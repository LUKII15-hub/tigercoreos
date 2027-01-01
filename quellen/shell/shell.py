#!/usr/bin/python3
"""TigerCoreOS shell: bar, dock, start menu, quick panel, messages."""
import json, os, shutil, sys, time, math, cairo; sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from ui import *
import spiel
from kopie import Clips
gi.require_version("PangoCairo", "1.0"); from gi.repository import PangoCairo
LIVE = "rd.live.image" in open("/proc/cmdline").read()
PINS = ["tiger-files.desktop", "firefox.desktop", "org.mozilla.firefox.desktop", "tiger-store.desktop", "tiger-terminal.desktop", "tiger-editor.desktop", "tiger-snake.desktop", "tiger-schutz.desktop", "tiger-settings.desktop"]
SPINS = ["tiger-files.desktop", "firefox.desktop", "tiger-meteor.desktop", "tiger-code.desktop", "tiger-malen.desktop", "tiger-hacker.desktop", "tiger-regen.desktop", "tiger-settings.desktop", "tiger-geheim.desktop"]
def pins():
    if SECRET: return SPINS
    p = conf("dock"); return p.split() if p else PINS
def get_app(i):
    try: return Gio.DesktopAppInfo.new(i)
    except TypeError: return None
def volume():
    f = run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@").split()
    try: return float(f[1]), "[MUTED]" in f
    except (IndexError, ValueError): return None, True
def battery():
    for b in ("BAT0", "BAT1"):
        try: return int(open(f"/sys/class/power_supply/{b}/capacity").read()), open(f"/sys/class/power_supply/{b}/status").read().strip()
        except OSError: pass
    return None, ""
def net():
    for l in run("nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device").splitlines():
        t, s, *c = l.split(":")
        if s == "connected" and t in ("wifi", "ethernet"): return t, ":".join(c)
    return None, ""
def clock(t, sec=False):
    if conf("h12") == "1": return f"{t.tm_hour % 12 or 12}:{t.tm_min:02}" + (f":{t.tm_sec:02}" if sec else "") + (" PM" if t.tm_hour > 11 else " AM")
    return f"{t.tm_hour:02}:{t.tm_min:02}" + (f":{t.tm_sec:02}" if sec else "")
class Bar:
    def __init__(s, sh):
        s.w = shell_window("tiger:bar"); s.w.set_default_size(1280, 30); s.w.set_resizable(True); b = cls(Gtk.Box(), "bar"); s.w.add(b); l = box(False, 4); b.pack_start(l, False, False, 8)
        l.pack_start(button("", lambda: sh.toggle("menu"), "flat", icon=SHARE + "/mark.png", size=max(16, min(28, int(conf("logo", "24") or 24))), tip="Startmenü"), False, False, 0); s.name = label("TigerCoreOS", "clock", ell=50); l.pack_start(s.name, False, False, 6)
        s.clock = cls(Gtk.Button(label=""), "flat", "clock"); s.clock.connect("clicked", lambda *_: sh.toggle("quick")); b.set_center_widget(s.clock)
        r = cls(Gtk.Button(), "flat"); r.connect("clicked", lambda *_: sh.toggle("quick")); s.icons = box(False, 10); r.add(s.icons); b.pack_end(r, False, False, 8); s.upd = Upd(sh); b.pack_end(s.upd.a, False, False, 0); s.i = {k: icon(n, 16) for k, n in (("net", "network-offline-symbolic"), ("vol", "audio-volume-muted-symbolic"), ("bat", "battery-symbolic"))}
        for k in ("net", "vol", "bat"): s.icons.pack_start(s.i[k], False, False, 0)
        s.w.show_all(); s.tick(); s.status(); GLib.timeout_add_seconds(1, s.tick); GLib.timeout_add_seconds(8, s.status)
    def tick(s):
        t = time.localtime(); x = (date(t, True) + "  " if conf("bardate", "1") == "1" else "") + clock(t, conf("sec") == "1")
        if s.clock.get_label() != x: s.clock.set_label(x)
        return True
    def status(s):
        t, _ = net(); s.i["net"].set_from_icon_name({"wifi": "network-wireless-signal-excellent-symbolic", "ethernet": "network-wired-symbolic"}.get(t, "network-offline-symbolic"), 1); v, m = volume(); s.i["vol"].set_from_icon_name("audio-volume-muted-symbolic" if m or not v else "audio-volume-high-symbolic" if v > .6 else "audio-volume-medium-symbolic" if v > .25 else "audio-volume-low-symbolic", 1)
        p, st = battery(); s.i["bat"].set_visible(p is not None)
        if p is not None: s.i["bat"].set_from_icon_name(f"battery-level-{p // 10 * 10}{'-charging' if st == 'Charging' else ''}-symbolic", 1); s.i["bat"].set_tooltip_text(f"Akku {p} %")
        for i in s.i.values(): i.set_pixel_size(16)
        return True
def theme_pic(gi_icon, size):
    """icon as cairo picture, sharp enough for the largest size"""
    t = Gtk.IconTheme.get_default(); gi_icon = gi_icon or Gio.ThemedIcon.new("application-x-executable")
    for g in (gi_icon, Gio.ThemedIcon.new("application-x-executable")):
        i = t.lookup_by_gicon(g, size, Gtk.IconLookupFlags.FORCE_SIZE)
        try: return Gdk.cairo_surface_create_from_pixbuf(i.load_icon(), 1, None)
        except (AttributeError, GLib.Error): pass
    return cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
