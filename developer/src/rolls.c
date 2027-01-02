/* Film associations and the eight last choices. No camera setters or I/O here.
 * All persistence goes through NOVA's existing verified / deferred config writer. */
#include "rolls.h"
#include "library.h"
#include "feat.h"
#include "can.h"
#if !defined(CUBE_HOST) && defined(NOVA_FW) && NOVA_FW == 12
#include "gx80_state.h"
#define ROLL_V12
#endif

typedef struct { lens_info lens; roll_recipe recipe; int legacy; } pair;
static pair bindings[LENS_N];
/* Explicit shelf presets have no lens, LUT or grain policy. */
enum { STOCK_MAX = 16 };
typedef struct {
    int key, scan, strength, variant, wb, warmth, tint, contrast;
} stock_tune;
static stock_tune stocks[STOCK_MAX];
static int stock_count;
static int restored[LIBRARY_RECENT], binding_keys[LENS_N];
int roll_auto;
static lens_info candidate, stable, visited;
static unsigned samples;
static u32 first_ms, last_ms;
enum { NO_OVERLAY, LENS_OVERLAY, CONFIRMED_MIX };
static int locked, overlay, selected;
static roll_recipe original;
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
    extern int nova_fs_ok(void);
    return sim_ready && nova_fs_ok() && (sim_dial==1 || sim_dial==2) && sim_mode==sim_dial;
#elif defined(ROLL_V12)
    int mode = st_mode_dial();
    return (mode == ST_MODE_P || mode == ST_MODE_A) && mode == st_mode()
        && st_cam_mode() == 1 && !st_recording() && st_card_present()
        && !st_card_busy() && st_drive_raw() != 13;
#else
    return 0;
#endif
}

/* Polling pauses while a menu is open. A fresh read may invalidate the last
 * stable identity, but only roll_poll can establish a new one. */
static int lens_still_mounted(void) {
    lens_info current;
    return valid(&stable) && ready() && read_lens(&current) && same(&stable, &current);
}

int roll_count(void) { return library_count(FILM_HISTORY); }
int roll_at(int i) { return library_at(FILM_HISTORY, i); }
static void remember(int id) { library_remember(FILM_HISTORY, id); }
void roll_manual(int id) {
    overlay=NO_OVERLAY; remember(id);
    if (roll_auto && !lens_still_mounted()) {
        /* Reserve this choice for the next stable lens, not the old one. */
        stable.name[0] = 0;
        samples = 0;
    }
    locked=1; copy_lens(&visited,&stable);
    status="Manual";
}

/* Called only after SET succeeds, including accepting B from DISP. Loading
 * a table for preview, comparison or the RAM monitor never commits it. */
void roll_confirm_lut(void) {
    library_remember(LUT_HISTORY, cfg.lut);
#ifdef CUBE_HOST
    if (overlay)
        overlay = cfg.lut && cfg.look == selected && !feat_lut_base(cfg.lut - 1)
            ? CONFIRMED_MIX : LENS_OVERLAY;
#endif
}
/* Keep the pre-automatic manual state separate even when the same film
 * is used by two lenses. Temporary changes never update a saved binding. */
#define RECIPE_FIELDS(X) \
    X(film,cfg.look) X(strength,cfg.look_strength) X(variant,cfg.film_var) \
    X(wb,film_wb_on) X(warmth,wb_shift_ab) X(tint,wb_shift_gm) \
    X(contrast,cfg.t_contrast) X(grain,cfg.grain) X(texture,cfg.grain_type)
