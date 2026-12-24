#include "00-obshchee.h"

typedef struct {
    long long tokens;
    long long token_chars;
    long long terms;
    long long term_chars;
    Map map;
} Acc;

static void on_tok(void *ctx, const char *tok) {
    Acc *a = (Acc *)ctx;
    a->tokens++;
    a->token_chars += utf8_chars(tok);
    char stem[256];
    stem_token(tok, stem);
    int *slot = map_get(&a->map, stem, 1);
    if (slot && *slot < 0) {
        *slot = 1;
        a->terms++;
        a->term_chars += utf8_chars(stem);
    }
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: stemstat corpus_dir\n");
        return 1;
    }
    Doc *docs = NULL;
    int nd = load_docs(argv[1], &docs);
    Acc a;
    a.tokens = 0;
    a.token_chars = 0;
    a.terms = 0;
    a.term_chars = 0;
    map_init(&a.map);
    clock_t t0 = clock();
    for (int i = 0; i < nd; i++) {
        for_each_token(docs[i].text, &a, on_tok);
    }
    double sec = (double)(clock() - t0) / CLOCKS_PER_SEC;
    if (sec < 0.000001) {
        sec = 0.000001;
    }
    printf("Документов: %d\n", nd);
    printf("Токенов: %lld\n", a.tokens);
    printf("Средняя длина токена: %.2f\n", a.tokens ? (double)a.token_chars / (double)a.tokens : 0);
    printf("Термов после стемминга: %lld\n", a.terms);
    printf("Средняя длина терма: %.2f\n", a.terms ? (double)a.term_chars / (double)a.terms : 0);
    printf("Секунд: %.3f\n", sec);
    map_free(&a.map);
    free_docs(docs, nd);
    return 0;
}
