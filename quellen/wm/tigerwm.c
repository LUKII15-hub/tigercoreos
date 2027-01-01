// tigerwm - the window manager of TigerCoreOS. Builds on wlroots (MIT).
#define _GNU_SOURCE
#define WLR_USE_UNSTABLE
#include <assert.h>
#include <cairo.h>
#include <drm_fourcc.h>
#include <errno.h>
#include <fcntl.h>
#include <libinput.h>
#include <linux/input-event-codes.h>
#include <math.h>
#include <pango/pangocairo.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <wayland-server-core.h>
#include <wlr/backend.h>
#include <wlr/backend/libinput.h>
#include <wlr/backend/session.h>
#include <wlr/interfaces/wlr_buffer.h>
#include <wlr/render/allocator.h>
#include <wlr/render/wlr_renderer.h>
#include <wlr/interfaces/wlr_keyboard.h>
#include <wlr/types/wlr_compositor.h>
#include <wlr/types/wlr_cursor.h>
#include <wlr/types/wlr_cursor_shape_v1.h>
#include <wlr/types/wlr_data_control_v1.h>
#include <wlr/types/wlr_data_device.h>
#include <wlr/types/wlr_fractional_scale_v1.h>
#include <wlr/types/wlr_gamma_control_v1.h>
#include <wlr/types/wlr_input_device.h>
#include <wlr/types/wlr_keyboard.h>
#include <wlr/types/wlr_output.h>
#include <wlr/types/wlr_output_layout.h>
#include <wlr/types/wlr_pointer.h>
#include <wlr/types/wlr_pointer_constraints_v1.h>
#include <wlr/types/wlr_presentation_time.h>
#include <wlr/types/wlr_primary_selection.h>
#include <wlr/types/wlr_primary_selection_v1.h>
#include <wlr/types/wlr_relative_pointer_v1.h>
#include <wlr/types/wlr_scene.h>
#include <wlr/types/wlr_screencopy_v1.h>
#include <wlr/types/wlr_seat.h>
#include <wlr/types/wlr_server_decoration.h>
#include <wlr/types/wlr_single_pixel_buffer_v1.h>
#include <wlr/types/wlr_subcompositor.h>
#include <wlr/types/wlr_viewporter.h>
#include <wlr/types/wlr_xcursor_manager.h>
#include <wlr/types/wlr_xdg_decoration_v1.h>
#include <wlr/types/wlr_xdg_output_v1.h>
#include <wlr/types/wlr_xdg_shell.h>
#include <wlr/util/log.h>
#include <wlr/xwayland.h>
#include <xcb/xcb_icccm.h>
#include <xkbcommon/xkbcommon.h>

#define TITLE_H 36
#define EDGE 7
#define BAR_H 30
#define DOCK_H 88
#define DOCK_G 66 // height of the glass plate of the dock
#define DOCK_M 10
#define SP 48 // reach of a window shadow
#define SI 18

enum { L_BG, L_WIN, L_PANEL, L_FULL, L_OVER, L_COUNT };
enum { ACT_NONE, ACT_MOVE, ACT_RESIZE };
enum { K_XDG, K_X11 };
enum { SH_NONE, SH_BAR, SH_DOCK, SH_MENU, SH_QUICK, SH_TOAST, SH_FULL, SH_WIDGET, SH_UPD, SH_DESK };

struct view {
	struct wl_list link; // srv.views, front = most recently used
	int kind, shell, id; char scr[48]; // scr: this dock or desktop belongs to that screen (empty: main screen)
	struct wlr_xdg_toplevel *top;
	struct wlr_xwayland_surface *x11;
	struct wlr_scene_tree *tree, *content;
	struct wlr_scene_buffer *title;
	struct wlr_scene_rect *line[3];
	struct wlr_scene_buffer *cor[2]; int ck;
	struct wlr_scene_buffer *glass, *sh[8]; int rx, ry, gk[5]; // glass plate, shadow, resting place
	double oy, al, oy0, oy1, al0, al1; uint32_t t0, dur; bool an, leaving;
	int x, y, w, h; // content geometry (without decoration)
	struct wlr_box saved;
	unsigned pics; int ix, qx, qy; bool mapped, ssd, maximized, minimized, fullscreen, snapped, placed;
	int hover, drawn_w, drawn_hover; bool drawn_active, drawn_max; char *drawn_title;
	struct wl_listener map, unmap, commit, destroy, req_move, req_resize, req_max, req_full, req_min, set_title, assoc, dissoc, req_conf, req_act, set_or;
};
struct output { struct wl_list link; struct wlr_output *o; struct wlr_scene_buffer *bg; cairo_surface_t *blur, *soft; struct wl_listener frame, state, destroy; };
struct keyboard { struct wlr_keyboard *k; struct wl_listener mods, key, destroy; };
struct popup { struct wlr_xdg_popup *p; struct wl_listener commit, destroy; };
struct deco { struct wlr_xdg_toplevel_decoration_v1 *d; struct wl_listener mode, destroy, commit; };
static struct wl_list kdecos; static void kd_check(struct wlr_surface *s);
struct client { struct wl_list link; int fd; struct wl_event_source *src; };

struct cbuf;
static struct {
	struct wl_display *dpy; struct wl_event_loop *loop;
	struct wlr_backend *backend; struct wlr_session *session; struct wlr_renderer *rend; struct wlr_allocator *alloc;
	struct wlr_scene *scene; struct wlr_scene_output_layout *sol; struct wlr_scene_tree *layer[L_COUNT];
	struct wlr_compositor *comp; struct wlr_xdg_shell *xdg; struct wlr_xwayland *xw;
	struct wlr_output_layout *layout; struct wlr_seat *seat; struct wlr_cursor *cur; struct wlr_xcursor_manager *xcm;
	struct wlr_relative_pointer_manager_v1 *rel; struct wlr_pointer_constraints_v1 *cons; struct wlr_pointer_constraint_v1 *active_con;
	struct wl_list views, outputs, clients;
	struct view *focus, *grab; int act; uint32_t edges; double gx, gy; struct wlr_box gbox; bool moved;
	struct view *hover; uint32_t last_click; struct view *last_view; int press_btn; struct view *press_view;
	struct wl_event_source *tick; struct cbuf *shadow; int wall_gen;
	bool super_only, greeter, test; int next_id; char *wallpaper; struct view *cycle; bool cycling;
	struct wl_listener new_output, new_input, new_top, new_popup, new_deco, new_kdeco, new_x11, xready, c_motion, c_abs, c_button, c_axis, c_frame,
		req_cursor, req_sel, req_psel, req_drag, start_drag, req_shape, new_con, layout_change;
} S;

static int anim_off, m_speed, m_left, m_nat, m_side, m_night, m_rate = 28, m_delay = 450, m_slow = 100; static char main_screen[64]; static int m_tick = 14, m_sc = 1, m_dock = 1, m_dmouse, m_wpos, m_neon; static bool low; static bool no_input(struct wlr_scene_buffer *b, double *x, double *y); static uint32_t now(void); static void motion(uint32_t t); static void glass(struct view *v); static void shade(struct view *v); static void arrange(void); static void focus_view(struct view *v); static void draw_title(struct view *v); static void tell(const char *fmt, ...);

/* ---------- cairo pictures as buffers ---------- */
struct cbuf { struct wlr_buffer base; cairo_surface_t *s; };
static void cb_destroy(struct wlr_buffer *b) { struct cbuf *c = wl_container_of(b, c, base); cairo_surface_destroy(c->s); free(c); }
static bool cb_begin(struct wlr_buffer *b, uint32_t fl, void **d, uint32_t *f, size_t *st) {
	struct cbuf *c = wl_container_of(b, c, base); if (fl & WLR_BUFFER_DATA_PTR_ACCESS_WRITE) return false;
	*d = cairo_image_surface_get_data(c->s); *f = DRM_FORMAT_ARGB8888; *st = cairo_image_surface_get_stride(c->s); return true; }
static void cb_end(struct wlr_buffer *b) {}
static const struct wlr_buffer_impl cb_impl = { .destroy = cb_destroy, .begin_data_ptr_access = cb_begin, .end_data_ptr_access = cb_end };
static struct cbuf *cbuf_new(int w, int h) {
	struct cbuf *c = calloc(1, sizeof *c); wlr_buffer_init(&c->base, &cb_impl, w, h); c->s = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, w, h); return c; }

static void spawn(const char *cmd) {
	pid_t p = fork(); if (p) { waitpid(p, NULL, 0); return; }
	setsid(); if (fork()) _exit(0);
	sigset_t set; sigemptyset(&set); sigprocmask(SIG_SETMASK, &set, NULL); signal(SIGPIPE, SIG_DFL);
	execl("/bin/sh", "sh", "-c", cmd, NULL); _exit(127); }

/* ---------- helpers ---------- */
static struct wlr_box screen_at(double x, double y) {
	struct wlr_output *o = wlr_output_layout_output_at(S.layout, x, y); if (!o) o = wlr_output_layout_get_center_output(S.layout);
	struct wlr_box b = {0, 0, 1280, 800}; if (o) wlr_output_layout_get_box(S.layout, o, &b); return b; }
static struct wlr_box primary(void) {
	struct wlr_box b = {0, 0, 1280, 800}; if (!wl_list_empty(&S.outputs)) { struct output *o = wl_container_of(S.outputs.prev, o, link), *q; wl_list_for_each(q, &S.outputs, link) if (main_screen[0] && !strcmp(q->o->name, main_screen)) o = q; wlr_output_layout_get_box(S.layout, o->o, &b); } return b; }
static struct wlr_box home(struct view *v) { struct output *o; struct wlr_box b = primary(); if (v->scr[0]) wl_list_for_each(o, &S.outputs, link) if (!strcmp(o->o->name, v->scr)) wlr_output_layout_get_box(S.layout, o->o, &b); return b; }
static struct view *dock_on(struct wlr_box b) { struct view *v, *m = NULL; wl_list_for_each(v, &S.views, link) if (v->shell == SH_DOCK && v->mapped) { struct wlr_box h = home(v); if (h.x == b.x && h.y == b.y) return v; if (!v->scr[0]) m = v; } return m; } // the dock of this screen, else the main one
static struct wlr_box usable(struct wlr_box b) { struct wlr_box p = primary(); if (b.x != p.x || b.y != p.y) { struct view *d = dock_on(b); if (d && d->scr[0]) b.height -= DOCK_G + DOCK_M + 6; return b; } if (b.x == p.x && b.y == p.y) { b.y += BAR_H; b.height -= BAR_H + DOCK_G + DOCK_M + 6; } return b; } // free space between the bar and the dock
static struct wlr_box large(struct wlr_box b) { struct wlr_box p = primary(); if (b.x == p.x && b.y == p.y) { b.y += BAR_H; b.height -= BAR_H; } return b; } // large windows reach the lower edge, the dock floats above them
static const char *v_title(struct view *v) { const char *t = v->kind == K_XDG ? v->top->title : v->x11->title; return t ? t : ""; }
static const char *v_app(struct view *v) { const char *t = v->kind == K_XDG ? v->top->app_id : v->x11->class; return t ? t : ""; }
static struct wlr_surface *v_surf(struct view *v) { return v->kind == K_XDG ? v->top->base->surface : v->x11->surface; }
static int th(struct view *v) { return v->ssd && !v->fullscreen ? TITLE_H : 0; }
static bool normal(struct view *v) { return v->mapped && !v->shell && !(v->kind == K_X11 && v->x11->override_redirect); }

static void v_place(struct view *v) {
	if (normal(v) && !v->fullscreen && !S.greeter) { struct wlr_box p = primary(); if (v->x < p.x + p.width && v->x + v->w > p.x && v->y - th(v) < p.y + BAR_H && v->y > p.y - 400) v->y = p.y + BAR_H + th(v); }
	wlr_scene_node_set_position(&v->tree->node, v->x, v->y - th(v) + (int)lround(v->oy));
	int gx = 0, gy = 0;
	if (v->kind == K_XDG) { struct wlr_box g; wlr_xdg_surface_get_geometry(v->top->base, &g); gx = g.x; gy = g.y; }
	wlr_scene_node_set_position(&v->content->node, -gx, th(v) - gy);
	draw_title(v); shade(v); glass(v); }
static void v_resize(struct view *v, int x, int y, int w, int h) {
	if (w < 120) w = 120; if (h < 60) h = 60;
	if (v->kind == K_XDG) {
		struct wlr_xdg_toplevel_state *c = &v->top->current;
		if (c->min_width > w) w = c->min_width; if (c->min_height > h) h = c->min_height;
		v->x = x; v->y = y; if (v->top->base->initialized) wlr_xdg_toplevel_set_size(v->top, w, h);
	} else { v->x = x; v->y = y; v->w = w; v->h = h; wlr_xwayland_surface_configure(v->x11, x, y, w, h); }
	v_place(v); }
/* ---------- motion: things slide and fade ---------- */
static void alpha_one(struct wlr_scene_buffer *b, int x, int y, void *d) { struct view *v = d; double k = b->node.data ? (S.focus == v ? .92 : .55) : 1; wlr_scene_buffer_set_opacity(b, v->al * k); }
static void alpha(struct view *v) { if (v->ssd) for (int i = 0; i < 3; i++) wlr_scene_node_set_enabled(&v->line[i]->node, v->al > .5 && !v->maximized && th(v) > 0); wlr_scene_node_for_each_buffer(&v->tree->node, alpha_one, v); }
static void anim(struct view *v, double oy0, double oy1, double al0, double al1, int ms) {
	if (S.greeter) { v->oy = 0; v->al = 1; return; } v->oy = v->oy0 = oy0; v->oy1 = oy1; v->al = v->al0 = al0; v->al1 = al1; v->t0 = now(); v->dur = anim_off ? 1 : ms * m_slow / 100; v->an = true; v_place(v); alpha(v); wl_event_source_timer_update(S.tick, 12); }
/* TigerCoreOS window animations: three claws slash the window, it falls into four slanted slices.
   minimise: the slices whirl into the dock one after the other; bring back: the same way home;
   open: the slices shoot in from above and below and lock together with a flash; close: slash, the slices slip apart and fade */
enum { G_CLOSE, G_MIN, G_SHOW, G_OPEN };
struct strip { struct wlr_scene_buffer *b; float x, y, w, h; int k; };
struct ghost { struct wlr_scene_tree *t; struct wlr_scene_buffer *claw; struct view *v; int kind, n, dur; bool wait; uint32_t t0; struct wlr_box r; double tx, ty; struct strip s[420]; }; static struct ghost ghosts[8];
static int from_x; static uint32_t from_t;
struct gcopy { struct ghost *g; struct view *v; int rows; };
#define SLANT .20
static double smooth(double x) { x = x < 0 ? 0 : x > 1 ? 1 : x; return x * x * (3 - 2 * x); }
static double cut_at(int k, double u) { return k <= 0 ? 0 : k >= 4 ? 1 : k / 4.0 + SLANT * (.5 - u); } // left edge of slice k at height u
static void ghost_one(struct wlr_scene_buffer *b, int x, int y, void *d) {
	struct gcopy *c = d; struct ghost *g = c->g; if (!b->buffer) return; for (int i = 0; i < 8; i++) if (c->v->sh[i] == b) return; if (c->v->glass == b) return;
	struct wlr_fbox sb = b->src_box; if (wlr_fbox_empty(&sb)) sb = (struct wlr_fbox){0, 0, b->buffer->width, b->buffer->height}; int W = b->dst_width, H = b->dst_height; if (W <= 0 || H <= 0) { W = b->buffer->width; H = b->buffer->height; } if (W <= 0 || H <= 0) return;
	int n = (H * c->rows + g->r.height - 1) / g->r.height; if (n < 1) n = 1; double bx = (double)(x - g->r.x) / g->r.width, bw = (double)W / g->r.width, by = (double)(y - g->r.y) / g->r.height, bh = (double)H / g->r.height;
	for (int i = 0; i < n; i++) for (int k = 0; k < 4 && g->n < 420; k++) { double u = by + bh * (i + .5) / n, l = fmax(bx, k ? cut_at(k, u) : -1), r = fmin(bx + bw, k < 3 ? cut_at(k + 1, u) : 2); if (r - l < .0005) continue;
		struct wlr_scene_buffer *q = wlr_scene_buffer_create(g->t, b->buffer); if (!q) return; q->point_accepts_input = no_input; wlr_scene_buffer_set_transform(q, b->transform);
		struct wlr_fbox f = {sb.x + sb.width * (l - bx) / bw, sb.y + sb.height * i / n, sb.width * (r - l) / bw, sb.height / n}; double mw = b->buffer->width, mh = b->buffer->height; if (b->transform & 1) { double q_ = mw; mw = mh; mh = q_; } if (f.x < 0) f.x = 0; if (f.y < 0) f.y = 0; if (f.x + f.width > mw - .01) f.width = mw - .01 - f.x; if (f.y + f.height > mh - .01) f.height = mh - .01 - f.y; if (f.width < .05 || f.height < .05) { wlr_scene_node_destroy(&q->node); continue; } /* never a hair outside the picture: the renderer stops the program then */ wlr_scene_buffer_set_source_box(q, &f); g->s[g->n++] = (struct strip){q, l, by + bh * i / n, r - l, bh / n, k}; } }
static void claws(struct ghost *g) { // three glowing scratches along the cuts
	int w = g->r.width, h = g->r.height, P = 30; struct cbuf *b = cbuf_new(w / 2 + P, h / 2 + P); cairo_t *c = cairo_create(b->s); cairo_scale(c, .5, .5); cairo_translate(c, P, P); cairo_set_line_join(c, CAIRO_LINE_JOIN_ROUND);
	for (int k = 1; k < 4; k++) for (int p = 0; p < 4; p++) { double a = .06 + .05 * abs(k - 2), z = 1 - a, x0 = cut_at(k, a) * w, y0 = a * h, x1 = cut_at(k, z) * w, y1 = z * h, m = (double[]){15, 9, 5, 2}[p], xm = (x0 + x1) / 2, ym = (y0 + y1) / 2, len = hypot(x1 - x0, y1 - y0), nx = -(y1 - y0) / len, ny = (x1 - x0) / len;
		cairo_move_to(c, x0, y0); cairo_curve_to(c, xm + nx * m, ym + ny * m, xm + nx * m, ym + ny * m, x1, y1); cairo_curve_to(c, xm - nx * m, ym - ny * m, xm - nx * m, ym - ny * m, x0, y0); if (p == 3) cairo_set_source_rgba(c, 1, .98, .90, 1); else if (m_neon) cairo_set_source_rgba(c, .1, .95, 1, .22 + .16 * p); else cairo_set_source_rgba(c, 1, .42 + .12 * p, .06, .22 + .16 * p); cairo_fill(c); }
	cairo_destroy(c); cairo_surface_flush(b->s); g->claw = wlr_scene_buffer_create(g->t, &b->base); g->claw->point_accepts_input = no_input; wlr_scene_buffer_set_dest_size(g->claw, w + 2 * P, h + 2 * P); wlr_scene_node_set_position(&g->claw->node, g->r.x - P, g->r.y - P); wlr_buffer_drop(&b->base); }
