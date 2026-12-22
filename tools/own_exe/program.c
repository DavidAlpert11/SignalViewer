/* A stand-in for a user's own .exe, to try Sweeps > Run settings with a real program (owner, 2026-12-22). It is
   examples/run_envelope/bin/program.py in C - the same arguments, the same numbers (backend/tests/
   test_launcher_by_number.py compares them):

     Program.exe -o <out_dir> [-mc N] [-seed S] -per <n> -perdata <k> name value name value ...
     Program.exe -sweep <n>          its arguments read from permutations/permutations.json, entry <n>

   A name is a plain input (azimuth 40) or a field of an XML file (../model/config.xml:distance 1500), replaced for
   this run only. Relative paths count from the folder the program is started in (the bin folder). It writes
   <out_dir>/stat_<c>.csv, c a counter of its own: per[,seed],miss_m,flight_s.

   Build: x86_64-w64-mingw32-gcc -O2 -static -o Program.exe program.c      (Linux: gcc -O2 -o program program.c -lm) */
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <direct.h>
#include <io.h>
#define MKDIR(p) _mkdir(p)
#else
#include <unistd.h>
#define O_BINARY 0
#define MKDIR(p) mkdir(p, 0777)
#endif

#define MODEL "../model/config.xml"
#define PERMUTATIONS "permutations/permutations.json"
#define MAX_ARGS 2000
#define MAX_VALUES 200

static struct { char name[128]; double value; } vals[MAX_VALUES];
static int nvals = 0;

static int fail(const char *what, const char *which) {
    fprintf(stderr, "program: %s %s\nusage: Program -o <out_dir> [-mc N] [-seed S] -per <n> -perdata <k> name value ... | Program -sweep <n>\n", what, which);
    return 2;
}

static char *slurp(const char *path) {
    FILE *f = fopen(path, "rb");
    size_t n = 0, cap = 1 << 16, got;
    char *b;
    if (!f) return NULL;
    b = malloc(cap + 1);
    while (b && (got = fread(b + n, 1, cap - n, f)) > 0) {
        n += got;
        if (n == cap) b = realloc(b, (cap *= 2) + 1);
    }
    fclose(f);
    if (b) b[n] = 0;
    return b;
}

static int number(const char *s, double *v) {
    char *end;
    *v = strtod(s, &end);
    while (*end == ' ' || *end == '\t' || *end == '\r' || *end == '\n') end++;
    return end != s && *end == 0;
}

/* <name>value</name> of an XML file, comments skipped; 1 found, 0 no such field, -1 no such file */
static int field(const char *path, const char *name, double *v) {
    char *t = slurp(path), *p, *c, text[64];
    size_t n = strlen(name);
    int ok = 0;
    if (!t) return -1;
    while ((c = strstr(t, "<!--")) != NULL) {
        char *e = strstr(c, "-->");
        if (!e) { *c = 0; break; }
        memmove(c, e + 3, strlen(e + 3) + 1);
    }
    for (p = t; (p = strchr(p, '<')) != NULL; p++) {
        if (strncmp(p + 1, name, n) || !strchr("> \t\r\n", p[1 + n]) || !p[1 + n]) continue;
        if ((p = strchr(p, '>')) == NULL) break;
        snprintf(text, sizeof text, "%.*s", (int)strcspn(p + 1, "<"), p + 1);
        ok = number(text, v);
        break;
    }
    free(t);
    return ok;
}

static double *slot(const char *name) {
    int i;
    for (i = 0; i < nvals; i++) if (!strcmp(vals[i].name, name)) return &vals[i].value;
    if (nvals == MAX_VALUES) { fprintf(stderr, "program: too many values\n"); exit(2); }
    snprintf(vals[nvals].name, sizeof vals[nvals].name, "%s", name);
    vals[nvals].value = 0;
    return &vals[nvals++].value;
}

static double get(const char *name, double otherwise) {
    int i;
    for (i = 0; i < nvals; i++) if (!strcmp(vals[i].name, name)) return vals[i].value;
    return otherwise;
}

/* a JSON string at *p (on its opening quote), decoded in place; *p moves past it */
static char *json_string(char **p) {
    char *s = ++*p, *w = s, *r = s;
    while (*r && *r != '"') {
        if (*r != '\\') { *w++ = *r++; continue; }
        r++;
        if (*r == 'n') *w++ = '\n';
        else if (*r == 't') *w++ = '\t';
        else if (*r == 'u') {                                   /* to UTF-8 (the basic plane) */
            unsigned u = 0;
            if (sscanf(r + 1, "%4x", &u) != 1 || strlen(r) < 5) return NULL;
            if (u < 0x80) *w++ = (char)u;
            else if (u < 0x800) { *w++ = (char)(0xC0 | u >> 6); *w++ = (char)(0x80 | (u & 63)); }
            else { *w++ = (char)(0xE0 | u >> 12); *w++ = (char)(0x80 | (u >> 6 & 63)); *w++ = (char)(0x80 | (u & 63)); }
            r += 4;
        }
        else if (*r) *w++ = *r;                                 /* \" \\ \/ */
        if (*r) r++;
    }
    if (!*r) return NULL;
    *p = r + 1;
    *w = 0;
    return s;
}

