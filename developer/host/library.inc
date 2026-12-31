/* Shared simulator presentation. Only the classic shelf and Live LUT browser
 * have a focusable media item. These functions never commit a selection. */
#include "../src/library.h"
#include "../src/filmdb.h"

static const int lab_kinds[] = { FILM_STARS, LUT_STARS, LUT_HISTORY };

static const char *lut_title(int id)
{
    return id > 0 && id <= n_luts ? lut_name[id - 1] : "-";
}

static const char *item_title(int list, int id)
{
    if (list == LUT_STARS || list == LUT_HISTORY) return lut_title(id);
    if (id < 1 || id > look_count()) return "-";
    return id <= n_filmdb ? filmdb[id - 1].stock : look_get(id)->name;
}

static int focus_kind(void)
{
    return menu_test_is_lut() ? LUT_STARS : FILM_STARS;
}

static const char *focus_name(void)
{
    return item_title(focus_kind(), menu_test_focus());
}

static int focus_starred(void)
{
    return library_contains(focus_kind(), menu_test_focus());
}
