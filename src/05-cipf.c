#include "00-obshchee.h"

#include <math.h>

typedef struct {
    char *s;
    int f;
} Pair;

typedef struct {
    Map map;
    Pair *p;
    int n;
    int cap;
} Acc;

static void on_tok(void *ctx, const char *tok) {
    Acc *a = (Acc *)ctx;
    char stem[256];
    stem_token(tok, stem);
    int *slot = map_get(&a->map, stem, 1);
    if (!slot) {
        return;
    }
    if (*slot < 0) {
        if (a->n + 1 > a->cap) {
            a->cap = a->cap ? a->cap * 2 : 1024;
            a->p = (Pair *)realloc(a->p, (size_t)a->cap * sizeof(Pair));
        }
        a->p[a->n].s = strdup(stem);
        a->p[a->n].f = 0;
        *slot = a->n;
        a->n++;
    }
    a->p[*slot].f++;
}

static int cmp_freq(const void *a, const void *b) {
    const Pair *pa = (const Pair *)a;
    const Pair *pb = (const Pair *)b;
    if (pa->f != pb->f) {
        return pb->f - pa->f;
    }
    return strcmp(pa->s, pb->s);
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: zipf corpus_dir out_dir\n");
        return 1;
    }
    Doc *docs = NULL;
    int nd = load_docs(argv[1], &docs);
    Acc a;
    map_init(&a.map);
    a.p = NULL;
    a.n = 0;
    a.cap = 0;
    for (int i = 0; i < nd; i++) {
        for_each_token(docs[i].text, &a, on_tok);
    }
    qsort(a.p, (size_t)a.n, sizeof(Pair), cmp_freq);
    ensure_dir(argv[2]);
    char path[520];
    snprintf(path, sizeof(path), "%s\\05-2-tablica-cipfa.csv", argv[2]);
    FILE *csv = fopen(path, "wb");
    if (!csv || !a.n) { fprintf(stderr, "cannot write Zipf data or empty corpus\n"); return 1; }
    fprintf(csv, "rank,freq,zipf\n");
    double c = a.n ? (double)a.p[0].f : 1;
    for (int i = 0; i < a.n; i++) {
        double z = c / (double)(i + 1);
        fprintf(csv, "%d,%d,%.4f\n", i + 1, a.p[i].f, z);
    }
    if (ferror(csv) || fclose(csv)) return 1;
    snprintf(path, sizeof(path), "%s\\05-3-grafik-cipfa.svg", argv[2]);
    FILE *svg = fopen(path, "wb");
    if (!svg) return 1;
    fprintf(svg, "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 840 520\" width=\"840\" height=\"520\">\n");
    fprintf(svg, "<rect width=\"840\" height=\"520\" fill=\"white\"/>\n");
    fprintf(svg, "<text x=\"72\" y=\"24\">Частота, вхождений</text><text x=\"704\" y=\"508\">Ранг</text>\n");
    fprintf(svg, "<text x=\"445\" y=\"24\" fill=\"#c0392b\">Корпус</text><text x=\"600\" y=\"24\" fill=\"#2980b9\">Модель C/r</text>\n");
    double max_x = a.n > 1 ? log10((double)a.n) : 1;
    double max_y = c > 1 ? log10(c) : 1;
    double min_y = fmin(0.0, floor(log10(c / a.n)));
    for (int k = 0; k <= (int)max_x; k++) {
        double x = 72 + 720*k/max_x;
        fprintf(svg,"<path d=\"M%.1f 50V460\" stroke=\"#ddd\"/><text x=\"%.1f\" y=\"485\" text-anchor=\"middle\">%.0f</text>\n",x,x,pow(10.0,k));
    }
    for (int k = (int)min_y; k <= (int)max_y; k++) {
        double y = 460 - 410*(k-min_y)/(max_y-min_y);
        fprintf(svg,"<path d=\"M72 %.1fH792\" stroke=\"#ddd\"/><text x=\"67\" y=\"%.1f\" text-anchor=\"end\">%g</text>\n",y,y+4,pow(10.0,k));
    }
    fprintf(svg, "<polyline fill=\"none\" stroke=\"#c0392b\" stroke-width=\"2.5\" points=\"");
    int steps = a.n < 1500 ? a.n : 1500;
    for (int j = 0, prev = -1; j < steps; ++j) {
        int i = a.n <= steps ? j : (int)(0.5 + pow((double)a.n, (double)j/(steps-1))) - 1;
        if (i == prev) continue;
        prev = i;
        double x = 72 + 720 * log10((double)i+1) / max_x;
        double y = 460 - 410 * (log10((double)a.p[i].f)-min_y)/(max_y-min_y);
        fprintf(svg, "%.1f,%.1f ", x, y);
    }
    fprintf(svg, "\"/>\n");
    fprintf(svg, "<path d=\"M72 %.1f L%.1f %.1f\" fill=\"none\" stroke=\"#2980b9\" stroke-width=\"2\" stroke-dasharray=\"8 4\"/>\n</svg>\n",
        460-410*(log10(c)-min_y)/(max_y-min_y),72+720*log10((double)a.n)/max_x,
        460-410*(log10(c/a.n)-min_y)/(max_y-min_y));
    if (ferror(svg) || fclose(svg)) return 1;
    printf("Термов: %d\n", a.n);
    printf("Константа Ципфа C: %.0f\n", c);
    printf("Топ:\n");
    int show = a.n < 15 ? a.n : 15;
    for (int i = 0; i < show; i++) {
        printf("%d\t%d\t%s\n", i + 1, a.p[i].f, a.p[i].s);
    }
    for (int i = 0; i < a.n; i++) {
        free(a.p[i].s);
    }
    free(a.p);
    map_free(&a.map);
    free_docs(docs, nd);
    return 0;
}
