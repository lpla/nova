/* Bare-metal ARM build of the simulator. No Panasonic code, no OS, no devices.
 * The Python host loads only the three bounded data arrays and a test config. */
#define printf(...) ((void)0)
#define fputs(...) ((void)0)
static void strcpy(char *d,const char *s) { while ((*d++=*s++)) {} }
void *p_memcpy(void *d,const void *s,u32 n) {
    u8 *dst=d; const u8 *src=s; while (n--) *dst++=*src++; return d;
}
void *p_memset(void *d,int c,u32 n) { u8 *b=d; while (n--) *b++=(u8)c; return d; }
u32 p_ticks(void) { return now_ms+754000; }
int c24_fix_extra;
volatile u32 nova_card_events;
static int simulated_half, tear_write;
static int fs_ready = 1;
int nova_fs_ok(void) { return fs_ready; }
int g9cs_current_crc(int slots,u32 *out) { (void)slots;(void)out;return -1; }
u32 g9cs_file_crc(int slot) { (void)slot;return 0; }
int g9cs_restore(int slot,int slots) { (void)slot;(void)slots;return -1; }
static int eq(const char *a,const char *b) {
    while (*a && *a==*b) ++a,++b; return *a==*b;
}
u8 lab_pack[721120], lab_lang[65536], lab_cfg[6144];
u32 lab_lang_size, lab_cfg_size;
u8 lab_new[6144];
u32 lab_new_size, lab_new_exists, lab_cfg_exists;
u8 lab_sa[6144], lab_sb[6144];
u32 lab_sa_size, lab_sb_size, lab_sa_exists, lab_sb_exists;
typedef struct { const char *path; u8 *data; u32 *size, *exists; } lab_file;
static const lab_file lab_files[] = {
    {"a:\\NOVA.CFG", lab_cfg, &lab_cfg_size, &lab_cfg_exists},
    {"a:\\NOVA.NEW", lab_new, &lab_new_size, &lab_new_exists},
    {"a:\\NVA80A.SAV", lab_sa, &lab_sa_size, &lab_sa_exists},
    {"a:\\NVA80B.SAV", lab_sb, &lab_sb_size, &lab_sb_exists},
};
static const lab_file *file(const char *p) {
    for (unsigned i=0; i<sizeof lab_files/sizeof *lab_files; i++)
        if (eq(p, lab_files[i].path)) return &lab_files[i];
    return 0;
}
int p_file_read(const char *p,void *d,u32 n) {
    const lab_file *f=file(p);
    if (!fs_ready || !f || !*f->exists) return -1;
    if (*f->size<n) n=*f->size;
    p_memcpy(d,f->data,n);
    return (int)n;
}
int p_file_write(const char *p,const void *s,u32 n) {
    const lab_file *f=file(p);
    if (!fs_ready || !f || n>sizeof lab_cfg) return -1;
    if (tear_write==f-lab_files+1) n/=2;
    *f->exists=1; *f->size=n;
    p_memcpy(f->data,s,n); return (int)n;
}
int p_file_remove(const char *p) {
    const lab_file *f=file(p);
    if (!fs_ready || !f || !*f->exists) return -1;
    *f->exists=*f->size=0;
    return 0;
}
static u8 *source;
static u32 position, length;
int p_fopen(const char *p) {
    ++lab_opens;
    if(source || !fs_ready) return -1;
    if(eq(p,"a:\\NOVALUTS.BIN")) {source=lab_pack;length=sizeof lab_pack;}
    else if(eq(p,"a:\\NOVALANG.BIN")) {source=lab_lang;length=lab_lang_size;}
    else if((source=lab_gx3_file(p))) length=LAB_GX3_BYTES;
    else if((source=lab_cube_file(p, &length))) {}
    else {
        const lab_file *f=file(p);
        if (!f || !*f->exists) return -1;
        source=f->data; length=*f->size;
    }
    position=0; return 0;
}
void p_fclose(void) { source=0; }
int p_fsize(void) { return source?(int)length:-1; }
int p_fseek(u32 pos) { if(!source || pos>length) return -1; position=pos; return 0; }
int p_fread(void *d,u32 n) {
    if(!source) return -1;
    if (n>length-position) n=length-position;
    p_memcpy(d,source+position,n); position+=n; return (int)n;
}
#ifndef NOVA_RAM
static u32 lease[25000];
void *p_lease(u32 n) { return !lab_low && n<=sizeof lease?lease:0; }
void p_unlease(void *p) { (void)p; }
#endif
