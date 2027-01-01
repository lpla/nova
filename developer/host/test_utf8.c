/* cc -std=c11 -fsanitize=address,undefined host/test_utf8.c -o /tmp/test-utf8 */
#include <assert.h>
#include <string.h>
#include "../src/utf8.h"

static int columns(const char *s, const void *ctx)
{
    (void)ctx;
    int count = 0;
    while (*s) { utf8_next(&s); count++; }
    return count;
}

int main(void)
{
    char b[20];
    assert(utf8_copy(b, "Aé", 3) == 1 && !strcmp(b, "A"));
    assert(utf8_copy(b, "ñ镜📷", 9) == 5 && !strcmp(b, "ñ镜"));
    assert(utf8_copy(b, "ñ镜📷", 10) == 9 && !strcmp(b, "ñ镜📷"));
    assert(utf8_copy(b, 0, 1) == 0 && !*b);
    const char *bad[] = { "\xf0", "\xe0\xae", "\xc0\x80", "\xed\xa0\x80",
                          "\xf0\x80\x80\x80", "\xf4\x90\x80\x80", "\xe0\x80\x80" };
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++) {
        const char *p = bad[i];
        while (*p) assert(utf8_next(&p) == '?');
        assert(utf8_next(&p) == 0);
    }
    const char *s = utf8_line("uno dos\n镜头📷", b, sizeof b, 5, columns, 0);
    assert(!strcmp(b, "uno"));
    s = utf8_line(s, b, sizeof b, 3, columns, 0);
    assert(!strcmp(b, "dos"));
    s = utf8_line(s, b, sizeof b, 2, columns, 0);
    assert(!strcmp(b, "镜头"));
    s = utf8_line(s, b, sizeof b, 0, columns, 0);
    assert(!strcmp(b, "📷") && !*s);
    const char *word = "ñññ📷abcdefg镜头镜头ñññ🔧";
    for (int cap = 5; cap <= (int)sizeof b; cap++)
        for (int w = 1; w <= 20; w++) {
            s = word;
            while (*s) {
                const char *next = utf8_line(s, b, cap, w, columns, 0);
                assert(next > s && (int)strlen(b) < cap && columns(b, 0) <= w);
                assert(!strncmp(s, b, next - s) && (int)strlen(b) == next - s);
                s = next;
            }
        }
    return 0;
}