static void ghost_end(struct ghost *g) { struct view *v = g->v; wlr_scene_node_destroy(&g->t->node); g->t = NULL; g->v = NULL; if (v && (g->kind == G_SHOW || g->kind == G_OPEN)) { v->al = 1; alpha(v); } }
static void ghost_drop(struct view *v) { for (int i = 0; i < 8; i++) if (ghosts[i].t && ghosts[i].v == v) ghost_end(&ghosts[i]); }
/* the picture for closing is taken when the wish to close comes: once the window is gone its content is gone as well */
static bool ghost_make(struct view *v, int kind);
static void ghost_wait(struct view *v) { if (!normal(v) || !ghost_make(v, G_CLOSE)) return; for (int i = 0; i < 8; i++) if (ghosts[i].t && ghosts[i].kind == G_CLOSE && !ghosts[i].v && ghosts[i].t0 + 40 > now() && !ghosts[i].wait && ghosts[i].r.x == v->x && ghosts[i].r.width == v->w) { ghosts[i].wait = true; ghosts[i].v = v; wlr_scene_node_set_enabled(&ghosts[i].t->node, false); return; } }
static bool ghost_go(struct view *v) { for (int i = 0; i < 8; i++) { struct ghost *g = &ghosts[i]; if (!g->t || !g->wait || g->v != v) continue; if (g->r.x != v->x || g->r.y != v->y - th(v) || g->r.width != v->w || v->minimized) return false; g->wait = false; g->v = NULL; g->t0 = now(); wlr_scene_node_set_enabled(&g->t->node, true); wlr_scene_node_raise_to_top(&g->t->node); wl_event_source_timer_update(S.tick, 12); return true; } return false; }
static void ghost_draw(struct ghost *g, double f) {
	double w = g->r.width, h = g->r.height, cx = g->r.x + w / 2, cy = g->r.y + h / 2, op[4], ox[4], oy[4], z[4]; bool dock = g->kind == G_MIN || g->kind == G_SHOW; double t = g->kind == G_SHOW || g->kind == G_OPEN ? 1 - f : f; // t: 0 whole window, 1 gone
	for (int k = 0; k < 4; k++) { double side = k % 2 ? -1 : 1, fan = k - 1.5; op[k] = 1; z[k] = 1; ox[k] = oy[k] = 0;
		if (dock) { double a = smooth(t / .32), e = (t - .24 - k * .055) / (1 - .24 - 3 * .055); e = e < 0 ? 0 : e > 1 ? 1 : e; double q = pow(e, 1.9), arc = sin(e * M_PI); z[k] = 1 - .95 * q; ox[k] = (g->tx - cx) * q + fan * (w * .022 * a + w * .10 * arc); oy[k] = (g->ty - cy) * q + side * h * .035 * a * (1 - q) - h * .07 * arc; op[k] = e > .88 ? (1 - e) / .12 : 1; }
		else if (g->kind == G_OPEN) { double e = (t - .10 - (3 - k) * .06) / (1 - .10 - 3 * .06); e = e < 0 ? 0 : e > 1 ? 1 : e; double q = e * e; oy[k] = side * h * .42 * q; ox[k] = -side * h * .42 * q * SLANT * w / h + fan * w * .012 * smooth(t / .2); op[k] = 1 - smooth(e * 1.15); }
		else { double e = (t - .22 - k * .05) / (1 - .22 - 3 * .05); e = e < 0 ? 0 : e > 1 ? 1 : e; double q = e * e; oy[k] = side * h * .26 * q; ox[k] = -side * h * .26 * q * SLANT * w / h + fan * w * .016 * smooth(t / .2); op[k] = 1 - smooth(e); } }
	for (int i = 0; i < g->n; i++) { struct strip *q = &g->s[i]; int k = q->k; double X = g->r.x + q->x * w, Y = g->r.y + q->y * h, a = cx + ox[k] + (X - cx) * z[k], b = cy + oy[k] + (Y - cy) * z[k];
		int x0 = (int)floor(a), x1 = (int)ceil(a + q->w * w * z[k]), y0 = (int)floor(b), y1 = (int)floor(b + q->h * h * z[k] + .001); bool on = y1 > y0 && x1 > x0 && op[k] > .01; wlr_scene_node_set_enabled(&q->b->node, on); if (!on) continue;
		wlr_scene_buffer_set_opacity(q->b, op[k]); wlr_scene_buffer_set_dest_size(q->b, x1 - x0, y1 - y0); wlr_scene_node_set_position(&q->b->node, x0, y0); }
	if (g->claw) { double c = t < .03 ? t / .03 : 1 - (t - .03) / .30; if (g->kind == G_OPEN) c = t < .04 ? t / .04 : 1 - (t - .04) / .36; c = c < 0 ? 0 : c > 1 ? 1 : c; wlr_scene_node_set_enabled(&g->claw->node, c > .01); wlr_scene_buffer_set_opacity(g->claw, c); } }
static bool ghost_make(struct view *v, int kind) {
	if (S.greeter || anim_off || v->fullscreen || v->shell || !v->content || v->w < 40 || v->h < 20) return false; if (kind == G_CLOSE && v->minimized) return false; ghost_drop(v); struct ghost *g = NULL; for (int i = 0; i < 8; i++) if (!ghosts[i].t) { g = &ghosts[i]; break; } if (!g) return false;
	struct view *o = dock_on(screen_at(v->x + v->w / 2.0, v->y + v->h / 2.0)); struct wlr_box p = o ? home(o) : primary(); int dx = p.x + p.width / 2, base = o ? o->rx : 0;
	*g = (struct ghost){.v = kind == G_CLOSE ? NULL : v, .kind = kind, .dur = (kind == G_CLOSE ? 330 : kind == G_OPEN ? 380 : 520) * m_slow / 100, .t0 = now(), .r = {v->x, v->y - th(v), v->w, v->h + th(v)}, .tx = v->ix > 0 ? base + v->ix : dx, .ty = p.y + p.height - DOCK_M - DOCK_G / 2.0};
	bool wt = v->tree->node.enabled, wc = v->content->node.enabled; wlr_scene_node_set_enabled(&v->tree->node, true); wlr_scene_node_set_enabled(&v->content->node, true); wlr_scene_node_set_position(&v->tree->node, v->x, v->y - th(v));
	g->t = wlr_scene_tree_create(S.layer[L_WIN]); struct gcopy c = {g, v, 72}; wlr_scene_node_for_each_buffer(&v->tree->node, ghost_one, &c); wlr_scene_node_set_enabled(&v->content->node, wc); wlr_scene_node_set_enabled(&v->tree->node, wt);
	if (!g->n) { wlr_scene_node_destroy(&g->t->node); g->t = NULL; g->v = NULL; return false; } claws(g); ghost_draw(g, 0); wl_event_source_timer_update(S.tick, 12); return true; }
static int on_tick(void *d) {
	bool more = false; uint32_t t = now(); for (int i = 0; i < 8; i++) { struct ghost *g = &ghosts[i]; if (!g->t) continue; if (g->wait) { if (t - g->t0 > 8000) ghost_end(g); else more = true; continue; } double f = (double)(t - g->t0) / g->dur; if (f >= 1) { ghost_end(g); continue; } more = true; ghost_draw(g, f); } struct view *v; wl_list_for_each(v, &S.views, link) { if (!v->an) continue; double f = (double)(t - v->t0) / v->dur; if (f >= 1) { f = 1; v->an = false; } else more = true; double e = 1 - pow(1 - f, 3);
		v->oy = v->oy0 + (v->oy1 - v->oy0) * e; bool fade = v->al0 != v->al1; v->al = v->al0 + (v->al1 - v->al0) * e;
		if (!v->an && v->leaving) { v->leaving = false; wlr_scene_node_set_enabled(&v->tree->node, false); v->oy = 0; v->al = 1; }
		wlr_scene_node_set_position(&v->tree->node, v->x, v->y - th(v) + (int)lround(v->oy)); if (fade) alpha(v); }
	if (more) wl_event_source_timer_update(S.tick, m_tick); return 0; }
static void show(struct view *v, bool on) {
	if (on) { v->leaving = false; bool fly = ghost_make(v, G_SHOW); wlr_scene_node_set_enabled(&v->tree->node, true); if (fly) { v->an = false; v->oy = 0; v->al = 0; v_place(v); alpha(v); } else anim(v, 46, 0, 0, 1, 200); }
	else if (ghost_make(v, G_MIN)) { v->an = v->leaving = false; v->oy = 0; v->al = 1; wlr_scene_node_set_enabled(&v->tree->node, false); } else { v->leaving = true; anim(v, 0, 60, 1, 0, 170); } }
static void remember(struct view *v) { if (!v->maximized && !v->fullscreen && !v->snapped) v->saved = (struct wlr_box){v->x, v->y, v->w, v->h}; }
static void restore(struct view *v) { if (v->saved.width > 0) v_resize(v, v->saved.x, v->saved.y, v->saved.width, v->saved.height); }

static void set_max(struct view *v, bool on) {
	if (v->shell || v->fullscreen) return;
	if (on) { remember(v); struct wlr_box b = large(screen_at(v->x + v->w / 2.0, v->y + 20)); v->maximized = true; v->snapped = false;
		if (v->kind == K_XDG) wlr_xdg_toplevel_set_maximized(v->top, true); else wlr_xwayland_surface_set_maximized(v->x11, true);
		v_resize(v, b.x, b.y + th(v), b.width, b.height - th(v));
	} else { bool was = v->maximized || v->snapped; v->maximized = v->snapped = false;
		if (v->kind == K_XDG) wlr_xdg_toplevel_set_maximized(v->top, false); else wlr_xwayland_surface_set_maximized(v->x11, false);
		if (was) restore(v); }
	arrange(); tell("changed"); }
/* magnet: qx -1 left, 1 right; qy -1 upper, 0 full height, 1 lower */
static struct wlr_box part(struct wlr_box b, int qx, int qy) { int w = b.width / 2, h = b.height / 2; return (struct wlr_box){qx < 0 ? b.x : b.x + w, qy > 0 ? b.y + h : b.y, w, qy ? h : b.height}; }
static void snap(struct view *v, int side, int qy) {
	if (v->shell || v->fullscreen) return; remember(v); struct wlr_box b = large(screen_at(S.cur->x, S.cur->y));
	if (v->maximized) { v->maximized = false; if (v->kind == K_XDG) wlr_xdg_toplevel_set_maximized(v->top, false); else wlr_xwayland_surface_set_maximized(v->x11, false); }
	v->snapped = true; v->qx = side; v->qy = qy; b = part(b, side, qy); v_resize(v, b.x, b.y + th(v), b.width, b.height - th(v)); arrange(); }
static struct wlr_scene_rect *mag; static int mag_x, mag_y;
static bool magnet(int *qx, int *qy) { // where would the window that is being dragged go? qx 0: whole screen
	struct wlr_box b = screen_at(S.cur->x, S.cur->y); double y = (S.cur->y - b.y) / fmax(1, b.height); *qx = *qy = 0; if (S.cur->x <= b.x + 2) *qx = -1; else if (S.cur->x >= b.x + b.width - 3) *qx = 1; else return S.cur->y <= b.y + 2; *qy = y < .22 ? -1 : y > .78 ? 1 : 0; return true; }
static void mag_show(struct view *v) { int x, y; if (!v || !magnet(&x, &y)) { if (mag) { wlr_scene_node_destroy(&mag->node); mag = NULL; } return; }
	if (mag && mag_x == x && mag_y == y) return; mag_x = x; mag_y = y; struct wlr_box b = large(screen_at(S.cur->x, S.cur->y)); if (x) b = part(b, x, y); float c[4] = {.20, .20, .20, .20};
	if (!mag) mag = wlr_scene_rect_create(S.layer[L_WIN], 1, 1, c); wlr_scene_rect_set_size(mag, b.width - 12, b.height - 12); wlr_scene_node_set_position(&mag->node, b.x + 6, b.y + 6); wlr_scene_node_place_below(&mag->node, &v->tree->node); }
static void set_full(struct view *v, bool on) {
	if (v->shell || on == v->fullscreen) return;
	if (on) { remember(v); v->fullscreen = true; struct wlr_box b = screen_at(v->x + v->w / 2.0, v->y + v->h / 2.0); wlr_scene_node_reparent(&v->tree->node, S.layer[L_FULL]);
		if (v->kind == K_XDG) wlr_xdg_toplevel_set_fullscreen(v->top, true); else wlr_xwayland_surface_set_fullscreen(v->x11, true);
		v_resize(v, b.x, b.y, b.width, b.height);
	} else { v->fullscreen = false; wlr_scene_node_reparent(&v->tree->node, S.layer[L_WIN]);
		if (v->kind == K_XDG) wlr_xdg_toplevel_set_fullscreen(v->top, false); else wlr_xwayland_surface_set_fullscreen(v->x11, false);
		if (v->maximized) set_max(v, true); else restore(v); }
	arrange(); }
static struct view *next_view(void) { struct view *v; wl_list_for_each(v, &S.views, link) if (normal(v) && !v->minimized) return v; return NULL; }
static void set_min(struct view *v, bool on) {
	if (v->shell) return; if (v->minimized != on) show(v, !on); v->minimized = on;
	if (v->kind == K_X11) wlr_xwayland_surface_set_minimized(v->x11, on);
	if (on && S.focus == v) { focus_view(NULL); focus_view(next_view()); } else if (!on) focus_view(v);
	arrange(); tell("changed"); }
static void v_close(struct view *v) { ghost_wait(v); if (v->kind == K_XDG) wlr_xdg_toplevel_send_close(v->top); else wlr_xwayland_surface_close(v->x11); }

static void activate(struct view *v, bool on) {
	if (v->kind == K_XDG) { if (v->top->base->initialized) wlr_xdg_toplevel_set_activated(v->top, on); }
	else { wlr_xwayland_surface_activate(v->x11, on); if (on) wlr_xwayland_surface_restack(v->x11, NULL, XCB_STACK_MODE_ABOVE); } }
static void check_constraint(void);
static void focus_view(struct view *v) {
	if (v && !v->mapped) return;
	if (v && (v->shell == SH_BAR || v->shell == SH_DOCK || v->shell == SH_TOAST || v->shell == SH_WIDGET || v->shell == SH_UPD)) return;
	if (S.focus == v) { if (v) wlr_scene_node_raise_to_top(&v->tree->node); return; }
	struct view *old = S.focus; S.focus = v;
	if (old && old->mapped) { activate(old, false); draw_title(old); alpha(old); }
	if (!v) { wlr_seat_keyboard_notify_clear_focus(S.seat); tell("changed"); return; }
	if (v->minimized) { v->minimized = false; show(v, true); }
	wlr_scene_node_raise_to_top(&v->tree->node); if (!S.cycling) { wl_list_remove(&v->link); wl_list_insert(&S.views, &v->link); }
	activate(v, true); draw_title(v); alpha(v);
	struct wlr_keyboard *k = wlr_seat_get_keyboard(S.seat);
	if (k) wlr_seat_keyboard_notify_enter(S.seat, v_surf(v), k->keycodes, k->num_keycodes, &k->modifiers); else wlr_seat_keyboard_notify_enter(S.seat, v_surf(v), NULL, 0, NULL);
	check_constraint(); arrange(); tell("changed"); }

/* ---------- title bar ---------- */
static void rr(cairo_t *c, double x, double y, double w, double h, double r) {
	cairo_new_sub_path(c); cairo_arc(c, x + w - r, y + r, r, -M_PI / 2, 0); cairo_arc(c, x + w - r, y + h - r, r, 0, M_PI / 2); cairo_arc(c, x + r, y + h - r, r, M_PI / 2, M_PI); cairo_arc(c, x + r, y + r, r, M_PI, 1.5 * M_PI); cairo_close_path(c); }
static double bx(struct view *v, int i) { return m_side ? 10 + (i == 1 ? 0 : i == 3 ? 1 : 2) * 30 : v->w + 1 - 10 - i * 30 + 1; } // left edge of button i (1 close, 2 large, 3 small)
static bool no_input(struct wlr_scene_buffer *b, double *x, double *y) { return false; }
static int m_hue, m_light, m_corner = 12, m_glass = 100, m_flat = 1; // look: turn all warm colours, light window bars, round corners, strength of the glass
static void hue_rot(double *q) { // same turn as in ui.py
	if (!m_hue || m_neon) return; double mx = fmax(q[0], fmax(q[1], q[2])), mn = fmin(q[0], fmin(q[1], q[2])), d = mx - mn, h, l = (mx + mn) / 2, s; if (d < .004) return;
	s = l > .5 ? d / (2 - mx - mn) : d / (mx + mn); h = mx == q[0] ? fmod((q[1] - q[2]) / d + 6, 6) : mx == q[1] ? (q[2] - q[0]) / d + 2 : (q[0] - q[1]) / d + 4; h = fmod(h * 60 + m_hue + 720, 360);
	double k = fmax(0, 1 - fabs(h - 132) / 62); if (s > .5) l *= 1 - .14 * k; s *= 1 - .30 * k;
	double C = (1 - fabs(2 * l - 1)) * s, X = C * (1 - fabs(fmod(h / 60, 2) - 1)), m = l - C / 2, r = 0, g = 0, b = 0; if (h < 60) r = C, g = X; else if (h < 120) r = X, g = C; else if (h < 180) g = C, b = X; else if (h < 240) g = X, b = C; else if (h < 300) r = X, b = C; else r = C, b = X; q[0] = r + m; q[1] = g + m; q[2] = b + m; }
static void tstop(cairo_pattern_t *p, double o, double r, double g, double b) { double q[3] = {r, g, b}; hue_rot(q); cairo_pattern_add_color_stop_rgb(p, o, q[0], q[1], q[2]); }
static void tsrc(cairo_t *c, double r, double g, double b) { double q[3] = {r, g, b}; hue_rot(q); cairo_set_source_rgb(c, q[0], q[1], q[2]); }
static void stop(cairo_pattern_t *p, double o, double r, double g, double b, double a) { double q[3] = {r, g, b}; hue_rot(q); cairo_pattern_add_color_stop_rgba(p, o, q[0], q[1], q[2], a); }
static bool rounded(struct view *v) { // our own programs leave their lower corners free
	if (v->kind != K_XDG || v->maximized || v->fullscreen || !m_corner || !v->top->app_id || strncmp(v->top->app_id, "tiger-", 6)) return false; struct wlr_surface *s = v->top->base->surface; return !pixman_region32_contains_point(&s->opaque_region, 0, s->current.height - 1, NULL); }