class Dock:
    """own drawing: icons grow under the mouse and hop when something starts; the glass plate comes from tigerwm"""
    H, G, M, BIG = 132, 66, 10, 96
    def __init__(s, sh, scr=None):
        s.sh = sh; s.scr = scr; s.pr = None; s.w = shell_window("tiger:dock" + ("@" + scr if scr else "")); s.a = Gtk.DrawingArea(); s.w.add(s.a); s.items = []; s.sc = []; s.key = None; s.mx = None; s.tm = 0; s.pics = {}; s.hop = {}; s.a.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK); s.a.connect("enter-notify-event", lambda w, e: s.over(e.x))
        s.a.connect("draw", s.draw); s.a.connect("motion-notify-event", s.motion); s.a.connect("button-release-event", s.release); s.a.connect("leave-notify-event", lambda *_: s.over(None)); s.a.connect("button-press-event", s.press); s.fill([]); s.w.show_all()
    def motion(s, w, e):
        p = s.pr
        if p and not p[2] and p[0] < s.pin and abs(e.x - p[1]) > 8: p[2] = True
        if not (p and p[2]): return s.over(e.x if e.y > s.H - s.G - s.M - 6 else None)
        p[1] = max(s.cx(0), min(s.cx(s.pin - 1), e.x)); j = max(0, min(s.pin - 1, int((e.x - 22) // s.slot))) # the icon follows the mouse, the others make room
        if j != p[0]: s.items.insert(j, s.items.pop(p[0])); s.sc.insert(j, s.sc.pop(p[0])); p[0] = j
        s.mx = None; s.wake(); s.a.queue_draw(); return True
    def release(s, w, e):
        p, s.pr = s.pr, None
        if not p or e.button != 1: return False
        if p[2]: conf_set("dock", " ".join(a.get_id() for a, _ in s.items[:s.pin])); s.sh.docks_fill(True)
        elif p[0] < len(s.items): s.click(*s.items[p[0]])
        return True
    def gone(s):
        if s.tm: GLib.source_remove(s.tm); s.tm = 0
        s.w.destroy()
    def fill(s, wins):
        if s.pr and s.pr[2]: return # not while an icon is being moved
        items = [(a, []) for a in (get_app(p) for p in pins()) if a]; idx = {a.get_id(): w for a, w in items}; s.pin = len(items)
        for w in sorted(wins, key=lambda w: w["id"]):
            a = app_for(w["app"]); k = a.get_id() if a else "?" + w["app"]
            if k not in idx: idx[k] = []; items.append((a, idx[k]))
            idx[k].append(w)
        key = [(a.get_id() if a else "?", [(w["id"], w["focus"], w["title"]) for w in ws]) for a, ws in items]
        if key == s.key: return
        s.key = key; s.flat = conf("dockzoom", "1") == "0"; n = len(items); s.sc = (s.sc + [1.0] * n)[:n]; s.items = items; d = Gdk.Display.get_default(); mw = min([d.get_monitor(i).get_geometry().width for i in range(d.get_n_monitors())] or [1280]) or 1280; s.z = max(34, min(50, int(conf("docksize", "46") or 46))); s.slot = min(s.z * 1.35, (mw - 80) / max(n, 1)); s.wd = int(n * s.slot + 44 + (14 if n > s.pin else 0))
        for a, _ in items:
            k = a.get_id() if a else "?"
            if k not in s.pics: s.pics[k] = theme_pic(a.get_icon() if a else None, s.BIG)
        for i, (a, ws) in enumerate(s.items if not s.scr else []):
            for w in ws: s.sh.wm.send(f"dock {w['id']} {int(s.cx(i))}")
        s.a.set_size_request(s.wd, s.H); s.w.resize(s.wd, s.H); r = cairo.Region(cairo.RectangleInt(0, s.H - s.G - s.M, s.wd, s.G + s.M)); s.a.realize(); s.w.input_shape_combine_region(r); s.a.queue_draw()
    def cx(s, i): return 22 + s.slot * (i + .5) + (14 if i >= s.pin else 0)
    def at(s): return next((i for i in range(len(s.items)) if s.mx is not None and abs(s.mx - s.cx(i)) <= s.slot / 2), None)
    def over(s, x): s.mx = x; s.wake(); return False
    def wake(s):
        if not s.tm: s.tm = GLib.timeout_add(15, s.step)
    def step(s):
        busy = bool(s.hop); now = time.time(); s.hop = {k: t for k, t in s.hop.items() if now - t < 1.0}
        for i in range(len(s.sc)):
            t = 1.0 if s.mx is None or s.flat else 1 + .36 * math.exp(-((s.mx - s.cx(i)) / (s.slot * .85)) ** 2); d = t - s.sc[i]
            if abs(d) > .004: s.sc[i] += d * .30; busy = True
            else: s.sc[i] = t
        s.a.queue_draw()
        if not busy: s.tm = 0
        return busy
    def draw(s, w, c):
        c.set_operator(cairo.OPERATOR_SOURCE); c.set_source_rgba(0, 0, 0, 0); c.paint(); c.set_operator(cairo.OPERATOR_OVER); base = s.H - s.M - 14; z = min(s.z, s.slot * .76)
        if len(s.items) > s.pin: x = s.cx(s.pin) - s.slot / 2 - 7; c.set_source_rgba(.1, .03, 0, .45); c.rectangle(x, s.H - s.M - s.G + 14, 1.5, s.G - 28); c.fill(); c.set_source_rgba(1, .9, .8, .35); c.rectangle(x + 1.5, s.H - s.M - s.G + 14, 1, s.G - 28); c.fill()
        for i, (a, ws) in enumerate(s.items):
            k = a.get_id() if a else "?"; mv = s.pr and s.pr[2] and s.pr[0] == i; x = s.pr[1] if mv else s.cx(i); q = z * (1.18 if mv else s.sc[i]); t = s.hop.get(k); up = abs(math.sin((time.time() - t) * math.pi * 2)) * 15 * (1 - (time.time() - t)) if t else 0; y = base - q - up
            g = cairo.RadialGradient(x, 0, 0, x, 0, q * .56); g.add_color_stop_rgba(0, .12, .02, 0, 0 if plain() else .62); g.add_color_stop_rgba(1, .12, .02, 0, 0); c.save(); c.translate(0, base + 1); c.scale(1, .2); c.set_source(g); c.arc(x, 0, q * .56, 0, 7); c.fill(); c.restore()
            c.save(); c.translate(x - q / 2, y); c.scale(q / s.BIG, q / s.BIG); c.set_source_surface(s.pics[k], 0, 0); c.get_source().set_filter(cairo.FILTER_GOOD); c.paint(); c.restore()
            if ws:
                f = any(v["focus"] for v in ws); l = 18 if f else 6; rrect(c, x - l / 2, base + 5, l, 4, 2); c.set_source_rgba(1, .97, .9, 1 if f else .75); c.fill_preserve(); c.set_source_rgba(.2, .05, 0, .55); c.set_line_width(.8); c.stroke()
        i = s.at() if conf("docknames", "1") == "1" else None
        if i is not None:
            a, ws = s.items[i]; l = s.a.create_pango_layout(dn(a) if a else ws[0]["title"][:30]); l.set_font_description(Pango.FontDescription("Noto Sans SemiBold 10")); tw, th = l.get_pixel_size(); W = tw + 24; x = max(2, min(s.wd - W - 2, s.cx(i) - W / 2)); y = s.H - s.M - s.G - 37
            rrect(c, x, y, W, 27, 6 if plain() else 11); c.set_source_rgba(*((.11, .11, .11, .97) if plain() else (.09, .055, .04, .94))); c.fill_preserve(); c.set_source_rgba(*((1, 1, 1, .12) if plain() else (1, .62, .28, .75))); c.set_line_width(1.2); c.stroke(); c.move_to(x + 12, y + (27 - th) / 2); c.set_source_rgb(1, .93, .86); PangoCairo.show_layout(c, l)
    def press(s, w, e):
        s.mx = e.x; i = s.at()
        if i is None or i >= len(s.items) or e.type != Gdk.EventType.BUTTON_PRESS: return False
        a, ws = s.items[i]
        if e.button == 3: s.right(e, a, ws)
        elif e.button == 1: s.pr = [i, e.x, False]
        return True
    def start(s, a):
        k = a.get_id(); hop = conf("dockhop", "1") == "1"; i = next((i for i, (b, _) in enumerate(s.items) if b and b.get_id() == k), None); s.sh.wm.send(f"from {int(s.cx(i)) if i is not None else 0}"); s.hop.update({k: time.time()} if hop else {}); s.wake(); launch(a)
    def pinned(s, k, on):
        p = [x for x in pins() if x != k] + ([k] if on else []); conf_set("dock", " ".join(p)); s.sh.docks_fill(True)
    def click(s, a, ws):
        s.sh.hide()
        if not ws: a and s.start(a); return
        f = next((w for w in ws if w["focus"]), None)
        if f and len(ws) == 1: s.sh.wm.send(f"min {f['id']}")
        else: i = ws.index(f) + 1 if f else 0; s.sh.wm.send(f"focus {ws[i % len(ws)]['id']}")
    def right(s, e, a, ws):
        m = Gtk.Menu(); it = []
        if a: k = a.get_id(); on = k in pins(); it += [("Neues Fenster", lambda *_: s.start(a)), ("Auf den Desktop", lambda *_: s.sh.desk.add(a)), ("Aus dem Dock nehmen" if on else "Im Dock behalten", lambda *_: s.pinned(k, not on))]
        for w in ws: it.append((tr("Schließen: ") + w["title"][:30], lambda *_, i=w["id"]: s.sh.wm.send(f"close {i}")))
        for t, f in it: x = Gtk.MenuItem(label=tr(t)); x.connect("activate", f); m.append(x)
        m.show_all(); r = Gdk.Rectangle(); r.x, r.y, r.width, r.height = int(e.x) - 10, s.H - s.M - s.G, 20, 10; m.popup_at_rect(s.a.get_window(), r, Gdk.Gravity.NORTH, Gdk.Gravity.SOUTH, e); s.m = m
class Desk:
    """icons on the desktop: programs and files from the folder "Schreibtisch"; drag a frame to select, drag icons to move them"""
    CW, CH, IC = 104, 108, 56
    def sizes(s): z = max(32, min(96, int(conf("deskicon", "56") or 56))); s.IC = z; s.CW = z + 48; s.CH = z + 52
    def __init__(s, sh, scr=None, name=None):
        s.sh = sh; s.scr = scr; s.name = name or scr; s.guest = []; s.one = None; s.dir = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser("~/Desktop"); s.posf = os.path.expanduser("~/.config/tigercore-desktop.json"); s.items = []; s.sel = set(); s.frame = None; s.drag = None; s.hot = None; s.pics = {}
        if s.dir.rstrip("/") == os.path.expanduser("~").rstrip("/"): s.dir = os.path.expanduser("~/Desktop")
        if SECRET: s.dir = os.path.expanduser("~/.local/share/tigercore/geheimer-desktop"); s.posf = os.path.expanduser("~/.config/tigercore-geheim.json")
        s.base = s.posf; s.recall()
        try: os.makedirs(s.dir, exist_ok=True)
        except OSError: pass
        if SECRET and not scr and conf("deskinit2") != "1": [s.add(get_app(i)) for i in SAPPS]; conf_set("deskinit2", "1")
        if not SECRET and not scr and conf("deskinit") != "1":
            for i in [*(["tiger-setup.desktop"] if LIVE else []), "tiger-files.desktop", "firefox.desktop", "tiger-store.desktop", "tiger-settings.desktop"]: s.add(get_app(i))
            conf_set("deskinit", "1")
        s.sizes(); s.w = shell_window("tiger:desk" + ("@" + scr if scr else "")); s.w.set_resizable(True); s.w.set_default_size(1280, 770); s.a = Gtk.DrawingArea(); s.a.set_can_focus(True); s.w.add(s.a); M = Gdk.EventMask; s.a.add_events(M.BUTTON_PRESS_MASK | M.BUTTON_RELEASE_MASK | M.POINTER_MOTION_MASK | M.LEAVE_NOTIFY_MASK)
        s.a.connect("draw", s.draw); s.a.connect("button-press-event", s.press); s.a.connect("button-release-event", s.release); s.a.connect("motion-notify-event", s.motion); s.a.connect("leave-notify-event", lambda *_: s.over(None)); s.w.connect("key-press-event", s.key); s.a.connect("size-allocate", lambda *_: s.place()); s.a.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY | Gdk.DragAction.MOVE); s.a.drag_dest_add_uri_targets(); s.a.connect("drag-data-received", s.drop)
        s.mon = Gio.File.new_for_path(s.dir).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None); s.tm = 0; s.mon.connect("changed", lambda *_: s.later()); s.load(); s.w.show_all()
    def recall(s):
        """every screen remembers the places of its own icons"""
        s.pos = {}; s.posf = s.base if not s.scr and conf("deskall", "0") != "2" else s.base[:-5] + "-" + re.sub(r"[^\w-]", "_", s.name or "haupt") + ".json"
        for f in ([s.posf] if s.scr else [s.posf, s.base]):
            try: s.pos = {k: tuple(v) for k, v in json.load(open(f)).items()}; break
            except (OSError, ValueError, TypeError, AttributeError): pass
    def where(s, n=None):
        """mode "verteilt": which icon lies on which screen; n: this icon lies here from now on"""
        f = s.base[:-5] + "-wo.json"
        try: w = {k: v for k, v in json.load(open(f)).items() if isinstance(v, str)}
        except (OSError, ValueError, AttributeError): w = {}
        if n and s.name:
            w[n] = s.name; w = {k: v for k, v in w.items() if k == n or os.path.lexists(os.path.join(s.dir, k))}
            try: json.dump(w, open(f + ".neu", "w")); os.replace(f + ".neu", f)
            except OSError: pass
        return w
    def gone(s):
        s.mon.cancel(); s.tm and GLib.source_remove(s.tm); s.tm = 0; s.w.destroy()
    def later(s):
        if not s.tm: s.tm = GLib.timeout_add(250, lambda: (setattr(s, "tm", 0), s.load()) and False)
    def add(s, a):
        """put a program on the desktop"""
        f = a and a.get_filename()
        if not f: return
        t = os.path.join(s.dir, os.path.basename(f))
        try:
            with open(f, "rb") as i, open(t + ".neu", "wb") as o: o.write(i.read()); o.flush(); os.fsync(o.fileno()) # really on the disk, also when the power goes
            os.chmod(t + ".neu", 0o755); os.replace(t + ".neu", t)
        except (OSError, shutil.SameFileError) as e: say("Das hat nicht geklappt", str(getattr(e, "strerror", "") or e))
    def load(s):
        old = {i["f"] for i in s.items}; s.items = []
        try: names = sorted((n for n in os.listdir(s.dir) if not n.startswith(".")), key=str.lower)
        except OSError: names = []
        if conf("deskall", "0") == "2" and len(s.sh.desks) > 1: w = s.where(); others = {d.name for d in s.sh.desks if d is not s}; names = [n for n in names if (w.get(n) == s.name if s.scr else w.get(n) not in others)]
        for n in names[:300]:
            f = os.path.join(s.dir, n); a = None
            if n.endswith(".neu"): continue
            if n.endswith(".desktop") and os.path.isfile(f) and not os.path.getsize(f) and get_app(n): s.add(get_app(n)) # left empty by a power cut: heal it
            if n.endswith(".desktop") and os.access(f, os.X_OK): # only programs the user put here himself
                try: a = Gio.DesktopAppInfo.new_from_filename(f)
                except TypeError: a = None
            if a: t, g = a.get_display_name() or n[:-8], a.get_icon()
            elif os.path.isdir(f): t, g = n, Gio.ThemedIcon.new("folder")
            else: t, g = n, Gio.content_type_get_icon(Gio.content_type_guess(f, None)[0])
            k = g.to_string() if g else "?"
            if k not in s.pics: s.pics[k] = theme_pic(g, 96)
            s.items.append(dict(f=f, n=n, t=t, app=a, pic=s.pics[k]))
        s.sel &= {i["f"] for i in s.items}; s.place()
    def grid(s): return max(1, (s.a.get_allocated_width() - 24) // s.CW), max(1, (s.a.get_allocated_height() - 100) // s.CH)
    def place(s):
        c, r = s.grid(); used = set(); rest = []
        for i in s.items:
            p = s.pos.get(i["n"])
            if p and 0 <= p[0] < c and 0 <= p[1] < r and p not in used: i["p"] = p; used.add(p)
            else: rest.append(i)
        free = ((x, y) for x in range(c) for y in range(r) if (x, y) not in used)
        for i in rest: i["p"] = next(free, (c - 1, r - 1))
        s.a.queue_draw()
    def store(s):
        s.pos = {**{k: v for k, v in s.pos.items() if os.path.lexists(os.path.join(s.dir, k))}, **{i["n"]: i["p"] for i in s.items}}
        try: json.dump(s.pos, open(s.posf + ".neu", "w")); os.replace(s.posf + ".neu", s.posf)
        except OSError: pass
    def box(s, i): return 12 + i["p"][0] * s.CW, 12 + i["p"][1] * s.CH, s.CW - 8, s.CH - 8
    def at(s, x, y): return next((i for i in s.items if (lambda b: b[0] <= x < b[0] + b[2] and b[1] <= y < b[1] + b[3])(s.box(i))), None)
    def over(s, i):
        h = i["f"] if i else None
        if h != s.hot: s.hot = h; s.a.queue_draw()
        return False
    def press(s, w, e):
        s.a.grab_focus(); s.sh.hide(); i = s.at(e.x, e.y); add = e.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK)
        if conf("oneclick") == "1" and e.type == Gdk.EventType.BUTTON_PRESS and e.button == 1 and i and not add: s.one = i # opens when the button goes up, so that icons can still be moved
        if e.type == Gdk.EventType.DOUBLE_BUTTON_PRESS and e.button == 1: s.frame = s.drag = s.one = None; i and conf("oneclick") != "1" and s.open(i); return True
        if e.type != Gdk.EventType.BUTTON_PRESS: return True
        if i:
            if add and e.button == 1: s.sel ^= {i["f"]}
            elif i["f"] not in s.sel: s.sel = {i["f"]}
            if e.button == 1 and i["f"] in s.sel: s.drag = [e.x, e.y, 0, 0, i]
        else:
            if not add: s.sel = set()
            if e.button == 1: s.frame = [e.x, e.y, e.x, e.y, set(s.sel)]
        s.a.queue_draw()
        if e.button == 3: s.menu(e, i)
        return True
    def motion(s, w, e):
        if s.frame:
            s.frame[2:4] = [e.x, e.y]; x0, x1 = sorted((s.frame[0], e.x)); y0, y1 = sorted((s.frame[1], e.y)); s.sel = set(s.frame[4])
            for i in s.items:
                x, y, W, H = s.box(i)
                if x + 14 < x1 and x + W - 14 > x0 and y + 6 < y1 and y + H - 6 > y0: s.sel.add(i["f"])
            s.a.queue_draw()
        elif s.drag:
            dx, dy = e.x - s.drag[0], e.y - s.drag[1]
            if s.drag[2] or s.drag[3] or math.hypot(dx, dy) > 6: s.drag[2:4] = [dx, dy]; s.one = None; s.over_there(e); s.a.queue_draw()
        else: s.over(s.at(e.x, e.y))
        return True
    def there(s, e):
        """the desktop of another screen under the mouse, and how far away it is"""
        if conf("deskall", "0") != "2" or not s.sh.scr: return None, 0, 0
        o = {q["n"]: q for q in s.sh.scr}; a = o.get(s.name)
        if not a: return None, 0, 0
        top = lambda d: 0 if d.scr else 30
        X, Y = a["x"] + e.x, a["y"] + top(s) + e.y
        for d in s.sh.desks:
            q = o.get(d.name)
            if d is not s and q and q["x"] <= X < q["x"] + q["w"] and q["y"] <= Y < q["y"] + q["h"]: return d, a["x"] - q["x"], a["y"] + top(s) - q["y"] - top(d)
        return None, 0, 0
    def over_there(s, e):
        d, ox, oy = s.there(e)
        for q in s.sh.desks:
            g = [(i, s.box(i)[0] + s.drag[2] + ox, s.box(i)[1] + s.drag[3] + oy) for i in s.items if i["f"] in s.sel] if q is d else []
            if q is not s and (g or q.guest): q.guest = g; q.a.queue_draw()
    def release(s, w, e):
        if s.one and e.button == 1: i, s.one, s.drag = s.one, None, None; s.open(i); s.a.queue_draw(); return True
        d, ox, oy = s.there(e) if s.drag and (s.drag[2] or s.drag[3]) else (None, 0, 0)
        if d: # over to the other screen
            g = d.guest; d.guest = []; c, r = d.grid(); used = {i["p"] for i in d.items}
            for i, x, y in g:
                q = (min(c - 1, max(0, round((x - 12) / d.CW))), min(r - 1, max(0, round((y - 12) / d.CH)))); q = q if q not in used else min(((x, y) for x in range(c) for y in range(r) if (x, y) not in used), key=lambda z: abs(z[0] - q[0]) + abs(z[1] - q[1]), default=q); used.add(q); d.pos[i["n"]] = q; d.where(i["n"])
            s.drag = None; s.sel = set(); s.load(); s.store(); d.load(); d.store(); return True
        if s.drag and (s.drag[2] or s.drag[3]):
            c, r = s.grid(); lead = s.drag[4]["p"]; t = (min(c - 1, max(0, int((e.x - 12) // s.CW))), min(r - 1, max(0, int((e.y - 12) // s.CH)))); mv = [i for i in s.items if i["f"] in s.sel]; rest = [i for i in s.items if i["f"] not in s.sel]; used = {i["p"] for i in rest}
            into = next((i for i in rest if i["p"] == t and os.path.isdir(i["f"])), None)
            if into:
                for i in mv:
                    try: shutil.move(i["f"], into["f"])
                    except (OSError, shutil.Error) as x: say("Das hat nicht geklappt", str(x))
            else:
                for i in sorted(mv, key=lambda i: i is not s.drag[4]):
                    q = (min(c - 1, max(0, i["p"][0] + t[0] - lead[0])), min(r - 1, max(0, i["p"][1] + t[1] - lead[1]))); i["p"] = q if q not in used else min(((x, y) for x in range(c) for y in range(r) if (x, y) not in used), key=lambda z: abs(z[0] - q[0]) + abs(z[1] - q[1]), default=i["p"]); used.add(i["p"])
                s.store()
        s.frame = s.drag = None; s.a.queue_draw(); return True
    def drop(s, w, ctx, x, y, d, info, t):
        for u in d.get_uris() or []:
            f = Gio.File.new_for_uri(u).get_path()
            if f and os.path.dirname(f) != s.dir:
                try: shutil.copytree(f, os.path.join(s.dir, os.path.basename(f))) if os.path.isdir(f) else shutil.copy2(f, s.dir)
                except (OSError, shutil.Error) as e: say("Das hat nicht geklappt", str(getattr(e, "strerror", "") or e)); continue
                s.where(os.path.basename(f))
    def open(s, i):
        if i["app"]: a = get_app(i["n"]); s.sh.dock.start(a) if a else launch(i["app"])
        elif os.path.isdir(i["f"]): go(["tiger-files", i["f"]])
        else: go(["tiger-files", "--open", i["f"]])
    def trash(s):
        for i in s.items:
            if i["f"] in s.sel:
                try: os.remove(i["f"]) if i["app"] else Gio.File.new_for_path(i["f"]).trash(None)
                except (OSError, GLib.Error) as e: say("Das hat nicht geklappt", str(getattr(e, "message", "") or e))
    def key(s, w, e):
        k = e.keyval; c = e.state & Gdk.ModifierType.CONTROL_MASK
        if k == Gdk.KEY_Delete and s.sel: s.trash()
        elif k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter): [s.open(i) for i in s.items if i["f"] in s.sel][:0]
        elif c and k == Gdk.KEY_a: s.sel = {i["f"] for i in s.items}
        elif k == Gdk.KEY_Escape: s.sel = set()
        else: return False
        s.a.queue_draw(); return True
    def new(s):
        n, k = tr("Neuer Ordner"), 2; t = os.path.join(s.dir, n)
        while os.path.exists(t): t = os.path.join(s.dir, f"{n} {k}"); k += 1
        try: os.mkdir(t); s.where(os.path.basename(t))
        except OSError as e: say("Das hat nicht geklappt", e.strerror)
    def menu(s, e, i):
        def tidy(): s.pos = {}; s.place(); s.store()
        if i: it = [("Öffnen", lambda: [s.open(x) for x in s.items if x["f"] in s.sel]), ("Vom Desktop entfernen" if i["app"] else "In den Papierkorb", s.trash)]
        else: it = [("Neuer Ordner", s.new), ("Apps hinzufügen …", lambda: s.sh.toggle("menu")), ("Symbole ordnen", tidy), ("Hintergrund ändern", lambda: go("tiger-settings look")), ("Terminal öffnen", lambda: go("tiger-terminal")), ("Einstellungen", lambda: go("tiger-settings desk"))]
        popup(s, it, e)
    def draw(s, w, c):
        c.set_operator(cairo.OPERATOR_SOURCE); c.set_source_rgba(0, 0, 0, 0); c.paint(); c.set_operator(cairo.OPERATOR_OVER); m = mark(); mv = s.drag and (s.drag[2] or s.drag[3])
        for i, gx, gy in [(i, None, None) for i in sorted(s.items, key=lambda i: i["f"] in s.sel)] + s.guest:
            x, y, W, H = (gx, gy, s.CW - 8, s.CH - 8) if gx is not None else s.box(i); on = gx is not None or i["f"] in s.sel
            if mv and on and gx is None: x += s.drag[2]; y += s.drag[3]
            if on: rrect(c, x + .5, y + .5, W - 1, H - 1, 17); c.set_source_rgba(*m, .34); c.fill_preserve(); c.set_source_rgba(*m, .95); c.set_line_width(1.4); c.stroke()
            elif s.hot == i["f"]: rrect(c, x + .5, y + .5, W - 1, H - 1, 17); c.set_source_rgba(1, .85, .7, .13); c.fill_preserve(); c.set_source_rgba(1, .9, .8, .22); c.set_line_width(1); c.stroke()
            c.save(); c.translate(x + (W - s.IC) / 2, y + 7); k = s.IC / 96; c.scale(k, k); c.set_source_surface(i["pic"], 0, 0); c.get_source().set_filter(cairo.FILTER_GOOD); c.paint(); c.restore()
            l = s.a.create_pango_layout(tr(i["t"])); l.set_font_description(Pango.FontDescription("Noto Sans SemiBold 9")); l.set_width(int((W - 8) * Pango.SCALE)); l.set_alignment(Pango.Alignment.CENTER); l.set_ellipsize(Pango.EllipsizeMode.END); l.set_height(-2); l.set_wrap(Pango.WrapMode.WORD_CHAR); c.move_to(x + 4, y + s.IC + 10); PangoCairo.layout_path(c, l); c.set_source_rgba(.05, .02, .01, .72); c.set_line_width(3); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke(); c.move_to(x + 4, y + s.IC + 10); c.set_source_rgb(1, .96, .92); PangoCairo.show_layout(c, l)
        if s.frame: x0, x1 = sorted((s.frame[0], s.frame[2])); y0, y1 = sorted((s.frame[1], s.frame[3])); rrect(c, x0 + .5, y0 + .5, max(1, x1 - x0), max(1, y1 - y0), min(8, (x1 - x0) / 2, (y1 - y0) / 2)); c.set_source_rgba(*m, .20); c.fill_preserve(); c.set_source_rgba(*m, .95); c.set_line_width(1.5); c.stroke()
def popup(o, items, e):
    o.mn = Gtk.Menu()
    for t, fn in items: x = Gtk.MenuItem(label=tr(t)); x.connect("activate", lambda *_, fn=fn: fn()); o.mn.append(x)
    o.mn.show_all(); o.mn.popup_at_pointer(e)
class Widget:
    """clock and computer values on the desktop"""
    def __init__(s, sh):
        s.w = shell_window("tiger:widget"); s.a = Gtk.DrawingArea(); s.a.set_size_request(300, 292); s.w.add(s.a); s.a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); s.a.connect("button-press-event", s.press); s.a.connect("draw", s.draw); s.party = 0; s.cpu = 0; s.old = (0, 0); s.val = [0, 0, 0]; s.last = ""; s.read(); s.w.show_all(); GLib.timeout_add_seconds(2, s.read)
    def read(s):
        t = time.localtime()
        if (t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min) == (1, 1, 0, 0) and s.party != t.tm_year: s.party = t.tm_year; go("tiger-feuerwerk")
        try: f = [int(x) for x in open("/proc/stat").readline().split()[1:9]]; idle, al = f[3] + f[4], sum(f); d = al - s.old[1]; s.cpu = 1 - (idle - s.old[0]) / d if d and s.old[1] else s.cpu; s.old = (idle, al)
        except (OSError, ValueError): pass
        m = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}; v = os.statvfs(os.path.expanduser("~")); n = [round(max(0, min(1, x)), 2) for x in (s.cpu, 1 - m["MemAvailable"] / m["MemTotal"], 1 - v.f_bavail / max(1, v.f_blocks))]; t = time.strftime("%H:%M")
        if n != s.val or t != s.last: s.val, s.last = n, t; s.a.queue_draw()
        return True
    def press(s, w, e):
        if e.button == 3: popup(s, [("Uhr entfernen", lambda: (conf_set("widget", "0"), s.w.hide())), ("Nach links", lambda: s.move("links")), ("In die Mitte", lambda: s.move("mitte")), ("Nach rechts", lambda: s.move("rechts")), ("Einstellungen", lambda: go("tiger-settings desk"))], e)
        return True
    def move(s, p): conf_set("widgetpos", p); WMSEND(f"widget {('rechts', 'mitte', 'links').index(p)}")
    def text(s, c, t, font, y, col, x=None):
        l = s.a.create_pango_layout(tr(t)); l.set_font_description(Pango.FontDescription(font)); w, h = l.get_pixel_size(); X = (300 - w) / 2 if x is None else x - w / 2; c.move_to(X, y); c.set_source(col) if isinstance(col, cairo.Pattern) else c.set_source_rgba(*col); PangoCairo.show_layout(c, l); return h
    def draw(s, w, c):
        t = time.localtime(); h = t.tm_hour; s.text(c, conf("spruch")[:34] or "Gute Nacht" if conf("spruch") or h < 5 or h > 22 else "Guten Morgen" if h < 11 else "Guten Tag" if h < 18 else "Guten Abend" if (t.tm_mon, t.tm_mday) != (12, 31) else "Guten Rutsch!", "Noto Sans SemiBold 12", 20, (1, .86, .74, .95))
        g = cairo.LinearGradient(50, 50, 250, 140); [g.add_color_stop_rgb(*q) for q in (((0, .75, 1, .98), (.5, .1, .9, .95), (1, 1, .18, .7)) if SECRET else ((0, *tint(1, .84, .45)), (.5, *tint(1, .56, .15)), (1, *tint(1, .30, .06))))]; tx = clock(t).split(" "); s.text(c, tx[0], "Noto Sans Light 54" if plain() else "Noto Sans Black 54", 32, (1, 1, 1, .96) if plain() else g)
        s.text(c, date(t), "Noto Sans Medium 12", 132, (1, .95, .9, .95))
        if conf("widgetvals", "1") != "1": return False
        for i, (n, v) in enumerate(zip(("Prozessor", "RAM", "Speicher"), s.val)):
            x, y, r = 58 + i * 92, 212, 29; c.new_path(); c.set_line_width(4 if plain() else 7); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgba(1, .85, .7, .15); c.arc(x, y, r, 0, 7); c.stroke(); g = cairo.LinearGradient(x - r, y - r, x + r, y + r); [g.add_color_stop_rgb(*q) for q in (((0, .2, 1, .95), (1, 1, .18, .7)) if SECRET else ((0, 1, 1, 1), (1, .9, .9, .9)) if plain() else ((0, *tint(1, .80, .38)), (1, *tint(1, .34, .05))))]; c.set_source(g); c.new_path(); c.arc(x, y, r, -math.pi / 2, -math.pi / 2 + max(.03, v) * 2 * math.pi); c.stroke(); s.text(c, f"{v * 100:.0f}%", "Noto Sans Bold 10", y - 9, (1, .95, .9, 1), x); s.text(c, n, "Noto Sans 9", y + 41, (1, .88, .78, .8), x)
class Upd:
    """small button in the lower right corner; the number shows how many updates wait"""
    def __init__(s, sh):
        s.sh = sh; s.a = Gtk.DrawingArea(); s.a.set_size_request(40, 28); s.a.set_tooltip_text("Update"); s.a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK); s.n = 0; s.busy = False; s.hot = False; s.turn = 0; s.tm = 0
        s.a.connect("draw", s.draw); s.a.connect("button-press-event", lambda *_: s.click() or True); s.a.connect("enter-notify-event", lambda *_: s.over(True)); s.a.connect("leave-notify-event", lambda *_: s.over(False)); s.look(); GLib.timeout_add_seconds(2, s.look)
    def over(s, h): s.hot = h; s.a.queue_draw(); return False
    def click(s):
        s.sh.hide(); s.spin(1); w = next((w for w in s.sh.wm.wins if w["app"] == "tiger-update"), None)
        s.sh.wm.send(f"focus {w['id']}") if w else go("tiger-update")
    def spin(s, rounds=0):
        s.end = max(getattr(s, "end", 0), time.time() + rounds)
        if not s.tm: s.tm = GLib.timeout_add(20, s.step)
    def step(s):
        s.turn += .12; s.a.queue_draw(); on = s.busy or time.time() < s.end
        if not on: s.turn = 0; s.tm = 0
        return on
    def look(s):
        st = updates(); n = len(st["list"]); b = st["check"] == "suche" or st["state"].startswith("laden")
        if b and not s.busy: s.busy = True; s.spin()
        s.busy = b
        if n != s.n: s.n = n; s.a.queue_draw()
        return True
    def draw(s, w, c):
        h = s.a.get_allocated_height()
        if s.hot: rrect(c, 3, h / 2 - 12, 34, 24, 9); c.set_source_rgba(1, .65, .35, .24); c.fill()
        c.save(); c.translate(19, h / 2 + .5); c.rotate(s.turn); r = 11.5; k = .62; c.scale(k, k); c.set_line_cap(cairo.LINE_CAP_ROUND)
        for col, dy, lw in (((.2, .05, 0, .45), 1.6, 4), (((.94, .94, .94, 1) if plain() else (1, .62, .22, 1)), 0, 3.9)):
            c.set_source_rgba(*col)
            for a in (0, math.pi):
                c.save(); c.translate(0, dy); c.rotate(a); c.set_line_width(lw); c.new_path(); c.arc(0, 0, r, math.radians(200), math.radians(325)); c.stroke(); x, y = r * math.cos(math.radians(340)), r * math.sin(math.radians(340)); c.move_to(x + 4.6, y - 5.6); c.line_to(x + 3, y + 4); c.line_to(x - 6, y + .4); c.close_path(); c.fill(); c.restore()
        c.restore()
        if s.n:
            t = str(min(s.n, 99)); l = s.a.create_pango_layout(tr(t)); l.set_font_description(Pango.FontDescription("Noto Sans Bold 8")); tw, th = l.get_pixel_size(); W = max(16, tw + 8); y = h / 2 - 14; c.new_path(); rrect(c, 41 - W, y, W, 16, 8); c.set_source_rgb(.91, .13, .05); c.fill_preserve(); c.set_source_rgb(.05, .02, .01); c.set_line_width(1.3); c.stroke(); c.move_to(41 - W / 2 - tw / 2, y + 8 - th / 2); c.set_source_rgb(1, 1, 1); PangoCairo.show_layout(c, l)
def rechne(t):
    """a sum like 12*(3+4) or 15% von 80; None when it is none"""
    import ast, operator as o; t = t.strip().lower().replace(",", ".").replace("x", "*").replace("×", "*").replace("÷", "/").replace(":", "/").replace("^", "**").replace("% von", "/100*").replace("%", "/100").lstrip("=")
    if not t or len(t) > 60 or not any(c.isdigit() for c in t) or not any(c in "+-*/" for c in t[1:]) or not set(t) <= set("0123456789.+-*/() "): return None
    ops = {ast.Add: o.add, ast.Sub: o.sub, ast.Mult: o.mul, ast.Div: o.truediv, ast.FloorDiv: o.floordiv, ast.Pow: lambda a, b: a ** b if abs(b) <= 64 and abs(a) < 1e6 else 1 / 0}
    def e(n):
        if isinstance(n, ast.Expression): return e(n.body)
        if isinstance(n, ast.Constant): return n.value
        if isinstance(n, ast.UnaryOp): return -e(n.operand) if isinstance(n.op, ast.USub) else e(n.operand)
        return ops[type(n.op)](e(n.left), e(n.right))
    try: z = e(ast.parse(t, mode="eval")); return (str(int(z)) if z == int(z) and abs(z) < 1e15 else f"{z:.8g}").replace(".", ",")
    except (SyntaxError, KeyError, ZeroDivisionError, OverflowError, ValueError, TypeError, AttributeError): return None
class Menu:
    def __init__(s, sh):
        s.sh = sh; s.w = shell_window("tiger:menu"); v = cls(box(True, 14), "pop"); v.set_size_request(640, 580); s.w.add(v); s.q = Gtk.Entry(placeholder_text=tr("Apps, Dateien und Einstellungen suchen oder rechnen …")); s.files = []; s.ft = 0; s.more = box(True, 2); s.q.connect("changed", lambda *_: s.fill()); s.q.connect("activate", lambda *_: s.first()); v.pack_start(s.q, False, False, 0); v.pack_start(s.more, False, False, 0); s.more.set_no_show_all(True)
        s.f = Gtk.FlowBox(max_children_per_line=5, min_children_per_line=5, homogeneous=True, selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START, row_spacing=4, column_spacing=4); v.pack_start(scroll(s.f), True, True, 0)
        h = box(False, 8); h.pack_start(face_pic(38), False, False, 0); h.pack_start(label("Gast" if LIVE else GLib.get_real_name() if GLib.get_real_name() not in ("", "Unknown") else GLib.get_user_name(), "h2", ell=20), False, False, 0)
        for t, i, f in (("Ausschalten", "system-shutdown-symbolic", "poweroff"), ("Neu starten", "system-reboot-symbolic", "reboot"), ("Abmelden", "system-log-out-symbolic", "logout")): h.pack_end(button("", lambda f=f, t=t: s.power(f, t), "gray", icon=i, size=18, tip=t), False, False, 0)
        v.pack_start(h, False, False, 0); s.w.connect("key-press-event", lambda w, e: sh.hide() or True if e.keyval == Gdk.KEY_Escape else False); s.pages = v
    def power(s, f, t):
        s.sh.hide(); d = Gtk.Window(title=tr(t)); d.set_resizable(False); b = box(True, 14); b.set_border_width(24); d.add(b); b.pack_start(label(t + "?", "h1"), False, False, 0); b.pack_start(label("Speichere vorher deine Sachen.", "dim"), False, False, 0); r = box(False, 10); b.pack_start(r, False, False, 0)
        def do():
            d.destroy(); s.sh.wm.send("quit") if f == "logout" else down(f)
        r.pack_start(button(t, do), False, False, 0); r.pack_start(button("Abbrechen", d.destroy, "gray"), False, False, 0); d.show_all()
    def fill(s):
        for c in s.f.get_children(): s.f.remove(c); c.destroy()
        q = s.q.get_text().lower(); s.hits = []
        for a in apps():
            n = dn(a); txt = " ".join([n, a.get_display_name() or "", a.get_description() or "", " ".join(a.get_keywords() or [])]).lower()
            if q and q not in txt: continue
            s.hits.append(a); b = cls(Gtk.Button(), "flat", "tile"); l = label(n, "small", x=.5); l.set_ellipsize(Pango.EllipsizeMode.END); l.set_max_width_chars(11); l.set_lines(2); l.set_line_wrap(True); l.set_justify(Gtk.Justification.CENTER); b.add(box(True, 6, icon(a.get_icon() or "application-x-executable", 56), l)); b.set_tooltip_text(a.get_description() or n); b.connect("button-press-event", lambda w, e, a=a: s.right(e, a)); b.connect("clicked", lambda *_, a=a: s.start(a)); s.f.add(b)
        s.hits.sort(key=lambda a: not dn(a).lower().startswith(q)); s.f.show_all(); s.extra(q)
    def extra(s, q):
        """everything that is no app: sums, settings, files, internet"""
        for c in s.more.get_children(): s.more.remove(c); c.destroy()
        s.top = []
        if not q: s.more.hide(); return
        rows = []; z = rechne(q)
        if z: rows.append(("accessories-calculator", f"{q.strip()} = {z}", "Enter kopiert das Ergebnis", lambda: (Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(z, -1), Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).store(), say("Kopiert", z))))
        if len(q) > 1:
            rows += [(i, tr(n), "Einstellungen", lambda k=k: go(["tiger-settings", k])) for k, n, i, w in PAGES if q in f"{n} {tr(n)} {w}".lower()][:3]
            rows += [("folder" if d else "text-x-generic", n, p.replace(os.path.expanduser("~"), "~"), lambda p=p, n=n, d=d: go(["tiger-files", p + "/" + n]) if d else go(["xdg-open", p + "/" + n])) for n, p, d in sorted((f for f in s.files if q in f[0].lower()), key=lambda f: (not f[0].lower().startswith(q), len(f[1]), f[0]))[:4]]
            if not z: rows.append(("web-browser", tr("Im Internet suchen: {}").format(s.q.get_text()), "", lambda t=s.q.get_text(): go(["xdg-open", "https://duckduckgo.com/?q=" + GLib.uri_escape_string(t, None, True)])))
        for i, t, u, f in rows[:8]:
            b = cls(Gtk.Button(), "flat"); h = box(False, 12, icon(i, 26), label(t, ell=44)); l = label(u, "dim", "small", ell=30); h.pack_end(l, False, False, 0); b.add(h); run_ = lambda *_, f=f: (s.sh.hide(), f()); b.connect("clicked", run_); s.top.append(run_); s.more.pack_start(b, False, False, 0)
        s.first_row = bool(z); s.more.set_no_show_all(False); s.more.show_all(); s.more.set_no_show_all(True)
    def scan(s):
        """names of the own files, read in the background and kept for a minute"""
        if time.time() - s.ft < 60: return
        s.ft = time.time(); import threading
        def w():
            r = []; h = os.path.expanduser("~"); t0 = time.time()
            for d, ds, fs in os.walk(h):
                ds[:] = [x for x in ds if x[0] != "." and x not in ("node_modules", "__pycache__")]
                if d.count("/") - h.count("/") >= 6: ds[:] = []
                r += [(x, d, True) for x in ds] + [(x, d, False) for x in fs if x[0] != "."]
                if len(r) > 60000 or time.time() - t0 > 15: break
            GLib.idle_add(lambda: setattr(s, "files", r) or (s.q.get_text() and s.extra(s.q.get_text().lower())) and False)
        threading.Thread(target=w, daemon=True).start()
    def right(s, e, a):
        if e.button != 3: return False
        k = a.get_id(); on = k in pins()
        popup(s, [("Öffnen", lambda: s.start(a)), ("Auf den Desktop", lambda: s.sh.desk.add(a)), ("Aus dem Dock nehmen" if on else "Im Dock behalten", lambda: s.sh.dock.pinned(k, not on))], e); return True
    def first(s):
        q = s.q.get_text().lower()
        if getattr(s, "top", None) and (s.first_row or not s.hits or not any(q in dn(a).lower() for a in s.hits[:1])): s.top[0]()
        elif s.hits: s.start(s.hits[0])
    def start(s, a): s.sh.hide(); s.sh.dock.start(a)
    def open(s): s.q.set_text(""); s.scan(); s.fill(); s.w.show_all(); s.q.grab_focus()
