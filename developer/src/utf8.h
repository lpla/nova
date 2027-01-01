#ifndef NOVA_UTF8_H
#define NOVA_UTF8_H

/* NUL-terminated menu text. Consume one byte on error, so a bad lead byte
 * cannot swallow ASCII, consume the terminator or make a reader stall. */
static inline unsigned utf8_next(const char **s)
{
    const unsigned char *p = (const unsigned char *)*s;
    unsigned lead = *p;
    if (!lead) return 0;
    (*s)++;
    if (lead < 128) return lead;
    if (lead < 0xc2 || lead > 0xf4) return '?';
    int len = lead < 0xe0 ? 2 : lead < 0xf0 ? 3 : 4;
    unsigned cp = lead & (0x7f >> len);
    for (int i = 1; i < len; i++) {
        unsigned c = p[i];
        if ((c & 0xc0) != 0x80) return '?';
        cp = (cp << 6) | (c & 63);
    }
    if ((len == 3 && cp < 0x800) || (len == 4 && cp < 0x10000) ||
        (cp >= 0xd800 && cp <= 0xdfff) || (lead == 0xf4 && p[1] > 0x8f)) return '?';
    *s += len - 1;
    return cp;
}

static inline int utf8_copy(char *out, const char *s, int cap)
{
    int n = 0;
    if (cap <= 0) return 0;
    while (s && *s && n < cap - 1) {
        const char *start = s;
        unsigned cp = utf8_next(&s);
        if (s - start >= cap - n) break;
        if (cp == '?') out[n++] = '?';
        else while (start < s) out[n++] = *start++;
    }
    out[n] = 0;
    return n;
}

typedef int (*utf8_width)(const char *, const void *);

/* cap >= 5. Find the longest fitting prefix using the real font and
 * kerning. Prefer a word break, but also handle CJK and long filenames.
 * A single over-wide glyph still advances the input. */
static inline const char *utf8_line(const char *s, char *out, int cap,
                                    int width, utf8_width measure, const void *ctx)
{
    int hi = 0, lo = 0;
    while (s[hi] && s[hi] != '\n') {
        const char *p = s + hi;
        unsigned cp = utf8_next(&p);
        if (p - s >= cap) break;
        if (cp == '?') out[hi++] = '?';
        else while (s + hi < p) { out[hi] = s[hi]; hi++; }
    }
    out[hi] = 0;
    if (measure(out, ctx) > width) {
        while (lo < hi) {
            int k = (lo + hi + 1) / 2;
            while (k < hi && (out[k] & 0xc0) == 0x80) k++;
            char saved = out[k]; out[k] = 0;
            int fits = measure(out, ctx) <= width;
            out[k] = saved;
            if (fits) lo = k;
            else {
                do k--; while (k && (out[k] & 0xc0) == 0x80);
                hi = k;
            }
        }
        if (!hi) { const char *p = s; utf8_next(&p); hi = (int)(p - s); }
    }
    if (s[hi] && s[hi] != '\n' && s[hi] != ' ') {
        int k = hi;
        while (k > 0 && s[k] != ' ') k--;
        if (k) hi = k;
    }
    out[hi] = 0;
    s += hi;
    while (*s == ' ') s++;
    return *s == '\n' ? s + 1 : s;
}
#endif
