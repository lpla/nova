/* One bounded store for manual favorites and the two independent histories.
 * A missing or ambiguous item occupies its original slot but is not selectable.
 * Only explicit changes and catalog refreshes resolve keys. Drawing never scans
 * the LUT pack and never writes to the card. */
#include "library.h"
#include "feat.h"

typedef struct {
    u32 key;
    u16 id;
} entry;

typedef struct {
    entry *items;
    int size, limit;
} sequence;

static entry favorites[2][LIBRARY_STARS], recent[2][LIBRARY_RECENT];
static sequence lists[LIBRARY_LISTS] = {
    { favorites[0], 0, LIBRARY_STARS }, { favorites[1], 0, LIBRARY_STARS },
    { recent[0], 0, LIBRARY_RECENT }, { recent[1], 0, LIBRARY_RECENT }
};
static int loaded, restored_lut;

static int is_lut(enum library_list list)
{
    return list == LUT_STARS || list == LUT_HISTORY;
}

/* Name-derived keys survive catalogue reordering. Separate built-ins and
 * user looks. A missing or ambiguous key never selects another entry. */
u32 library_film_key(int id)
{
    if (id < 1 || id > look_count()) return 0;
    const look *l = look_get(id);
    u32 h = id > n_looks ? 101u : 37u;
    for (const char *s = l->name; *s; ++s) h = h * 33u + (u8)*s;
    if (id > n_looks) for (int i=0;i<42;i++) h = h * 33u + l->rec[i];
    return 1u + (h & 0x0fffffffu);
}

static u32 item_key(enum library_list list, int id)
{
    return is_lut(list) ? feat_lut_key(id) : library_film_key(id);
}

static int resolve(enum library_list list, u32 key)
{
    if (!key) return 0;
    int count = is_lut(list) ? n_luts : look_count();
    int found = 0;
    for (int id = 1; id <= count; ++id) {
        if (item_key(list, id) != key) continue;
        if (found) return 0;
        found = id;
    }
    return found;
}

int library_resolve_film(u32 key) { return resolve(FILM_HISTORY, key); }
int library_resolve_lut(u32 key) { return resolve(LUT_HISTORY, key); }

void library_refresh(void)
{
    for (int i = 0; i < LIBRARY_LISTS; ++i) {
        sequence *s = &lists[i];
        for (int j = 0; j < s->size; ++j)
            s->items[j].id = (u16)resolve(i, s->items[j].key);
    }
}

void library_reset(void)
{
    for (int i = 0; i < LIBRARY_LISTS; ++i) lists[i].size = 0;
    loaded = restored_lut = 0;
}

int library_loaded(void) { return loaded; }
int library_active_lut(void) { return restored_lut; }

int library_hidden(enum library_list list)
{
    const sequence *s = &lists[list];
    int hidden = 0;
    for (int i = 0; i < s->size; ++i) hidden += !s->items[i].id;
    return hidden;
}

int library_count(enum library_list list)
{
    return lists[list].size - library_hidden(list);
}

int library_at(enum library_list list, int index)
{
    const sequence *s = &lists[list];
    for (int i = 0; i < s->size; ++i)
        if (s->items[i].id && index-- == 0) return s->items[i].id;
    return 0;
}

static int position(const sequence *s, int id)
{
    for (int i = 0; i < s->size; ++i)
        if (s->items[i].id == id) return i;
    return -1;
}

int library_contains(enum library_list list, int id)
{
    return id > 0 && position(&lists[list], id) >= 0;
}

enum star_result library_toggle(enum library_list list, int id)
{
    if ((list != FILM_STARS && list != LUT_STARS) || id <= 0) return STAR_UNAVAILABLE;
    sequence *s = &lists[list];
    int pos = position(s, id);
    if (pos >= 0) {
        --s->size;
        for (int i = pos; i < s->size; ++i) s->items[i] = s->items[i + 1];
        return STAR_REMOVED;
    }
    if (s->size == s->limit) return STAR_FULL;
    u32 key = item_key(list, id);
    if (resolve(list, key) != id) return STAR_UNAVAILABLE;
    s->items[s->size++] = (entry){ key, (u16)id };
    return STAR_ADDED;
}

