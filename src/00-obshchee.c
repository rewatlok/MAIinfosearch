#include "00-obshchee.h"

#ifdef _WIN32
#include <direct.h>
#include <windows.h>
#else
#include <dirent.h>
#include <sys/stat.h>
#endif

void buf_init(Buf *b) {
    b->s = NULL;
    b->n = 0;
    b->cap = 0;
}

void buf_free(Buf *b) {
    free(b->s);
    b->s = NULL;
    b->n = 0;
    b->cap = 0;
}

void buf_add(Buf *b, const char *p, int n) {
    if (b->n + n + 1 > b->cap) {
        int c = b->cap ? b->cap : 64;
        while (b->n + n + 1 > c) {
            c *= 2;
        }
        char *s = (char *)realloc(b->s, (size_t)c);
        if (!s) {
            return;
        }
        b->s = s;
        b->cap = c;
    }
    if (n > 0) {
        memcpy(b->s + b->n, p, (size_t)n);
    }
    b->n += n;
    b->s[b->n] = 0;
}

void buf_puts(Buf *b, const char *p) {
    buf_add(b, p, (int)strlen(p));
}

void buf_putc(Buf *b, char c) {
    buf_add(b, &c, 1);
}

void vecs_push(VecS *v, char *s) {
    if (v->n + 1 > v->cap) {
        int c = v->cap ? v->cap * 2 : 16;
        char **p = (char **)realloc(v->s, (size_t)c * sizeof(char *));
        if (!p) {
            return;
        }
        v->s = p;
        v->cap = c;
    }
    v->s[v->n++] = s;
}

void vecs_free(VecS *v) {
    for (int i = 0; i < v->n; i++) {
        free(v->s[i]);
    }
    free(v->s);
    v->s = NULL;
    v->n = 0;
    v->cap = 0;
}

void veci_push(VecI *v, int x) {
    if (v->n + 1 > v->cap) {
        int c = v->cap ? v->cap * 2 : 16;
        int *p = (int *)realloc(v->v, (size_t)c * sizeof(int));
        if (!p) {
            return;
        }
        v->v = p;
        v->cap = c;
    }
    v->v[v->n++] = x;
}

void veci_free(VecI *v) {
    free(v->v);
    v->v = NULL;
    v->n = 0;
    v->cap = 0;
}

VecI veci_clone(const int *v, int n) {
    VecI r;
    r.v = NULL;
    r.n = 0;
    r.cap = 0;
    for (int i = 0; i < n; i++) {
        veci_push(&r, v[i]);
    }
    return r;
}

static unsigned hash_str(const char *s) {
    unsigned h = 2166136261u;
    for (const unsigned char *p = (const unsigned char *)s; *p; p++) {
        h ^= *p;
        h *= 16777619u;
    }
    return h;
}

void map_init(Map *m) {
    m->s = NULL;
    m->cap = 0;
    m->n = 0;
}

void map_free(Map *m) {
    for (int i = 0; i < m->cap; i++) {
        if (m->s[i].used) {
            free(m->s[i].key);
        }
    }
    free(m->s);
    m->s = NULL;
    m->cap = 0;
    m->n = 0;
}

static void map_grow(Map *m, int ncap) {
    Slot *old = m->s;
    int ocap = m->cap;
    m->s = (Slot *)calloc((size_t)ncap, sizeof(Slot));
    m->cap = ncap;
    m->n = 0;
    for (int i = 0; i < ocap; i++) {
        if (!old[i].used) {
            continue;
        }
        unsigned h = hash_str(old[i].key);
        for (int k = 0; k < ncap; k++) {
            int j = (int)((h + (unsigned)k) % (unsigned)ncap);
            if (!m->s[j].used) {
                m->s[j] = old[i];
                m->n++;
                break;
            }
        }
    }
    free(old);
}

int *map_get(Map *m, const char *key, int make) {
    if (m->cap == 0) {
        if (!make) {
            return NULL;
        }
        map_grow(m, 1024);
    } else if (make && (m->n + 1) * 2 > m->cap) {
        map_grow(m, m->cap * 2);
    }
    unsigned h = hash_str(key);
    for (int i = 0; i < m->cap; i++) {
        int j = (int)((h + (unsigned)i) % (unsigned)m->cap);
        if (!m->s[j].used) {
            if (!make) {
                return NULL;
            }
            m->s[j].used = 1;
            m->s[j].key = strdup(key);
            m->s[j].val = -1;
            m->n++;
            return &m->s[j].val;
        }
        if (strcmp(m->s[j].key, key) == 0) {
            return &m->s[j].val;
        }
    }
    return NULL;
}

