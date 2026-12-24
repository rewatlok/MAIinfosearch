#include "00-obshchee.h"

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: stats corpus_dir\n");
        return 1;
    }
    Doc *docs = NULL;
    int n = load_docs(argv[1], &docs);
    long long raw = 0;
    long long text = 0;
    for (int i = 0; i < n; i++) {
        raw += docs[i].raw_n;
        text += docs[i].text_n;
    }
    printf("Документов: %d\n", n);
    printf("Сырой размер, байт: %lld\n", raw);
    printf("Текст, байт: %lld\n", text);
    printf("Средний размер файла, байт: %.1f\n", n ? (double)raw / (double)n : 0);
    printf("Средний текст, байт: %.1f\n", n ? (double)text / (double)n : 0);
    free_docs(docs, n);
    return 0;
}