static void corners(struct view *v, int r, float *lc) { // the curved pieces of the frame
	if (!r) { for (int i = 0; i < 2; i++) if (v->cor[i]) wlr_scene_node_set_enabled(&v->cor[i]->node, false); return; }
	int key = r * 2 + (S.focus == v) + m_hue * 64 + m_light * 40000 + m_neon * 80000 + m_flat * 160000; for (int i = 0; i < 2; i++) { if (!v->cor[i]) { v->cor[i] = wlr_scene_buffer_create(v->tree, NULL); v->cor[i]->point_accepts_input = no_input; v->ck = -1; }
		wlr_scene_node_set_enabled(&v->cor[i]->node, true); wlr_scene_node_set_position(&v->cor[i]->node, i ? v->w - r : -1, TITLE_H + v->h - r); if (v->ck == key) continue;
		struct cbuf *b = cbuf_new((r + 1) * 2, (r + 1) * 2); cairo_t *c = cairo_create(b->s); cairo_scale(c, 2, 2); cairo_set_source_rgb(c, lc[0], lc[1], lc[2]); cairo_set_line_width(c, 1); if (i) cairo_arc(c, 0, 0, r + .5, 0, M_PI / 2); else cairo_arc(c, r + 1, 0, r + .5, M_PI / 2, M_PI); cairo_stroke(c); cairo_destroy(c); cairo_surface_flush(b->s); wlr_scene_buffer_set_buffer(v->cor[i], &b->base); wlr_scene_buffer_set_dest_size(v->cor[i], r + 1, r + 1); wlr_buffer_drop(&b->base); } v->ck = key; }
static void draw_title(struct view *v) {
	bool show = th(v) > 0 && v->mapped; wlr_scene_node_set_enabled(&v->title->node, show); for (int i = 0; i < 3; i++) wlr_scene_node_set_enabled(&v->line[i]->node, show && !v->maximized && v->al > .5);
	if (!show || v->w <= 0) return;
	bool act = S.focus == v; const char *t = v_title(v);
	float lc[4] = {act ? .42 : .17, act ? .2 : .14, act ? .07 : .125, 1}; if (m_neon) { lc[0] = .03; lc[1] = act ? .5 : .16; lc[2] = act ? .52 : .22; }
	if (m_light) { lc[0] = act ? .78 : .72; lc[1] = act ? .66 : .70; lc[2] = act ? .58 : .68; } { double q[3] = {lc[0], lc[1], lc[2]}; hue_rot(q); for (int i = 0; i < 3; i++) lc[i] = q[i]; }
	bool flat = m_flat && !m_neon; if (flat) lc[0] = lc[1] = lc[2] = m_light ? .78 : .09; /* plain style: quiet greys, no shine */
	bool rnd = rounded(v); int cr = rnd ? m_corner : 0; for (int i = 0; i < 3; i++) wlr_scene_rect_set_color(v->line[i], lc);
	wlr_scene_rect_set_size(v->line[0], 1, v->h - cr); wlr_scene_node_set_position(&v->line[0]->node, -1, TITLE_H);
	wlr_scene_rect_set_size(v->line[1], 1, v->h - cr); wlr_scene_node_set_position(&v->line[1]->node, v->w, TITLE_H);
	wlr_scene_rect_set_size(v->line[2], v->w + 2 - 2 * (cr ? cr + 1 : 0), 1); wlr_scene_node_set_position(&v->line[2]->node, cr ? cr : -1, TITLE_H + v->h); corners(v, cr, lc);
	if (v->drawn_w == v->w && v->drawn_hover == v->hover && v->drawn_active == act && v->drawn_max == v->maximized && v->drawn_title && !strcmp(v->drawn_title, t)) return;
	v->drawn_w = v->w; v->drawn_hover = v->hover; v->drawn_active = act; v->drawn_max = v->maximized; free(v->drawn_title); v->drawn_title = strdup(t);
	int w = v->w + 2, sc = m_sc; struct cbuf *b = cbuf_new(w * sc, TITLE_H * sc); cairo_t *c = cairo_create(b->s); cairo_scale(c, sc, sc);
	double r = v->maximized ? 0 : m_corner; rr(c, .5, .5, w - 1, TITLE_H + 40, r); cairo_pattern_t *tg = cairo_pattern_create_linear(0, 0, 0, TITLE_H); if (flat) { double g = m_light ? act ? .92 : .96 : act ? .188 : .157; cairo_pattern_add_color_stop_rgb(tg, 0, g, g, g); } else if (m_neon) { tstop(tg, 0, .05, act ? .13 : .08, act ? .24 : .13); tstop(tg, 1, .035, .08, .16); } else if (m_light) { tstop(tg, 0, act ? .99 : .95, act ? .955 : .93, act ? .925 : .915); tstop(tg, 1, act ? .97 : .93, act ? .925 : .91, act ? .89 : .895); } else if (act) { tstop(tg, 0, .165, .105, .075); tstop(tg, 1, .145, .092, .066); } else { tstop(tg, 0, .125, .1, .086); tstop(tg, 1, .085, .07, .06); } cairo_set_source(c, tg); cairo_fill_preserve(c); cairo_pattern_destroy(tg);
	if (act && !flat) { tg = cairo_pattern_create_linear(0, 0, w, 0); stop(tg, 0, 1, .6, .25, 0); stop(tg, .5, 1, .72, .4, .75); stop(tg, 1, 1, .6, .25, 0); cairo_path_t *keep = cairo_copy_path(c); cairo_new_path(c); cairo_rectangle(c, 14, 1, w - 28, 1); cairo_set_source(c, tg); cairo_fill(c); cairo_pattern_destroy(tg); cairo_append_path(c, keep); cairo_path_destroy(keep); }
	cairo_set_source_rgb(c, lc[0], lc[1], lc[2]); cairo_set_line_width(c, 1); cairo_stroke(c);
	PangoLayout *l = pango_cairo_create_layout(c); PangoFontDescription *fd = pango_font_description_from_string("Noto Sans SemiBold 10"); pango_layout_set_font_description(l, fd); pango_font_description_free(fd);
	pango_layout_set_text(l, t, -1); pango_layout_set_ellipsize(l, PANGO_ELLIPSIZE_END); int tw, tht; pango_layout_get_pixel_size(l, &tw, &tht); int maxw = w - 260; if (maxw < 40) maxw = w > 160 ? w - 150 : 10;
	if (tw > maxw) { pango_layout_set_width(l, maxw * PANGO_SCALE); tw = maxw; } if (flat) { double g = m_light ? act ? .16 : .55 : act ? .95 : .58; cairo_set_source_rgb(c, g, g, g); } else if (m_light) tsrc(c, act ? .17 : .5, act ? .10 : .45, act ? .06 : .42); else if (act) tsrc(c, .96, .92, .89); else tsrc(c, .55, .5, .47);
	double tx = (w - tw) / 2.0; if (tx + tw > w - 120) tx = m_side ? 110 : 16; cairo_move_to(c, tx, (TITLE_H - tht) / 2.0); pango_cairo_show_layout(c, l); g_object_unref(l);
	for (int i = 1; i <= 3; i++) { // 1 close, 2 maximise, 3 minimise
		double x = bx(v, i) + 4, y = (TITLE_H - 22) / 2.0; bool h = v->hover == i;
		rr(c, x + 1, y + 1, 20, 20, 10); if (!flat) { cairo_new_path(c); rr(c, x + 2.5, y + 2.5, 17, 17, 8.5); } if (flat) { double g = m_light ? h ? .76 : act ? .84 : .92 : h ? .36 : act ? .265 : .2; if (h && i == 1) cairo_set_source_rgb(c, .86, .2, .16); else cairo_set_source_rgb(c, g, g, g); } else if (h && i == 1) cairo_set_source_rgb(c, 1, .3, .17); else if (h) tsrc(c, 1, .66, .34); else if (act) { cairo_pattern_t *bg = cairo_pattern_create_linear(0, y, 0, y + 22); tstop(bg, 0, m_neon ? .3 : 1, m_neon ? 1 : .62, m_neon ? .96 : .25); tstop(bg, 1, m_neon ? .06 : 1, m_neon ? .75 : .42, m_neon ? .85 : .08); cairo_set_source(c, bg); cairo_pattern_destroy(bg); } else tsrc(c, .45, .26, .13);
		cairo_fill_preserve(c); cairo_set_source_rgba(c, 0, 0, 0, flat ? 0 : .55); cairo_set_line_width(c, 1); cairo_stroke(c); if (!h && !act && !flat) continue;
		if (flat) { double g = h && i == 1 ? 1 : m_light ? act ? .18 : .6 : act ? .95 : .5; cairo_set_source_rgb(c, g, g, g); } else tsrc(c, .07, .04, .02); cairo_set_line_width(c, flat ? 1.5 : 1.7); cairo_set_line_cap(c, CAIRO_LINE_CAP_ROUND); double mx = x + 11, my = y + 11;
		if (i == 1) { cairo_move_to(c, mx - 2.9, my - 2.9); cairo_line_to(c, mx + 2.9, my + 2.9); cairo_move_to(c, mx + 2.9, my - 2.9); cairo_line_to(c, mx - 2.9, my + 2.9); }
		else if (i == 2 && !v->maximized) rr(c, mx - 3.1, my - 3.1, 6.2, 6.2, 1.6);
		else if (i == 2) { cairo_rectangle(c, mx - 4.2, my - 1.8, 6, 6); cairo_move_to(c, mx - 1.6, my - 4.2); cairo_line_to(c, mx + 4.2, my - 4.2); cairo_line_to(c, mx + 4.2, my + 1.6); }
		else { cairo_move_to(c, mx - 3.4, my); cairo_line_to(c, mx + 3.4, my); }
		cairo_stroke(c); }
	cairo_destroy(c); cairo_surface_flush(b->s); wlr_scene_buffer_set_buffer(v->title, &b->base); wlr_scene_buffer_set_dest_size(v->title, w, TITLE_H); wlr_scene_node_set_position(&v->title->node, -1, 0); wlr_buffer_drop(&b->base); }
static int title_button(struct view *v, double lx, double ly) { // position inside the title bar -> button
	if (ly < 4 || ly > TITLE_H - 4) return 0; for (int i = 1; i <= 3; i++) { double x = bx(v, i); if (lx >= x && lx < x + 28) return i; } return 0; }

/* ---------- soft shadows and frosted glass ---------- */
static void blur8(unsigned char *d, int w, int h, int st, int ch, int r) { // three box passes per direction
	int m = w > h ? w : h; unsigned char *t = malloc(m); for (int pass = 0; pass < 3; pass++) for (int dir = 0; dir < 2; dir++) { int n = dir ? h : w, o = dir ? w : h, step = dir ? st : ch, os = dir ? ch : st;
		for (int j = 0; j < o; j++) for (int c = 0; c < ch; c++) { unsigned char *p = d + j * os + c; long sum = 0; for (int i = -r; i <= r; i++) { int k = i < 0 ? 0 : i >= n ? n - 1 : i; sum += p[k * step]; }
			for (int i = 0; i < n; i++) { t[i] = sum / (2 * r + 1); int a = i - r < 0 ? 0 : i - r, b = i + r + 1 >= n ? n - 1 : i + r + 1; sum += p[b * step] - p[a * step]; } for (int i = 0; i < n; i++) p[i * step] = t[i]; } } free(t); }
static void shade(struct view *v) {
	bool on = normal(v) && !v->maximized && !v->fullscreen && v->w > 40 && !S.greeter && (v->ssd || v->kind == K_XDG); if (!on) { if (v->sh[0]) for (int i = 0; i < 8; i++) wlr_scene_node_set_enabled(&v->sh[i]->node, false); return; }
	int C = SP + SI, T = 2 * C + 4; if (!S.shadow) { struct cbuf *b = S.shadow = cbuf_new(T, T); cairo_t *c = cairo_create(b->s); rr(c, SP, SP, T - 2 * SP, T - 2 * SP, 14); cairo_set_source_rgba(c, 0, 0, 0, .78); cairo_fill(c); cairo_destroy(c); cairo_surface_flush(b->s); blur8(cairo_image_surface_get_data(b->s), T, T, cairo_image_surface_get_stride(b->s), 4, 11); cairo_surface_mark_dirty(b->s); }
	int W = v->w + 2, H = v->h + th(v) + 1, ox = -1, oy = 12, xs[3] = {-SP, SI, W - SI}, ys[3] = {-SP, SI, H - SI}, ws[3] = {C, W - 2 * SI, C}, hs[3] = {C, H - 2 * SI, C}, sx[3] = {0, C, C + 4}, sw[3] = {C, 4, C}, n = 0; if (ws[1] < 1 || hs[1] < 1) return;
	for (int j = 0; j < 3; j++) for (int i = 0; i < 3; i++) { if (i == 1 && j == 1) continue; struct wlr_scene_buffer *b = v->sh[n]; if (!b) { b = v->sh[n] = wlr_scene_buffer_create(v->tree, &S.shadow->base); b->point_accepts_input = no_input; b->node.data = b; wlr_scene_node_lower_to_bottom(&b->node); wlr_scene_buffer_set_opacity(b, v->al * (S.focus == v ? .92 : .55)); } n++;
		wlr_scene_node_set_enabled(&b->node, true); struct wlr_fbox f = {sx[i], sx[j], sw[i], sw[j]}; wlr_scene_buffer_set_source_box(b, &f); wlr_scene_buffer_set_dest_size(b, ws[i], hs[j]); wlr_scene_node_set_position(&b->node, xs[i] + ox, ys[j] + oy); } }
static void fill(cairo_t *c, cairo_pattern_t *p, bool line) { cairo_set_source(c, p); if (line) cairo_stroke(c); else cairo_fill(c); cairo_pattern_destroy(p); }
static void backdrop(cairo_t *c, cairo_surface_t *src, double k, double ox, double oy, double cx, double cy, double zoom, double a) { // the blurred desktop, bent around the centre of the plate
	cairo_save(c); cairo_translate(c, cx, cy); cairo_scale(c, zoom, zoom); cairo_translate(c, -cx, -cy); cairo_translate(c, ox, oy); cairo_scale(c, k, k); cairo_set_source_surface(c, src, 0, 0); cairo_pattern_set_extend(cairo_get_source(c), CAIRO_EXTEND_PAD); cairo_paint_with_alpha(c, a); cairo_restore(c); }
static void glass(struct view *v) { // tiger glass: clear plate, light bends at the rim, soft glow from two corners
	if (!v->shell || v->shell == SH_FULL || v->shell == SH_DESK || !v->mapped || v->w <= 0 || wl_list_empty(&S.outputs)) return; struct output *o = wl_container_of(S.outputs.prev, o, link), *q; struct wlr_box pb = home(v); wl_list_for_each(q, &S.outputs, link) { struct wlr_box b; wlr_output_layout_get_box(S.layout, q->o, &b); if (b.x == pb.x && b.y == pb.y) o = q; } if (!o->blur) return; // the picture of the screen it stands on
	int key[5] = {v->w, v->h, v->rx, v->ry, S.wall_gen * 2 + m_neon + m_hue * 4096 + m_glass * 2000003 + m_flat * 777}; if (v->glass && !memcmp(key, v->gk, sizeof key)) return; memcpy(v->gk, key, sizeof key);
	bool bar = v->shell == SH_BAR, dock = v->shell == SH_DOCK; int P = 52, w = v->w, h = dock ? DOCK_G : v->h, dy = dock ? v->h - DOCK_G - DOCK_M : 0; double r = bar ? 0 : dock ? h / 2.0 - 3 : 30; bool flat = m_flat && !m_neon; if (flat && !bar) r = dock ? 16 : 14;
	struct cbuf *b = cbuf_new(w + 2 * P, h + 2 * P); cairo_t *c = cairo_create(b->s);
	if (!bar) { int q = 4, sw = (w + 2 * P) / q + 1, sh = (h + 2 * P) / q + 1; cairo_surface_t *s = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, sw, sh); cairo_t *z = cairo_create(s); cairo_scale(z, 1. / q, 1. / q); rr(z, P + 6, P + 14, w - 12, h - 8, r); cairo_set_source_rgba(z, 0, 0, 0, .62); cairo_fill(z); cairo_destroy(z); cairo_surface_flush(s); blur8(cairo_image_surface_get_data(s), sw, sh, cairo_image_surface_get_stride(s), 4, 3); cairo_surface_mark_dirty(s);
		cairo_save(c); cairo_set_fill_rule(c, CAIRO_FILL_RULE_EVEN_ODD); cairo_rectangle(c, 0, 0, w + 2 * P, h + 2 * P); rr(c, P + .5, P + .5, w - 1, h - 1, r); cairo_clip(c); cairo_scale(c, q, q); cairo_set_source_surface(c, s, 0, 0); cairo_paint(c); cairo_restore(c); cairo_surface_destroy(s); }
	cairo_translate(c, P, P); cairo_save(c); if (bar) cairo_rectangle(c, 0, 0, w, h); else rr(c, 0, 0, w, h, r); cairo_clip(c);
	cairo_surface_t *src = dock && o->soft ? o->soft : o->blur; double k = (double)pb.width / cairo_image_surface_get_width(src), ox = pb.x - v->rx, oy = pb.y - v->ry - dy, cx = w / 2.0, cy = h / 2.0;
	if (flat) { cairo_rectangle(c, 0, 0, w, h); double g = bar ? .105 : dock ? .15 : .165, a = bar || !dock ? 1 : .55 + .4 * m_glass / 100.; if (a < 1) backdrop(c, src, k, ox, oy, cx, cy, 1, 1); cairo_rectangle(c, 0, 0, w, h); cairo_set_source_rgba(c, g, g, g, a); cairo_fill(c); cairo_restore(c); if (!bar) { rr(c, .5, .5, w - 1, h - 1, r); cairo_set_source_rgba(c, 1, 1, 1, .09); cairo_set_line_width(c, 1); cairo_stroke(c); } goto done; } // plain style
	backdrop(c, src, k, ox, oy, cx, cy, 1, 1);
	if (!bar) for (int i = 0; i < 9; i++) { double in = 13 - i * 1.55, zy = 1 - .055 * (i + 1); cairo_save(c); cairo_set_fill_rule(c, CAIRO_FILL_RULE_EVEN_ODD); cairo_rectangle(c, 0, 0, w, h); rr(c, in, in, w - 2 * in, h - 2 * in, r > in + 2 ? r - in : 2); cairo_clip(c); backdrop(c, src, k, ox, oy, cx, cy, zy, .8); cairo_restore(c); } // refraction ring
	cairo_pattern_t *p = cairo_pattern_create_linear(0, 0, w * .25, h); if (dock && m_neon) { stop(p, 0, .35, 1, .98, .24); stop(p, .5, .1, .5, .9, .20); stop(p, 1, .7, .05, .5, .34); } else if (dock) { stop(p, 0, 1, .80, .58, .20); stop(p, .5, 1, .56, .24, .13); stop(p, 1, .28, .08, .02, .26); } else if (m_neon) { stop(p, 0, .03, .12, .22, .56); stop(p, 1, .02, .03, .09, .72); } else if (bar) { stop(p, 0, .06, .035, .025, .50); stop(p, 1, .06, .035, .025, .50); } else { stop(p, 0, .24, .12, .06, .46); stop(p, .5, .08, .05, .037, .60); stop(p, 1, .05, .033, .026, .66); }
	cairo_push_group(c); cairo_rectangle(c, 0, 0, w, h); fill(c, p, false); cairo_pop_group_to_source(c); cairo_paint_with_alpha(c, m_glass / 100.);
	if (!bar) { double R = w * .55 > 260 ? 260 : w * .55; p = cairo_pattern_create_radial(w * .16, -h * .1, 0, w * .16, -h * .1, R); stop(p, 0, 1, .96, .9, dock ? .30 : .17); stop(p, 1, 1, .96, .9, 0); cairo_rectangle(c, 0, 0, w, h); fill(c, p, false); p = cairo_pattern_create_radial(w * .86, h * 1.12, 0, w * .86, h * 1.12, R); stop(p, 0, 1, .55, .18, dock ? .42 : .16); stop(p, 1, 1, .5, .15, 0); cairo_rectangle(c, 0, 0, w, h); fill(c, p, false);
		for (int i = 0; i < 6; i++) { rr(c, .5, .5, w - 1, h - 1, r); cairo_set_line_width(c, 13 - 2 * i); cairo_set_source_rgba(c, 1, .93, .86, dock ? .030 : .016); cairo_stroke(c); } }
	cairo_restore(c);
	if (!bar) { for (int i = 0; i < 2; i++) { p = cairo_pattern_create_linear(0, 0, w > 3 * h ? w * .55 : w * .8, h * 1.15); double f = i ? .35 : 1; stop(p, 0, 1, 1, 1, .95 * f); stop(p, .22, 1, .97, .93, .34 * f); stop(p, .5, 1, .9, .8, .12 * f); stop(p, .8, 1, .85, .7, .28 * f); stop(p, 1, 1, .93, .82, .80 * f); double in = i ? 2.2 : .8; rr(c, in, in, w - 2 * in, h - 2 * in, r - in); cairo_set_line_width(c, i ? 1.6 : 1.1); fill(c, p, true); } }
