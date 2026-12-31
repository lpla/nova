/* Film associations and the eight last choices. No camera setters or I/O here.
 * All persistence goes through NOVA's existing verified / deferred config writer. */
#include "rolls.h"
#include "feat.h"
#include "filmdb.h"
#if !defined(CUBE_HOST) && defined(NOVA_FW) && NOVA_FW == 12
#include "gx80_state.h"
#define ROLL_V12
#endif

typedef struct { lens_info lens; int film; } pair;
static pair bindings[LENS_N];
static int history[ROLL_N], used, restored[ROLL_N], pending_keys[LENS_N];
int roll_auto;
static lens_info candidate, stable, visited;
static unsigned samples;
static u32 first_ms, last_ms;
static int locked, overlay, original, original_var, selected;
static const char *status="Off";
/* Temporary loss of identification must not discard the last decision. */
static const char *reading_status;
#ifdef CUBE_HOST
lens_info sim_lens;
int sim_ready = 1, sim_dial = 1, sim_mode = 1;
#endif
static int equal(const char *a, const char *b) {
    while (*a && *a == *b) { a++; b++; }
    return *a == *b;
}
static int same(const lens_info *a, const lens_info *b) {
    return a->wide == b->wide && a->tele == b->tele && equal(a->name,b->name);
}
static void copy_lens(lens_info *to, const lens_info *from) {
    p_memcpy(to,from,sizeof *to);
}
static int valid(const lens_info *l) {
    if (l->wide < 1 || l->wide > l->tele || l->tele > 2000) return 0;
    int seen = 0;
    for (unsigned i = 0; i < MODEL_MAX; i++) {
        unsigned char c = (unsigned char)l->name[i];
        if (!c) return seen;
        if (c < 32 || c > 126) return 0;
        if (c != ' ') seen = 1;
    }
    return 0;
}
static int read_lens(lens_info *out) {
#ifdef CUBE_HOST
    copy_lens(out,&sim_lens);
    return valid(out);
#elif defined(ROLL_V12)
    if (!st_lens_attached()) return 0;
    /* Bound reads strictly within the name field, never keep a borrowed pointer.
     * Sample again on another tick. No v1.2 addresses on v1.3. */
    const volatile char *s = st_lens_name();
    if (!s || !*s) return 0;
    for (unsigned i = 0; i < MODEL_MAX; i++) {
        char c = s[i]; out->name[i] = c;
        if (!c) break;
    }
    out->wide = st_lens_wide_mm(); out->tele = st_lens_tele_mm();
    return st_lens_attached() && s == st_lens_name() && valid(out);
#else
    (void)out; return 0;
#endif
}
static int ready(void) {
#ifdef CUBE_HOST
    return sim_ready && (sim_dial==1 || sim_dial==2) && sim_mode==sim_dial;
#elif defined(ROLL_V12)
    int mode = st_mode_dial();
    return (mode == ST_MODE_P || mode == ST_MODE_A) && mode == st_mode()
        && st_cam_mode() == 1 && !st_recording() && st_card_present()
        && !st_card_busy() && st_drive_raw() != 13;
#else
    return 0;
#endif
}

/* Name-derived keys survive catalogue reordering. Separate built-ins and
 * user looks. A missing or ambiguous key never selects another entry. */
