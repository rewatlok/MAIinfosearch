#include "00-obshchee.h"

typedef struct {
    char *term;
    VecI docs;
} TRec;

static int cmp_str(const void *a, const void *b) {
    const char *sa = *(char *const *)a;
    const char *sb = *(char *const *)b;
    return strcmp(sa, sb);
}

static int cmp_rec(const void *a, const void *b) {
    const TRec *ta = (const TRec *)a;
    const TRec *tb = (const TRec *)b;
    return strcmp(ta->term, tb->term);
}

typedef struct {
    VecS *v;
} TokCtx;

static void on_tok(void *ctx, const char *tok) {
    TokCtx *c = (TokCtx *)ctx;
    char stem[256];
    stem_token(tok, stem);
    vecs_push(c->v, strdup(stem));
}

static void wr_str(FILE *f, const char *s) {
    unsigned n = (unsigned)strlen(s);
    if (n > 65535) {
        n = 65535;
    }
    wr_u16(f, n);
    fwrite(s, 1, n, f);
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: index corpus_dir idx_dir\n");
        return 1;
    }
    Doc *docs = NULL;
    int nd = load_docs(argv[1], &docs);
    if (nd <= 0) {
        fprintf(stderr, "no documents\n");
        return 1;
    }
    clock_t t0 = clock();
    TRec *recs = NULL;
    int nrec = 0;
    int cap = 0;
    Map map;
    map_init(&map);
    long long text_bytes = 0;
    for (int id = 0; id < nd; id++) {
        text_bytes += docs[id].text_n;
        VecS words;
        words.s = NULL;
        words.n = 0;
        words.cap = 0;
        TokCtx ctx;
        ctx.v = &words;
        for_each_token(docs[id].text, &ctx, on_tok);
        if (words.n > 1) {
            qsort(words.s, (size_t)words.n, sizeof(char *), cmp_str);
        }
        for (int i = 0; i < words.n; i++) {
            if (i > 0 && strcmp(words.s[i], words.s[i - 1]) == 0) {
                continue;
            }
            int *slot = map_get(&map, words.s[i], 1);
            if (!slot) {
                continue;
            }
            if (*slot < 0) {
                if (nrec + 1 > cap) {
                    cap = cap ? cap * 2 : 1024;
                    recs = (TRec *)realloc(recs, (size_t)cap * sizeof(TRec));
                }
                recs[nrec].term = strdup(words.s[i]);
                recs[nrec].docs.v = NULL;
                recs[nrec].docs.n = 0;
                recs[nrec].docs.cap = 0;
                *slot = nrec;
                nrec++;
            }
            veci_push(&recs[*slot].docs, id);
        }
        vecs_free(&words);
    }
    qsort(recs, (size_t)nrec, sizeof(TRec), cmp_rec);
    ensure_dir(argv[2]);
    char path[520];
    snprintf(path, sizeof(path), "%s\\docs.bin", argv[2]);
    FILE *fd = fopen(path, "wb");
    snprintf(path, sizeof(path), "%s\\terms.bin", argv[2]);
    FILE *ft = fopen(path, "wb");
    if (!fd || !ft) {
        fprintf(stderr, "cannot write index\n");
        return 1;
    }
    fwrite("DOCS", 1, 4, fd);
    wr_u32(fd, (unsigned)nd);
    for (int i = 0; i < nd; i++) {
        wr_u32(fd, (unsigned)i);
        wr_str(fd, docs[i].title ? docs[i].title : "");
        wr_str(fd, docs[i].url ? docs[i].url : "");
    }
    if (ferror(fd) || fclose(fd)) {
        fprintf(stderr, "cannot finish docs.bin\n");
        return 1;
    }
    fwrite("TERM", 1, 4, ft);
    wr_u32(ft, (unsigned)nrec);
    wr_u32(ft, 0);
    for (int i = 0; i < nrec; i++) {
        wr_str(ft, recs[i].term);
        wr_u32(ft, (unsigned)recs[i].docs.n);
        for (int j = 0; j < recs[i].docs.n; j++) {
            wr_u32(ft, (unsigned)recs[i].docs.v[j]);
        }
    }
    if (ferror(ft) || fclose(ft)) {
        fprintf(stderr, "cannot finish terms.bin\n");
        return 1;
    }
    long long term_chars = 0;
    for (int i = 0; i < nrec; i++) {
        term_chars += utf8_chars(recs[i].term);
    }
    double sec = (double)(clock() - t0) / CLOCKS_PER_SEC;
    if (sec < 0.000001) {
        sec = 0.000001;
    }
    snprintf(path, sizeof(path), "%s\\docs.bin", argv[2]);
    FILE *a = fopen(path, "rb");
    if (!a || _fseeki64(a, 0, SEEK_END)) return 1;
    long long sz1 = _ftelli64(a);
    fclose(a);
    snprintf(path, sizeof(path), "%s\\terms.bin", argv[2]);
    a = fopen(path, "rb");
    if (!a || _fseeki64(a, 0, SEEK_END)) return 1;
    long long sz2 = _ftelli64(a);
    fclose(a);
    printf("Документов: %d\n", nd);
    printf("Термов: %d\n", nrec);
    printf("Средняя длина терма: %.2f\n", nrec ? (double)term_chars / (double)nrec : 0);
    printf("Размер индекса, байт: %lld\n", sz1 + sz2);
    printf("Секунд: %.3f\n", sec);
    printf("Документов в секунду: %.1f\n", (double)nd / sec);
    printf("Килобайт текста в секунду: %.1f\n", (text_bytes / 1024.0) / sec);
    for (int i = 0; i < nrec; i++) {
        free(recs[i].term);
        veci_free(&recs[i].docs);
    }
    free(recs);
    map_free(&map);
    free_docs(docs, nd);
    return 0;
}