int utf8_get(const char *s, int *cp) {
    const unsigned char *u = (const unsigned char *)s;
    if (u[0] < 0x80) {
        *cp = u[0];
        return u[0] ? 1 : 0;
    }
    if ((u[0] & 0xE0) == 0xC0 && (u[1] & 0xC0) == 0x80) {
        *cp = ((u[0] & 31) << 6) | (u[1] & 63);
        return 2;
    }
    if ((u[0] & 0xF0) == 0xE0 && (u[1] & 0xC0) == 0x80 && (u[2] & 0xC0) == 0x80) {
        *cp = ((u[0] & 15) << 12) | ((u[1] & 63) << 6) | (u[2] & 63);
        return 3;
    }
    if ((u[0] & 0xF8) == 0xF0 && (u[1] & 0xC0) == 0x80 && (u[2] & 0xC0) == 0x80 && (u[3] & 0xC0) == 0x80) {
        *cp = ((u[0] & 7) << 18) | ((u[1] & 63) << 12) | ((u[2] & 63) << 6) | (u[3] & 63);
        return 4;
    }
    *cp = u[0];
    return 1;
}

int utf8_put(char *d, int cp) {
    if (cp < 0x80) {
        d[0] = (char)cp;
        return 1;
    }
    if (cp < 0x800) {
        d[0] = (char)(0xC0 | (cp >> 6));
        d[1] = (char)(0x80 | (cp & 63));
        return 2;
    }
    d[0] = (char)(0xE0 | (cp >> 12));
    d[1] = (char)(0x80 | ((cp >> 6) & 63));
    d[2] = (char)(0x80 | (cp & 63));
    return 3;
}

int utf8_chars(const char *s) {
    int n = 0;
    while (*s) {
        int cp = 0;
        int k = utf8_get(s, &cp);
        if (k <= 0) {
            break;
        }
        n++;
        s += k;
    }
    return n;
}

int cp_is_letter(int cp) {
    if (cp >= 'A' && cp <= 'Z') {
        return 1;
    }
    if (cp >= 'a' && cp <= 'z') {
        return 1;
    }
    if (cp >= 0x410 && cp <= 0x44F) {
        return 1;
    }
    if (cp == 0x401 || cp == 0x451) {
        return 1;
    }
    return 0;
}

int cp_is_digit(int cp) {
    return cp >= '0' && cp <= '9';
}

int cp_lower(int cp) {
    if (cp >= 'A' && cp <= 'Z') {
        return cp - 'A' + 'a';
    }
    if (cp >= 0x410 && cp <= 0x42F) {
        return cp + 0x20;
    }
    if (cp == 0x401 || cp == 0x451) {
        return 0x435;
    }
    return cp;
}

void for_each_token(const char *text, void *ctx, void (*fn)(void *, const char *)) {
    char buf[256];
    int n = 0;
    int chars = 0;
    const char *s = text ? text : "";
    while (*s) {
        int cp = 0;
        int k = utf8_get(s, &cp);
        if (k <= 0) {
            break;
        }
        if (cp_is_letter(cp) || cp_is_digit(cp)) {
            if (n < 180) {
                n += utf8_put(buf + n, cp_lower(cp));
            }
            chars++;
            s += k;
        } else {
            if (chars > 0) {
                buf[n] = 0;
                fn(ctx, buf);
            }
            n = 0;
            chars = 0;
            s += k;
        }
    }
    if (chars > 0) {
        buf[n] = 0;
        fn(ctx, buf);
    }
}

char *read_file(const char *path, int *n) {
    FILE *f = fopen(path, "rb");
    if (!f) {
        *n = 0;
        return NULL;
    }
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (sz < 0) {
        sz = 0;
    }
    char *s = (char *)malloc((size_t)sz + 1);
    if (!s) {
        fclose(f);
        *n = 0;
        return NULL;
    }
    int got = (int)fread(s, 1, (size_t)sz, f);
    if (got != sz || ferror(f)) {
        fprintf(stderr, "cannot read complete file: %s\n", path);
        exit(EXIT_FAILURE);
    }
    s[got] = 0;
    fclose(f);
    *n = got;
    return s;
}

static char *dup_range(const char *p, int n) {
    char *s = (char *)malloc((size_t)n + 1);
    if (!s) {
        return NULL;
    }
    memcpy(s, p, (size_t)n);
    s[n] = 0;
    return s;
}

static void parse_doc(Doc *d, char *file, int n) {
    d->raw_n = n;
    d->title = strdup("");
    d->url = strdup("");
    char *s = file;
    char *end = file + n;
    while (s < end && *s == '@') {
        char *line = s;
        while (s < end && *s != '\n') {
            s++;
        }
        int len = (int)(s - line);
        if (len > 0 && line[len - 1] == '\r') {
            len--;
        }
        if (s < end && *s == '\n') {
            s++;
        }
        if (len >= 5 && memcmp(line, "@url ", 5) == 0) {
            free(d->url);
            d->url = dup_range(line + 5, len - 5);
        } else if (len >= 7 && memcmp(line, "@title ", 7) == 0) {
            free(d->title);
            d->title = dup_range(line + 7, len - 7);
        }
    }
    if (s < end && *s == '\r' && s + 1 < end && s[1] == '\n') s += 2;
    else if (s < end && *s == '\n') ++s;
    d->text = s;
    d->text_n = (int)(end - s);
}