class Quick:
    """control panel: round switches, sliders, calendar"""
    def __init__(s, sh):
        s.sh = sh; s.w = shell_window("tiger:quick"); s.v = cls(box(True, 14), "pop"); s.v.set_size_request(384, -1); s.w.add(s.v); s.w.connect("key-press-event", lambda w, e: sh.hide() or True if e.keyval == Gdk.KEY_Escape else False)
    def slide(s, i, val, f, tip):
        z = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1); z.set_draw_value(False); z.set_value(val or 0); z.set_sensitive(val is not None); p = label(f"{val:.0f}%" if val is not None else "aus", "small"); p.set_width_chars(5); p.set_xalign(1); z.connect("value-changed", lambda w: (p.set_text(f"{w.get_value():.0f}%"), f(w.get_value()))); h = box(False, 12, cls(box(False, 0, icon(i, 18)), "chip")); h.set_tooltip_text(tip); h.pack_start(z, True, True, 0); h.pack_start(p, False, False, 0); return h
    def open(s):
        for c in s.v.get_children(): s.v.remove(c); c.destroy()
        t, n = net(); wifi = run("nmcli", "radio", "wifi") == "enabled"; prof = run("tiger-tempo", "get"); nu = len(updates()["list"]); hd = box(False, 12, icon(SHARE + "/badge.png", 42), box(True, 0, label("Gast" if LIVE else GLib.get_user_name(), "h2", ell=16), label("TigerCoreOS 27", "dim", "small")))
        for i, tip, f in (("system-shutdown-symbolic", "Ausschalten", lambda: s.sh.menu.power("poweroff", "Ausschalten")), ("emblem-system-symbolic", "Einstellungen", lambda: (s.sh.hide(), go("tiger-settings")))): hd.pack_end(button("", f, "gray", "round", icon=i, size=18, tip=tip), False, False, 0)
        s.v.pack_start(hd, False, False, 0); r = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True); s.v.pack_start(r, False, False, 0)
        def tile(x, y, i, a, b, on, f): bt = cls(Gtk.Button(), "switchtile", *(["on"] if on else [])); ch = cls(box(False, 0, icon(i, 20)), "chip"); ch.set_valign(3); tx = box(True, 0, label(a, "tt", ell=13), label(b, "ts", ell=16)); tx.set_valign(3); bt.add(box(False, 11, ch, tx)); bt.connect("clicked", lambda *_: f()); r.attach(bt, x, y, 1, 1)
        tile(0, 0, "network-wired-symbolic" if t == "ethernet" else "network-wireless-symbolic", "Internet", n or "nicht verbunden", bool(t), lambda: (s.sh.hide(), go("tiger-settings internet"))); tile(1, 0, "network-wireless-symbolic", "WLAN", "an" if wifi else "aus", wifi, lambda: (run("nmcli", "radio", "wifi", "off" if wifi else "on"), s.open()))
        tile(0, 1, "applications-games-symbolic", "Gaming", "an" if prof == "performance" else "aus", prof == "performance", lambda: (run("tiger-tempo", "set", "balanced" if prof == "performance" else "performance"), s.open())); tile(1, 1, "software-update-available-symbolic", "Update", f"{nu} bereit" if nu else "suchen", nu > 0, lambda: s.sh.bar.upd.click())
        tile(0, 2, "camera-photo-symbolic", "Foto", "vom Bildschirm", False, lambda: (s.sh.hide(), GLib.timeout_add(500, lambda: go("tiger-shot --save") or False))); tile(1, 2, "preferences-desktop-wallpaper-symbolic", "Hintergrund", "ändern", False, lambda: (s.sh.hide(), go("tiger-settings look")))
        v, m = volume(); k = cls(box(True, 10), "card"); s.v.pack_start(k, False, False, 0); k.pack_start(s.slide("audio-volume-muted-symbolic" if m else "audio-volume-high-symbolic", None if v is None else v * 100, lambda x: (go(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"]), go(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{x:.0f}%"])), "Lautstärke"), False, False, 0); li = run("tiger-licht")
        if li.isdigit(): k.pack_start(s.slide("display-brightness-symbolic", int(li), lambda x: go(["tiger-licht", f"{max(5, x):.0f}"]), "Helligkeit"), False, False, 0)
        s.v.pack_start(Gtk.Calendar(), False, False, 0); s.w.show_all(); s.w.resize(1, 1)
