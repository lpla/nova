/* Exported entry points of the simulator, linked only in the Unicorn lab. */
#include "../src/rolls.h"
#include "../src/can.h"
extern volatile u32 cfg_stats[6];
extern int cfg_load_result;
u8 lab_rgb[SCR_W*SCR_H*3];
u32 lab_state[64];
static char lab_chip[80];
u32 lab_lists[3][LIBRARY_STARS + 2], lab_focus[8];
char lab_selector[64];
static int mounted, zoom=18;
static const lens_info optics[]={
    {"",0,0},{"SIM ZOOM",12,32},{"SIM PRIME",25,25},{"SIM OTHER",25,25},{"SIM ZOOM",14,42},{"SIM FIFTH",45,45}
};
static const char *arm_film(int id) {
    return id < 1 || id > look_count() ? "-" : film_name(id);
}
void lab_start(int low) {
    p_poke32(0x01d6dbd4,1); fwmem[0x428]=2; fwmem[0x429]=1;
    g_init(bb); feat_init();
#ifdef NOVA_RAM
    ram_boot();
#else
    if (!cfg_load_result) {
        roll_demo(); cfg.look_strength=80; cfg.grain=1; cfg.lut=0; cfg.film_var=0;
        film_wb_on=1; wb_shift_ab=wb_shift_gm=0; cfg.lang=5; i18n_tick();
    }
#endif
    feat_apply_look(); pages_init(); lab_low = low; menu_open();
}
int lab_input(int action,int a,int b) {
    switch(action) {
    case 0:
        if(a<0 || a>200) return -1;
        while(a--) {
            now_ms+=33; menu_tick(now_ms);
            feat_tick(p_ticks(),menu_is_open());
#ifdef NOVA_RAM
            ram_poll(p_ticks());
#endif
        }
        break;
    case 1: if(a<0 || a>5) return -1; mounted=a; p_memcpy(&sim_lens,&optics[a],sizeof sim_lens); break;
    case 2: menu_key(a,a); break;
    case 3: menu_touch(a,b,1); menu_touch(a,b,2); break;
    case 4: menu_close(); break;
    case 5: menu_close(); menu_open_classic(); menu_goto_tab(-99); menu_test_select("Film Simulation"); break;
    case 6: return menu_test_select(lab_selector);
    case 7: menu_set_touch_mode(a); break;
    case 8: lab_pressure(!a); break;
    case 9: roll_auto=a; roll_enable(); break;
    case 10: zoom=a; break;
    case 11: sim_ready=a; break;
    case 12: fs_ready=a; break;
    case 13:
        menu_close(); cfg.lang=1; i18n_tick(); s9_enabled=1; menu_open();
        return s9_test_find(a==2 ? "Film Simulation" : a ? "Real Time LUT" : "Night mode");
    case 14: menu_touch(a,b,1); break;
    case 15: case 16:
        now_ms+=16; menu_touch(a,b,3);
        if(action==16) { menu_tick(now_ms); feat_tick(p_ticks(),menu_is_open()); }
        break;
    case 17: menu_touch(a,b,2); break;
    case 18: sim_mode=sim_dial=a; break;
    case 19: lab_recipe_limit=a; break;
    case 20: tear_write=a; break;
    case 21: /* Test fixture with an exact name and range, supplied by the offline runner. */
        if(a<1 || b<a || b>2000 || lab_selector[MODEL_MAX-1]) return -1;
        p_memcpy(sim_lens.name,lab_selector,MODEL_MAX);
        sim_lens.wide=a; sim_lens.tele=b; break;
    case 22: return menu_test_browse(a, b);
    case 24: if (!s9_test_text()) return -1; break;
    case 23: lab_mount_gx3(a); break;
    case 25: simulated_shutter = a; break;
    case 26: nm_mock_recording = a; break;
    case 27: grain_fault = a; break;
    case 28: return lab_hold(a,b);
    case 29: mock_file = a; break;
    default: return -1;
    }
    return 0;
}
void lab_render(void) {
    static u32 stripe[SCR_W*48];
    for(int y=0;y<SCR_H;y+=48) {
        g_band(stripe,y,48); menu_draw();
        p_memcpy(bb+y*SCR_W,stripe,sizeof stripe);
    }
    if (!menu_is_open()) hud_preview();
    for (int y = 0; y < SCR_H; ++y)
        lab_rgb_row(lab_rgb + 3 * y * SCR_W, y, 1);
}
void lab_report(void) {
    u8 t[2187];
    u32 fields[]={now_ms,cfg.look,(u32)arm_film(cfg.look),sim_lens.wide,sim_lens.tele,mounted==1?zoom:sim_lens.wide,
        mounted,(u32)roll_name(),(u32)arm_film(roll_map()),(u32)roll_status(),roll_auto,lab_low || can_compact(),
        menu_is_open(),menu_test_screen(),menu_test_sel(),cfg_stats[0],cfg_stats[1],cfg_load_result,p_recording(),
        feat_hw_table(t),feat_film_lut_index(cfg.look,cfg.film_var),cfg.look_strength,cfg.grain,film_wb_on,
        wb_shift_ab,wb_shift_gm,cfg.film_var,roll_saved(&cfg.look),roll_count()};
    p_memcpy(lab_state,fields,sizeof fields);
    lab_focus[0] = (u32)focus_name();
    lab_focus[1] = (u32)lut_title(cfg.lut);
    lab_focus[2] = focus_starred();
    lab_focus[3] = menu_test_list();
    lab_focus[4] = menu_test_is_lut();
    lab_focus[5] = library_hidden(FILM_HISTORY);
    lab_focus[6] = menu_test_groups();
    lab_focus[7] = menu_test_group_pos();
    for (int i = 0; i < 3; ++i) {
        int kind = lab_kinds[i], n = library_count(kind);
        lab_lists[i][0] = n;
        lab_lists[i][1] = library_hidden(kind);
        for (int j = 0; j < n; ++j)
            lab_lists[i][j+2] = (u32)item_title(kind, library_at(kind, j));
    }
    extern int lab_pending(void);
    lab_state[37]=!fs_ready;
    lab_state[38]=lab_pending();
    lab_state[39]=menu_animating();
    lab_state[40]=ui_lut_strength;
    lab_state[41]=s9_test_misc(2);
    lab_state[42]=cfg.g9_night_lcd;
    lab_state[43]=cfg.lut;
    lab_state[44]=feat_preview_active();
    unsigned sum=0;
    if(fields[19]) for(unsigned j=0;j<sizeof t;j++) sum=sum*31u+t[j];
    lab_state[45]=sum&0x7fffffffu;
    lab_state[46]=cfg.t_contrast;
    lab_state[47]=cfg.grain_type;
    lab_state[48]=roll_bound_strength();
    lab_state[49]=roll_differs();
    lab_state[50]=roll_slots();
    lab_state[51]=lab_save_issue;
    lab_state[52]=feat_preview_original();
    lab_state[53]=lab_opens;
    lab_state[54]=cfg.texture;
    lab_state[55]=grain_level;
    lab_state[56]=lumix_level;
    lab_state[57]=(u32)feat_status();
    lab_state[58]=feat_colour_paused();
    lab_state[59]=lab_pulses;
    lab_state[60]=lab_long;
    lab_state[61]=feat_chip_text(lab_chip);
    lab_state[62]=(u32)lab_chip;
    lab_state[63]=playback_hq;
    for(int i=0;i<roll_count();i++) lab_state[29+i]=(u32)arm_film(roll_at(i));
}