void library_remember(enum library_list list, int id)
{
    if ((list != FILM_HISTORY && list != LUT_HISTORY) || id <= 0) return;
    sequence *s = &lists[list];
    int pos = position(s, id);
    if (pos == 0) return;
    u32 key = item_key(list, id);
    if (resolve(list, key) != id) return;
    if (pos < 0) {
        if (s->size < s->limit) ++s->size;
        pos = s->size - 1;
    }
    for (int i = pos; i > 0; --i) s->items[i] = s->items[i - 1];
    s->items[0] = (entry){ key, (u16)id };
}

/* One checked record. Each ordered group consists of fixed-width hex keys,
 * followed by the active LUT key and a checksum for accidental damage.
 * The size is measured before the first byte is emitted. */
static const char prefix[] = "library=v1/";

static u32 checksum(const char *begin, const char *end)
{
    u32 h = 37;
    while (begin < end) h = h * 33u + (u8)*begin++;
    return h;
}

static char *put_hex(char *p, u32 key)
{
    static const char digits[] = "0123456789ABCDEF";
    for (int shift = 28; shift >= 0; shift -= 4) *p++ = digits[(key >> shift) & 15u];
    return p;
}

char *library_save(char *p, char *end, int active_lut)
{
    int length = sizeof prefix - 1 + LIBRARY_LISTS + 8 + 1 + 8 + 1;
    for (int i = 0; i < LIBRARY_LISTS; ++i) length += 8 * lists[i].size;
    if (end - p <= length) return 0;
    char *start = p;
    for (const char *q = prefix; *q; ++q) *p++ = *q;
    for (int i = 0; i < LIBRARY_LISTS; ++i) {
        const sequence *s = &lists[i];
        for (int j = 0; j < s->size; ++j) p = put_hex(p, s->items[j].key);
        *p++ = '/';
    }
    p = put_hex(p, feat_lut_key(active_lut));
    *p++ = '/';
    p = put_hex(p, checksum(start, p));
    *p++ = '\n';
    *p = 0;
    return p;
}

static int get_hex(const char **at, u32 *key)
{
    u32 n = 0;
    for (int i = 0; i < 8; ++i) {
        char c = **at;
        if (c >= '0' && c <= '9') n = (n << 4) | (u32)(c - '0');
        else if (c >= 'A' && c <= 'F') n = (n << 4) | (u32)(c - 'A' + 10);
        else return 0;
        ++*at;
    }
    *key = n;
    return 1;
}

static int starts(const char *s, const char *label)
{
    while (*label) if (*s++ != *label++) return 0;
    return 1;
}

int library_read(const char *text, int required)
{
    const char *line = 0;
    for (const char *s = text; *s;) {
        if (starts(s, "library=")) {
            if (line || !required || !starts(s, prefix)) return 0;
            line = s;
        }
        while (*s && *s != '\n') ++s;
        if (*s) ++s;
    }
    if (!line) return !required;
    /* Parse into a temporary buffer. A bad CFG must leave NEW a clean slate. */
    u32 keys[2 * (LIBRARY_STARS + LIBRARY_RECENT)], active, sum;
    int ends[LIBRARY_LISTS], n = 0;
    const char *p = line + sizeof prefix - 1;
    for (int i = 0; i < LIBRARY_LISTS; ++i) {
        int begin = n;
        while (*p != '/') {
            u32 key;
            if (n - begin == lists[i].limit || !get_hex(&p, &key) || !key) return 0;
            for (int j = begin; j < n; ++j) if (keys[j] == key) return 0;
            keys[n++] = key;
        }
        ends[i] = n;
        ++p;
    }
    if (!get_hex(&p, &active) || *p++ != '/') return 0;
    u32 expected = checksum(line, p);
    if (!get_hex(&p, &sum) || sum != expected || *p != '\n') return 0;

    n = 0;
    for (int i = 0; i < LIBRARY_LISTS; ++i) {
        sequence *s = &lists[i];
        s->size = ends[i] - n;
        for (int j = 0; j < s->size; ++j) s->items[j].key = keys[n++];
    }
    library_refresh();
    restored_lut = library_resolve_lut(active);
    loaded = 1;
    return 1;
}