/* permutation n's command: {"1": "...", "2": ...} or [["1", "..."], ...] - in both, the strings come in pairs */
static char *permutation(char *text, const char *n) {
    char *p = text;
    while ((p = strchr(p, '"')) != NULL) {
        char *key = json_string(&p), *value;
        if (!key || (p = strchr(p, '"')) == NULL || (value = json_string(&p)) == NULL) return NULL;
        if (!strcmp(key, n)) return value;
    }
    return NULL;
}

/* a command line's arguments; "..." or '...' keeps spaces together */
static int split(char *s, char **out, int max) {
    int n = 0;
    while (*s) {
        while (*s == ' ' || *s == '\t') s++;
        if (!*s) break;
        if (n == max) return -1;
        if (*s == '"' || *s == '\'') {
            char q = *s++;
            out[n++] = s;
            while (*s && *s != q) s++;
        } else {
            out[n++] = s;
            while (*s && *s != ' ' && *s != '\t') s++;
        }
        if (*s) *s++ = 0;
    }
    return n;
}

static void make_folders(const char *path) {
    char b[2048], *p;
    snprintf(b, sizeof b, "%s", path);
    for (p = b + 1; *p; p++)
        if (*p == '/' || *p == '\\') { char c = *p; *p = 0; MKDIR(b); *p = c; }
    MKDIR(b);
}

int main(int argc, char **argv) {
    static char *args[MAX_ARGS];
    static const char *model[] = {"distance", "speed", "mass"};
    char **a = argv + 1, path[2100];
    const char *out = NULL;
    int n = argc - 1, i, k = -1, mc = 1, seed = 1, sampled = 0, per = -1, c;
    double v, miss = 0;
    FILE *f = NULL;

    if (n == 2 && !strcmp(a[0], "-sweep")) {
        char *text = slurp(PERMUTATIONS), *line;
        if (!text) return fail("cannot read", PERMUTATIONS);
        if ((line = permutation(text, a[1])) == NULL) return fail(PERMUTATIONS " has no permutation", a[1]);
        n = split(line, args, MAX_ARGS);
        a = args;
    }
    for (i = 0; i + 1 < n; i += 2) {
        if (!strcmp(a[i], "-o")) out = a[i + 1];
        else if (!strcmp(a[i], "-mc")) { mc = atoi(a[i + 1]); sampled = 1; }
        else if (!strcmp(a[i], "-seed")) { seed = atoi(a[i + 1]); sampled = 1; }
        else if (!strcmp(a[i], "-per")) per = atoi(a[i + 1]);
        else if (!strcmp(a[i], "-perdata")) { k = atoi(a[i + 1]); i += 2; break; }
        else return fail("unknown option", a[i]);
    }
    if (!out) return fail("missing", "-o");
    if (per < 0) return fail("missing", "-per");
    if (k < 0) return fail("missing", "-perdata");
    if (n - i != 2 * k) return fail("the number of name / value pairs is not", "-perdata's");

    for (c = 0; c < 3; c++) {
        if (field(MODEL, model[c], &v) != 1) return fail(MODEL " cannot be read, or has no field", model[c]);
        *slot(model[c]) = v;
    }
    for (; i + 1 < n; i += 2) {
        char *colon = strrchr(a[i], ':'), *name = a[i];
        if (colon) {                                            /* file.xml:name - the field must be there */
            int got;
            *colon = 0;
            name = colon + 1;
            got = field(a[i], name, &v);
            if (got < 0) return fail("there is no file", a[i]);
            if (got == 0) return fail("the file has no such field:", name);
        }
        if (!number(a[i + 1], &v)) return fail("not a number:", a[i + 1]);
        *slot(name) = v;
    }

    make_folders(out);
    for (c = 1; !f && c < 1000000; c++) {                       /* its own counter: the first name no other run has taken */
        snprintf(path, sizeof path, "%s/stat_%d.csv", out, c);
        /* made only if it is not there: runs in parallel never take the same name (fopen's "x" is ignored by msvcrt) */
        int fd = open(path, O_CREAT | O_EXCL | O_WRONLY | O_BINARY, 0666);
        if (fd < 0 && errno != EEXIST) return fail("cannot write", path);
        if (fd >= 0) f = fdopen(fd, "wb");
    }
    if (!f) return fail("cannot write", path);
    fprintf(f, "per,%smiss_m,flight_s\n", sampled ? "seed," : "");
    for (i = 0; i < mc; i++) {
        double wind = get("wind", 0), d = (get("distance", 0) - 1800) / 400, rad = acos(-1.0) / 180;
        miss = 3 + 4 * d * d + 0.3 * wind + 0.05 * fabs(get("mass", 12) - 12) + 6 * (1 - cos((get("azimuth", 0) - 40 - 2 * wind) * rad));
        if (sampled) {                                          /* a normal number of its own from the seed (Box-Muller) */
            double u1, u2;
            srand((unsigned)(seed + i) * 7919u);
            rand();
            u1 = (rand() + 1.0) / (RAND_MAX + 2.0);
            u2 = (rand() + 1.0) / (RAND_MAX + 2.0);
            miss += 0.5 * sqrt(-2 * log(u1)) * cos(360 * rad * u2);
        }
        fprintf(f, "%d,", per);
        if (sampled) fprintf(f, "%d,", seed + i);
        fprintf(f, "%.6f,%.6f\n", miss, get("distance", 0) / get("speed", 1));
    }
    fclose(f);
    printf("permutation %d: miss %.3f m -> %s\n", per, miss, path);
    return 0;
}