static int cmp_name(const void *a, const void *b) {
    const char *sa = *(char *const *)a;
    const char *sb = *(char *const *)b;
    return strcmp(sa, sb);
}

int load_docs(const char *dir, Doc **out) {
    VecS names;
    names.s = NULL;
    names.n = 0;
    names.cap = 0;
#ifdef _WIN32
    char pattern[520];
    snprintf(pattern, sizeof(pattern), "%s\\*.txt", dir);
    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA(pattern, &fd);
    if (h == INVALID_HANDLE_VALUE) {
        fprintf(stderr, "cannot enumerate documents: %s\n", dir);
        exit(EXIT_FAILURE);
    }
    do {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
            continue;
        }
        char *path = (char *)malloc(strlen(dir) + strlen(fd.cFileName) + 2);
        sprintf(path, "%s\\%s", dir, fd.cFileName);
        vecs_push(&names, path);
    } while (FindNextFileA(h, &fd));
    if (GetLastError() != ERROR_NO_MORE_FILES) {
        fprintf(stderr, "incomplete directory listing: %s\n", dir);
        exit(EXIT_FAILURE);
    }
    FindClose(h);
#else
    DIR *d = opendir(dir);
    if (!d) {
        fprintf(stderr, "cannot enumerate documents: %s\n", dir);
        exit(EXIT_FAILURE);
    }
    struct dirent *ent;
    while ((ent = readdir(d)) != NULL) {
        size_t len = strlen(ent->d_name);
        if (len < 4 || strcmp(ent->d_name + len - 4, ".txt") != 0) {
            continue;
        }
        char *path = (char *)malloc(strlen(dir) + len + 2);
        sprintf(path, "%s/%s", dir, ent->d_name);
        vecs_push(&names, path);
    }
    closedir(d);
#endif
    qsort(names.s, (size_t)names.n, sizeof(char *), cmp_name);
    Doc *docs = (Doc *)calloc((size_t)names.n, sizeof(Doc));
    int n = 0;
    for (int i = 0; i < names.n; i++) {
        int sz = 0;
        char *file = read_file(names.s[i], &sz);
        if (!file) {
            fprintf(stderr, "cannot read document: %s\n", names.s[i]);
            exit(EXIT_FAILURE);
        }
        parse_doc(&docs[n], file, sz);
        docs[n].text = dup_range(docs[n].text, docs[n].text_n);
        if (!docs[n].title || !docs[n].url || !docs[n].text) {
            fprintf(stderr, "out of memory while loading documents\n");
            exit(EXIT_FAILURE);
        }
        free(file);
        n++;
    }
    vecs_free(&names);
    *out = docs;
    return n;
}

void free_docs(Doc *docs, int n) {
    for (int i = 0; i < n; i++) {
        free(docs[i].title);
        free(docs[i].url);
        free(docs[i].text);
    }
    free(docs);
}

void trim_line(char *s) {
    int n = (int)strlen(s);
    while (n > 0) {
        char c = s[n - 1];
        if (c != '\n' && c != '\r' && c != ' ' && c != '\t') {
            break;
        }
        s[--n] = 0;
    }
    int i = 0;
    while (s[i] == ' ' || s[i] == '\t') {
        i++;
    }
    if (i > 0) {
        memmove(s, s + i, strlen(s + i) + 1);
    }
}

void ensure_dir(const char *dir) {
#ifdef _WIN32
    _mkdir(dir);
#else
    mkdir(dir, 0755);
#endif
}

void wr_u16(FILE *f, unsigned x) {
    unsigned char b[2];
    b[0] = (unsigned char)x;
    b[1] = (unsigned char)(x >> 8);
    fwrite(b, 1, 2, f);
}

void wr_u32(FILE *f, unsigned x) {
    unsigned char b[4];
    b[0] = (unsigned char)x;
    b[1] = (unsigned char)(x >> 8);
    b[2] = (unsigned char)(x >> 16);
    b[3] = (unsigned char)(x >> 24);
    fwrite(b, 1, 4, f);
}

int rd_u16(FILE *f, unsigned *x) {
    unsigned char b[2];
    if (fread(b, 1, 2, f) != 2) {
        return 0;
    }
    *x = (unsigned)b[0] | ((unsigned)b[1] << 8);
    return 1;
}

int rd_u32(FILE *f, unsigned *x) {
    unsigned char b[4];
    if (fread(b, 1, 4, f) != 4) {
        return 0;
    }
    *x = (unsigned)b[0] | ((unsigned)b[1] << 8) | ((unsigned)b[2] << 16) | ((unsigned)b[3] << 24);
    return 1;
}