void roll_snapshot(roll_recipe *r) {
#define GET(name,setting) r->name=setting;
    RECIPE_FIELDS(GET)
#undef GET
    r->variant_key=0;
}
void roll_restore(const roll_recipe *r) {
#define SET(name,setting) setting=r->name;
    RECIPE_FIELDS(SET)
#undef SET
}
int roll_saved(const int *field) {
    if (overlay && cfg.look == selected) {
#define SAVED(name,setting) if(field==&setting) return original.name;
        RECIPE_FIELDS(SAVED)
#undef SAVED
    }
    return *field;
}
void roll_reset(void) {
    stock_count = 0;
    p_memset(bindings,0,sizeof bindings);
    p_memset(restored,0,sizeof restored);
    p_memset(binding_keys,0,sizeof binding_keys);
    p_memset(&stable,0,sizeof stable);
    p_memset(&visited,0,sizeof visited);
    library_reset(); roll_auto=0; overlay=NO_OVERLAY; samples=0; locked=0; status="Off"; reading_status=0;
}
static char *number(char *p, int v) {
    char d[12]; int i=0;
    if(v<0) { *p++='-'; v=-v; }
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
static int valid_settings(const roll_recipe *r) {
    return r->strength>=0 && r->strength<=100 && r->variant>=0 && r->variant<=4 &&
        r->wb>=0 && r->wb<=1 && r->warmth>=-12 && r->warmth<=12 &&
        r->tint>=-12 && r->tint<=12 && r->contrast>=-50 && r->contrast<=50 &&
        r->grain>=0 && r->grain<=4 && r->texture>=0 && r->texture<=1 &&
        r->variant_key>0 && r->variant_key<=268435456;
}
/* Only protect the lens section. The ordinary NOVA settings remain editable. */
static int section_sum(const char *from,const char *to) {
    u32 h=37;
    while(from<to) h=h*33u+(u8)*from++;
    return (int)(h&0x0fffffffu);
}
static char *line(char *p,char *end,const char *start,const char *finish) {
    if(end-p<=finish-start) return 0; /* keep room for NUL */
    while(start<finish) *p++=*start++;
    return p;
}
static int stock_find(int id)
{
    int key = library_film_key(id);
    for (int i = 0; i < stock_count; i++)
        if (stocks[i].key == key) return i;
    return -1;
}

int stock_saved(int id) { return stock_find(id) >= 0; }

/* Prepare the variant before committing any selection. With no saved profile
 * the current fine tuning remains global, as on previous releases. */
int stock_prepare(int id, roll_recipe *r)
{
    int i = stock_find(id);
    r->film = id;
    r->variant = 0;
    if (i >= 0) {
        const stock_tune *s = &stocks[i];
        if (library_resolve_film(s->key) != id || feat_recipe_key(id, s->variant) != s->scan)
            return 0;
        r->strength = s->strength;
        r->variant = s->variant;
        r->wb = s->wb;
        r->warmth = s->warmth;
        r->tint = s->tint;
        r->contrast = s->contrast;
    }
    return feat_prepare_film(id, r->variant);
}

const char *stock_action(int action)
{
    if (feat_colour_paused() || !feat_photo_ready()) return "Camera busy";
    int id = cfg.look, i = stock_find(id);
    int key = library_film_key(id);
    if (!key || library_resolve_film(key) != id) return "Choose a film";
    if (action == STOCK_DELETE) {
        if (i < 0) return "No saved tuning";
        --stock_count;
        if (i != stock_count) p_memcpy(&stocks[i], &stocks[stock_count], sizeof *stocks);
        return "Tuning removed";
    }
    roll_recipe r;
    roll_snapshot(&r);
    if (action == STOCK_RECALL) {
        if (i < 0) return "No saved tuning";
        if (!stock_prepare(id, &r)) return "Film variant unavailable";
        roll_restore(&r);
        feat_apply_look();
        roll_manual(id);
        return "Tuning restored";
    }
    if (action != STOCK_SAVE) return "Unknown action";
    int scan = feat_recipe_key(id, r.variant);
    if (!scan) return "Choose a LUT film";
    if (i < 0 && stock_count == STOCK_MAX) return "Film list full";
    int previous = stock_count;
    if (i < 0) i = stock_count++;
    stock_tune backup, next = {key, scan, r.strength, r.variant, r.wb, r.warmth, r.tint, r.contrast};
    p_memcpy(&backup, &stocks[i], sizeof backup);
    p_memcpy(&stocks[i], &next, sizeof next);
    if (!feat_settings_fit()) {
        p_memcpy(&stocks[i], &backup, sizeof backup);
        stock_count = previous;
        return "Settings full";
    }
    return "Tuning queued";
}

static char *save_stocks(char *p, char *end)
{
    for (int i = 0; i < stock_count; i++) {
        const stock_tune *s = &stocks[i];
        int values[] = {s->key, s->scan, s->strength, s->variant, s->wb, s->warmth, s->tint, s->contrast};
        char row[128], *q = field(row, "film_tune", -1);
        char *start = q;
        *q++ = 'v'; *q++ = '1';
        for (unsigned j = 0; j < sizeof values / sizeof *values; j++) {
            *q++ = ',';
            q = number(q, values[j]);
        }
        *q++ = ',';
        q = number(q, section_sum(start, q));
        *q++ = '\n';
        if (!(p = line(p, end, row, q))) return 0;
    }
    return p;
}
#ifdef CUBE_HOST
/* Active combinations belong to the simulator until automatic recipes ship
 * on the GX80. The ordinary settings still hold the previous manual film.
 * A separate, bounded line leaves both the lens list and its checksum intact. */
typedef struct {
    roll_recipe recipe;
    u32 film_key, lut_key;
} saved_mix;
static saved_mix pending_mix;

static char *save_mix(char *p, char *end) {
    if (overlay != CONFIRMED_MIX || cfg.look != selected || !cfg.lut) return p;
    roll_recipe r;
    roll_snapshot(&r);
    r.variant_key = feat_recipe_key(r.film, r.variant);
    u32 film = library_film_key(r.film), lut = feat_lut_key(cfg.lut);
    if (!valid_settings(&r) || !film || !lut || feat_lut_base(cfg.lut - 1)) return 0;
    /* Decimal settings use at most nine digits. Split the full LUT key. */
    int fields[] = { (int)film, (int)(lut >> 16), (int)(lut & 65535),
                     r.strength, r.variant, r.wb, r.warmth, r.tint, r.contrast,
                     r.grain, r.texture, r.variant_key };
    char row[128], *q = field(row, "lens_colour", -1);
    char *start = q;
    *q++ = 'v'; *q++ = '1';
    for (unsigned i = 0; i < sizeof fields / sizeof *fields; i++) {
        *q++ = ',';
        q = number(q, fields[i]);
    }
    *q++ = ',';
    q = number(q, section_sum(start, q));
    *q++ = '\n';
    return line(p, end, row, q);
}
#endif
char *roll_save(char *p,char *end) {
    static const char hex[]="0123456789ABCDEF";
    /* 62 name digits + 2 x 9 key digits + 8 range digits + 8 fields,
     * separators, tag and newline fit in a row. Never emit a partial list. */
    char row[160], *q;
    if(end-p<1) return 0;
    char *start=p;
    q=field(row,"lens_auto",-1); *q++=roll_auto?'1':'0'; *q++='\n';
    if(!(p=line(p,end,row,q))) return 0;
    for (int i=0;i<LENS_N;i++) {
        const pair *b=&bindings[i];
        const roll_recipe *r=&b->recipe;
        if(!binding_keys[i]) continue;
        if(!valid(&b->lens) || (!b->legacy && !valid_settings(r))) return 0;
        q=field(row,"lens",i); *q++='v'; *q++=b->legacy?'1':'2'; *q++=',';
        q=number(q,binding_keys[i]); *q++=',';
        q=number(q,b->lens.wide); *q++=','; q=number(q,b->lens.tele); *q++=',';
        for(const char *s=b->lens.name;*s;s++) { *q++=hex[(u8)*s>>4]; *q++=hex[*s&15]; }
        if(!b->legacy) {
            int v[]={r->strength,r->variant,r->wb,r->warmth,r->tint,r->contrast,
                     r->grain,r->texture,r->variant_key};
            for(unsigned k=0;k<sizeof v/sizeof *v;k++) { *q++=','; q=number(q,v[k]); }
        }
        *q++='\n';
        if(!(p=line(p,end,row,q))) return 0;
    }
    q=field(row,"recipe_check",-1); q=number(q,section_sum(start,p)); *q++='\n';
    if(!(p=line(p,end,row,q))) return 0;
#ifdef CUBE_HOST
    if (!(p = save_mix(p, end))) return 0;
#endif
    if (!(p = save_stocks(p, end))) return 0;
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
static int read_stock(const char *start, stock_tune *s)
{
    if (!prefix(start, "v1,")) return 0;
    const char *p = start + 3;
    int *fields[] = {&s->key, &s->scan, &s->strength, &s->variant, &s->wb,
                     &s->warmth, &s->tint, &s->contrast};
    for (unsigned j = 0; j < sizeof fields / sizeof *fields; j++) {
        int neg = *p == '-';
        if (neg) ++p;
        int n = readnum(&p);
        if (n < 0 || *p++ != ',') return 0;
        *fields[j] = neg ? -n : n;
    }
    int check = section_sum(start, p);
    return readnum(&p) == check && *p == '\n' &&
           s->key > 0 && s->key <= 268435456 && s->scan > 0 && s->scan <= 268435456 &&
           s->strength >= 0 && s->strength <= 100 && s->variant >= 0 && s->variant <= 4 &&
           (unsigned)s->wb <= 1 && s->warmth >= -12 && s->warmth <= 12 &&
           s->tint >= -12 && s->tint <= 12 && s->contrast >= -50 && s->contrast <= 50;
}
#ifdef CUBE_HOST
static int read_mix(const char *start, saved_mix *mix) {
    if (!prefix(start, "v1,")) return 0;
    const char *p = start + 3;
    int hi, lo, key;
    roll_recipe *r = &mix->recipe;
    int *fields[] = { &key, &hi, &lo, &r->strength, &r->variant, &r->wb,
                      &r->warmth, &r->tint, &r->contrast, &r->grain,
                      &r->texture, &r->variant_key };
    for (unsigned i = 0; i < sizeof fields / sizeof *fields; i++) {
        int neg = *p == '-';
        if (neg) p++;
        int v = readnum(&p);
        if (v < 0 || *p++ != ',') return 0;
        *fields[i] = neg ? -v : v;
    }
    if (key < 1 || key > 268435456 || (u32)hi > 65535 || (u32)lo > 65535 ||
        (!hi && !lo) || !valid_settings(r)) return 0;
    int sum = section_sum(start, p);
    if (readnum(&p) != sum || *p != '\n') return 0;
    mix->film_key = key;
    mix->lut_key = ((u32)hi << 16) | (u32)lo;
    return 1;
}
#endif
static int decode(const char *v,pair *out) {
    p_memset(out,0,sizeof *out);
    out->legacy=prefix(v,"v1,");
    if(!out->legacy && !prefix(v,"v2,")) return 0;
    v+=3;
    int key=readnum(&v);
    if(key<=0 || key>268435456 || *v++!=',') return 0;
    lens_info *a=&out->lens;
    a->wide=readnum(&v); if(a->wide<1 || *v++!=',') return 0;
    a->tele=readnum(&v); if(a->tele<1 || *v++!=',') return 0;
    for(int j=0;!eol(*v) && *v!=',';j++) {
        if(j>=MODEL_MAX-1) return 0;
        int hi=digit(*v++); if(hi<0) return 0;
        int lo=digit(*v++); if(lo<0) return 0;
        int c=hi*16+lo; if(c<32 || c>126) return 0;
        a->name[j]=(char)c;
    }
    if (!valid(a)) return 0;
    if(!out->legacy) {
        roll_recipe *r=&out->recipe;
        int *fields[]={&r->strength,&r->variant,&r->wb,&r->warmth,&r->tint,
                       &r->contrast,&r->grain,&r->texture,&r->variant_key};
        for(unsigned j=0;j<sizeof fields/sizeof *fields;j++) {
            if(*v++!=',') return 0;
            int neg=*v=='-'; if(neg) v++;
            int x=readnum(&v); if(x<0) return 0;
            *fields[j]=neg?-x:x;
        }
        if(!valid_settings(r)) return 0;
    }
    return eol(*v)?key:0;
}
/* Validate before parsing any global field, so a failed read cannot partially
 * change the next attempt from the backup. Legacy cards keep their v1 rules. */
int roll_verify(const char *text, int required) {
    int keys[STOCK_MAX], count = 0;
    const char *start=0;
    int seen=0, done=0;
#ifdef CUBE_HOST
    saved_mix mix;
    p_memset(&mix, 0, sizeof mix);
#endif
    lens_info names[LENS_N];
    for(const char *s=text;*s;) {
        const char *next=s;
        while(*next && *next!='\n') next++;
        if(*next) next++;
        if (prefix(s, "film_tune=")) {
            stock_tune tune;
            if (!done || count == STOCK_MAX || !read_stock(s + 10, &tune)) return 0;
            for (int j = 0; j < count; j++) if (keys[j] == tune.key) return 0;
            keys[count++] = tune.key;
            s = next;
            continue;
        }
#ifdef CUBE_HOST
        if (prefix(s, "lens_colour=")) {
            if (!done || mix.film_key || !read_mix(s + 12, &mix)) return 0;
            s = next;
            continue;
        }
#endif
        if(!required) {
            if(prefix(s,"recipe_check=") || (prefix(s,"lens") && s[4] && prefix(s+5,"=v2,"))) return 0;
        } else if(prefix(s,"lens_auto=")) {
            if(start || (s[10]!='0' && s[10]!='1') || s[11]!='\n') return 0;
            start=s;
        } else if(prefix(s,"lens") && s[4]>='0' && s[4]<='9' && s[5]=='=') {
            if(!start || done || s[4]>='0'+LENS_N) return 0;
            int i=s[4]-'0';
            pair b;
            if((seen&(1<<i)) || !decode(s+6,&b)) return 0;
            for(const char *c=s;c<next;c++) if(*c=='\r') return 0;
            for(int j=0;j<LENS_N;j++) if((seen&(1<<j)) && same(&names[j],&b.lens)) return 0;
            copy_lens(&names[i],&b.lens); seen|=1<<i;
        } else if(prefix(s,"recipe_check=")) {
            const char *value=s+13;
            if(!start || done || readnum(&value)!=section_sum(start,s) || *value!='\n') return 0;
            done=1;
        } else if(start && !done) return 0;
        s=next;
    }
    if (required && !done) return 0;
#ifdef CUBE_HOST
    p_memcpy(&pending_mix, &mix, sizeof mix);
#endif
    return 1;
}
void roll_load(const char *k,int n,const char *v) {
    if (n == 9 && prefix(k, "film_tune")) {
        if (stock_count < STOCK_MAX && read_stock(v, &stocks[stock_count])) stock_count++;
        return;
    }
    if(n==9 && prefix(k,"lens_auto")) { roll_auto=(*v=='1' && eol(v[1])); return; }
    if(n==7 && prefix(k,"recent") && k[6]>='0' && k[6]<'0'+LIBRARY_RECENT) {
        int key=readnum(&v);
        if(key>0 && eol(*v)) restored[k[6]-'0']=key;
        return;
    }
    if(n!=5 || !prefix(k,"lens") || k[4]<'0' || k[4]>='0'+LENS_N) return;
    int slot=k[4]-'0';
    binding_keys[slot]=decode(v,&bindings[slot]);
}
void roll_finish(void) {
    if (!library_loaded()) {
        for (int i = LIBRARY_RECENT - 1; i >= 0; --i) remember(library_resolve_film(restored[i]));
        if (!roll_count()) remember(cfg.look);
        library_remember(LUT_HISTORY, cfg.lut);
    }
    for(int i=0;i<LENS_N;i++) {
        int id=library_resolve_film(binding_keys[i]);
        bindings[i].recipe.film=id>0 && id<=n_looks && looks[id-1].lut>=0 ? id : 0;
    }
    for(int i=0;i<LENS_N;i++) {
        int copies=0;
        for(int j=0;j<LENS_N;j++) if(binding_keys[j] && same(&bindings[i].lens,&bindings[j].lens)) copies++;
        if(copies>1) bindings[i].recipe.film=0;
    }
    for(int i=0;i<LENS_N;i++) {
        if(bindings[i].legacy && !bindings[i].recipe.film) binding_keys[i]=0;
    }
    status=roll_auto?"Waiting":"Off";
#ifdef CUBE_HOST
    /* All settings and the library have now been parsed. Loading a film
     * may reuse nova_scratch, so never do this while parsing the file. */
    if (pending_mix.film_key) {
        roll_recipe *r = &pending_mix.recipe;
        r->film = library_resolve_film(pending_mix.film_key);
        if (roll_auto && cfg.lut && feat_lut_key(cfg.lut) == pending_mix.lut_key &&
            !feat_lut_base(cfg.lut - 1) && r->film &&
            feat_recipe_key(r->film, r->variant) == r->variant_key &&
            feat_prepare_lut(cfg.lut) && feat_prepare_film(r->film, r->variant)) {
            roll_snapshot(&original);
            roll_restore(r);
            selected = r->film;
            overlay = CONFIRMED_MIX;
        } else {
            /* Do not silently layer the LUT over an unrelated manual film. */
            cfg.lut = 0;
        }
        pending_mix.film_key = 0;
    }
#endif
}
static int find(const lens_info *l) {
    for (int i=0;i<LENS_N;i++)
        if(binding_keys[i] && same(&bindings[i].lens,l)) return i;
    return -1;
}
const char *roll_status(void) { return reading_status ? reading_status : status; }
const char *roll_name(void) { return stable.name[0]?stable.name:"-"; }
int roll_map(void) { int i=find(&stable); return i<0?0:bindings[i].recipe.film; }
int roll_slots(void) {
    int count=0;
    for(int i=0;i<LENS_N;i++) if(binding_keys[i]) count++;
    return count;
}
int roll_bound_strength(void) {
    int i=find(&stable);
    return i<0 || bindings[i].legacy ? -1 : bindings[i].recipe.strength;
}
int roll_differs(void) {
    int i=find(&stable);
    if(i<0) return 0;
    const roll_recipe *r=&bindings[i].recipe;
    if(bindings[i].legacy) return cfg.look!=r->film || cfg.film_var!=0;
#define DIFF(name,setting) if(r->name!=setting) return 1;
    RECIPE_FIELDS(DIFF)
#undef DIFF
    return 0;
}
void roll_enable(void) {
    samples=0; locked=0; reading_status=0;
    if (!roll_auto) { overlay=NO_OVERLAY; stable.name[0]=0; } /* keep the visible choice on disable */
    status=roll_auto?"Waiting":"Off";
}
const char *roll_recall(void) {
    if (!roll_auto || feat_preview_active() || !lens_still_mounted())
        return "Close menu and wait for lens";
    if (cfg.lut) return "Live LUT active";
    int i = find(&stable);
    if (i < 0) return "Unassigned";
    if (!bindings[i].recipe.film) return "Film unavailable";

    /* Re-arm only. After the menu closes, roll_poll must identify the lens
     * again and pass all the normal shooting and table checks. A subsequent
     * manual choice can still supersede this request. */
    roll_enable();
    return "Close menu to apply";
}

const char *roll_bind(int remove) {
    if (!roll_auto || feat_preview_active() || !lens_still_mounted())
        return "Close menu and wait for lens";
    int i=find(&stable);
    if (remove) {
        if(i<0) return "Unassigned";
        binding_keys[i]=0; bindings[i].recipe.film=0; overlay=NO_OVERLAY; status="Unassigned"; return "Lens unlinked";
    }
    roll_recipe r;
    roll_snapshot(&r);
    r.variant_key=feat_recipe_key(r.film,r.variant);
    if(cfg.lut || !valid_settings(&r) || library_resolve_film(library_film_key(r.film))!=r.film)
        return "Load a supported film first";
    if(i<0) for(i=0;i<LENS_N && binding_keys[i];i++) {}
    if(i==LENS_N) return "Lens list full";
    copy_lens(&bindings[i].lens,&stable);
    p_memcpy(&bindings[i].recipe,&r,sizeof r);
    bindings[i].legacy=0; binding_keys[i]=library_film_key(r.film);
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
    int i=find(&stable);
    if(i<0) {
        /* Unknown lens: do not activate any rule, leave current colour untouched. */
        status="Unassigned"; return;
    }
    if(cfg.lut) { status="Live LUT active"; return; }
    roll_recipe before, target;
    roll_snapshot(&before);
    const pair *b=&bindings[i];
    int id=b->recipe.film;
    if(b->legacy) {
        /* v1 linked just a film. Use manual settings, never those of another lens. */
        p_memcpy(&target,overlay?&original:&before,sizeof target);
        target.film=id; target.variant=0; target.variant_key=feat_recipe_key(id,0);
    } else p_memcpy(&target,&b->recipe,sizeof target);
    if(!id || !valid_settings(&target) || !feat_try_recipe(&target)) {
        status="Film unavailable"; return;
    }
    if(!overlay) p_memcpy(&original,&before,sizeof before);
    selected=id; overlay=LENS_OVERLAY; remember(id); status="Applied";
    feat_note(film_name(id),1800);
}
#ifdef CUBE_HOST
void roll_demo(void) {
    static const lens_info demo[]={{"SIM ZOOM",12,32},{"SIM PRIME",25,25}};
    static const char *names[]={"Doc Chrome","Portrait 400"};
    for (int i=0;i<2;i++) for (int j=0;j<n_looks;j++) if(equal(names[i],looks[j].name)) {
        copy_lens(&bindings[i].lens,&demo[i]);
        roll_recipe r={j+1,80,0,1,0,0,0,1,0,feat_recipe_key(j+1,0)};
        p_memcpy(&bindings[i].recipe,&r,sizeof r);
        bindings[i].legacy=0; binding_keys[i]=library_film_key(j+1);
    }
    roll_auto=1; roll_enable();
}
#endif