SPIELT = lambda: False # true while a game is in front
class Notes:
    XML = """<node><interface name="org.freedesktop.Notifications"><method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{sv}" direction="in"/><arg type="i" direction="in"/><arg type="u" direction="out"/></method><method name="CloseNotification"><arg type="u" direction="in"/></method><method name="GetCapabilities"><arg type="as" direction="out"/></method><method name="GetServerInformation"><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/><arg type="s" direction="out"/></method><signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal><signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal></interface></node>"""
    def __init__(s):
        s.n = 0; s.cards = {}; s.w = shell_window("tiger:toast"); s.v = box(True, 8); s.w.add(s.v); s.w.set_accept_focus(False); s.con = None; Gio.bus_own_name(Gio.BusType.SESSION, "org.freedesktop.Notifications", 0, s.bus, None, None)
    def bus(s, c, n): s.con = c; c.register_object("/org/freedesktop/Notifications", Gio.DBusNodeInfo.new_for_xml(s.XML).interfaces[0], s.call, None, None)
    def call(s, c, snd, path, i, m, p, inv):
        if m == "Notify":
            app, rep, ic, t, b, act, hints, to = p.unpack(); nid = rep or s.n + 1; s.n = max(s.n, nid); s.show(nid, app, ic, t, b, act, to); inv.return_value(GLib.Variant("(u)", (nid,)))
        elif m == "CloseNotification": s.close(p.unpack()[0], 3); inv.return_value(None)
        elif m == "GetCapabilities": inv.return_value(GLib.Variant("(as)", (["body", "actions"],)))
        else: inv.return_value(GLib.Variant("(ssss)", ("TigerCoreOS", "LUKII", "27", "1.2")))
    def emit(s, n, a): s.con and s.con.emit_signal(None, "/org/freedesktop/Notifications", "org.freedesktop.Notifications", n, a)
    def show(s, nid, app, ic, t, b, act, to):
        if nid in s.cards: s.v.remove(s.cards.pop(nid))
        if (conf("dnd") == "1" or SPIELT()) and app != "TigerCoreOS": return
        import re; b = re.sub(r"<[^>]+>", "", b); f = cls(Gtk.EventBox(), "toast"); f.set_size_request(340, -1); v = box(True, 4, label(t, "h2", wrap=True, chars=32))
        if b: v.pack_start(label(b[:300], "dim", wrap=True, chars=36), False, False, 0)
        if len(act) > 1:
            r = box(False, 8)
            for k, l in zip(act[::2], act[1::2]):
                if k != "default": r.pack_start(button(l, lambda k=k: (s.emit("ActionInvoked", GLib.Variant("(us)", (nid, k))), s.close(nid, 2))), False, False, 0)
            v.pack_start(r, False, False, 4)
        inner = box(False, 12, icon(ic if ic and (ic.startswith("/") and os.path.exists(ic) or not "/" in ic) else SHARE + "/badge.png", 36), v); inner.set_border_width(17); f.add(inner); f.connect("button-press-event", lambda *_: (("default" in act[::2]) and s.emit("ActionInvoked", GLib.Variant("(us)", (nid, "default"))), s.close(nid, 2))); s.cards[nid] = f; s.v.pack_start(f, False, False, 0); s.w.show_all(); s.w.resize(1, 1)
        GLib.timeout_add(to if to > 0 else int(conf("notetime", "6") or 6) * 1000, lambda: s.close(nid, 1, f) or False)
    def close(s, nid, why, f=None):
        c = s.cards.get(nid)
        if not c or (f and c is not f): return
        del s.cards[nid]; s.v.remove(c); s.emit("NotificationClosed", GLib.Variant("(uu)", (nid, why))); s.w.resize(1, 1)
        if not s.cards: s.w.hide()
