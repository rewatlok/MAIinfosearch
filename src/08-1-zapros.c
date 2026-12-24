#include "00-obshchee.h"

enum {
    T_WORD = 1,
    T_AND,
    T_OR,
    T_NOT,
    T_LP,
    T_RP
};

typedef struct {
    int kind;
    char word[256];
} Tok;

static VecI merge_and(VecI a, VecI b) {
    VecI r;
    r.v = NULL;
    r.n = 0;
    r.cap = 0;
    int i = 0;
    int j = 0;
    while (i < a.n && j < b.n) {
        if (a.v[i] == b.v[j]) {
            veci_push(&r, a.v[i]);
            i++;
            j++;
        } else if (a.v[i] < b.v[j]) {
            i++;
        } else {
            j++;
        }
    }
    veci_free(&a);
    veci_free(&b);
    return r;
}

static VecI merge_or(VecI a, VecI b) {
    VecI r;
    r.v = NULL;
    r.n = 0;
    r.cap = 0;
    int i = 0;
    int j = 0;
    while (i < a.n || j < b.n) {
        if (j >= b.n || (i < a.n && a.v[i] < b.v[j])) {
            veci_push(&r, a.v[i]);
            i++;
        } else if (i >= a.n || b.v[j] < a.v[i]) {
            veci_push(&r, b.v[j]);
            j++;
        } else {
            veci_push(&r, a.v[i]);
            i++;
            j++;
        }
    }
    veci_free(&a);
    veci_free(&b);
    return r;
}

static VecI merge_not(VecI a, int doc_n) {
    VecI r;
    r.v = NULL;
    r.n = 0;
    r.cap = 0;
    int j = 0;
    for (int i = 0; i < doc_n; i++) {
        if (j < a.n && a.v[j] == i) {
            j++;
        } else {
            veci_push(&r, i);
        }
    }
    veci_free(&a);
    return r;
}

static VecI empty_list(void) {
    VecI r;
    r.v = NULL;
    r.n = 0;
    r.cap = 0;
    return r;
}

typedef struct {
    Tok *t;
    int *n;
    int maxn;
    int *last_val;
} Lx;

static void emit_word(void *ctx, const char *tok) {
    Lx *lx = (Lx *)ctx;
    if (*lx->n >= lx->maxn) {
        return;
    }
    if (*lx->last_val) {
        lx->t[*lx->n].kind = T_AND;
        lx->t[*lx->n].word[0] = 0;
        (*lx->n)++;
        if (*lx->n >= lx->maxn) {
            return;
        }
    }
    char stem[256];
    stem_token(tok, stem);
    lx->t[*lx->n].kind = T_WORD;
    snprintf(lx->t[*lx->n].word, sizeof(lx->t[*lx->n].word), "%s", stem);
    (*lx->n)++;
    *lx->last_val = 1;
}

static int lex(const char *q, Tok *t, int maxn) {
    int n = 0;
    int last_val = 0;
    const char *s = q;
    while (*s && n < maxn) {
        if (*s == ' ' || *s == '\t') {
            s++;
            continue;
        }
        int kind = 0;
        if (s[0] == '&' && s[1] == '&') {
            kind = T_AND;
            s += 2;
        } else if (s[0] == '|' && s[1] == '|') {
            kind = T_OR;
            s += 2;
        } else if (*s == '!') {
            kind = T_NOT;
            s++;
        } else if (*s == '(') {
            kind = T_LP;
            s++;
        } else if (*s == ')') {
            kind = T_RP;
            s++;
        } else if (*s == '&' || *s == '|') {
            s++;
            continue;
        } else {
            char raw[256];
            int rn = 0;
            while (*s && *s != ' ' && *s != '\t' && *s != '(' && *s != ')' && *s != '!' && *s != '&' && *s != '|') {
                if (rn < 180) {
                    raw[rn++] = *s;
                }
                s++;
            }
            raw[rn] = 0;
            Lx lx;
            lx.t = t;
            lx.n = &n;
            lx.maxn = maxn;
            lx.last_val = &last_val;
            for_each_token(raw, &lx, emit_word);
            continue;
        }
        if ((kind == T_NOT || kind == T_LP) && last_val && n < maxn) {
            t[n].kind = T_AND;
            t[n].word[0] = 0;
            n++;
        }
        if (n >= maxn) {
            break;
        }
        t[n].kind = kind;
        t[n].word[0] = 0;
        n++;
        last_val = (kind == T_RP);
    }
    return n;
}

static VecI term_docs(Index *ix, const char *stem) {
    int *slot = map_get(&ix->map, stem, 0);
    if (!slot || *slot < 0) {
        return empty_list();
    }
    TermRef *t = &ix->terms[*slot];
    return veci_clone(t->docs, t->n);
}

static VecI parse_or(Index *ix, Tok *t, int n, int *i, int *err);

static VecI parse_unary(Index *ix, Tok *t, int n, int *i, int *err) {
    if (*i >= n) {
        *err = 1;
        return empty_list();
    }
    if (t[*i].kind == T_NOT) {
        (*i)++;
        VecI a = parse_unary(ix, t, n, i, err);
        return merge_not(a, ix->doc_n);
    }
    if (t[*i].kind == T_LP) {
        (*i)++;
        VecI a = parse_or(ix, t, n, i, err);
        if (*i >= n || t[*i].kind != T_RP) {
            *err = 1;
        } else {
            (*i)++;
        }
        return a;
    }
    if (t[*i].kind == T_WORD) {
        VecI a = term_docs(ix, t[*i].word);
        (*i)++;
        return a;
    }
    *err = 1;
    return empty_list();
}

