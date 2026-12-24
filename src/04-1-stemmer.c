#include "00-obshchee.h"

static const char *SUF[] = {
    "\xD0\xBE\xD1\x81\xD1\x82\xD1\x8F\xD0\xBC\xD0\xB8",
    "\xD0\xB5\xD1\x81\xD1\x82\xD1\x8F\xD0\xBC\xD0\xB8",
    "\xD0\xB0\xD0\xBC\xD0\xB8",
    "\xD1\x8F\xD0\xBC\xD0\xB8",
    "\xD0\xBE\xD0\xB3\xD0\xBE",
    "\xD0\xB5\xD0\xB3\xD0\xBE",
    "\xD0\xBE\xD0\xBC\xD1\x83",
    "\xD0\xB5\xD0\xBC\xD1\x83",
    "\xD1\x8B\xD0\xBC\xD0\xB8",
    "\xD0\xB8\xD0\xBC\xD0\xB8",
    "\xD0\xB0\xD1\x85",
    "\xD1\x8F\xD1\x85",
    "\xD0\xBE\xD0\xBC",
    "\xD0\xB5\xD0\xBC",
    "\xD0\xBE\xD0\xB9",
    "\xD0\xB5\xD0\xB9",
    "\xD1\x8B\xD0\xB9",
    "\xD0\xB8\xD0\xB9",
    "\xD0\xB0\xD1\x8F",
    "\xD1\x8F\xD1\x8F",
    "\xD0\xBE\xD0\xB5",
    "\xD0\xB5\xD0\xB5",
    "\xD1\x8B\xD0\xB5",
    "\xD0\xB8\xD0\xB5",
    "\xD0\xBE\xD1\x8E",
    "\xD0\xB5\xD1\x8E",
    "\xD0\xBE\xD0\xB2",
    "\xD0\xB5\xD0\xB2",
    "\xD0\xB0\xD0\xBC",
    "\xD1\x8F\xD0\xBC",
    "\xD1\x83",
    "\xD1\x8E",
    "\xD0\xB0",
    "\xD1\x8F",
    "\xD1\x8B",
    "\xD0\xB8",
    "\xD0\xB5",
    "\xD0\xBE",
    "\xD1\x8C",
    NULL
};

static int has_cyr(const char *s) {
    while (*s) {
        int cp = 0;
        int k = utf8_get(s, &cp);
        if (k <= 0) {
            break;
        }
        if (cp >= 0x410 && cp <= 0x44F) {
            return 1;
        }
        s += k;
    }
    return 0;
}

static int has_lat(const char *s) {
    while (*s) {
        int cp = 0;
        int k = utf8_get(s, &cp);
        if (k <= 0) {
            break;
        }
        if ((cp >= 'a' && cp <= 'z') || (cp >= 'A' && cp <= 'Z')) {
            return 1;
        }
        s += k;
    }
    return 0;
}

void stem_token(const char *in, char *out) {
    char low[256];
    int ln = 0;
    const char *p = in ? in : "";
    while (*p && ln < 180) {
        int cp = 0;
        int k = utf8_get(p, &cp);
        if (k <= 0) {
            break;
        }
        ln += utf8_put(low + ln, cp_lower(cp));
        p += k;
    }
    low[ln] = 0;
    strcpy(out, low);
    if (!has_cyr(low) || has_lat(low)) {
        return;
    }
    int n = (int)strlen(out);
    int chars = utf8_chars(out);
    for (int i = 0; SUF[i]; i++) {
        int m = (int)strlen(SUF[i]);
        int sc = utf8_chars(SUF[i]);
        if (m <= n && chars - sc >= 3 && memcmp(out + n - m, SUF[i], (size_t)m) == 0) {
            out[n - m] = 0;
            return;
        }
    }
}
