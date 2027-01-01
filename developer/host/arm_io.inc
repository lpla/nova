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
static int file(const char *p) {
    return eq(p,"a:\\NOVA.CFG")?1:eq(p,"a:\\NOVA.NEW")?2:0;
}
int p_file_read(const char *p,void *d,u32 n) {
    int k=file(p); u32 len=k==1?lab_cfg_size:lab_new_size;
    if (!fs_ready || !k || !(k==1?lab_cfg_exists:lab_new_exists)) return -1;
    if (len>n) len=n;
    p_memcpy(d,k==1?lab_cfg:lab_new,len);
    return (int)len;
}
int p_file_write(const char *p,const void *s,u32 n) {
    int k=file(p); if (!fs_ready || !k || n>sizeof lab_cfg) return -1;
    if(tear_write==k) n/=2;
    if(k==1) {lab_cfg_exists=1; lab_cfg_size=n;} else {lab_new_exists=1; lab_new_size=n;}
    p_memcpy(k==1?lab_cfg:lab_new,s,n); return (int)n;
}
int p_file_remove(const char *p) {
    int k=file(p); if (!fs_ready || !k) return -1;
    if(k==1) lab_cfg_exists=lab_cfg_size=0; else lab_new_exists=lab_new_size=0;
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
    else if(file(p)==1 && lab_cfg_size) {source=lab_cfg;length=lab_cfg_size;}
    else if(file(p)==2 && lab_new_size) {source=lab_new;length=lab_new_size;}
    else return -1;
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
static u32 lease[25000];
void *p_lease(u32 n) { return n<=sizeof lease?lease:0; }
void p_unlease(void *p) { (void)p; }