def screens_put(wm):
    """arrangement of the screens as chosen in the settings"""
    try: d = json.loads(conf("screens") or "{}")
    except ValueError: d = {}
    for n, x in d.items():
        if x.get("mode"): wm.send(f"mode {n} {x['mode']}")
        if "x" in x: wm.send(f"place {n} {int(x['x'])} {int(x['y'])}")
        if x.get("main"): wm.send(f"main {n}")
WMSEND = lambda t: None
class Guard:
    """TigerSchutz: looks at every new file in Downloads once the antivirus is set up"""
    def __init__(s):
        s.q = []; s.busy = False; d = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or os.path.expanduser("~/Downloads"); s.seen = {}
        try: os.makedirs(d, exist_ok=True); s.m = Gio.File.new_for_path(d).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None); s.m.connect("changed", s.ev)
        except (OSError, GLib.Error): pass
    def ev(s, m, f, o, t):
        E = Gio.FileMonitorEvent; p = (o or f).get_path() if t in (E.RENAMED, E.MOVED_IN) else f.get_path()
        if t not in (E.CHANGES_DONE_HINT, E.RENAMED, E.MOVED_IN) or not p or p.endswith((".part", ".crdownload", ".tmp")) or conf("autoscan", "1") != "1": return
        GLib.timeout_add(1500, lambda: s.add(p) and False)
    def add(s, p):
        try: k = (os.path.getmtime(p), os.path.getsize(p))
        except OSError: return
        if os.path.isfile(p) and k[1] and not os.path.exists(p + ".part") and s.seen.get(p) != k: s.seen[p] = k; s.q.append(p); s.next()
    def next(s):
        if s.busy or not s.q or not shutil.which("clamscan"): return
        s.busy = True; go(["tiger-schutz", "--leise", *s.q]); s.q = []; GLib.timeout_add_seconds(20, lambda: (setattr(s, "busy", False), s.next()) and False)