done:
	cairo_destroy(c); cairo_surface_flush(b->s); if (!v->glass) { v->glass = wlr_scene_buffer_create(v->tree, NULL); v->glass->point_accepts_input = no_input; wlr_scene_node_lower_to_bottom(&v->glass->node); }
	wlr_scene_buffer_set_buffer(v->glass, &b->base); wlr_scene_buffer_set_opacity(v->glass, v->al); wlr_scene_node_set_position(&v->glass->node, -P, dy - P); wlr_buffer_drop(&b->base); }

/* ---------- where things go ---------- */
static bool menu_open(void) { struct view *o; wl_list_for_each(o, &S.views, link) if (o->shell == SH_MENU && o->mapped) return true; return false; } // the hidden dock comes together with the start menu
static void arrange(void) {
	struct view *v;
	wl_list_for_each(v, &S.views, link) {
		if (!v->mapped || !v->shell) continue; int x = v->x, y = v->y, ry = -99999; struct wlr_box p = home(v);
		if (v->shell == SH_BAR || v->shell == SH_DOCK || v->shell == SH_UPD) { bool cover = false; struct view *o; wl_list_for_each(o, &S.views, link) if (normal(o) && !o->minimized && o->fullscreen && o->x + o->w / 2 >= p.x && o->x + o->w / 2 < p.x + p.width && o->y + o->h / 2 >= p.y && o->y + o->h / 2 < p.y + p.height) cover = true; wlr_scene_node_set_enabled(&v->tree->node, !cover); } // full screen hides only the panels of its own screen
		switch (v->shell) {
		case SH_BAR: x = p.x; y = p.y; if (v->w != p.width) wlr_xdg_toplevel_set_size(v->top, p.width, BAR_H); break;
		case SH_DOCK: case SH_UPD: { bool dk = v->shell == SH_DOCK; int B = p.y + p.height; x = dk ? p.x + (p.width - v->w) / 2 : p.x + p.width - v->w - 16; ry = dk ? B - v->h : B - v->h - 16;
			if (dk && !m_dock && !(m_dmouse && low && wlr_box_contains_point(&p, S.cur->x, S.cur->y)) && !menu_open()) { struct view *o; wl_list_for_each(o, &S.views, link) if (normal(o) && !o->minimized && o->y + o->h > B - DOCK_G - DOCK_M && o->x < x + v->w && o->x + o->w > x) { ry = B + 4; break; } }
			y = ry; break; }
		case SH_DESK: { int b = v->scr[0] ? 0 : BAR_H; x = p.x; y = p.y + b; if (v->w != p.width || v->h != p.height - b) wlr_xdg_toplevel_set_size(v->top, p.width, p.height - b); break; }
		case SH_WIDGET: x = m_wpos == 2 ? p.x + 140 : m_wpos == 1 ? p.x + (p.width - v->w) / 2 : p.x + p.width - v->w - 26; y = p.y + BAR_H + 26; break;
		case SH_MENU: x = p.x + 8; y = p.y + BAR_H + 6; break;
		case SH_QUICK: x = p.x + p.width - v->w - 8; y = p.y + BAR_H + 6; break;
		case SH_TOAST: x = p.x + p.width - v->w - 12; y = p.y + BAR_H + 10; break;
		case SH_FULL: x = p.x; y = p.y; if (v->w != p.width || v->h != p.height) wlr_xdg_toplevel_set_size(v->top, p.width, p.height); break; }
		if (ry == -99999) ry = y; v->rx = x; v->ry = ry; if (x != v->x || y != v->y) { double from = v->y + v->oy; bool slide = v->placed && (v->shell == SH_DOCK || v->shell == SH_UPD) && y != v->y; v->x = x; v->y = y; if (slide) anim(v, from - y, 0, v->al, 1, 260); } v->placed = true; v_place(v); } }
static void draw_bg(struct output *o) {
	int w = o->o->width, h = o->o->height, ew, eh; if (w <= 0) return; struct cbuf *b = cbuf_new(w, h); cairo_t *c = cairo_create(b->s); cairo_set_source_rgb(c, .05, .043, .04); cairo_paint(c);
	cairo_surface_t *i = cairo_image_surface_create_from_png(S.wallpaper ? S.wallpaper : "/usr/share/tigercore/wallpaper.png");
	if (cairo_surface_status(i) == CAIRO_STATUS_SUCCESS) { double iw = cairo_image_surface_get_width(i), ih = cairo_image_surface_get_height(i), f = fmax(w / iw, h / ih); cairo_translate(c, (w - iw * f) / 2, (h - ih * f) / 2); cairo_scale(c, f, f); cairo_set_source_surface(c, i, 0, 0); cairo_paint(c); }
	cairo_surface_destroy(i); cairo_destroy(c); cairo_surface_flush(b->s);
	{ int bw = w / 4, bh = h / 4; if (o->blur) cairo_surface_destroy(o->blur); o->blur = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, bw, bh); c = cairo_create(o->blur); cairo_scale(c, (double)bw / w, (double)bh / h); cairo_set_source_surface(c, b->s, 0, 0); cairo_pattern_set_filter(cairo_get_source(c), CAIRO_FILTER_GOOD); cairo_paint(c); cairo_destroy(c); cairo_surface_flush(o->blur);
		if (o->soft) cairo_surface_destroy(o->soft); o->soft = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, bw, bh); c = cairo_create(o->soft); cairo_set_source_surface(c, o->blur, 0, 0); cairo_paint(c); cairo_destroy(c); cairo_surface_flush(o->soft); blur8(cairo_image_surface_get_data(o->soft), bw, bh, cairo_image_surface_get_stride(o->soft), 4, 1); cairo_surface_mark_dirty(o->soft);
		blur8(cairo_image_surface_get_data(o->blur), bw, bh, cairo_image_surface_get_stride(o->blur), 4, 4); cairo_surface_mark_dirty(o->blur); S.wall_gen++; }
	wlr_scene_buffer_set_buffer(o->bg, &b->base); wlr_output_effective_resolution(o->o, &ew, &eh); wlr_scene_buffer_set_dest_size(o->bg, ew, eh); wlr_buffer_drop(&b->base); }
/* start and end screen: same picture as the boot film (mark and name on dark ground), so that the eye sees one long picture */
static struct wlr_scene_tree *spl; static double spl_a; static int spl_dir; static struct wl_event_source *spl_t; static uint32_t spl_0; static bool spl_done;
static struct wlr_scene_buffer *gold_b[8]; static int gold_n; static struct wl_event_source *gold_t; static uint32_t gold_0;
static bool gold(void) { static int g = -1; if (g < 0) g = getenv("TIGER_GOLD") && !S.greeter; return g; }
static void gold_frame(void) { static cairo_surface_t *pic[2]; if (!pic[0]) { pic[0] = cairo_image_surface_create_from_png("/usr/share/plymouth/themes/tigercore/mark.png"); pic[1] = cairo_image_surface_create_from_png("/usr/share/plymouth/themes/tigercore/word.png"); }
	int W = 760, H = 340; double t = (now() - gold_0) / 1000.0, ph = fmod(t, 1.9) / 1.15 * 1.7 - .35; struct cbuf *b = cbuf_new(W, H); cairo_t *c = cairo_create(b->s); cairo_pattern_t *g = cairo_pattern_create_radial(W / 2, 100, 10, W / 2, 100, 210); double k = .20 + .06 * sin(t * 3); cairo_pattern_add_color_stop_rgba(g, 0, 1, .74, .24, k); cairo_pattern_add_color_stop_rgba(g, 1, 1, .6, .1, 0); cairo_set_source(c, g); cairo_paint(c); cairo_pattern_destroy(g);
	for (int i = 0; i < 2; i++) { if (cairo_surface_status(pic[i]) != CAIRO_STATUS_SUCCESS) continue; int iw = cairo_image_surface_get_width(pic[i]); double x = i ? W / 2 - iw / 2 : W / 2 - 100, y = i ? 220 : 0; g = cairo_pattern_create_linear(0, 0, W, H * .55); cairo_pattern_add_color_stop_rgb(g, 0, .86, .62, .17); cairo_pattern_add_color_stop_rgb(g, 1, .93, .72, .28); for (int q = -1; q <= 1; q++) { double o = ph + q * .09; if (o > 0 && o < 1) cairo_pattern_add_color_stop_rgb(g, o, q ? .93 : 1, q ? .70 : .97, q ? .26 : .80); } cairo_set_source(c, g); cairo_mask_surface(c, pic[i], x, y); cairo_pattern_destroy(g); }
	cairo_destroy(c); cairo_surface_flush(b->s); for (int i = 0; i < gold_n; i++) if (gold_b[i]) wlr_scene_buffer_set_buffer(gold_b[i], &b->base); wlr_buffer_drop(&b->base); }
static int gold_tick(void *d) { if (!spl || !gold_n) return 0; gold_frame(); wl_event_source_timer_update(gold_t, 33); return 0; }
static void spl_alpha(struct wlr_scene_buffer *b, int x, int y, void *d) { wlr_scene_buffer_set_opacity(b, spl_a); }
static void spl_draw(void) {
	if (spl) { wlr_scene_node_destroy(&spl->node); spl = NULL; } gold_n = 0; struct output *o; int n = 0; wl_list_for_each(o, &S.outputs, link) if (o->o->width > 0) n++; if (!n) return; spl = wlr_scene_tree_create(&S.scene->tree);
	wl_list_for_each(o, &S.outputs, link) { int w = o->o->width, h = o->o->height, ew, eh; if (w <= 0) continue; struct cbuf *b = cbuf_new(w, h); cairo_t *c = cairo_create(b->s); cairo_set_source_rgb(c, .051, .043, .039); cairo_paint(c);
		const char *f[2] = {"/usr/share/plymouth/themes/tigercore/mark.png", "/usr/share/plymouth/themes/tigercore/word.png"}; for (int i = 0; i < 2 && !gold(); i++) { cairo_surface_t *s = cairo_image_surface_create_from_png(f[i]); if (cairo_surface_status(s) == CAIRO_STATUS_SUCCESS) { int iw = cairo_image_surface_get_width(s); cairo_set_source_surface(c, s, i ? w / 2 - iw / 2 : w / 2 - 100, i ? h / 2 + 30 : h / 2 - 190); cairo_paint(c); } cairo_surface_destroy(s); }
		cairo_destroy(c); cairo_surface_flush(b->s); struct wlr_box p; wlr_output_layout_get_box(S.layout, o->o, &p); struct wlr_scene_buffer *q = wlr_scene_buffer_create(spl, &b->base); q->point_accepts_input = no_input; wlr_output_effective_resolution(o->o, &ew, &eh); wlr_scene_buffer_set_dest_size(q, ew, eh); wlr_scene_node_set_position(&q->node, p.x, p.y); wlr_buffer_drop(&b->base); if (gold() && gold_n < 8) { q = gold_b[gold_n++] = wlr_scene_buffer_create(spl, NULL); q->point_accepts_input = no_input; wlr_scene_node_set_position(&q->node, p.x + ew / 2 - 380, p.y + eh / 2 - 190); } }
	if (gold()) { if (!gold_0) gold_0 = now(); gold_frame(); if (!gold_t) gold_t = wl_event_loop_add_timer(S.loop, gold_tick, NULL); wl_event_source_timer_update(gold_t, 33); }
	wlr_scene_node_raise_to_top(&spl->node); wlr_scene_node_for_each_buffer(&spl->node, spl_alpha, NULL); }
static int spl_tick(void *d) { double f = (now() - spl_0) / (spl_dir > 0 ? 220.0 : 480.0); if (f > 1) f = 1; if (f < 0) f = 0; spl_a = spl_dir > 0 ? f : 1 - f; if (spl) wlr_scene_node_for_each_buffer(&spl->node, spl_alpha, NULL); if (f < 1) wl_event_source_timer_update(spl_t, 16); else if (spl_dir < 0 && spl) { gold_n = 0; wlr_scene_node_destroy(&spl->node); spl = NULL; } return 0; }
static void spl_go(int dir, int wait) { if (dir < 0 && spl_done) return; if (dir < 0) spl_done = true; else { spl_a = 0; spl_draw(); } spl_dir = dir; spl_0 = now() + wait; if (!spl_t) spl_t = wl_event_loop_add_timer(S.loop, spl_tick, NULL); wl_event_source_timer_update(spl_t, wait > 0 ? wait : 1); }
static void place_bgs(void) { struct output *o; wl_list_for_each(o, &S.outputs, link) { struct wlr_box b; wlr_output_layout_get_box(S.layout, o->o, &b); wlr_scene_node_set_position(&o->bg->node, b.x, b.y); } }

/* ---------- views ---------- */
static int shell_kind(struct view *v) {
	if (v->kind != K_XDG || strcmp(v_app(v), "tiger-shell")) return SH_NONE; char t[80]; snprintf(t, sizeof t, "%s", v_title(v)); char *at = strchr(t, '@'); v->scr[0] = 0; if (at) { *at = 0; snprintf(v->scr, sizeof v->scr, "%s", at + 1); } // "tiger:dock@DP-1": for that screen
	if (!strcmp(t, "tiger:bar")) return SH_BAR; if (!strcmp(t, "tiger:dock")) return SH_DOCK; if (!strcmp(t, "tiger:menu")) return SH_MENU; if (!strcmp(t, "tiger:quick")) return SH_QUICK; if (!strcmp(t, "tiger:toast")) return SH_TOAST; if (!strcmp(t, "tiger:full")) return SH_FULL; if (!strcmp(t, "tiger:widget")) return SH_WIDGET; if (!strcmp(t, "tiger:update")) return SH_UPD; if (!strcmp(t, "tiger:desk")) return SH_DESK; return SH_NONE; }
static void v_first_place(struct view *v) {
	struct wlr_box b = usable(screen_at(S.cur->x, S.cur->y)); int t = th(v), n = 0; struct view *o; wl_list_for_each(o, &S.views, link) if (o != v && normal(o) && !o->minimized) n++;
	if (v->w > b.width || v->h + t > b.height) { int nw = v->w > b.width ? b.width - 40 : v->w, nh = v->h + t > b.height ? b.height - t - 20 : v->h; v_resize(v, b.x + (b.width - nw) / 2, b.y + t + 8, nw, nh); return; }
	int off = (n % 6) * 28, space = b.height; v->x = b.x + (b.width - v->w) / 2 + off; v->y = b.y + t + (space - v->h - t) / 2 + off;
	if (v->x + v->w > b.x + b.width) v->x = b.x + b.width - v->w; if (v->y + v->h > b.y + space) v->y = b.y + space - v->h; if (v->x < b.x) v->x = b.x; if (v->y < b.y + t) v->y = b.y + t;
	if (v->kind == K_X11) wlr_xwayland_surface_configure(v->x11, v->x, v->y, v->w, v->h); }
static void sync_size(struct view *v) { struct wlr_box g; if (v->kind == K_XDG) { wlr_xdg_surface_get_geometry(v->top->base, &g); v->w = g.width; v->h = g.height; } else { v->w = v->x11->width; v->h = v->x11->height; } }
static void fly_in(void *d) { struct view *v; wl_list_for_each(v, &S.views, link) if (v->id == (int)(intptr_t)d && v->mapped) { if (v->minimized || !ghost_make(v, G_OPEN)) { v->al = 1; alpha(v); } return; } } // one step later: only now the picture of the window is in the scene
static void on_map(struct wl_listener *l, void *d) {
	struct view *v = wl_container_of(l, v, map); v->mapped = true; v->shell = shell_kind(v);
	if (v->kind == K_X11) { v->content = wlr_scene_subsurface_tree_create(v->tree, v->x11->surface); v->content->node.data = v; v->x = v->x11->x; v->y = v->x11->y; v->ssd = !v->x11->override_redirect && !(v->x11->decorations & (WLR_XWAYLAND_SURFACE_DECORATIONS_NO_TITLE | WLR_XWAYLAND_SURFACE_DECORATIONS_NO_BORDER)); }
	sync_size(v); wlr_scene_node_set_enabled(&v->tree->node, true);
	if (v->kind == K_X11 && v->x11->override_redirect) { wlr_scene_node_reparent(&v->tree->node, S.layer[L_OVER]); v_place(v); if (wlr_xwayland_or_surface_wants_focus(v->x11)) wlr_seat_keyboard_notify_enter(S.seat, v->x11->surface, NULL, 0, NULL); return; }
	if (v->shell == SH_DOCK) spl_go(-1, gold() && gold_0 && now() - gold_0 < 1500 ? 1700 - (int)(now() - gold_0) : 250);
	if (v->shell) { v->ssd = false; wlr_scene_node_reparent(&v->tree->node, S.layer[v->shell == SH_WIDGET || v->shell == SH_DESK ? L_BG : v->shell == SH_BAR || v->shell == SH_DOCK || v->shell == SH_UPD ? L_PANEL : L_OVER]); arrange();
		if (v->shell == SH_BAR) anim(v, -BAR_H, 0, 1, 1, 420); else if (v->shell == SH_DOCK || v->shell == SH_UPD) anim(v, 120, 0, 1, 1, 620); else if (v->shell == SH_WIDGET || v->shell == SH_DESK) anim(v, v->shell == SH_DESK ? 0 : 24, 0, 0, 1, 700); else if (v->shell != SH_FULL) anim(v, v->shell == SH_TOAST ? -50 : -34, 0, 0, 1, 230); if (v->shell == SH_MENU || v->shell == SH_QUICK || v->shell == SH_FULL) focus_view(v); return; }
	if (S.greeter) { v->ssd = false; set_full(v, true); focus_view(v); spl_go(-1, 350); return; }
	if (v->kind == K_XDG) kd_check(v->top->base->surface);
	v_first_place(v); v_place(v);
	bool full = v->kind == K_XDG ? v->top->requested.fullscreen : v->x11->fullscreen, max = v->kind == K_XDG ? v->top->requested.maximized : v->x11->maximized_horz;
	if (full) set_full(v, true); else if (max) set_max(v, true); focus_view(v); if (!v->fullscreen) { v->ix = from_t && now() - from_t < 15000 ? from_x : 0; from_t = 0; if (!v->maximized && !anim_off && !S.greeter) { v->al = 0; alpha(v); wl_event_loop_add_idle(S.loop, fly_in, (void *)(intptr_t)v->id); } else anim(v, 70, 0, 0, 1, 280); } arrange(); tell("changed"); if (!S.act) motion(now()); }
