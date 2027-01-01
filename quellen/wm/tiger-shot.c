// tiger-shot: picture of the screen as PNG. tiger-shot FILE | tiger-shot --save (into ~/Bilder, with a message)
#define _GNU_SOURCE
#include <cairo.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include <wayland-client.h>
#include "wlr-screencopy-client.h"
static int onr; static struct wl_shm *shm; static struct wl_output *out; static struct zwlr_screencopy_manager_v1 *mgr; static uint32_t fmt, W, H, ST, flags; static int done; static void *data; static struct wl_buffer *buf;
static void reg(void *d, struct wl_registry *r, uint32_t n, const char *i, uint32_t v) { if (!strcmp(i, "wl_shm")) shm = wl_registry_bind(r, n, &wl_shm_interface, 1); else if (!strcmp(i, "wl_output") && !out && (!getenv("TIGER_OUT") || onr++ == atoi(getenv("TIGER_OUT")))) out = wl_registry_bind(r, n, &wl_output_interface, 1); else if (!strcmp(i, "zwlr_screencopy_manager_v1")) mgr = wl_registry_bind(r, n, &zwlr_screencopy_manager_v1_interface, 1); }
static void regx(void *d, struct wl_registry *r, uint32_t n) {}
static const struct wl_registry_listener rl = {reg, regx};
static void f_buf(void *d, struct zwlr_screencopy_frame_v1 *f, uint32_t fo, uint32_t w, uint32_t h, uint32_t st) { fmt = fo; W = w; H = h; ST = st; int fd = memfd_create("shot", 0); if (ftruncate(fd, st * h)) exit(1); data = mmap(NULL, st * h, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0); struct wl_shm_pool *p = wl_shm_create_pool(shm, fd, st * h); buf = wl_shm_pool_create_buffer(p, 0, w, h, st, fo); zwlr_screencopy_frame_v1_copy(f, buf); }
static void f_flags(void *d, struct zwlr_screencopy_frame_v1 *f, uint32_t fl) { flags = fl; } static void f_ready(void *d, struct zwlr_screencopy_frame_v1 *f, uint32_t a, uint32_t b, uint32_t c) { done = 1; } static void f_fail(void *d, struct zwlr_screencopy_frame_v1 *f) { done = -1; }
static void f_dmg(void *d, struct zwlr_screencopy_frame_v1 *f, uint32_t a, uint32_t b, uint32_t c, uint32_t e) {} static void f_dma(void *d, struct zwlr_screencopy_frame_v1 *f, uint32_t a, uint32_t b, uint32_t c) {} static void f_bd(void *d, struct zwlr_screencopy_frame_v1 *f) {}
static const struct zwlr_screencopy_frame_v1_listener fl = {f_buf, f_flags, f_ready, f_fail, f_dmg, f_dma, f_bd};
int main(int c, char **v) {
	int save = c > 1 && !strcmp(v[1], "--save"); char path[600]; if (c < 2) { fprintf(stderr, "tiger-shot DATEI.png | --save\n"); return 2; }
	if (save) { char dir[400]; const char *h = getenv("HOME"); snprintf(dir, sizeof dir, "%s/Bilder", h ? h : "/tmp"); mkdir(dir, 0755); time_t t = time(NULL); char ts[64]; strftime(ts, sizeof ts, "Bildschirmfoto_%Y-%m-%d_%H-%M-%S.png", localtime(&t)); snprintf(path, sizeof path, "%s/%s", dir, ts); } else snprintf(path, sizeof path, "%s", v[1]);
	struct wl_display *d = wl_display_connect(NULL); if (!d) { fprintf(stderr, "keine Oberfläche gefunden\n"); return 1; } struct wl_registry *r = wl_display_get_registry(d); wl_registry_add_listener(r, &rl, NULL); wl_display_roundtrip(d); if (!shm || !out || !mgr) return 1;
	struct zwlr_screencopy_frame_v1 *f = zwlr_screencopy_manager_v1_capture_output(mgr, 1, out); zwlr_screencopy_frame_v1_add_listener(f, &fl, NULL); while (!done && wl_display_dispatch(d) >= 0) {} if (done < 0) return 1;
	int sw = fmt == WL_SHM_FORMAT_XBGR8888 || fmt == WL_SHM_FORMAT_ABGR8888; for (uint32_t y = 0; y < H; y++) { uint32_t *p = (uint32_t *)((char *)data + y * ST); for (uint32_t x = 0; x < W; x++) { uint32_t q = p[x]; if (sw) q = (q & 0xff00ff00) | ((q & 0xff) << 16) | ((q >> 16) & 0xff); p[x] = q | 0xff000000; } }
	cairo_surface_t *s = cairo_image_surface_create_for_data(data, CAIRO_FORMAT_RGB24, W, H, ST); if (flags & 1) { cairo_surface_t *n = cairo_image_surface_create(CAIRO_FORMAT_RGB24, W, H); cairo_t *k = cairo_create(n); cairo_translate(k, 0, H); cairo_scale(k, 1, -1); cairo_set_source_surface(k, s, 0, 0); cairo_paint(k); cairo_destroy(k); s = n; }
	if (cairo_surface_write_to_png(s, path)) return 1; if (save) execlp("notify-send", "notify-send", "-a", "Bildschirmfoto", "Bildschirmfoto gespeichert", "Es liegt im Ordner Bilder.", NULL); return 0; }
