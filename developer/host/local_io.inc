/* Simulator only. Four private files, no virtual pass-through to a real card. */
static int fs_ready = 1, simulated_half, tear_write;
static char cfg_file[768], tmp_file[768], slot_a[768], slot_b[768];
int c24_fix_extra;
volatile u32 nova_card_events;
int nova_fs_ok(void) { return fs_ready; }
int g9cs_current_crc(int slots, u32 *out) { (void)slots; (void)out; return -1; }
u32 g9cs_file_crc(int slot) { (void)slot; return 0; }
int g9cs_restore(int slot, int slots) { (void)slot; (void)slots; return -1; }
static void set_card(const char *dir) {
    if (!dir || !*dir) return;
    if (strlen(dir) > sizeof(cfg_file)-16) { fputs("Simulator path too long\n",stderr); exit(2); }
    snprintf(cfg_file,sizeof(cfg_file),"%s/NOVA.CFG",dir);
    snprintf(tmp_file,sizeof(tmp_file),"%s/NOVA.NEW",dir);
    snprintf(slot_a,sizeof(slot_a),"%s/NVA80A.SAV",dir);
    snprintf(slot_b,sizeof(slot_b),"%s/NVA80B.SAV",dir);
}
static const char *map_cfg(const char *p) {
    if (!cfg_file[0] || !fs_ready) return NULL;
    if (!strcmp(p,"a:\\NOVA.CFG")) return cfg_file;
    if (!strcmp(p,"a:\\NOVA.NEW")) return tmp_file;
    if (!strcmp(p,"a:\\NVA80A.SAV")) return slot_a;
    if (!strcmp(p,"a:\\NVA80B.SAV")) return slot_b;
    return NULL;
}
int p_file_read(const char *p, void *d, u32 m) {
    const char *path = map_cfg(p);
    FILE *f = path ? fopen(path,"rb") : NULL;
    if (!f) return -1;
    int n = (int)fread(d,1,m,f);
    if (ferror(f)) n = -1;
    fclose(f); return n;
}
int p_file_write(const char *p, const void *s, u32 l) {
    const char *path = map_cfg(p);
    if (!cfg_file[0]) { printf("write %s %u bytes\n",p,l); return (int)l; }
    if (!path || getenv("LAB_READONLY")) return -1;
    FILE *f = fopen(path,"wb");
    if (!f) return -1;
    /* Fault injection, only on the private virtual card. */
    if ((tear_write==1 && path==cfg_file) || (tear_write==2 && path==tmp_file) ||
        (tear_write==3 && path==slot_a) || (tear_write==4 && path==slot_b)) l/=2;
    int n = (int)fwrite(s,1,l,f);
    return fclose(f) ? -1 : n;
}
int p_file_remove(const char *p) { const char *path = map_cfg(p); return path && !getenv("LAB_READONLY") ? remove(path) : -1; }
static FILE *strm;
int p_fopen(const char *p) {
    ++lab_opens;
    if (strm || !fs_ready) return -1;
    u8 *data = lab_gx3_file(p);
    u32 length = LAB_GX3_BYTES;
    if (!data) data = lab_cube_file(p, &length);
    if (data) {
        strm = fmemopen(data, length, "rb");
        return strm ? 0 : -1;
    }
    const char *path = map_cfg(p);
    if (strstr(p,"NOVALUTS")) path = getenv("LAB_LUT") ? getenv("LAB_LUT") : "out/NOVALUTS.BIN";
    if (strstr(p,"NOVALANG")) path = getenv("NOVALANG") ? getenv("NOVALANG") : "out/NOVALANG.BIN";
    if (!path) return -1;
    strm = fopen(path,"rb");
    return strm ? 0 : -1;
}
