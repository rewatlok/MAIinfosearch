#include "00-obshchee.h"
#include <io.h>
#include <windows.h>

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: search idx_dir\n");
        return 1;
    }
    Index ix;
    if (!load_index(argv[1], &ix)) {
        fprintf(stderr, "cannot load index\n");
        return 1;
    }
    LARGE_INTEGER hz, begin, end;
    QueryPerformanceFrequency(&hz);
    char line[4096];
    int interactive = _isatty(_fileno(stdin));
    if (interactive) {
        SetConsoleCP(CP_UTF8);
        SetConsoleOutputCP(CP_UTF8);
        fprintf(stderr, "Запрос, для выхода точка:\n");
    }
    while (1) {
        if (interactive) {
            fprintf(stderr, "> ");
            fflush(stderr);
        }
        if (!fgets(line, sizeof(line), stdin)) {
            break;
        }
        trim_line(line);
        if (line[0] == '.' && line[1] == 0) {
            break;
        }
        if (line[0] == 0 || line[0] == '#') {
            continue;
        }
        QueryPerformanceCounter(&begin);
        VecI r = eval_query(&ix, line);
        QueryPerformanceCounter(&end);
        double ms = 1000.0 * (end.QuadPart - begin.QuadPart) / hz.QuadPart;
        fprintf(stderr, "MS %.3f\t%s\n", ms, line);
        printf("QUERY %s\n", line);
        printf("COUNT %d\n", r.n);
        for (int i = 0; i < r.n; i++) {
            int id = r.v[i];
            const char *title = "";
            const char *url = "";
            if (id >= 0 && id < ix.doc_n) {
                title = ix.docs[id].title ? ix.docs[id].title : "";
                url = ix.docs[id].url ? ix.docs[id].url : "";
            }
            printf("DOC %s\t%s\n", title, url);
        }
        printf("END\n");
        fflush(stdout);
        veci_free(&r);
    }
    free_index(&ix);
    return 0;
}