static void on_unmap(struct wl_listener *l, void *d) {
	struct view *v = wl_container_of(l, v, unmap); if (!normal(v) || !ghost_go(v)) { ghost_drop(v); if (normal(v)) ghost_make(v, G_CLOSE); } v->mapped = v->placed = v->an = v->leaving = false; v->oy = 0; v->al = 1; if (S.grab == v) { S.grab = NULL; S.act = ACT_NONE; } if (S.hover == v) S.hover = NULL; if (S.press_view == v) S.press_view = NULL; if (S.last_view == v) S.last_view = NULL; if (S.cycle == v) S.cycle = NULL;
	wlr_scene_node_set_enabled(&v->tree->node, false); if (v->kind == K_X11) v->content = NULL;
	if (S.focus == v) { S.focus = NULL; struct view *n = next_view(); if (n) focus_view(n); else wlr_seat_keyboard_notify_clear_focus(S.seat); }
	v->fullscreen = v->maximized = v->minimized = v->snapped = false; arrange(); tell("changed"); if (!S.act) { wlr_cursor_set_xcursor(S.cur, S.xcm, "default"); motion(now()); } }
static void on_commit(struct wl_listener *l, void *d) {
	struct view *v = wl_container_of(l, v, commit); v->pics++;
	if (v->kind == K_XDG && v->top->base->initial_commit) { wlr_xdg_toplevel_set_wm_capabilities(v->top, WLR_XDG_TOPLEVEL_WM_CAPABILITIES_MAXIMIZE | WLR_XDG_TOPLEVEL_WM_CAPABILITIES_MINIMIZE | WLR_XDG_TOPLEVEL_WM_CAPABILITIES_FULLSCREEN); struct wlr_box p = primary(); if (S.greeter) wlr_xdg_toplevel_set_size(v->top, p.width, p.height); else wlr_xdg_toplevel_set_size(v->top, 0, 0); return; }
	if (!v->mapped || v->kind != K_XDG) return; if (v->al < 1) alpha(v); int ow = v->w, oh = v->h; sync_size(v); if (ow == v->w && oh == v->h) return;
	if (S.act == ACT_RESIZE && S.grab == v) { if (S.edges & WLR_EDGE_LEFT) v->x = S.gbox.x + S.gbox.width - v->w; if (S.edges & WLR_EDGE_TOP) v->y = S.gbox.y + S.gbox.height - v->h; }
	v_place(v); if (v->shell) arrange(); }
static void on_title(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, set_title); if (v->mapped) { draw_title(v); tell("changed"); } }
static void begin(struct view *v, int act, uint32_t edges) {
	if (v->shell || v->fullscreen || S.greeter) return; S.grab = v; S.act = act; S.edges = edges; S.gx = S.cur->x; S.gy = S.cur->y; S.gbox = (struct wlr_box){v->x, v->y, v->w, v->h}; S.moved = false; wlr_seat_pointer_notify_clear_focus(S.seat);
	if (act == ACT_RESIZE) { v->maximized = v->snapped = false; if (v->kind == K_XDG) wlr_xdg_toplevel_set_resizing(v->top, true); } }
static void on_req_move(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, req_move); if (S.seat->pointer_state.button_count) begin(v, ACT_MOVE, 0); }
static void on_req_resize(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, req_resize); uint32_t e = v->kind == K_XDG ? ((struct wlr_xdg_toplevel_resize_event *)d)->edges : ((struct wlr_xwayland_resize_event *)d)->edges; if (S.seat->pointer_state.button_count) begin(v, ACT_RESIZE, e); }
static void on_req_max(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, req_max); if (v->mapped) set_max(v, !v->maximized); if (v->kind == K_XDG && v->top->base->initialized) wlr_xdg_surface_schedule_configure(v->top->base); }
static void on_req_full(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, req_full); if (v->mapped) set_full(v, v->kind == K_XDG ? v->top->requested.fullscreen : v->x11->fullscreen); if (v->kind == K_XDG && v->top->base->initialized) wlr_xdg_surface_schedule_configure(v->top->base); }
static void on_req_min(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, req_min); if (v->mapped) set_min(v, v->kind == K_XDG ? true : ((struct wlr_xwayland_minimize_event *)d)->minimize); }
static void on_destroy(struct wl_listener *l, void *d) {
	struct view *v = wl_container_of(l, v, destroy); ghost_drop(v);
	if (v->kind == K_XDG) { wl_list_remove(&v->map.link); wl_list_remove(&v->unmap.link); wl_list_remove(&v->commit.link); } else { wl_list_remove(&v->assoc.link); wl_list_remove(&v->dissoc.link); wl_list_remove(&v->req_conf.link); wl_list_remove(&v->req_act.link); wl_list_remove(&v->set_or.link); }
	wl_list_remove(&v->destroy.link); wl_list_remove(&v->req_move.link); wl_list_remove(&v->req_resize.link); wl_list_remove(&v->req_max.link); wl_list_remove(&v->req_full.link); wl_list_remove(&v->req_min.link); wl_list_remove(&v->set_title.link);
	wl_list_remove(&v->link); wlr_scene_node_destroy(&v->tree->node); free(v->drawn_title); free(v); }
#define ON(sig, field, fn) do { v->field.notify = fn; wl_signal_add(&(sig), &v->field); } while (0)
static struct view *v_new(int kind) {
	struct view *v = calloc(1, sizeof *v); v->kind = kind; v->id = ++S.next_id; v->al = 1; v->tree = wlr_scene_tree_create(S.layer[L_WIN]); v->tree->node.data = v; wlr_scene_node_set_enabled(&v->tree->node, false);
	v->title = wlr_scene_buffer_create(v->tree, NULL); float c[4] = {0, 0, 0, 1}; for (int i = 0; i < 3; i++) v->line[i] = wlr_scene_rect_create(v->tree, 1, 1, c); wl_list_insert(&S.views, &v->link); return v; }
static void new_toplevel(struct wl_listener *l, void *d) {
	struct wlr_xdg_toplevel *t = d; struct view *v = v_new(K_XDG); v->top = t; v->content = wlr_scene_xdg_surface_create(v->tree, t->base); t->base->data = v->content; v->content->node.data = v;
	ON(t->base->surface->events.map, map, on_map); ON(t->base->surface->events.unmap, unmap, on_unmap); ON(t->base->surface->events.commit, commit, on_commit); ON(t->events.destroy, destroy, on_destroy); ON(t->events.request_move, req_move, on_req_move); ON(t->events.request_resize, req_resize, on_req_resize);
	ON(t->events.request_maximize, req_max, on_req_max); ON(t->events.request_fullscreen, req_full, on_req_full); ON(t->events.request_minimize, req_min, on_req_min); ON(t->events.set_title, set_title, on_title); }
/* X11 programs */
static void x_conf(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, req_conf); struct wlr_xwayland_surface_configure_event *e = d;
	if (!v->mapped || v->x11->override_redirect) { wlr_xwayland_surface_configure(v->x11, e->x, e->y, e->width, e->height); if (v->mapped) { v->x = e->x; v->y = e->y; v->w = e->width; v->h = e->height; v_place(v); } }
	else if (v->maximized || v->fullscreen || v->snapped) wlr_xwayland_surface_configure(v->x11, v->x, v->y, v->w, v->h); else v_resize(v, e->x, e->y < BAR_H + th(v) ? BAR_H + th(v) : e->y, e->width, e->height); }
static void x_act(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, req_act); if (normal(v)) focus_view(v); }
static void x_or(struct wl_listener *l, void *d) {}
static void x_commit(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, commit); v->pics++; if (v->mapped && (v->w != v->x11->width || v->h != v->x11->height)) { sync_size(v); v_place(v); } }
static void x_assoc(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, assoc); ON(v->x11->surface->events.map, map, on_map); ON(v->x11->surface->events.unmap, unmap, on_unmap); ON(v->x11->surface->events.commit, commit, x_commit); }
static void x_dissoc(struct wl_listener *l, void *d) { struct view *v = wl_container_of(l, v, dissoc); wl_list_remove(&v->map.link); wl_list_remove(&v->unmap.link); wl_list_remove(&v->commit.link); }
static void new_x11(struct wl_listener *l, void *d) {
	struct wlr_xwayland_surface *x = d; struct view *v = v_new(K_X11); v->x11 = x; x->data = v;
	ON(x->events.associate, assoc, x_assoc); ON(x->events.dissociate, dissoc, x_dissoc); ON(x->events.destroy, destroy, on_destroy); ON(x->events.request_configure, req_conf, x_conf); ON(x->events.request_activate, req_act, x_act); ON(x->events.set_override_redirect, set_or, x_or);
	ON(x->events.request_move, req_move, on_req_move); ON(x->events.request_resize, req_resize, on_req_resize); ON(x->events.request_maximize, req_max, on_req_max); ON(x->events.request_fullscreen, req_full, on_req_full); ON(x->events.request_minimize, req_min, on_req_min); ON(x->events.set_title, set_title, on_title); }
static void xready(struct wl_listener *l, void *d) { wlr_xwayland_set_seat(S.xw, S.seat); struct wlr_xcursor *c = wlr_xcursor_manager_get_xcursor(S.xcm, "default", 1); if (c) { struct wlr_xcursor_image *i = c->images[0]; wlr_xwayland_set_cursor(S.xw, i->buffer, i->width * 4, i->width, i->height, i->hotspot_x, i->hotspot_y); } }
/* popups (menus of programs) */
static void pop_commit(struct wl_listener *l, void *d) { struct popup *p = wl_container_of(l, p, commit); if (!p->p->base->initial_commit) return;
	struct wlr_scene_tree *t = p->p->base->data; int lx = 0, ly = 0; struct wlr_scene_node *n = t ? &t->node.parent->node : NULL; struct view *v = NULL; while (n && !v) { v = n->data; n = n->parent ? &n->parent->node : NULL; }
	if (v) { lx = v->x; ly = v->y; struct wlr_box g; if (v->kind == K_XDG) { wlr_xdg_surface_get_geometry(v->top->base, &g); lx -= g.x; ly -= g.y; } } struct wlr_box b = screen_at(lx + 5, ly + 5), r = {b.x - lx, b.y - ly, b.width, b.height}; wlr_xdg_popup_unconstrain_from_box(p->p, &r); wlr_xdg_surface_schedule_configure(p->p->base); }
static void pop_destroy(struct wl_listener *l, void *d) { struct popup *p = wl_container_of(l, p, destroy); wl_list_remove(&p->commit.link); wl_list_remove(&p->destroy.link); free(p); }
static void new_popup(struct wl_listener *l, void *d) { struct wlr_xdg_popup *x = d; struct wlr_xdg_surface *par = x->parent ? wlr_xdg_surface_try_from_wlr_surface(x->parent) : NULL; if (!par || !par->data) return;
	struct popup *p = calloc(1, sizeof *p); p->p = x; x->base->data = wlr_scene_xdg_surface_create(par->data, x->base); p->commit.notify = pop_commit; wl_signal_add(&x->base->surface->events.commit, &p->commit); p->destroy.notify = pop_destroy; wl_signal_add(&x->events.destroy, &p->destroy); }
/* decorations */
static struct view *view_of(struct wlr_surface *s) { struct view *v; wl_list_for_each(v, &S.views, link) if (v_surf(v) == s) return v; return NULL; }
static void deco_apply(struct deco *x) { struct view *v = view_of(x->d->toplevel->base->surface); if (x->d->toplevel->base->initialized) wlr_xdg_toplevel_decoration_v1_set_mode(x->d, WLR_XDG_TOPLEVEL_DECORATION_V1_MODE_SERVER_SIDE); if (v && !v->shell && !S.greeter) { bool was = v->ssd; v->ssd = true; if (!was && v->mapped) v_place(v); } }
static void deco_mode(struct wl_listener *l, void *d) { struct deco *x = wl_container_of(l, x, mode); deco_apply(x); }
static void deco_commit(struct wl_listener *l, void *d) { struct deco *x = wl_container_of(l, x, commit); if (x->d->toplevel->base->initial_commit) deco_apply(x); }
static void deco_destroy(struct wl_listener *l, void *d) { struct deco *x = wl_container_of(l, x, destroy); wl_list_remove(&x->mode.link); wl_list_remove(&x->destroy.link); wl_list_remove(&x->commit.link); free(x); }
static void new_deco(struct wl_listener *l, void *d) { struct deco *x = calloc(1, sizeof *x); x->d = d; x->mode.notify = deco_mode; wl_signal_add(&x->d->events.request_mode, &x->mode); x->destroy.notify = deco_destroy; wl_signal_add(&x->d->events.destroy, &x->destroy); x->commit.notify = deco_commit; wl_signal_add(&x->d->toplevel->base->surface->events.commit, &x->commit); deco_apply(x); }
struct kdeco { struct wl_list link; struct wlr_server_decoration *d; struct wl_listener mode, destroy; };
static void kd_apply(struct kdeco *k) { struct view *v = view_of(k->d->surface); if (v && !v->shell) { v->ssd = k->d->mode == WLR_SERVER_DECORATION_MANAGER_MODE_SERVER && !S.greeter; if (v->mapped) v_place(v); } }
static void kd_mode(struct wl_listener *l, void *d) { struct kdeco *k = wl_container_of(l, k, mode); kd_apply(k); }
static void kd_destroy(struct wl_listener *l, void *d) { struct kdeco *k = wl_container_of(l, k, destroy); wl_list_remove(&k->mode.link); wl_list_remove(&k->destroy.link); wl_list_remove(&k->link); free(k); }
static void new_kdeco(struct wl_listener *l, void *d) { struct kdeco *k = calloc(1, sizeof *k); k->d = d; k->mode.notify = kd_mode; wl_signal_add(&k->d->events.mode, &k->mode); k->destroy.notify = kd_destroy; wl_signal_add(&k->d->events.destroy, &k->destroy); wl_list_insert(&kdecos, &k->link); kd_apply(k); }

static void kd_check(struct wlr_surface *s) { struct kdeco *k; wl_list_for_each(k, &kdecos, link) if (k->d->surface == s) kd_apply(k); }

/* ---------- mouse ---------- */
static struct view *view_at(double x, double y, struct wlr_surface **s, double *sx, double *sy) {
	*s = NULL; struct wlr_scene_node *n = wlr_scene_node_at(&S.scene->tree.node, x, y, sx, sy); if (!n) return NULL;
	if (n->type == WLR_SCENE_NODE_BUFFER) { struct wlr_scene_surface *ss = wlr_scene_surface_try_from_buffer(wlr_scene_buffer_from_node(n)); if (ss) *s = ss->surface; }
	struct wlr_scene_tree *t = n->parent; while (t && !t->node.data) t = t->node.parent; return t ? t->node.data : NULL; }
static uint32_t edge_at(double x, double y, struct view **out) {
	struct view *v; wl_list_for_each(v, &S.views, link) { if (!normal(v) || v->minimized || v->maximized || v->fullscreen) continue; int l = v->x, t = v->y - th(v), r = v->x + v->w, b = v->y + v->h;
		if (x < l - EDGE || x > r + EDGE || y < t - EDGE || y > b + EDGE) continue; if (x >= l && x < r && y >= t + 3 && y < b) return 0; if (!v->ssd) return 0;
		uint32_t e = 0; if (x < l + 2) e |= WLR_EDGE_LEFT; else if (x >= r - 2) e |= WLR_EDGE_RIGHT; if (y < t + 3) e |= WLR_EDGE_TOP; else if (y >= b - 2) e |= WLR_EDGE_BOTTOM;
		if (e & (WLR_EDGE_TOP | WLR_EDGE_BOTTOM)) { if (x < l + 16) e |= WLR_EDGE_LEFT; else if (x > r - 16) e |= WLR_EDGE_RIGHT; } *out = v; return e; } return 0; }
