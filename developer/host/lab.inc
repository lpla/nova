/* Fixture generator and a restricted simulator channel. Never built for the camera. */
#include "../src/rolls.h"
#include "../src/can.h"
extern volatile u32 cfg_stats[6];
extern int cfg_load_result;
static const lens_info lenses[] = {
    {"",0,0},{"SIM ZOOM",12,32},{"SIM PRIME",25,25},{"SIM OTHER",25,25},{"SIM ZOOM",14,42},{"SIM FIFTH",45,45}
};
static int lens_id, zoom_mm=18;
static void change_lens(int n) {
    lens_id=n>=0 && n<(int)(sizeof lenses/sizeof *lenses)?n:0;
    sim_lens=lenses[lens_id];
}
static int fixture(const char *file) {
    /* A handful of stable menu labels let the same tests drive this catalog
     * and a local release pack. All color data below is synthetic. */
    static const char *const labels[] = {
        [0] = "Identity (test)", [3] = "Teal & Orange", [4] = "Bleach bypass", [5] = "Cool matte",
        [7] = "Sepia", [10] = "False colour"
    };
    FILE *f=fopen(file,"wb"); if(!f) return 1;
    const unsigned n=LOOKS_PACK_RECORDS;
    u8 h[8]={'N','L','U','T',n&255,n>>8,2212&255,2212>>8};
    if(fwrite(h,1,8,f)!=8) return 1;
    for(unsigned i=0;i<n;i++) {
        u8 row[2212]={0};
        if (i < sizeof labels / sizeof labels[0] && labels[i])
            snprintf((char *)row, 20, "%s", labels[i]);
        else
            snprintf((char *)row, 20, "LAB %03u", i);
        for(int k=0;k<n_looks;k++)
            if(looks[k].lut==(int)i && looks[k].lutname)
                snprintf((char *)row,20,"%.19s",looks[k].lutname);
        row[20] = (u8)(i < 10 || i == 14 ? 0 : i < 14 ? 1 : 2 + (i - 15) / 40);
        for(int k=0;k<729;k++) {
            const int node[3]={k/81,(k/9)%9,k%9};
            for(int j=0;j<3;j++) row[24+3*k+j]=(u8)(node[j]==8?63:8*node[j]);
            /* Distinct midtones exercise both the chart and the strength
             * curve. Keep the end points and the identity entry untouched. */
            if (i && node[0] > 0 && node[0] < 8)
                row[24 + 3*k] = (u8)(8*node[0] + (int)(i % 13) - 6);
        }
        /* Six-bit Y, Cb, Cr identity grid plus a diagnostic node at black. */
        row[24]=(u8)(i&63); row[25]=(u8)(i>>6);
        if(fwrite(row,1,sizeof row,f)!=sizeof row) return 1;
    }
    return fclose(f)!=0;
}
static void json_text(const char *s) {
    putchar('"');
    for(;*s;s++) {
        if(*s=='"' || *s=='\\') putchar('\\');
        putchar((unsigned char)*s<32?' ':*s);
    }
    putchar('"');
}
static void title(int f) {
    if(f<=0 || f>look_count()) json_text("-");
    else json_text(film_name(f));
}
static void emit_state(void) {
    u8 tab[2187];
    int ok=feat_hw_table(tab);
    printf("\nSTATE {\"time\":%u,\"look\":%d,\"film\":",now_ms,cfg.look);
    title(cfg.look);
    printf(",\"focus\":"); json_text(focus_name());
    printf(",\"live_name\":"); json_text(lut_title(cfg.lut));
    printf(",\"starred\":%d,\"list\":%d", focus_starred(), menu_test_list());
    printf(",\"lut_screen\":%d,\"recent_hidden\":%d", menu_test_is_lut(), library_hidden(FILM_HISTORY));
    printf(",\"groups\":%d,\"group_pos\":%d", menu_test_groups(), menu_test_group_pos());
    const char *names[] = {"films", "luts", "lut_recent"};
    for (int i = 0; i < 3; ++i) {
        int kind = lab_kinds[i];
        printf(",\"%s_hidden\":%d,\"%s\":[", names[i], library_hidden(kind), names[i]);
        for (int j = 0; j < library_count(kind); ++j) {
            if (j) putchar(',');
            json_text(item_title(kind, library_at(kind, j)));
        }
        putchar(']');
    }
    printf(",\"opacity\":%d,\"overlay\":%d,\"night\":%d,\"live\":%d",ui_lut_strength,s9_test_misc(2),cfg.g9_night_lcd,cfg.lut);
    unsigned sum=0;
    if(ok) for(unsigned j=0;j<sizeof tab;j++) sum=sum*31u+tab[j];
    printf(",\"preview\":%d,\"table_sum\":%u",feat_preview_active(),sum&0x7fffffffu);
    printf(",\"paused\":%d",feat_colour_paused());
    printf(",\"pulses\":%d,\"action\":%d",lab_pulses,lab_long);
    char chip[80];
    printf(",\"chip_kind\":%d,\"chip\":",feat_chip_text(chip));
    json_text(chip);
    printf(",\"hq\":%d",playback_hq);
    printf(",\"original\":%d,\"opens\":%u",feat_preview_original(),lab_opens);
    extern int lab_pending(void);
    int pending=lab_pending();
    printf(",\"contrast\":%d,\"texture\":%d,\"bound_strength\":%d,\"differs\":%d,\"slots\":%d,\"save_issue\":%d",
           cfg.t_contrast,cfg.grain_type,roll_bound_strength(),roll_differs(),roll_slots(),lab_save_issue);
    /* Keep "texture" as the original grain_type alias for older traces. */
    printf(",\"grain_type\":%d,\"video_texture\":%d",cfg.grain_type,cfg.texture);
    printf(",\"grain_stage\":%d,\"lumix_stage\":%d",grain_level,lumix_level);
    printf(",\"effect_status\":");json_text(feat_status());
    printf(",\"animating\":%d,\"pending\":%d,\"busy\":%d",menu_animating(),pending,!fs_ready);
    printf(",\"wide\":%d,\"tele\":%d,\"mm\":%d",sim_lens.wide,sim_lens.tele,lens_id==1?zoom_mm:sim_lens.wide);
    printf(",\"lens\":%d,\"name\":",lens_id);json_text(roll_name());
    printf(",\"bound\":");title(roll_map());
    printf(",\"status\":");json_text(roll_status());
    printf(",\"active\":%d,\"low\":%d,\"open\":%d,\"screen\":%d,\"sel\":%d,"
           "\"writes\":%u,\"errors\":%u,\"loaded\":%d,\"rec\":%d,\"table\":%d,\"lut\":%d,"
           "\"strength\":%d,\"grain\":%d,\"awb\":%d,\"warm\":%d,\"tint\":%d,\"variant\":%d,"
           "\"manual\":%d,\"recent\":[",
           roll_auto,lab_low || can_compact(),menu_is_open(),menu_test_screen(),menu_test_sel(),
           cfg_stats[0],cfg_stats[1],cfg_load_result,p_recording(),ok,
           feat_film_lut_index(cfg.look,cfg.film_var),cfg.look_strength,cfg.grain,
           film_wb_on,wb_shift_ab,wb_shift_gm,cfg.film_var,roll_saved(&cfg.look));
    for(int i=0;i<roll_count();i++) { if(i) putchar(','); title(roll_at(i)); }
    printf("]}\n");fflush(stdout);
}
static int lab_token(char *t) {
    if(t[0]!=':') return 0;
    if(!strcmp(t,":state")) emit_state();
    else if(!strncmp(t,":dcf",4)) mock_file=atoi(t+4);
    else if(!strncmp(t,":hold",5)) {
        unsigned int bit; int scans;
        if(sscanf(t+5,"%x,%d",&bit,&scans)!=2 || lab_hold(bit,scans)<0) exit(3);
    }
    else if(!strncmp(t,":lens",5)) change_lens(atoi(t+5));
    else if(!strncmp(t,":zoom",5)) zoom_mm=atoi(t+5);
    else if(!strcmp(t,":demo")) { roll_demo(); cfg.look_strength=80; cfg.grain=1;
        cfg.lut=0; film_wb_on=1; wb_shift_ab=wb_shift_gm=0; cfg.film_var=0; }
    else if(!strcmp(t,":on") || !strcmp(t,":off")) {
        roll_auto=!strcmp(t,":on"); roll_enable();
    } else if(!strcmp(t,":link") || !strcmp(t,":unlink")) {
        printf("LINK %s\n",roll_bind(t[1]=='u'));
    } else if(!strcmp(t,":night") || !strcmp(t,":s9lut") || !strcmp(t,":s9film")) {
        menu_close(); cfg.lang=1; i18n_tick(); s9_enabled=1; menu_open();
        if (s9_test_find(t[1]=='n' ? "Night mode" : t[3]=='l' ? "Real Time LUT" : "Film Simulation")<0) exit(3);
    }
    else if(!strcmp(t,":tearCFG")) tear_write=1;
    else if(!strcmp(t,":tearNEW")) tear_write=2;
    else if(!strcmp(t,":tearA")) tear_write=3;
    else if(!strcmp(t,":tearB")) tear_write=4;
    else if(!strcmp(t,":intact")) tear_write=0;
    else if(!strcmp(t,":text")) { if(!s9_test_text()) exit(3); }
    else if(!strncmp(t,":gx3",4)) lab_mount_gx3(atoi(t+4));
    else if(!strncmp(t,":cap",4)) lab_recipe_limit=atoi(t+4);
    else if(!strncmp(t,":browse",7)) {
        int kind, index;
        if (sscanf(t+7,"%d,%d",&kind,&index)!=2 || menu_test_browse(kind,index)<0) exit(3);
    }
    else if(!strcmp(t,":busy")) fs_ready=0;
    else if(!strcmp(t,":free")) fs_ready=1;
    else if(!strcmp(t,":modeP")) sim_mode=sim_dial=1;
    else if(!strcmp(t,":modeA")) sim_mode=sim_dial=2;
    else if(!strcmp(t,":modeC")) sim_mode=sim_dial=3;
    else if(!strcmp(t,":switch")) { sim_mode=2; sim_dial=1; }
    else if(!strcmp(t,":video")) sim_ready=0;
    else if(!strcmp(t,":still")) sim_ready=1;
    else if(!strcmp(t,":half")) simulated_shutter=K_HALF;
    else if(!strcmp(t,":full")) simulated_shutter=3;
    else if(!strcmp(t,":up")) simulated_shutter=0;
    else if(!strcmp(t,":grain_mismatch")) grain_fault=1;
    else if(!strcmp(t,":lumix_mismatch")) grain_fault=2;
    else if(!strcmp(t,":live")) cfg.lut=1;
    else if(!strcmp(t,":unlive")) cfg.lut=0;
    else if(!strcmp(t,":reset")) feat_reset_all();
    else if(!strcmp(t,":close")) menu_close();
    else if(!strcmp(t,":home")) { menu_close(); menu_open_classic(); menu_goto_tab(-99); menu_test_select("Film Simulation"); }
    else if(!strncmp(t,":manual",7)) {
        int f=atoi(t+7); if(f<0 || f>n_looks) exit(3);
        feat_film_loading(); cfg.look=f; feat_apply_look(); roll_manual(f);
    } else { fprintf(stderr,"Unrecognised simulator command %s\n",t); exit(3); }
    return 1;
}