static VecI parse_and(Index *ix, Tok *t, int n, int *i, int *err) {
    VecI left = parse_unary(ix, t, n, i, err);
    while (*i < n && t[*i].kind == T_AND) {
        (*i)++;
        VecI right = parse_unary(ix, t, n, i, err);
        left = merge_and(left, right);
    }
    return left;
}

static VecI parse_or(Index *ix, Tok *t, int n, int *i, int *err) {
    VecI left = parse_and(ix, t, n, i, err);
    while (*i < n && t[*i].kind == T_OR) {
        (*i)++;
        VecI right = parse_and(ix, t, n, i, err);
        left = merge_or(left, right);
    }
    return left;
}

VecI eval_query(Index *ix, const char *q) {
    Tok t[512];
    int n = lex(q, t, 512);
    if (n == 0) {
        return empty_list();
    }
    int i = 0;
    int err = 0;
    VecI r = parse_or(ix, t, n, &i, &err);
    if (err || i != n) {
        veci_free(&r);
        return empty_list();
    }
    return r;
}

static char *read_bytes(FILE *f, unsigned n) {
    char *s = (char *)malloc((size_t)n + 1);
    if (!s) {
        return NULL;
    }
    if (n > 0 && fread(s, 1, n, f) != n) {
        free(s);
        return NULL;
    }
    s[n] = 0;
    return s;
}

int load_index(const char *dir, Index *ix) {
    memset(ix, 0, sizeof(*ix));
    map_init(&ix->map);
    char path[520];
#ifdef _WIN32
    snprintf(path, sizeof(path), "%s\\docs.bin", dir);
#else
    snprintf(path, sizeof(path), "%s/docs.bin", dir);
#endif
    FILE *fd = fopen(path, "rb");
#ifdef _WIN32
    snprintf(path, sizeof(path), "%s\\terms.bin", dir);
#else
    snprintf(path, sizeof(path), "%s/terms.bin", dir);
#endif
    FILE *ft = fopen(path, "rb");
    if (!fd || !ft) {
        if (fd) {
            fclose(fd);
        }
        if (ft) {
            fclose(ft);
        }
        return 0;
    }
    char magic[4];
    unsigned count = 0;
    if (fread(magic, 1, 4, fd) != 4 || memcmp(magic, "DOCS", 4) != 0 || !rd_u32(fd, &count)) {
        fclose(fd);
        fclose(ft);
        return 0;
    }
    ix->doc_n = (int)count;
    ix->docs = (DocRef *)calloc((size_t)count, sizeof(DocRef));
    for (unsigned i = 0; i < count; i++) {
        unsigned id = 0;
        unsigned tl = 0;
        unsigned ul = 0;
        if (!rd_u32(fd, &id) || id != i || !rd_u16(fd, &tl)) {
            fclose(fd);
            fclose(ft);
            return 0;
        }
        ix->docs[i].title = read_bytes(fd, tl);
        if (!rd_u16(fd, &ul)) {
            fclose(fd);
            fclose(ft);
            return 0;
        }
        ix->docs[i].url = read_bytes(fd, ul);
    }
    fclose(fd);
    if (fread(magic, 1, 4, ft) != 4 || memcmp(magic, "TERM", 4) != 0 || !rd_u32(ft, &count)) {
        fclose(ft);
        return 0;
    }
    unsigned flags = 0;
    if (!rd_u32(ft, &flags) || flags != 0) {
        fclose(ft);
        return 0;
    }
    ix->term_n = (int)count;
    ix->terms = (TermRef *)calloc(count ? (size_t)count : 1, sizeof(TermRef));
    for (unsigned i = 0; i < count; i++) {
        unsigned tl = 0;
        unsigned df = 0;
        if (!rd_u16(ft, &tl)) {
            fclose(ft);
            return 0;
        }
        char *term = read_bytes(ft, tl);
        if (!rd_u32(ft, &df)) {
            free(term);
            fclose(ft);
            return 0;
        }
        ix->terms[i].term = term;
        ix->terms[i].n = (int)df;
        ix->terms[i].docs = (int *)malloc((size_t)df * sizeof(int));
        for (unsigned j = 0; j < df; j++) {
            unsigned id = 0;
            if (!rd_u32(ft, &id)) {
                fclose(ft);
                return 0;
            }
            ix->terms[i].docs[j] = (int)id;
        }
        int *slot = map_get(&ix->map, term, 1);
        if (slot) {
            *slot = (int)i;
        }
    }
    fclose(ft);
    return 1;
}

void free_index(Index *ix) {
    for (int i = 0; i < ix->doc_n; i++) {
        free(ix->docs[i].title);
        free(ix->docs[i].url);
    }
    free(ix->docs);
    for (int i = 0; i < ix->term_n; i++) {
        free(ix->terms[i].term);
        free(ix->terms[i].docs);
    }
    free(ix->terms);
    map_free(&ix->map);
}