static const char *edge_cursor(uint32_t e) { switch (e) { case WLR_EDGE_LEFT: case WLR_EDGE_RIGHT: return "ew-resize"; case WLR_EDGE_TOP: case WLR_EDGE_BOTTOM: return "ns-resize"; case WLR_EDGE_TOP | WLR_EDGE_LEFT: case WLR_EDGE_BOTTOM | WLR_EDGE_RIGHT: return "nwse-resize"; } return "nesw-resize"; }
static void set_hover(struct view *v, int h) { if (S.hover && S.hover != v && S.hover->hover) { S.hover->hover = 0; draw_title(S.hover); } S.hover = v; if (v && v->hover != h) { v->hover = h; draw_title(v); } }
static void motion(uint32_t t) {
	double x = S.cur->x, y = S.cur->y;
	if (S.act == ACT_MOVE) { struct view *v = S.grab; if (!S.moved && hypot(x - S.gx, y - S.gy) < 5) return;
		if (!S.moved && (v->maximized || v->snapped)) { double f = (x - v->x) / fmax(1, v->w); int w = v->saved.width > 0 ? v->saved.width : v->w; set_max(v, false); v->x = x - f * w; S.gbox.x = v->x; S.gbox.y = v->y = S.gy - 10 + th(v) / 2; S.gx = x; S.gy = y; S.gbox.y = y + th(v) / 2; }
		S.moved = true; v->x = S.gbox.x + (x - S.gx); v->y = S.gbox.y + (y - S.gy); if (v->y - th(v) < BAR_H) v->y = BAR_H + th(v); if (v->kind == K_X11) wlr_xwayland_surface_configure(v->x11, v->x, v->y, v->w, v->h); v_place(v); arrange(); mag_show(v); return; }
	if (S.act == ACT_RESIZE) { struct wlr_box b = S.gbox; int dx = x - S.gx, dy = y - S.gy; if (S.edges & WLR_EDGE_LEFT) { b.x += dx; b.width -= dx; } if (S.edges & WLR_EDGE_RIGHT) b.width += dx; if (S.edges & WLR_EDGE_TOP) { b.y += dy; b.height -= dy; } if (S.edges & WLR_EDGE_BOTTOM) b.height += dy;
		if (b.width < 200) b.width = 200; if (b.height < 100) b.height = 100; if (S.edges & WLR_EDGE_LEFT) b.x = S.gbox.x + S.gbox.width - b.width; if (S.edges & WLR_EDGE_TOP) b.y = S.gbox.y + S.gbox.height - b.height;
		int kx = S.grab->x, ky = S.grab->y; v_resize(S.grab, S.grab->kind == K_X11 ? b.x : kx, S.grab->kind == K_X11 ? b.y : ky, b.width, b.height); return; }
	double sx, sy; struct wlr_surface *s; struct view *v = view_at(x, y, &s, &sx, &sy), *ev = NULL; uint32_t e = 0; if (!v || !v->shell || v->shell == SH_DESK) e = edge_at(x, y, &ev);
	if (S.seat->pointer_state.button_count && S.seat->pointer_state.focused_surface) { // keep a drag inside the program that got the press
		struct wlr_surface *f = S.seat->pointer_state.focused_surface; if (f != s) { struct view *fv = view_of(wlr_surface_get_root_surface(f)); if (fv && fv->content) { int cx, cy; wlr_scene_node_coords(&fv->content->node, &cx, &cy); wlr_seat_pointer_notify_motion(S.seat, t, x - cx, y - cy); return; } } }
	if (e) { set_hover(ev, 0); wlr_cursor_set_xcursor(S.cur, S.xcm, edge_cursor(e)); wlr_seat_pointer_notify_clear_focus(S.seat); }
	else if (s) { set_hover(v, 0); wlr_seat_pointer_notify_enter(S.seat, s, sx, sy); wlr_seat_pointer_notify_motion(S.seat, t, sx, sy); }
	else { set_hover(v, v && v->ssd ? title_button(v, x - v->x + 1, y - (v->y - th(v))) : 0); wlr_cursor_set_xcursor(S.cur, S.xcm, "default"); wlr_seat_pointer_notify_clear_focus(S.seat); }
	check_constraint(); struct wlr_box p = screen_at(x, y); bool nl = y > p.y + p.height - DOCK_H - 10; if (nl || low) { low = nl; arrange(); } }
static void check_constraint(void) {
	struct wlr_surface *f = S.seat->pointer_state.focused_surface; struct wlr_pointer_constraint_v1 *c = f && S.focus && S.focus->mapped && wlr_surface_get_root_surface(f) == v_surf(S.focus) ? wlr_pointer_constraints_v1_constraint_for_surface(S.cons, f, S.seat) : NULL;
	if (c == S.active_con) return; if (S.active_con) { struct wlr_pointer_constraint_v1 *o = S.active_con; S.active_con = NULL; wlr_pointer_constraint_v1_send_deactivated(o); } S.active_con = c; if (c) wlr_pointer_constraint_v1_send_activated(c); }
struct con { struct wlr_pointer_constraint_v1 *c; struct wl_listener destroy; };
static void con_destroy(struct wl_listener *l, void *d) { struct con *c = wl_container_of(l, c, destroy); if (S.active_con == c->c) S.active_con = NULL; wl_list_remove(&c->destroy.link); free(c); }
static void new_con(struct wl_listener *l, void *d) { struct con *c = calloc(1, sizeof *c); c->c = d; c->destroy.notify = con_destroy; wl_signal_add(&c->c->events.destroy, &c->destroy); check_constraint(); }
static void c_motion(struct wl_listener *l, void *d) { struct wlr_pointer_motion_event *e = d; wlr_relative_pointer_manager_v1_send_relative_motion(S.rel, S.seat, (uint64_t)e->time_msec * 1000, e->delta_x, e->delta_y, e->unaccel_dx, e->unaccel_dy); if (S.active_con && S.active_con->type == WLR_POINTER_CONSTRAINT_V1_LOCKED) return; double k = m_speed > 100 ? 1 + (m_speed - 100) / 50.0 : 1; wlr_cursor_move(S.cur, &e->pointer->base, e->delta_x * k, e->delta_y * k); motion(e->time_msec); }
static void c_abs(struct wl_listener *l, void *d) { struct wlr_pointer_motion_absolute_event *e = d; double lx, ly; wlr_cursor_absolute_to_layout_coords(S.cur, &e->pointer->base, e->x, e->y, &lx, &ly); double dx = lx - S.cur->x, dy = ly - S.cur->y; wlr_relative_pointer_manager_v1_send_relative_motion(S.rel, S.seat, (uint64_t)e->time_msec * 1000, dx, dy, dx, dy); if (S.active_con && S.active_con->type == WLR_POINTER_CONSTRAINT_V1_LOCKED) return; if (!m_speed) { wlr_cursor_warp_absolute(S.cur, &e->pointer->base, e->x, e->y); motion(e->time_msec); return; }
	// virtual machines report places instead of steps: turn them into steps, so that the speed counts there as well; the screen edges always stay reachable
	if (isnan(lx) || isnan(ly)) return; static double ox = -1, oy; double k = m_speed < 0 ? 1 + m_speed / 130.0 : 1 + m_speed / 60.0, nx = S.cur->x + (lx - ox) * k, ny = S.cur->y + (ly - oy) * k; if (ox < 0) { nx = lx; ny = ly; } ox = lx; oy = ly; if (e->x <= .002 || e->x >= .998) nx = lx; if (e->y <= .002 || e->y >= .998) ny = ly;
	wlr_cursor_warp_closest(S.cur, &e->pointer->base, nx, ny); motion(e->time_msec); }
static void end_grab(void) { struct view *v = S.grab; int a = S.act; S.act = ACT_NONE; S.grab = NULL; if (!v) return; if (a == ACT_RESIZE && v->kind == K_XDG) wlr_xdg_toplevel_set_resizing(v->top, false);
	if (a == ACT_MOVE && S.moved) { int x, y; if (magnet(&x, &y)) { if (x) snap(v, x, y); else set_max(v, true); } } mag_show(NULL); arrange(); }
static void button(uint32_t t, uint32_t btn, bool press) {
	S.super_only = false; double sx, sy; struct wlr_surface *s;
	if (!press) { if (S.act) { end_grab(); motion(t); } if (S.press_btn) { struct view *v = view_at(S.cur->x, S.cur->y, &s, &sx, &sy); int b = S.press_btn; S.press_btn = 0; if (v && v == S.press_view && !s && title_button(v, S.cur->x - v->x + 1, S.cur->y - (v->y - th(v))) == b) { if (b == 1) v_close(v); else if (b == 2) set_max(v, !v->maximized); else set_min(v, true); } } wlr_seat_pointer_notify_button(S.seat, t, btn, WL_POINTER_BUTTON_STATE_RELEASED); return; }
	struct view *v = view_at(S.cur->x, S.cur->y, &s, &sx, &sy), *ev = NULL; uint32_t e = !v || !v->shell || v->shell == SH_DESK ? edge_at(S.cur->x, S.cur->y, &ev) : 0; struct wlr_keyboard *k = wlr_seat_get_keyboard(S.seat); uint32_t m = k ? wlr_keyboard_get_modifiers(k) : 0;
	if (!v || (v->shell != SH_MENU && v->shell != SH_QUICK)) tell(v && (v->shell == SH_BAR) ? "click bar" : "click");
	if (e && btn == BTN_LEFT) { focus_view(ev); begin(ev, ACT_RESIZE, e); return; }
	if (v && normal(v)) { focus_view(v); if (m & WLR_MODIFIER_LOGO) { if (btn == BTN_LEFT) { begin(v, ACT_MOVE, 0); return; } if (btn == BTN_RIGHT) { begin(v, ACT_RESIZE, (S.cur->x < v->x + v->w / 2 ? WLR_EDGE_LEFT : WLR_EDGE_RIGHT) | (S.cur->y < v->y + v->h / 2 ? WLR_EDGE_TOP : WLR_EDGE_BOTTOM)); return; } }
		if (!s && btn == BTN_LEFT && v->ssd) { int b = title_button(v, S.cur->x - v->x + 1, S.cur->y - (v->y - th(v))); if (b) { S.press_btn = b; S.press_view = v; return; } if (S.last_view == v && t - S.last_click < 400) { S.last_view = NULL; set_max(v, !v->maximized); return; } S.last_view = v; S.last_click = t; begin(v, ACT_MOVE, 0); return; } }
	else if (v && v->shell) focus_view(v);
	if (s) wlr_seat_pointer_notify_button(S.seat, t, btn, WL_POINTER_BUTTON_STATE_PRESSED); }
static void c_button(struct wl_listener *l, void *d) { struct wlr_pointer_button_event *e = d; button(e->time_msec, e->button, e->state == WL_POINTER_BUTTON_STATE_PRESSED); }
static void c_axis(struct wl_listener *l, void *d) { struct wlr_pointer_axis_event *e = d; wlr_seat_pointer_notify_axis(S.seat, e->time_msec, e->orientation, e->delta, e->delta_discrete, e->source, e->relative_direction); }
static void c_frame(struct wl_listener *l, void *d) { wlr_seat_pointer_notify_frame(S.seat); }
static void req_cursor(struct wl_listener *l, void *d) { struct wlr_seat_pointer_request_set_cursor_event *e = d; if (S.act == ACT_NONE && S.seat->pointer_state.focused_client == e->seat_client) wlr_cursor_set_surface(S.cur, e->surface, e->hotspot_x, e->hotspot_y); }
static void req_shape(struct wl_listener *l, void *d) { struct wlr_cursor_shape_manager_v1_request_set_shape_event *e = d; if (S.act == ACT_NONE && S.seat->pointer_state.focused_client == e->seat_client) wlr_cursor_set_xcursor(S.cur, S.xcm, wlr_cursor_shape_v1_name(e->shape)); }

/* ---------- keyboard ---------- */
static void cycle(int dir) {
	struct view *a[64], *v; int n = 0, at = 0; wl_list_for_each(v, &S.views, link) if (normal(v) && n < 64) { if (v == (S.cycling ? S.cycle : S.focus)) at = n; a[n++] = v; } if (!n) return; S.cycling = true; S.cycle = a[((at + dir) % n + n) % n]; if (S.cycle->minimized) set_min(S.cycle, false); focus_view(S.cycle); }
static bool shortcut(xkb_keysym_t k, uint32_t m) {
	if (k >= XKB_KEY_XF86Switch_VT_1 && k <= XKB_KEY_XF86Switch_VT_12) { if (S.session) wlr_session_change_vt(S.session, k - XKB_KEY_XF86Switch_VT_1 + 1); return true; }
	if (S.greeter) return false; struct view *f = S.focus && normal(S.focus) ? S.focus : NULL;
	if (m & WLR_MODIFIER_ALT) { if (k == XKB_KEY_Tab) { cycle(1); return true; } if (k == XKB_KEY_ISO_Left_Tab) { cycle(-1); return true; } if (k == XKB_KEY_F4) { if (f) v_close(f); return true; } }
	if ((m & WLR_MODIFIER_CTRL) && (m & WLR_MODIFIER_SHIFT) && k == XKB_KEY_Escape) { spawn("tiger-center"); return true; }
	if (m & WLR_MODIFIER_LOGO) switch (k) { case XKB_KEY_Up: if (f) { if (f->snapped && f->qy > -1) snap(f, f->qx, f->qy - 1); else set_max(f, true); } return true; case XKB_KEY_Down: if (f) { if (f->snapped && f->qy < 1) snap(f, f->qx, f->qy + 1); else if (f->maximized || f->snapped) set_max(f, false); else set_min(f, true); } return true; case XKB_KEY_Left: if (f) snap(f, -1, f->snapped ? f->qy : 0); return true; case XKB_KEY_Right: if (f) snap(f, 1, f->snapped ? f->qy : 0); return true;
		case XKB_KEY_e: spawn("tiger-files"); return true; case XKB_KEY_space: tell("menu"); return true; case XKB_KEY_g: tell("hud"); return true; case XKB_KEY_v: tell("clips"); return true; case XKB_KEY_period: tell("emoji"); return true; case XKB_KEY_t: spawn("tiger-terminal"); return true; case XKB_KEY_i: spawn("tiger-settings"); return true; case XKB_KEY_d: { struct view *v; bool any = false; wl_list_for_each(v, &S.views, link) if (normal(v) && !v->minimized) any = true; wl_list_for_each(v, &S.views, link) if (normal(v)) { if (v->minimized != any) show(v, !any); v->minimized = any; } focus_view(NULL); if (!any) focus_view(next_view()); arrange(); tell("changed"); return true; } }
	if (k == XKB_KEY_F11 && f && !strncmp(v_app(f), "tiger-", 6)) { set_full(f, !f->fullscreen); return true; }
	switch (k) { case XKB_KEY_Print: spawn("tiger-shot --save"); return true; case XKB_KEY_XF86AudioRaiseVolume: spawn("wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+"); tell("volume"); return true; case XKB_KEY_XF86AudioLowerVolume: spawn("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"); tell("volume"); return true; case XKB_KEY_XF86AudioMute: spawn("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"); tell("volume"); return true; case XKB_KEY_XF86MonBrightnessUp: spawn("tiger-licht +8"); return true; case XKB_KEY_XF86MonBrightnessDown: spawn("tiger-licht -8"); return true; }
	return false; }
static void k_mods(struct wl_listener *l, void *d) { struct keyboard *k = wl_container_of(l, k, mods); wlr_seat_set_keyboard(S.seat, k->k); wlr_seat_keyboard_notify_modifiers(S.seat, &k->k->modifiers); if (S.cycling && !(wlr_keyboard_get_modifiers(k->k) & WLR_MODIFIER_ALT)) { S.cycling = false; struct view *v = S.focus; if (v) { wl_list_remove(&v->link); wl_list_insert(&S.views, &v->link); } } }
static void k_key(struct wl_listener *l, void *d) {
	struct keyboard *k = wl_container_of(l, k, key); struct wlr_keyboard_key_event *e = d; const xkb_keysym_t *syms; int n = xkb_state_key_get_syms(k->k->xkb_state, e->keycode + 8, &syms); uint32_t m = wlr_keyboard_get_modifiers(k->k); bool done = false; wlr_seat_set_keyboard(S.seat, k->k);
	if (e->state == WL_KEYBOARD_KEY_STATE_PRESSED) { bool sup = false; for (int i = 0; i < n; i++) { if (syms[i] == XKB_KEY_Super_L || syms[i] == XKB_KEY_Super_R) sup = true; done |= shortcut(syms[i], m); } S.super_only = sup; }
	else { for (int i = 0; i < n; i++) if ((syms[i] == XKB_KEY_Super_L || syms[i] == XKB_KEY_Super_R) && S.super_only && !S.greeter) tell("menu"); S.super_only = false; }
	if (!done) wlr_seat_keyboard_notify_key(S.seat, e->time_msec, e->keycode, e->state); }
static void k_destroy(struct wl_listener *l, void *d) { struct keyboard *k = wl_container_of(l, k, destroy); wl_list_remove(&k->mods.link); wl_list_remove(&k->key.link); wl_list_remove(&k->destroy.link); free(k); }
struct dev { struct wl_list link; struct wlr_input_device *d; struct wl_listener destroy; }; static struct wl_list devs; static char kbd_layout[24];
static void numlock(struct wlr_keyboard *k) { // the number block types numbers from the start, otherwise a PIN typed there never arrives
	if (!k->keymap) return; xkb_mod_index_t i = xkb_keymap_mod_get_index(k->keymap, XKB_MOD_NAME_NUM); if (i != XKB_MOD_INVALID) wlr_keyboard_notify_modifiers(k, k->modifiers.depressed, k->modifiers.latched, k->modifiers.locked | (1u << i), k->modifiers.group); }
static void dev_apply(struct wlr_input_device *d) {
	if (d->type == WLR_INPUT_DEVICE_POINTER && wlr_input_device_is_libinput(d)) { struct libinput_device *li = wlr_libinput_get_device_handle(d); if (libinput_device_config_accel_is_available(li)) libinput_device_config_accel_set_speed(li, (m_speed > 100 ? 100 : m_speed) / 100.0); if (libinput_device_config_left_handed_is_available(li)) libinput_device_config_left_handed_set(li, m_left);
		if (libinput_device_config_scroll_has_natural_scroll(li)) libinput_device_config_scroll_set_natural_scroll_enabled(li, m_nat || libinput_device_config_tap_get_finger_count(li) > 0); }
	if (d->type == WLR_INPUT_DEVICE_KEYBOARD && kbd_layout[0]) { struct xkb_context *x = xkb_context_new(XKB_CONTEXT_NO_FLAGS); struct xkb_rule_names n = {.layout = kbd_layout}; struct xkb_keymap *m = xkb_keymap_new_from_names(x, &n, XKB_KEYMAP_COMPILE_NO_FLAGS); if (m) { wlr_keyboard_set_keymap(wlr_keyboard_from_input_device(d), m); numlock(wlr_keyboard_from_input_device(d)); } xkb_keymap_unref(m); xkb_context_unref(x); } }
static void devs_apply(void) { struct dev *v; wl_list_for_each(v, &devs, link) dev_apply(v->d); }
static void dev_destroy(struct wl_listener *l, void *d) { struct dev *v = wl_container_of(l, v, destroy); wl_list_remove(&v->link); wl_list_remove(&v->destroy.link); free(v); }
static void new_input(struct wl_listener *l, void *d) {
	struct wlr_input_device *dev = d; static bool ptr;
	if (dev->type == WLR_INPUT_DEVICE_KEYBOARD) { struct keyboard *k = calloc(1, sizeof *k); k->k = wlr_keyboard_from_input_device(dev); struct xkb_context *x = xkb_context_new(XKB_CONTEXT_NO_FLAGS); struct xkb_keymap *m = xkb_keymap_new_from_names(x, NULL, XKB_KEYMAP_COMPILE_NO_FLAGS);
		if (m) wlr_keyboard_set_keymap(k->k, m); xkb_keymap_unref(m); xkb_context_unref(x); wlr_keyboard_set_repeat_info(k->k, m_rate, m_delay); k->mods.notify = k_mods; wl_signal_add(&k->k->events.modifiers, &k->mods); k->key.notify = k_key; wl_signal_add(&k->k->events.key, &k->key); k->destroy.notify = k_destroy; wl_signal_add(&dev->events.destroy, &k->destroy); numlock(k->k); wlr_seat_set_keyboard(S.seat, k->k); }
	else if (dev->type == WLR_INPUT_DEVICE_POINTER) { ptr = true; wlr_cursor_attach_input_device(S.cur, dev); if (wlr_input_device_is_libinput(dev)) { struct libinput_device *li = wlr_libinput_get_device_handle(dev); if (libinput_device_config_tap_get_finger_count(li) > 0) { libinput_device_config_tap_set_enabled(li, LIBINPUT_CONFIG_TAP_ENABLED); if (libinput_device_config_scroll_has_natural_scroll(li)) libinput_device_config_scroll_set_natural_scroll_enabled(li, 1); } } }
	{ struct dev *v = calloc(1, sizeof *v); v->d = dev; v->destroy.notify = dev_destroy; wl_signal_add(&dev->events.destroy, &v->destroy); wl_list_insert(&devs, &v->link); if (m_speed || m_left || m_nat || kbd_layout[0]) dev_apply(dev); }
	wlr_seat_set_capabilities(S.seat, WL_SEAT_CAPABILITY_KEYBOARD | (ptr || S.test ? WL_SEAT_CAPABILITY_POINTER : 0)); }