static int key_for(int id) {
    if (id < 1 || id > look_count()) return 0;
    const look *l = look_get(id);
    u32 h = id > n_looks ? 101u : 37u;
    for (const char *s = l->name; *s; ++s) h = h * 33u + (u8)*s;
    if (id > n_looks) for (int i=0;i<42;i++) h = h * 33u + l->rec[i];
    return 1 + (int)(h & 0x0fffffffu);
}
static int resolve(int key) {
    if (!key) return 0;
    int id = 0;
    for (int i=1;i<=look_count();i++) if (key_for(i)==key) {
        if (id) return 0;
        id = i;
    }
    return id;
}
int roll_count(void) { return used; }
int roll_at(int i) { return i >= 0 && i < used ? history[i] : 0; }
static void remember(int id) {
    if (id < 1 || id > look_count()) return;
    int i = 0;
    while (i < used && history[i] != id) i++;
    if (i == used && used < ROLL_N) used++;
    if (i == ROLL_N) i--;
    for (;i>0;i--) history[i]=history[i-1];
    history[0]=id;
}
void roll_manual(int id) {
    overlay=0; remember(id);
    locked=1; copy_lens(&visited,&stable);
    status="Manual";
}
int roll_saved(const int *field) {
    if (overlay && cfg.look == selected && cfg.film_var == 0) {
        if (field == &cfg.look) return original;
        if (field == &cfg.film_var) return original_var;
    }
    return *field;
}
void roll_reset(void) {
    p_memset(bindings,0,sizeof bindings);
    p_memset(restored,0,sizeof restored);
    p_memset(pending_keys,0,sizeof pending_keys);
    p_memset(&stable,0,sizeof stable);
    p_memset(&visited,0,sizeof visited);
    used=0; roll_auto=0; overlay=0; samples=0; locked=0; status="Off"; reading_status=0;
}
static char *number(char *p, int v) {
    char d[12]; int i=0;
    do { d[i++]=(char)('0'+v%10); v/=10; } while(v);
    while(i) *p++=d[--i];
    return p;
}
static char *field(char *p,const char *prefix,int slot) {
    while (*prefix) *p++=*prefix++;
    if (slot>=0) *p++=(char)('0'+slot);
    *p++='=';
    return p;
}
char *roll_save(char *p,char *end) {
    static const char hex[]="0123456789ABCDEF";
    if (roll_auto && end-p>=16) {
        p=field(p,"lens_auto",-1); *p++='1'; *p++='\n';
    }
    for (int i=0;i<used && end-p>=24;i++) {
        p=field(p,"recent",i); p=number(p,key_for(history[i])); *p++='\n';
    }
    for (int i=0;i<LENS_N && end-p>=96;i++) {
        const pair *b=&bindings[i];
        if (!b->film || !valid(&b->lens)) continue;
        p=field(p,"lens",i); *p++='v'; *p++='1'; *p++=',';
        p=number(p,key_for(b->film)); *p++=',';
        p=number(p,b->lens.wide); *p++=','; p=number(p,b->lens.tele); *p++=',';
        for(const char *s=b->lens.name;*s;s++) { *p++=hex[(u8)*s>>4]; *p++=hex[*s&15]; }
        *p++='\n';
    }
    *p=0; return p;
}
static int readnum(const char **at) {
    const char *p=*at; int v=0;
    while (*p>='0' && *p<='9') {
        if (p-*at>=9) return -1;
        v=v*10+(*p++-'0');
    }
    if (p==*at) return -1;
    *at=p; return v;
}
static int digit(char c) {
    return c>='0'&&c<='9'?c-'0':c>='A'&&c<='F'?c-'A'+10:-1;
}
static int eol(char c) { return !c || c=='\n'||c=='\r'; }
static int prefix(const char *k,const char *s) {
    while (*s) if (*k++!=*s++) return 0;
    return 1;
}
void roll_load(const char *k,int n,const char *v) {
    if(n==9 && prefix(k,"lens_auto")) { roll_auto=(*v=='1' && eol(v[1])); return; }
    if(n==7 && prefix(k,"recent") && k[6]>='0' && k[6]<'0'+ROLL_N) {
        int key=readnum(&v);
        if(key>0 && eol(*v)) restored[k[6]-'0']=key;
        return;
    }
    if(n!=5 || !prefix(k,"lens") || k[4]<'0' || k[4]>='0'+LENS_N || !prefix(v,"v1,")) return;
    v+=3; int i=k[4]-'0', key=readnum(&v);
    if(key<=0 || *v++!=',') return;
    lens_info a; p_memset(&a,0,sizeof a);
    a.wide=readnum(&v); if(a.wide<1 || *v++!=',') return;
    a.tele=readnum(&v); if(a.tele<1 || *v++!=',') return;
    for(int j=0;!eol(*v);j++) {
        if(j>=MODEL_MAX-1) return;
        int hi=digit(*v++); if(hi<0) return;
        int lo=digit(*v++); if(lo<0) return;
        int c=hi*16+lo; if(c<32 || c>126) return;
        a.name[j]=(char)c;
    }
    if (!valid(&a)) return;
    copy_lens(&bindings[i].lens,&a); pending_keys[i]=key;
}
void roll_finish(void) {
    for(int i=ROLL_N-1;i>=0;i--) remember(resolve(restored[i]));
    if (!used) remember(cfg.look);
    for(int i=0;i<LENS_N;i++) {
        int id=resolve(pending_keys[i]);
        bindings[i].film=id>0 && id<=n_looks && looks[id-1].lut>=0 ? id : 0;
    }
    for(int i=0;i<LENS_N;i++) {
        int copies=0;
        for(int j=0;j<LENS_N;j++) if(pending_keys[j] && same(&bindings[i].lens,&bindings[j].lens)) copies++;
        if(copies>1) bindings[i].film=0;
    }
    status=roll_auto?"Waiting":"Off";
}
static int find(const lens_info *l) {
    for (int i=0;i<LENS_N;i++)
        if(bindings[i].film && same(&bindings[i].lens,l)) return i;
    return -1;
}
const char *roll_status(void) { return reading_status ? reading_status : status; }
const char *roll_name(void) { return stable.name[0]?stable.name:"-"; }
int roll_map(void) { int i=find(&stable); return i<0?0:bindings[i].film; }
void roll_enable(void) {
    samples=0; locked=0; reading_status=0;
    if (!roll_auto) { overlay=0; stable.name[0]=0; } /* keep the visible choice on disable */
    status=roll_auto?"Waiting":"Off";
}
const char *roll_bind(int remove) {
    lens_info check;
    if (!roll_auto || !valid(&stable) || !read_lens(&check) || !same(&stable,&check))
        return "Close menu and wait for lens";
    int i=find(&stable);
    if (remove) {
        if(i<0) return "Unassigned";
        bindings[i].film=0; overlay=0; status="Unassigned"; return "Lens unlinked";
    }
    if(cfg.film_var) return "Choose Canonical first";
    if(cfg.lut || !feat_film_is_lut(cfg.look) || feat_film_lut_index(cfg.look,0)<0)
        return "Load a film first";
    if(i<0) for(i=0;i<LENS_N && bindings[i].film;i++) {}
    if(i==LENS_N) return "Lens list full";
    copy_lens(&bindings[i].lens,&stable); bindings[i].film=cfg.look;
    copy_lens(&visited,&stable); locked=1; status="Linked";
    return "Lens linked";
}
void roll_poll(u32 now,int allow) {
    if(!roll_auto) { samples=0; return; }
    if(!allow || !ready()) { samples=0; return; }
    lens_info got; p_memset(&got,0,sizeof got);
    if(!read_lens(&got)) { samples=0; stable.name[0]=0; reading_status="No lens"; return; }
    /* Stop advertising the old lens at the first differing sample. A manual
     * selection during identification will then follow the next stable lens.
     * Keep visited intact so a transient gap alone never re-applies a film. */
    if(!same(&got,&stable)) { stable.name[0]=0; reading_status="Waiting"; }
    if(!samples || now-last_ms>450u || !same(&got,&candidate)) {
        copy_lens(&candidate,&got); first_ms=last_ms=now; samples=1; return;
    }
    if(now-last_ms<100u) return;
    last_ms=now; if(samples<4) ++samples;
    if(samples<4 || now-first_ms<600u) return;
    copy_lens(&stable,&candidate); reading_status=0;
    if(locked && (!visited.name[0] || same(&visited,&stable))) {
        if(!visited.name[0]) copy_lens(&visited,&stable);
        return;
    }
    copy_lens(&visited,&stable); locked=1;
    int id=roll_map();
    if(!id) {
        /* Unknown lens: do not activate any rule, leave current colour untouched. */
        status="Unassigned"; return;
    }
    if(cfg.lut) { status="Live LUT active"; return; }
    int old=cfg.look, v=cfg.film_var;
    if(!feat_try_film(id)) { status="Film unavailable"; return; }
    if(!overlay) { original=old; original_var=v; }
    selected=id; overlay=1; remember(id); status="Applied";
    feat_note(look_get(id)->name,1800);
}
#ifdef CUBE_HOST
void roll_demo(void) {
    static const lens_info demo[]={{"SIM ZOOM",12,32},{"SIM PRIME",25,25}};
    static const char *names[]={"Doc Chrome","Portrait 400"};
    for (int i=0;i<2;i++) for (int j=0;j<n_looks;j++) if(equal(names[i],looks[j].name)) {
        copy_lens(&bindings[i].lens,&demo[i]); bindings[i].film=j+1;
    }
    roll_auto=1; roll_enable();
}
#endif
