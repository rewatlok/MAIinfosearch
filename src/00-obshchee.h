#ifndef COMMON_H
#define COMMON_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    char *s;
    int n;
    int cap;
} Buf;

typedef struct {
    char **s;
    int n;
    int cap;
} VecS;

typedef struct {
    int *v;
    int n;
    int cap;
} VecI;

typedef struct {
    char *key;
    int val;
    int used;
} Slot;

typedef struct {
    Slot *s;
    int cap;
    int n;
} Map;

typedef struct {
    char *title;
    char *url;
    char *text;
    int text_n;
    int raw_n;
} Doc;

void buf_init(Buf *b);
void buf_free(Buf *b);
void buf_add(Buf *b, const char *p, int n);
void buf_puts(Buf *b, const char *p);
void buf_putc(Buf *b, char c);

void vecs_push(VecS *v, char *s);
void vecs_free(VecS *v);
void veci_push(VecI *v, int x);
void veci_free(VecI *v);
VecI veci_clone(const int *v, int n);

void map_init(Map *m);
void map_free(Map *m);
int *map_get(Map *m, const char *key, int make);

int utf8_get(const char *s, int *cp);
int utf8_put(char *d, int cp);
int utf8_chars(const char *s);
int cp_is_letter(int cp);
int cp_is_digit(int cp);
int cp_lower(int cp);

void for_each_token(const char *text, void *ctx, void (*fn)(void *, const char *));
void stem_token(const char *in, char *out);

char *read_file(const char *path, int *n);
int load_docs(const char *dir, Doc **out);
void free_docs(Doc *docs, int n);
void trim_line(char *s);
void ensure_dir(const char *dir);

void wr_u16(FILE *f, unsigned x);
void wr_u32(FILE *f, unsigned x);
int rd_u16(FILE *f, unsigned *x);
int rd_u32(FILE *f, unsigned *x);

typedef struct {
    char *title;
    char *url;
} DocRef;

typedef struct {
    char *term;
    int *docs;
    int n;
} TermRef;

typedef struct {
    DocRef *docs;
    int doc_n;
    TermRef *terms;
    int term_n;
    Map map;
} Index;

int load_index(const char *dir, Index *ix);
void free_index(Index *ix);
VecI eval_query(Index *ix, const char *q);

#ifdef __cplusplus
}
#endif
#endif