/* ---------- screens ---------- */
static void o_frame(struct wl_listener *l, void *d) { struct output *o = wl_container_of(l, o, frame); struct wlr_scene_output *so = wlr_scene_get_scene_output(S.scene, o->o); if (!so) return; wlr_scene_output_commit(so, NULL); struct timespec n; clock_gettime(CLOCK_MONOTONIC, &n); wlr_scene_output_send_frame_done(so, &n); }
/* windows of a screen that is gone (or smaller now) come back to the main screen */
static void rescue(void) { struct view *v; struct wlr_box p = primary(); wl_list_for_each(v, &S.views, link) { if (!v->mapped || !normal(v)) continue; if (wlr_output_layout_output_at(S.layout, v->x + v->w / 2.0, v->y + 4)) { if (v->fullscreen || v->maximized) { bool f = v->fullscreen; if (f) set_full(v, true); else set_max(v, true); } continue; }
	int w = v->w > p.width ? p.width - 40 : v->w, h = v->h > p.height - BAR_H - DOCK_H ? p.height - BAR_H - DOCK_H - 40 : v->h; v->maximized = v->snapped = false; v_resize(v, p.x + (p.width - w) / 2, p.y + BAR_H + th(v) + 20, w, h); } }
/* night light: a warm veil over everything */
static void night(void) { static struct wlr_scene_buffer *r; static int kk = -1; struct wlr_box b; wlr_output_layout_get_box(S.layout, NULL, &b); double k = m_night / 100.0 * .42; if (!r) { if (!m_night) return; r = wlr_scene_buffer_create(&S.scene->tree, NULL); r->point_accepts_input = no_input; }
	wlr_scene_node_set_enabled(&r->node, m_night > 0 && b.width > 0); if (b.width <= 0) return; if (kk != m_night) { kk = m_night; struct cbuf *n = cbuf_new(2, 2); cairo_t *c = cairo_create(n->s); cairo_set_source_rgba(c, 1, .40, .02, k * .8); cairo_paint(c); cairo_destroy(c); cairo_surface_flush(n->s); wlr_scene_buffer_set_buffer(r, &n->base); wlr_buffer_drop(&n->base); } wlr_scene_buffer_set_dest_size(r, b.width, b.height); wlr_scene_node_set_position(&r->node, b.x, b.y); wlr_scene_node_raise_to_top(&r->node); if (spl) wlr_scene_node_raise_to_top(&spl->node); }
static struct output *screen(const char *n) { struct output *o; wl_list_for_each(o, &S.outputs, link) if (!strcmp(o->o->name, n)) return o; return NULL; }
static void screens_new(void) { struct output *o; wl_list_for_each(o, &S.outputs, link) draw_bg(o); place_bgs(); rescue(); arrange(); night(); tell("screens"); }
static void later_screens(void *d) { screens_new(); }
static void o_state(struct wl_listener *l, void *d) { struct output *o = wl_container_of(l, o, state); struct wlr_output_event_request_state *e = d; wlr_output_commit_state(o->o, e->state); draw_bg(o); place_bgs(); arrange(); if (spl) spl_draw(); night(); rescue(); tell("screens"); }
static void o_destroy(struct wl_listener *l, void *d) { struct output *o = wl_container_of(l, o, destroy); wl_list_remove(&o->frame.link); wl_list_remove(&o->state.link); wl_list_remove(&o->destroy.link); wl_list_remove(&o->link); wlr_scene_node_destroy(&o->bg->node); if (o->blur) cairo_surface_destroy(o->blur); if (o->soft) cairo_surface_destroy(o->soft); free(o); wl_event_loop_add_idle(S.loop, later_screens, NULL); }
static void new_output(struct wl_listener *l, void *d) {
	struct wlr_output *w = d; wlr_output_init_render(w, S.alloc, S.rend); struct wlr_output_state st; wlr_output_state_init(&st); wlr_output_state_set_enabled(&st, true); struct wlr_output_mode *m = wlr_output_preferred_mode(w), *q; if (m) { struct wlr_output_mode *p = m; wl_list_for_each(q, &w->modes, link) if (q->width == p->width && q->height == p->height && q->refresh > m->refresh && q->refresh <= 300000) m = q; } /* as many pictures per second as the screen can show */ if (m) wlr_output_state_set_mode(&st, m);
	int ww = m ? m->width : w->width; float sc = ww >= 3200 && w->phys_width > 0 && ww / (w->phys_width / 25.4) > 150 ? 2 : 1; wlr_output_state_set_scale(&st, sc); if (sc > 1 && m_sc < 2) { struct view *v; m_sc = 2; wl_list_for_each(v, &S.views, link) { v->drawn_w = -1; if (v->mapped) draw_title(v); } }
	if (!wlr_output_commit_state(w, &st) && m) { struct wlr_output_mode *o; wl_list_for_each(o, &w->modes, link) { wlr_output_state_set_mode(&st, o); if (wlr_output_commit_state(w, &st)) break; } } wlr_output_state_finish(&st);
	if (w->refresh > 90000) m_tick = 6; else if (w->refresh > 65000 && m_tick > 10) m_tick = 10;
	struct output *o = calloc(1, sizeof *o); o->o = w; o->bg = wlr_scene_buffer_create(S.layer[L_BG], NULL); wlr_scene_node_lower_to_bottom(&o->bg->node); o->frame.notify = o_frame; wl_signal_add(&w->events.frame, &o->frame); o->state.notify = o_state; wl_signal_add(&w->events.request_state, &o->state); o->destroy.notify = o_destroy; wl_signal_add(&w->events.destroy, &o->destroy); wl_list_insert(&S.outputs, &o->link);
	struct wlr_output_layout_output *lo = wlr_output_layout_add_auto(S.layout, w); struct wlr_scene_output *so = wlr_scene_output_create(S.scene, w); wlr_scene_output_layout_add_output(S.sol, lo, so); wlr_xcursor_manager_load(S.xcm, sc); draw_bg(o); place_bgs(); arrange(); night(); tell("screens"); if (!spl_done && !(S.test && !getenv("TIGER_SPLASH"))) { spl_a = 1; spl_draw(); if (!spl_t) { spl_t = wl_event_loop_add_timer(S.loop, spl_tick, NULL); spl_dir = -1; spl_0 = now() + 30000; wl_event_source_timer_update(spl_t, 30000); } } } // after 30 s at the latest the view is free, whatever happens

/* game mode: pictures per second of the window in front, counted here, so it works for every game */
static struct { struct wlr_scene_buffer *b; struct wl_event_source *t; bool on, show; char txt[160]; int id; unsigned n; uint32_t at; } hud;
static void hud_draw(int fps) {
	char t[200]; snprintf(t, sizeof t, "%d FPS%s%s", fps, hud.txt[0] ? "   " : "", hud.txt); struct wlr_box p = S.focus ? screen_at(S.focus->x + S.focus->w / 2.0, S.focus->y + S.focus->h / 2.0) : primary();
	cairo_surface_t *m = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, 1, 1); cairo_t *c = cairo_create(m); cairo_select_font_face(c, "Noto Sans", 0, CAIRO_FONT_WEIGHT_BOLD); cairo_set_font_size(c, 15 * m_sc); cairo_text_extents_t e; cairo_text_extents(c, t, &e); cairo_destroy(c); cairo_surface_destroy(m);
	int w = (int)e.x_advance + 24 * m_sc, h = 28 * m_sc; struct cbuf *b = cbuf_new(w, h); c = cairo_create(b->s); rr(c, 0, 0, w, h, 8 * m_sc); cairo_set_source_rgba(c, .04, .04, .04, .72); cairo_fill(c); cairo_select_font_face(c, "Noto Sans", 0, CAIRO_FONT_WEIGHT_BOLD); cairo_set_font_size(c, 15 * m_sc); if (fps >= 50) cairo_set_source_rgb(c, .55, .95, .45); else if (fps >= 25) cairo_set_source_rgb(c, 1, .78, .25); else cairo_set_source_rgb(c, 1, .38, .28); cairo_move_to(c, 12 * m_sc, 19.5 * m_sc); cairo_show_text(c, t); cairo_destroy(c); cairo_surface_flush(b->s);
	if (!hud.b) { hud.b = wlr_scene_buffer_create(S.layer[L_OVER], NULL); hud.b->point_accepts_input = no_input; } wlr_scene_buffer_set_buffer(hud.b, &b->base); wlr_scene_buffer_set_dest_size(hud.b, w / m_sc, h / m_sc); wlr_buffer_drop(&b->base); int top = S.focus && S.focus->fullscreen ? 10 : BAR_H + TITLE_H + 12; wlr_scene_node_set_position(&hud.b->node, p.x + 10, p.y + top); wlr_scene_node_set_enabled(&hud.b->node, true); wlr_scene_node_raise_to_top(&hud.b->node); }
static int hud_tick(void *d) { if (!hud.on) { if (hud.b) wlr_scene_node_set_enabled(&hud.b->node, false); return 0; } uint32_t t = now(); int fps = -1; if (S.focus && S.focus->id == hud.id && t > hud.at) fps = (int)lround((S.focus->pics - hud.n) * 1000.0 / (t - hud.at)); if (S.focus) { hud.id = S.focus->id; hud.n = S.focus->pics; hud.at = t; }
	if (fps >= 0) { tell("fps %d", fps); if (hud.show) hud_draw(fps); else if (hud.b) wlr_scene_node_set_enabled(&hud.b->node, false); } wl_event_source_timer_update(hud.t, 1000); return 0; }
/* living wallpaper: a few small lights drift over the picture. Only their own little squares are painted again, so it costs next to nothing; behind a large window or a game they stand still */
#define BITS 44
static struct { struct wlr_scene_tree *t; struct wl_event_source *tm; int kind; uint32_t last; struct bit { struct wlr_scene_buffer *b; double x, y, vx, vy, ph, sz, br; } p[BITS]; } live;
static double rnd(void) { return rand() / (RAND_MAX + 1.0); }
static struct cbuf *bit_pic(int kind, int i) { static const double col[8][2][3] = {{{1, 1, 1}, {1, 1, 1}}, {{1, .55, .14}, {1, .78, .35}}, {{.95, 1, 1}, {.6, 1, .86}}, {{1, 1, 1}, {.75, .85, 1}}, {{1, .80, .36}, {1, .93, .66}}, {{1, .25, .86}, {.3, .95, 1}}, {{.65, .92, 1}, {.9, 1, 1}}, {{1, 1, 1}, {1, .96, .9}}}; const double *k = col[kind][i % 2]; struct cbuf *b = cbuf_new(48, 48); cairo_t *c = cairo_create(b->s);
	cairo_pattern_t *g = cairo_pattern_create_radial(24, 24, 0, 24, 24, 23); if (kind == 6) { cairo_pattern_add_color_stop_rgba(g, 0, k[0], k[1], k[2], .05); cairo_pattern_add_color_stop_rgba(g, .72, k[0], k[1], k[2], .12); cairo_pattern_add_color_stop_rgba(g, .86, k[0], k[1], k[2], .8); cairo_pattern_add_color_stop_rgba(g, 1, k[0], k[1], k[2], 0); } else { cairo_pattern_add_color_stop_rgba(g, 0, k[0] * .4 + .6, k[1] * .4 + .6, k[2] * .4 + .6, 1); cairo_pattern_add_color_stop_rgba(g, .16, k[0], k[1], k[2], .85); cairo_pattern_add_color_stop_rgba(g, .42, k[0], k[1], k[2], .22); cairo_pattern_add_color_stop_rgba(g, 1, k[0], k[1], k[2], 0); } cairo_set_source(c, g); cairo_paint(c); cairo_pattern_destroy(g); cairo_destroy(c); cairo_surface_flush(b->s); return b; }
static void bit_new(struct bit *q, struct wlr_box l, bool any) { int k = live.kind; double z = rnd(); q->ph = rnd() * 6.28; q->sz = k == 3 ? 5 + z * z * 9 : k == 6 ? 8 + z * 16 : k == 2 ? 7 + z * 9 : 8 + z * z * 16; q->x = l.x + rnd() * l.width; q->y = any ? l.y + rnd() * l.height : k == 2 ? l.y - 20 : l.y + l.height + 20; q->br = .35 + rnd() * .6;
	q->vx = k == 3 ? 1.2 : (rnd() - .5) * 8; q->vy = k == 2 ? 14 + z * 20 : k == 3 ? 0 : k == 6 ? -(14 + z * 26) : k == 7 || k == 4 ? -(4 + z * 9) : -(9 + z * 20); if (q->b) { wlr_scene_buffer_set_dest_size(q->b, q->sz, q->sz); } }
static int live_tick(void *d) { if (!live.t) return 0; struct wlr_box l; wlr_output_layout_get_box(S.layout, NULL, &l); uint32_t t = now(); double dt = live.last ? fmin(.2, (t - live.last) / 1000.0) : .05; live.last = t; struct wlr_box hid[8]; int n = 0; struct view *v; struct output *o; int outs = 0; wl_list_for_each(o, &S.outputs, link) outs++;
	wl_list_for_each(v, &S.views, link) if (n < 8 && v->mapped && !v->shell && !v->minimized && (v->maximized || v->fullscreen)) hid[n++] = screen_at(v->x + v->w / 2.0, v->y + v->h / 2.0);
	if (n >= outs && outs) { wl_event_source_timer_update(live.tm, 700); live.last = 0; return 0; }
	for (int i = 0; i < BITS; i++) { struct bit *q = &live.p[i]; q->ph += dt * (live.kind == 3 ? 1.1 : .7); q->x += (q->vx + sin(q->ph) * (live.kind == 3 ? 0 : 7)) * dt; q->y += q->vy * dt; if (q->y < l.y - 30 || q->y > l.y + l.height + 30 || q->x < l.x - 40 || q->x > l.x + l.width + 40) bit_new(q, l, live.kind == 3); bool cov = false; for (int j = 0; j < n; j++) if (wlr_box_contains_point(&hid[j], q->x, q->y)) cov = true; if (cov) continue;
		wlr_scene_node_set_position(&q->b->node, lround(q->x), lround(q->y)); double a = q->br * (live.kind == 3 ? .25 + .75 * fabs(sin(q->ph)) : .72 + .28 * sin(q->ph * 1.7)); wlr_scene_buffer_set_opacity(q->b, lround(a * 24) / 24.0); }
	wl_event_source_timer_update(live.tm, live.kind == 3 ? 90 : 42); return 0; }
static void live_set(int kind) { if (kind < 0 || kind > 7 || (kind == live.kind && live.t)) return; if (live.t) { wlr_scene_node_destroy(&live.t->node); live.t = NULL; } live.kind = kind; if (!kind || S.greeter) return; struct wlr_box l; wlr_output_layout_get_box(S.layout, NULL, &l); live.t = wlr_scene_tree_create(S.layer[L_BG]); struct cbuf *b[2] = {bit_pic(kind, 0), bit_pic(kind, 1)};
	for (int i = 0; i < BITS; i++) { struct bit *q = &live.p[i]; q->b = wlr_scene_buffer_create(live.t, &b[i % 2]->base); q->b->point_accepts_input = no_input; bit_new(q, l, true); wlr_scene_node_set_position(&q->b->node, q->x, q->y); } wlr_buffer_drop(&b[0]->base); wlr_buffer_drop(&b[1]->base); live.last = 0; if (!live.tm) live.tm = wl_event_loop_add_timer(S.loop, live_tick, NULL); wl_event_source_timer_update(live.tm, 42); }
/* what was copied: text goes to the shell, which remembers the last ones until logging out. Password programs mark their text, that is never read */
static struct { struct wl_event_source *src; int fd; char *buf; size_t n; } clip;
static void clip_end(bool good) { if (!clip.src) return; wl_event_source_remove(clip.src); clip.src = NULL; close(clip.fd); const char *r = getenv("XDG_RUNTIME_DIR"); if (good && clip.n && r) { char p[256]; snprintf(p, sizeof p, "%s/tiger-kopie", r); int f = open(p, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC | O_NOFOLLOW, 0600); if (f >= 0) { bool ok = write(f, clip.buf, clip.n) == (ssize_t)clip.n; close(f); if (ok) tell("clip"); } } free(clip.buf); clip.buf = NULL; clip.n = 0; }
static int clip_read(int fd, uint32_t m, void *d) { char b[4096]; for (;;) { ssize_t k = read(fd, b, sizeof b); if (k < 0 && errno == EAGAIN) { if (m & WL_EVENT_ERROR) clip_end(false); return 0; } if (k < 0) { clip_end(false); return 0; } if (!k) { clip_end(true); return 0; } if (clip.n + k > 200000) { clip_end(false); return 0; } clip.buf = realloc(clip.buf, clip.n + k); memcpy(clip.buf + clip.n, b, k); clip.n += k; } }
static void clip_get(struct wlr_data_source *s) { if (S.greeter || !s) return; const char *best = NULL; char **m; wl_array_for_each(m, &s->mime_types) { if (strstr(*m, "passwordManager")) return; if (!strcmp(*m, "text/plain;charset=utf-8") || (!best && (!strcmp(*m, "UTF8_STRING") || !strcmp(*m, "text/plain")))) best = *m; } if (!best) return; clip_end(false); int p[2]; if (pipe2(p, O_CLOEXEC)) return; fcntl(p[0], F_SETFL, O_NONBLOCK); clip.fd = p[0]; clip.src = wl_event_loop_add_fd(S.loop, p[0], WL_EVENT_READABLE, clip_read, NULL); wlr_data_source_send(s, best, p[1]); }
/* another mouse pointer without logging in again */
static void pointer_look(const char *name, int size) {
	struct wlr_xcursor_manager *n = wlr_xcursor_manager_create(name, size); if (!n) return; struct output *o; if (!wlr_xcursor_manager_load(n, 1)) { wlr_xcursor_manager_destroy(n); return; } wl_list_for_each(o, &S.outputs, link) wlr_xcursor_manager_load(n, o->o->scale);
	struct wlr_xcursor_manager *old = S.xcm; S.xcm = n; char z[12]; snprintf(z, sizeof z, "%d", size); setenv("XCURSOR_THEME", name, 1); setenv("XCURSOR_SIZE", z, 1); if (!(S.focus && S.act != ACT_NONE)) wlr_cursor_set_xcursor(S.cur, S.xcm, "default"); if (S.xw) { struct wlr_xcursor *c = wlr_xcursor_manager_get_xcursor(S.xcm, "default", 1); if (c) { struct wlr_xcursor_image *i = c->images[0]; wlr_xwayland_set_cursor(S.xw, i->buffer, i->width * 4, i->width, i->height, i->hotspot_x, i->hotspot_y); } }
	wlr_xcursor_manager_destroy(old); }