class Shell:
    def __init__(s):
        s.open = None; s.wm = WM(s.event); s.menu = Menu(s); s.quick = Quick(s); s.clips = Clips(s); s.bar = Bar(s); s.scr = []; s.got = []; s.setup = None; s.docks = []; s.desks = []; s.dock = Dock(s); s.docks = [s.dock]; s.desk = Desk(s); s.desks = [s.desk]; s.widget = Widget(s); s.notes = Notes(); s.t = 0; w = SHARE + "/geheim/neon.png" if SECRET else conf("wallpaper"); s.wm.send(f"theme {int(SECRET)}"); s.wm.send("wallpaper " + SHARE + "/wallpaper.png") if not w else None; w and os.path.exists(w) and s.wm.send("wallpaper " + w); s.wm.send("list"); s.apply()
        if not conf("lang"): GLib.timeout_add(700, lambda: go("tiger-hallo") or False)
        elif LIVE and conf("willkommen") != "1": conf_set("willkommen", "1"); GLib.timeout_add(1500, lambda: go("tiger-welcome") or False)
        a = os.path.expanduser("~/.config/autostart")
        if os.path.isdir(a) and not os.path.exists(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "tiger-autostart")):
            open(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "tiger-autostart"), "w").close()
            for f in sorted(os.listdir(a)):
                try: x = f.endswith(".desktop") and Gio.DesktopAppInfo.new_from_filename(os.path.join(a, f)); x and GLib.timeout_add(2500, lambda x=x: launch(x) and False)
                except TypeError: pass
        if os.environ.get("TIGER_TURBO") and not os.path.exists(os.path.expanduser("~/.config/tigercore-3d-ok")): GLib.timeout_add(2500, lambda: go([sys.executable, SHARE + "/shell/start.py", "tiger-3d"]) or False)
        if conf("tempo") != "fertig" and battery()[0] is None: conf_set("tempo", "fertig"); go(["tiger-tempo", "set", "performance"]) # a PC with a plug does not have to save; only once, later the choice of the user counts
        global SPIELT; s.spiel = spiel.Spiel(s); SPIELT = lambda: s.spiel.on and s.spiel.front; s.guard = Guard(); s.slide = 0; GLib.timeout_add_seconds(30, s.wallslide)
        Gio.AppInfoMonitor.get().connect("changed", lambda *_: s.docks_fill(True))
    def apply(s):
        if (conf("lang") or "de") != tr.lang or os.path.exists(SFLAG) != SECRET: os.execv(sys.executable, [sys.executable, os.path.realpath(__file__)])
        global WMSEND; WMSEND = s.wm.send; [(d.sizes(), d.place()) for d in s.desks]; n = lambda k, d: int(conf(k, str(d)) or d)
        for l in (f"night {n('night', 0)}", f"slow {n('slow', 100)}", f"side {n('side', 0)}", f"repeat {n('rate', 28)} {n('delay', 450)}", f"dockstay {n('dockstay', 1)} {n('dockmaus', 0)}", f"widget {dict(rechts=0, mitte=1, links=2).get(conf('widgetpos'), 0)}"): s.wm.send(l)
        screens_put(s.wm); s.bar.tick(); s.widget.a.queue_draw()
        [(d.w.set_visible(conf("desk", "1") == "1"), d.a.queue_draw()) for d in s.desks]; css_load(); s.wm.send(look_line()); s.widget.a.queue_draw(); s.wm.send("screens?"); s.wm.send(pointer_env()); t = Gtk.Settings.get_default(); t.set_property("gtk-cursor-theme-name", pointer()[0]); t.set_property("gtk-cursor-theme-size", pointer()[1]); s.wm.send(live_line()); hasattr(s, "spiel") and (s.spiel.on and s.wm.send("night 0"), s.spiel.windows(s.wm.wins))
        s.docks_fill(True); s.widget.w.set_visible(conf("widget", "1") == "1"); s.wm.send("anim " + (conf("anim") or "1")); s.wm.send(f"mouse {conf('mspeed') or 0} {conf('mleft') or 0} {conf('mnatural') or 0}"); k = conf("kbd"); k and s.wm.send("kbd " + k)
    def docks_fill(s, new=False):
        for d in s.docks:
            if new: d.key = None
            d.fill(s.wm.wins)
    def screens(s):
        """a dock and a desktop for every further screen, as chosen in the settings"""
        s.scr, s.got = s.got, []; m = next((q for q in s.scr if q["main"]), None)
        if not m: return
        ex = list(dict.fromkeys(q["n"] for q in s.scr if (q["x"], q["y"]) != (m["x"], m["y"]))); dk = ex if conf("dockall", "0") == "1" else []; al = conf("deskall", "0"); ds = ex if al in ("1", "2") else []; new = (m["n"], dk, ds, al)
        if new == s.setup: return
        s.setup = new; [d.gone() for d in s.docks[1:] + s.desks[1:]]; s.desk.name = m["n"]; s.docks = [s.dock] + [Dock(s, n) for n in dk]; s.desks = [s.desk]
        for n in ds: d = Desk(s, n); s.desks.append(d); d.w.set_visible(conf("desk", "1") == "1")
        s.desk.recall(); [d.load() for d in s.desks]; s.docks_fill(True)
    def wallslide(s):
        m = int(conf("wallslide", "0") or 0); d = SHARE + "/wallpapers"
        if m and not SECRET and time.time() - s.slide > m * 60 and os.path.isdir(d):
            if s.slide: f = sorted(os.listdir(d)); c = os.path.basename(conf("wallpaper")); p = os.path.join(d, f[(f.index(c) + 1) % len(f)] if c in f else f[0]); conf_set("wallpaper", p); s.wm.send("wallpaper " + p); s.wm.send(live_line())
            s.slide = time.time()
        return True
    def hide(s):
        if s.open: s.open.w.hide(); s.open = None; s.t = time.time()
    def toggle(s, n):
        p = getattr(s, n); was = s.open
        s.hide()
        if was is not p: s.open = p; p.open()
    def event(s, e):
        if e == "windows": hasattr(s, "spiel") and s.spiel.windows(s.wm.wins); s.docks_fill(); f = next((w for w in s.wm.wins if w["focus"]), None); a = f and app_for(f["app"]); s.bar.name.set_text((dn(a) if a else f["title"]) if f else "TigerCoreOS")
        elif e == "reload": s.apply()
        elif e == "screens": screens_put(s.wm); s.wm.send("screens?")
        elif e.startswith("screen\t"):
            f = e.split("\t")
            if len(f) > 7: s.got.append(dict(n=f[1], x=int(f[3]), y=int(f[4]), w=int(f[5]), h=int(f[6]), main=f[7] == "1"))
        elif e == "screens.": s.screens()
        elif e == "menu": s.toggle("menu")
        elif e.startswith("fps "): hasattr(s, "spiel") and s.spiel.fps(int(e[4:]))
        elif e == "hud": conf_set("fpshud", "0" if conf("fpshud", "0") == "1" else "1"); s.spiel.hud(); s.spiel.tick()
        elif e == "clip": hasattr(s, "clips") and s.clips.take()
        elif e in ("clips", "emoji"): s.clips.tab = "e" if e == "emoji" else "k"; s.toggle("clips")
        elif e == "click": s.hide()
        elif e == "volume": GLib.timeout_add(150, lambda: s.bar.status() and False)
        elif e == "gone": Gtk.main_quit()
if __name__ == "__main__":
    init("tiger-shell"); Shell(); Gtk.main()
