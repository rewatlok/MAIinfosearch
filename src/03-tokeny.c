#include "00-obshchee.h"

typedef struct {
    long long n;
    long long chars;
} Acc;

static void on_tok(void *ctx, const char *tok) {
    Acc *a = (Acc *)ctx;
    a->n++;
    a->chars += utf8_chars(tok);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: tokstat corpus_dir\n");
        return 1;
    }
    Doc *docs = NULL;
    int nd = load_docs(argv[1], &docs);
    long long text = 0;
    for (int i = 0; i < nd; i++) {
        text += docs[i].text_n;
    }
    clock_t t0 = clock();
    long long tokens = 0;
    long long chars = 0;
    int min_doc = 0;
    int max_doc = 0;
    for (int i = 0; i < nd; i++) {
        Acc a;
        a.n = 0;
        a.chars = 0;
        for_each_token(docs[i].text, &a, on_tok);
        tokens += a.n;
        chars += a.chars;
        if (i == 0 || a.n < min_doc) {
            min_doc = (int)a.n;
        }
        if (a.n > max_doc) {
            max_doc = (int)a.n;
        }
    }
    double sec = (double)(clock() - t0) / CLOCKS_PER_SEC;
    if (sec < 0.000001) {
        sec = 0.000001;
    }
    printf("Документов: %d\n", nd);
    printf("Токенов: %lld\n", tokens);
    printf("Минимум токенов в документе: %d\n", nd ? min_doc : 0);
    printf("Максимум токенов в документе: %d\n", max_doc);
    printf("Среднее число токенов в документе: %.1f\n", nd ? (double)tokens / (double)nd : 0);
    printf("Средняя длина токена: %.2f\n", tokens ? (double)chars / (double)tokens : 0);
    printf("Секунд: %.3f\n", sec);
    printf("Килобайт текста в секунду: %.1f\n", (text / 1024.0) / sec);
    free_docs(docs, nd);
    return 0;
}