/* ---------- talk to the shell: one line per message ---------- */
static void send_line(int fd, const char *s) { if (write(fd, s, strlen(s)) < 0) {} }
static void tell(const char *fmt, ...) { char b[256]; va_list a; va_start(a, fmt); int n = vsnprintf(b, sizeof b - 1, fmt, a); va_end(a); b[n] = '\n'; b[n + 1] = 0; struct client *c; wl_list_for_each(c, &S.clients, link) send(c->fd, b, n + 1, MSG_NOSIGNAL | MSG_DONTWAIT); }
static struct view *by_id(int id) { struct view *v; wl_list_for_each(v, &S.views, link) if (v->id == id && v->mapped) return v; return NULL; }
static uint32_t now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000 + t.tv_nsec / 1000000; }
static int spl_back(void *d) { spl_done = false; spl_go(-1, 0); return 0; } // still running? then the shutdown was refused
static void command(int fd, char *s) {
	int id, x, y, z1, z2; struct view *v;
	if (!strcmp(s, "list")) { wl_list_for_each(v, &S.views, link) if (normal(v)) { char b[700], t[300]; snprintf(t, sizeof t, "%s", v_title(v)); for (char *p = t; *p; p++) if (*p == '\t' || *p == '\n') *p = ' '; snprintf(b, sizeof b, "win\t%d\t%d\t%d\t%s\t%s\n", v->id, S.focus == v, v->minimized, v_app(v), t); send_line(fd, b); } send_line(fd, "end\n"); }
	else if (sscanf(s, "focus %d", &id) == 1) { if ((v = by_id(id))) { if (v->minimized) set_min(v, false); else focus_view(v); } }
	else if (sscanf(s, "min %d", &id) == 1) { if ((v = by_id(id))) set_min(v, true); }
	else if (sscanf(s, "close %d", &id) == 1) { if ((v = by_id(id))) v_close(v); }
	else if (!strcmp(s, "screens?")) { struct output *o; struct wlr_box p = primary(); wl_list_for_each_reverse(o, &S.outputs, link) { struct wlr_box b; wlr_output_layout_get_box(S.layout, o->o, &b); char t[1600]; int n = snprintf(t, sizeof t, "screen\t%s\t%s\t%d\t%d\t%d\t%d\t%d\t%dx%d@%d\t", o->o->name, o->o->model ? o->o->model : "", b.x, b.y, b.width, b.height, b.x == p.x && b.y == p.y, o->o->width, o->o->height, o->o->refresh); struct wlr_output_mode *m; wl_list_for_each(m, &o->o->modes, link) if (n < 1400) n += snprintf(t + n, sizeof t - n, "%dx%d@%d ", m->width, m->height, m->refresh); snprintf(t + n, sizeof t - n, "\n"); send_line(fd, t); } send_line(fd, "screens.\n"); }
	else if (!strncmp(s, "main ", 5)) { if (strcmp(main_screen, s + 5)) { snprintf(main_screen, sizeof main_screen, "%s", s + 5); screens_new(); } }
	else if (!strncmp(s, "place ", 6)) { char n[64]; struct output *o; if (sscanf(s + 6, "%63s %d %d", n, &x, &y) == 3 && (o = screen(n))) { struct wlr_box b; wlr_output_layout_get_box(S.layout, o->o, &b); if (b.x != x || b.y != y) { wlr_output_layout_add(S.layout, o->o, x, y); screens_new(); } } }
	else if (!strncmp(s, "mode ", 5)) { char n[64]; struct output *o; if (sscanf(s + 5, "%63s %dx%d@%d", n, &x, &y, &id) == 4 && (o = screen(n)) && (o->o->width != x || o->o->height != y || o->o->refresh != id)) { struct wlr_output_mode *m; wl_list_for_each(m, &o->o->modes, link) if (m->width == x && m->height == y && m->refresh == id) { struct wlr_output_state st; wlr_output_state_init(&st); wlr_output_state_set_mode(&st, m); bool ok = wlr_output_commit_state(o->o, &st); wlr_output_state_finish(&st); if (ok) screens_new(); break; } } }
	else if (sscanf(s, "night %d", &x) == 1) { m_night = x < 0 ? 0 : x > 100 ? 100 : x; night(); }
	else if (sscanf(s, "dockstay %d %d", &x, &y) == 2) { if (m_dock != !!x || m_dmouse != !!y) { m_dock = !!x; m_dmouse = !!y; arrange(); } }
	else if (sscanf(s, "widget %d", &x) == 1) { m_wpos = x; arrange(); }
	else if (sscanf(s, "look %d %d %d %d", &x, &y, &z1, &z2) == 4) { int f = 0; sscanf(s, "look %*d %*d %*d %*d %d", &f); f = !!f; // hue, light, corner, glass
		if (x != m_hue || y != m_light || z1 != m_corner || z2 != m_glass || f != m_flat) { m_flat = f; m_hue = ((x % 360) + 360) % 360; m_light = y; m_corner = z1 < 0 ? 0 : z1 > 24 ? 24 : z1; m_glass = z2 < 0 ? 0 : z2 > 100 ? 100 : z2; wl_list_for_each(v, &S.views, link) { v->drawn_w = -1; if (v->mapped) { draw_title(v); glass(v); } } } }
	else if (sscanf(s, "theme %d", &x) == 1) { if (m_neon != !!x) { m_neon = !!x; wl_list_for_each(v, &S.views, link) { v->drawn_w = -1; if (v->mapped) { draw_title(v); if (normal(v) && !v->minimized) set_min(v, true); } } arrange(); } }
	else if (sscanf(s, "slow %d", &x) == 1) m_slow = x < 20 ? 20 : x > 600 ? 600 : x;
	else if (sscanf(s, "side %d", &x) == 1) { if (m_side != !!x) { m_side = !!x; wl_list_for_each(v, &S.views, link) { v->drawn_w = -1; if (v->mapped) draw_title(v); } } }
	else if (sscanf(s, "repeat %d %d", &x, &y) == 2) { m_rate = x < 1 ? 1 : x > 90 ? 90 : x; m_delay = y < 120 ? 120 : y > 1500 ? 1500 : y; struct wlr_keyboard *k = wlr_seat_get_keyboard(S.seat); if (k) wlr_keyboard_set_repeat_info(k, m_rate, m_delay); }
	else if (!strcmp(s, "ende")) { spl_go(1, 0); wl_event_source_timer_update(wl_event_loop_add_timer(S.loop, spl_back, NULL), 25000); }
	else if (!strcmp(s, "say reload")) tell("reload");
	else if (!strncmp(s, "hud ", 4)) { int a = 0, b = 0, n = 0; sscanf(s + 4, "%d %d %n", &a, &b, &n); hud.show = b; snprintf(hud.txt, sizeof hud.txt, "%s", n ? s + 4 + n : ""); if (!hud.t) hud.t = wl_event_loop_add_timer(S.loop, hud_tick, NULL); if (!!a != hud.on) { hud.on = a; hud.id = 0; wl_event_source_timer_update(hud.t, 1); } }
	else if (!strncmp(s, "live ", 5)) live_set(atoi(s + 5));
	else if (!strncmp(s, "cursor ", 7)) { char n[64]; if (sscanf(s + 7, "%63s %d", n, &x) == 2 && x >= 16 && x <= 128) pointer_look(n, x); }
	else if (sscanf(s, "dock %d %d", &id, &x) == 2) { if ((v = by_id(id))) v->ix = x; }
	else if (sscanf(s, "from %d", &x) == 1) { from_x = x; from_t = now(); }
	else if (sscanf(s, "anim %d", &x) == 1) anim_off = !x;
	else if (sscanf(s, "mouse %d %d %d", &x, &y, &id) == 3) { m_speed = x < -100 ? -100 : x > 400 ? 400 : x; m_left = !!y; m_nat = !!id; devs_apply(); }
	else if (!strncmp(s, "kbd ", 4)) { if (strcmp(kbd_layout, s + 4)) { snprintf(kbd_layout, sizeof kbd_layout, "%s", s + 4); devs_apply(); } }
	else if (!strncmp(s, "wallpaper ", 10)) { free(S.wallpaper); S.wallpaper = strdup(s + 10); struct output *o; wl_list_for_each(o, &S.outputs, link) draw_bg(o); }
	else if (!strcmp(s, "menu")) tell("menu"); else if (!strcmp(s, "quit")) wl_display_terminate(S.dpy);
	else if (S.test && sscanf(s, "point %d %d", &x, &y) == 2) { wlr_cursor_warp(S.cur, NULL, x, y); motion(now()); wlr_seat_pointer_notify_frame(S.seat); }
	else if (S.test && sscanf(s, "press %d", &x) == 1) { button(now(), BTN_LEFT, x); wlr_seat_pointer_notify_frame(S.seat); } }
static int client_in(int fd, uint32_t mask, void *data) { struct client *c = data; char b[2048]; ssize_t n = recv(fd, b, sizeof b - 1, MSG_DONTWAIT); if (n <= 0) { if (n < 0 && (errno == EAGAIN || errno == EINTR)) return 0; wl_list_remove(&c->link); wl_event_source_remove(c->src); close(fd); free(c); return 0; } b[n] = 0; char *sv, *p = strtok_r(b, "\n", &sv); while (p) { command(fd, p); p = strtok_r(NULL, "\n", &sv); } return 0; }
static int client_new(int fd, uint32_t mask, void *data) { int f = accept4(fd, NULL, NULL, SOCK_CLOEXEC); if (f < 0) return 0; struct client *c = calloc(1, sizeof *c); c->fd = f; c->src = wl_event_loop_add_fd(S.loop, f, WL_EVENT_READABLE, client_in, c); wl_list_insert(&S.clients, &c->link); return 0; }
static void open_socket(void) { const char *r = getenv("XDG_RUNTIME_DIR"); if (!r) return; struct sockaddr_un a = {.sun_family = AF_UNIX}; snprintf(a.sun_path, sizeof a.sun_path, "%s/tigerwm.sock", r); unlink(a.sun_path); int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0); if (bind(fd, (void *)&a, sizeof a) || listen(fd, 8)) { close(fd); return; } wl_event_loop_add_fd(S.loop, fd, WL_EVENT_READABLE, client_new, NULL); }

static void req_sel(struct wl_listener *l, void *d) { struct wlr_seat_request_set_selection_event *e = d; wlr_seat_set_selection(S.seat, e->source, e->serial); clip_get(e->source); }
static void req_psel(struct wl_listener *l, void *d) { struct wlr_seat_request_set_primary_selection_event *e = d; wlr_seat_set_primary_selection(S.seat, e->source, e->serial); }
static void req_drag(struct wl_listener *l, void *d) { struct wlr_seat_request_start_drag_event *e = d; if (wlr_seat_validate_pointer_grab_serial(S.seat, e->origin, e->serial)) wlr_seat_start_pointer_drag(S.seat, e->drag, e->serial); else wlr_data_source_destroy(e->drag->source); }
static void start_drag(struct wl_listener *l, void *d) { struct wlr_drag *g = d; if (g->icon) wlr_scene_drag_icon_create(S.layer[L_OVER], g->icon); }
/* leaving (login screen -> desktop, logging out): first a dark picture, then the screens off, and only then the picture memory may go.
   Otherwise the screen goes on showing memory that belongs to somebody else already: white stripes for a moment */
static void dark(void) {
	struct wlr_box b; struct output *o; wlr_output_layout_get_box(S.layout, NULL, &b); if (wl_list_empty(&S.outputs) || b.width <= 0) return; float c[4] = {.051, .043, .039, 1}; struct wlr_scene_rect *r = wlr_scene_rect_create(&S.scene->tree, b.width, b.height, c); wlr_scene_node_set_position(&r->node, b.x, b.y); wlr_scene_node_raise_to_top(&r->node); wlr_cursor_unset_image(S.cur);
	wl_list_for_each(o, &S.outputs, link) wlr_output_schedule_frame(o->o); for (uint32_t t = now(); now() - t < 70;) { wl_event_loop_dispatch(S.loop, 10); wl_display_flush_clients(S.dpy); }
	wl_list_for_each(o, &S.outputs, link) { wl_list_remove(&o->frame.link); wl_list_init(&o->frame.link); for (int i = 0; i < 12; i++) { struct wlr_output_state st; wlr_output_state_init(&st); wlr_output_state_set_enabled(&st, false); bool ok = wlr_output_commit_state(o->o, &st); wlr_output_state_finish(&st); if (ok) break; wl_event_loop_dispatch(S.loop, 16); } } }
static int on_term(int sig, void *d) { wl_display_terminate(S.dpy); return 0; }
#define LIS(sig, f, fn) do { S.f.notify = fn; wl_signal_add(&(sig), &S.f); } while (0)
int main(int argc, char **argv) {
	const char *start = NULL; for (int i = 1; i < argc; i++) { if (!strcmp(argv[i], "--greeter")) S.greeter = true; else start = argv[i]; }
	S.test = getenv("TIGERWM_TEST") != NULL; wlr_log_init(WLR_INFO, NULL); signal(SIGPIPE, SIG_IGN); if (getenv("TIGER_WALLPAPER")) S.wallpaper = strdup(getenv("TIGER_WALLPAPER"));
	wl_list_init(&S.views); wl_list_init(&S.outputs); wl_list_init(&S.clients); wl_list_init(&kdecos); wl_list_init(&devs); S.dpy = wl_display_create(); S.loop = wl_display_get_event_loop(S.dpy); S.tick = wl_event_loop_add_timer(S.loop, on_tick, NULL); wl_event_loop_add_signal(S.loop, SIGTERM, on_term, NULL); wl_event_loop_add_signal(S.loop, SIGINT, on_term, NULL);
	if (!(S.backend = wlr_backend_autocreate(S.loop, &S.session)) || !(S.rend = wlr_renderer_autocreate(S.backend)) || !(S.alloc = wlr_allocator_autocreate(S.backend, S.rend))) { fprintf(stderr, "tigerwm: Failed to open drm or renderer\n"); return 1; }
	wlr_renderer_init_wl_display(S.rend, S.dpy); S.comp = wlr_compositor_create(S.dpy, 5, S.rend); wlr_subcompositor_create(S.dpy); wlr_data_device_manager_create(S.dpy); wlr_primary_selection_v1_device_manager_create(S.dpy); wlr_data_control_manager_v1_create(S.dpy); wlr_screencopy_manager_v1_create(S.dpy); wlr_viewporter_create(S.dpy); wlr_single_pixel_buffer_manager_v1_create(S.dpy); wlr_fractional_scale_manager_v1_create(S.dpy, 1); wlr_gamma_control_manager_v1_create(S.dpy);
	S.layout = wlr_output_layout_create(S.dpy); wlr_xdg_output_manager_v1_create(S.dpy, S.layout); LIS(S.backend->events.new_output, new_output, new_output);
	S.scene = wlr_scene_create(); S.sol = wlr_scene_attach_output_layout(S.scene, S.layout); for (int i = 0; i < L_COUNT; i++) S.layer[i] = wlr_scene_tree_create(&S.scene->tree); wlr_presentation_create(S.dpy, S.backend);
	S.xdg = wlr_xdg_shell_create(S.dpy, 5); LIS(S.xdg->events.new_toplevel, new_top, new_toplevel); LIS(S.xdg->events.new_popup, new_popup, new_popup);
	struct wlr_xdg_decoration_manager_v1 *dm = wlr_xdg_decoration_manager_v1_create(S.dpy); LIS(dm->events.new_toplevel_decoration, new_deco, new_deco); struct wlr_server_decoration_manager *km = wlr_server_decoration_manager_create(S.dpy); wlr_server_decoration_manager_set_default_mode(km, WLR_SERVER_DECORATION_MANAGER_MODE_SERVER); LIS(km->events.new_decoration, new_kdeco, new_kdeco);
	S.cur = wlr_cursor_create(); wlr_cursor_attach_output_layout(S.cur, S.layout); const char *ct = getenv("XCURSOR_THEME"); S.xcm = wlr_xcursor_manager_create(ct ? ct : "TigerCore", getenv("XCURSOR_SIZE") ? atoi(getenv("XCURSOR_SIZE")) : 32); setenv("XCURSOR_THEME", ct ? ct : "TigerCore", 1); setenv("XCURSOR_SIZE", "32", 0);
	LIS(S.cur->events.motion, c_motion, c_motion); LIS(S.cur->events.motion_absolute, c_abs, c_abs); LIS(S.cur->events.button, c_button, c_button); LIS(S.cur->events.axis, c_axis, c_axis); LIS(S.cur->events.frame, c_frame, c_frame);
	char pid[16]; snprintf(pid, sizeof pid, "%d", (int)getpid()); setenv("TIGERWM_PID", pid, 1); // helpers of the session stop together with it
	S.seat = wlr_seat_create(S.dpy, "seat0"); LIS(S.backend->events.new_input, new_input, new_input); LIS(S.seat->events.request_set_cursor, req_cursor, req_cursor); LIS(S.seat->events.request_set_selection, req_sel, req_sel); LIS(S.seat->events.request_set_primary_selection, req_psel, req_psel); LIS(S.seat->events.request_start_drag, req_drag, req_drag); LIS(S.seat->events.start_drag, start_drag, start_drag);
	struct wlr_cursor_shape_manager_v1 *cs = wlr_cursor_shape_manager_v1_create(S.dpy, 1); LIS(cs->events.request_set_shape, req_shape, req_shape); S.rel = wlr_relative_pointer_manager_v1_create(S.dpy); S.cons = wlr_pointer_constraints_v1_create(S.dpy); LIS(S.cons->events.new_constraint, new_con, new_con); if (S.test) wlr_seat_set_capabilities(S.seat, WL_SEAT_CAPABILITY_POINTER | WL_SEAT_CAPABILITY_KEYBOARD);
	if (!S.greeter && (S.xw = wlr_xwayland_create(S.dpy, S.comp, true))) { LIS(S.xw->events.new_surface, new_x11, new_x11); LIS(S.xw->events.ready, xready, xready); setenv("DISPLAY", S.xw->display_name, 1); }
	const char *sock = wl_display_add_socket_auto(S.dpy); if (!sock || !wlr_backend_start(S.backend)) { fprintf(stderr, "tigerwm: Failed to start\n"); return 1; } setenv("WAYLAND_DISPLAY", sock, 1); wlr_cursor_set_xcursor(S.cur, S.xcm, "default"); if (!S.greeter) open_socket(); if (start) spawn(start);
	wl_display_run(S.dpy); dark(); wl_display_destroy_clients(S.dpy); return 0; }
