#!/usr/bin/python3
"""The TigerCoreOS programs. One file, started under different names."""
import cairo, colorsys
import os, sys; sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from ui import *
import ast, json, operator, random, re, shutil, threading, time, math
def window(title, w, h):
    x = rounded(Gtk.Window(title=tr(title))); x.set_default_size(w, h); x.connect("destroy", Gtk.main_quit); return x
def ask(parent, title, text="", entry=None, ok="OK", red=False):
    d = Gtk.Dialog(title=tr(title), transient_for=parent, modal=True, use_header_bar=0); d.set_resizable(False); b = d.get_content_area(); b.set_border_width(20); b.set_spacing(12); b.pack_start(label(title, "h2"), False, False, 0); e = None
    if text: b.pack_start(label(text, "dim", wrap=True), False, False, 0)
    if entry is not None: e = Gtk.Entry(text=entry); e.set_size_request(320, -1); e.connect("activate", lambda *_: d.response(1)); b.pack_start(e, False, False, 0)
    r = box(False, 10); r.pack_start(button(ok, lambda: d.response(1), *(["red"] if red else [])), False, False, 0); r.pack_start(button("Abbrechen", lambda: d.response(0), "gray"), False, False, 0); b.pack_start(r, False, False, 0); d.show_all(); a = d.run(); t = e.get_text() if e else True; d.destroy(); return t if a == 1 else None
def bg(work, done):
    def t():
        try: r = work()
        except Exception as e: r = e
        GLib.idle_add(lambda: done(r) and False)
    threading.Thread(target=t, daemon=True).start()
def allowed(parent, args, inp, done):
    """run something that needs permission; refused or closed by accident -> ask again as often as wanted. done(result)"""
    def end(r):
        t = ((getattr(r, "stdout", "") or "") + (getattr(r, "stderr", "") or "")).lower(); c = getattr(r, "returncode", 1)
        no = args[0] == "pkexec" and c in (126, 127) or c and any(x in t for x in ("not authorized", "failed to obtain auth", "authentication", "not authorised"))
        if no and ask(parent, "Das wurde nicht erlaubt.", "Willst du es noch einmal versuchen? Gib dann das richtige Passwort ein.", ok="NOCH EINMAL"): allowed(parent, args, inp, done); return
        done(r)
    bg(lambda: subprocess.run(args, input=inp, capture_output=True, text=True), end)
# ------------------------------------------------------------------ files
ARC = (".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst", ".tgz", ".zip", ".tar")
class Files:
    def __init__(s, args):
        if args and os.path.isfile(args[0]): args = ["--open", args[0]]
        s.first = args[1] if len(args) > 1 and args[0] == "--open" else None
        if s.first and not s.first.lower().endswith(ARC): s.w = None; s.open(s.first); GLib.timeout_add(1200, Gtk.main_quit); return
        if s.first: args = [os.path.dirname(s.first)]
        s.w = window("Dateien", 960, 620); h = box(False, 0); s.w.add(h); s.home = os.path.expanduser("~"); side = cls(box(True, 4), "side"); side.set_size_request(190, -1); h.pack_start(side, False, False, 0); s.hist = []; s.clip = None; s.hidden = conf("hidden") == "1"
        dirs = [("Zuhause", "user-home", s.home)] + [(n, i, GLib.get_user_special_dir(d)) for n, i, d in (("Schreibtisch", "user-desktop", 0), ("Dokumente", "folder-documents", 1), ("Downloads", "folder-download", 2), ("Musik", "folder-music", 3), ("Bilder", "folder-pictures", 4), ("Videos", "folder-videos", 7))] + [("Papierkorb", "user-trash", os.path.join(s.home, ".local/share/Trash/files")), ("System", "drive-harddisk", "/")]
        for n, i, p in dirs:
            if p: b = cls(Gtk.Button(), "flat"); b.add(box(False, 10, icon(i, 22), label(n))); b.connect("clicked", lambda *_, p=p: s.go(p)); side.pack_start(b, False, False, 0)
        s.drv = box(True, 4); side.pack_start(s.drv, False, False, 6); s.mon = Gio.VolumeMonitor.get(); [s.mon.connect(x, lambda *_: s.drives()) for x in ("mount-added", "mount-removed", "volume-added", "volume-removed")]; s.drives()
        v = box(True, 0); h.pack_start(v, True, True, 0); t = cls(box(False, 8), "tool"); v.pack_start(t, False, False, 0); t.pack_start(button("", s.back, "gray", icon="go-previous-symbolic", size=16, tip="Zurück"), False, False, 0); t.pack_start(button("", lambda: s.go(os.path.dirname(s.dir)), "gray", icon="go-up-symbolic", size=16, tip="Nach oben"), False, False, 0); s.path = Gtk.Entry(); s.path.connect("activate", lambda e: s.go(os.path.expanduser(e.get_text()))); t.pack_start(s.path, True, True, 0); t.pack_start(button("Neuer Ordner", s.mkdir), False, False, 0)
        s.m = Gtk.ListStore(Gio.Icon, str, str); s.iv = Gtk.IconView(model=s.m, text_column=1, item_width=100, margin=12, column_spacing=8, row_spacing=10); s.iv.set_selection_mode(Gtk.SelectionMode.MULTIPLE); r = Gtk.CellRendererPixbuf(stock_size=6); s.iv.pack_start(r, False); s.iv.add_attribute(r, "gicon", 0); s.iv.reorder(r, 0); s.iv.connect("item-activated", lambda i, p: s.open(s.m[p][2])); s.iv.connect("button-press-event", s.menu); s.iv.connect("key-press-event", s.key); v.pack_start(scroll(s.iv), True, True, 0)
        s.st = label("", "dim", "small"); s.st.set_margin_start(14); s.st.set_margin_bottom(8); v.pack_start(s.st, False, False, 0); s.go(args[0] if args and os.path.isdir(args[0]) else s.home); s.w.show_all(); s.first and s.unpack(s.first)
    def drives(s):
        for c in s.drv.get_children(): s.drv.remove(c)
        for v in s.mon.get_volumes():
            b = cls(Gtk.Button(), "flat"); b.add(box(False, 10, icon(v.get_icon(), 22), label(v.get_name(), ell=13))); b.connect("clicked", lambda *_, v=v: s.mount(v)); s.drv.pack_start(b, False, False, 0)
        s.drv.show_all()
    def mount(s, v):
        m = v.get_mount()
        if m: s.go(m.get_root().get_path()); return
        def done(v, r):
            try: v.mount_finish(r); s.go(v.get_mount().get_root().get_path())
            except GLib.Error as e: say("Laufwerk ließ sich nicht öffnen", e.message)
        v.mount(0, None, None, done)
    def go(s, p, keep=True):
        try: names = os.listdir(p)
        except OSError as e: say("Ordner ließ sich nicht öffnen", e.strerror or ""); return
        if keep and getattr(s, "dir", None) and s.dir != p: s.hist.append(s.dir)
        s.dir = p; s.path.set_text(p); s.w.set_title(os.path.basename(p) or "System"); s.m.clear(); names = [n for n in names if s.hidden or not n.startswith(".")]; names.sort(key=lambda n: (not os.path.isdir(os.path.join(p, n)), n.lower()))
        for n in names[:3000]:
            f = os.path.join(p, n); g = Gio.ThemedIcon.new("folder") if os.path.isdir(f) else Gio.content_type_get_icon(Gio.content_type_guess(n, None)[0]); s.m.append([g, n, f])
        s.st.set_text(tr(f"{len(names)} Objekte") + (f"   ·   " + tr(f"{human(shutil.disk_usage(p).free)} frei") if os.path.exists(p) else ""))
    def back(s): s.hist and s.go(s.hist.pop(), False)
    def sel(s): return [s.m[p][2] for p in s.iv.get_selected_items()]
    def open(s, f):
        if os.path.isdir(f): s.go(f); return
        l = f.lower()
        if l.endswith((".rpm", ".appimage", ".deb", ".exe", ".msi", ".flatpakref")): go(["tiger-install", f]); return
        if l.endswith(ARC): s.unpack(f); return
        a = Gio.AppInfo.get_default_for_type(Gio.content_type_guess(f, None)[0], False)
        if a: launch(a, [Gio.File.new_for_path(f)])
        else: go(["tiger-editor", f])
    def unpack(s, f):
        n = os.path.basename(f); b = next(n[:-len(x)] for x in ARC if n.lower().endswith(x)) or n; d = os.path.dirname(f); t = os.path.join(d, b); k = 2
        while os.path.exists(t): t = os.path.join(d, f"{b} ({k})"); k += 1
        def w():
            os.mkdir(t); r = subprocess.run(["unzip", "-q", "-o", f, "-d", t] if f.lower().endswith(".zip") else ["tar", "-xf", f, "-C", t], capture_output=True, text=True, stdin=subprocess.DEVNULL)
            if r.returncode > 1 or r.returncode and not os.listdir(t): shutil.rmtree(t, ignore_errors=True); raise OSError(0, (r.stderr.strip().split("\n") or ["?"])[-1][:160])
        hasattr(s, "st") and s.st.set_text("Wird entpackt …"); bg(w, lambda r: say("Entpacken hat nicht geklappt", getattr(r, "strerror", None) or str(r)) if isinstance(r, Exception) else s.go(t))
    def mkdir(s):
        n = ask(s.w, "Neuer Ordner", entry="Neuer Ordner", ok="Erstellen")
        if n: s.do(lambda: os.mkdir(os.path.join(s.dir, n.replace("/", "-"))))
    def do(s, f):
        try: f()
        except (OSError, shutil.Error, GLib.Error) as e: say("Das hat nicht geklappt", str(getattr(e, "strerror", None) or getattr(e, "message", None) or e))
        s.go(s.dir, False)
    def rename(s, f):
        n = ask(s.w, "Umbenennen", entry=os.path.basename(f), ok="Umbenennen"); t = n and os.path.join(s.dir, n.replace("/", "-"))
        if t and t != f: say("Diesen Namen gibt es schon") if os.path.exists(t) else s.do(lambda: os.rename(f, t))
    def trash(s, fs):
        if s.dir.startswith(os.path.join(s.home, ".local/share/Trash")):
            if ask(s.w, "Endgültig löschen?", "Das kann man nicht rückgängig machen.", ok="Löschen", red=True): s.do(lambda: [shutil.rmtree(f) if os.path.isdir(f) and not os.path.islink(f) else os.remove(f) for f in fs])
        else: s.do(lambda: [Gio.File.new_for_path(f).trash(None) for f in fs])
    def paste(s):
        if not s.clip: return
        cut, fs = s.clip
        def free(n):
            b, x = os.path.splitext(n); t = os.path.join(s.dir, n); i = 2
            while os.path.exists(t): t = os.path.join(s.dir, f"{b} ({i}){x}"); i += 1
            return t
        def w():
            for f in fs:
                if s.dir == f or s.dir.startswith(f + "/"): raise OSError(0, "Ein Ordner passt nicht in sich selbst.")
                t = free(os.path.basename(f)); shutil.move(f, t) if cut else shutil.copytree(f, t, symlinks=True) if os.path.isdir(f) else shutil.copy2(f, t)
        s.st.set_text("Wird kopiert …"); bg(w, lambda r: (isinstance(r, Exception) and say("Kopieren hat nicht geklappt", getattr(r, "strerror", None) or str(r)), s.go(s.dir, False)))
        if cut: s.clip = None
    def key(s, w, e):
        c = e.state & Gdk.ModifierType.CONTROL_MASK; f = s.sel(); k = e.keyval
        if k == Gdk.KEY_Delete and f: s.trash(f)
        elif k == Gdk.KEY_F2 and f: s.rename(f[0])
        elif k == Gdk.KEY_F5: s.go(s.dir, False)
        elif k == Gdk.KEY_BackSpace: s.go(os.path.dirname(s.dir))
        elif c and k == Gdk.KEY_c and f: s.clip = (False, f)
        elif c and k == Gdk.KEY_x and f: s.clip = (True, f)
        elif c and k == Gdk.KEY_v: s.paste()
        elif c and k == Gdk.KEY_h: s.hidden = not s.hidden; s.go(s.dir, False)
        else: return False
        return True
    def menu(s, w, e):
        if e.button != 3: return False
        p = w.get_path_at_pos(int(e.x), int(e.y))
        if p and not w.path_is_selected(p): w.unselect_all(); w.select_path(p)
        if not p: w.unselect_all()
        f = s.sel(); it = [("Öffnen", lambda: s.open(f[0])), ("Kopieren", lambda: setattr(s, "clip", (False, f))), ("Ausschneiden", lambda: setattr(s, "clip", (True, f))), ("Umbenennen", lambda: s.rename(f[0])), ("In den Papierkorb", lambda: s.trash(f))] if f else [("Neuer Ordner", s.mkdir), ("Einfügen", s.paste), ("Terminal hier öffnen", lambda: go(["tiger-terminal", s.dir])), ("Versteckte Dateien", lambda: (setattr(s, "hidden", not s.hidden), s.go(s.dir, False)))]
        s.mn = Gtk.Menu()
        for t, fn in it: x = Gtk.MenuItem(label=tr(t)); x.connect("activate", lambda *_, fn=fn: fn()); s.mn.append(x)
        s.mn.show_all(); s.mn.popup_at_pointer(e); return True
# ------------------------------------------------------------------ editor
class Editor:
    def __init__(s, args):
        gi.require_version("GtkSource", "4"); from gi.repository import GtkSource; s.G = GtkSource; s.w = Gtk.Window(title=tr("Notizblock")); s.w.set_default_size(820, 580); s.f = None; v = box(True, 0); s.w.add(v); t = cls(box(False, 8), "tool"); v.pack_start(t, False, False, 0)
        for n, f in (("Neu", s.new), ("Öffnen", s.ask_open)): t.pack_start(button(n, f, "gray"), False, False, 0)
        t.pack_start(button("Speichern", s.save), False, False, 0); s.st = label("", "dim", "small", ell=50); t.pack_end(s.st, False, False, 0); s.b = GtkSource.Buffer(); m = GtkSource.StyleSchemeManager.get_default(); s.b.set_style_scheme(m.get_scheme("oblivion")); e = GtkSource.View(buffer=s.b, monospace=True, show_line_numbers=True, tab_width=4, auto_indent=True, left_margin=8, top_margin=8); e.set_wrap_mode(Gtk.WrapMode.WORD_CHAR); v.pack_start(scroll(e), True, True, 0)
        s.b.connect("modified-changed", lambda *_: s.title()); s.w.connect("delete-event", lambda *_: not s.leave()); s.w.connect("destroy", Gtk.main_quit); s.w.connect("key-press-event", s.key); args and s.load(args[0]); s.w.show_all(); e.grab_focus()
    def key(s, w, e):
        if e.state & Gdk.ModifierType.CONTROL_MASK:
            f = {Gdk.KEY_s: s.save, Gdk.KEY_o: s.ask_open, Gdk.KEY_n: s.new}.get(e.keyval)
            if f: f(); return True
    def title(s): s.w.set_title(("• " if s.b.get_modified() else "") + (os.path.basename(s.f) if s.f else "Notizblock"))
    def leave(s): return not s.b.get_modified() or ask(s.w, "Ohne Speichern schließen?", "Deine Änderungen gehen dann verloren.", ok="Nicht speichern", red=True)
    def new(s):
        if s.leave(): s.f = None; s.b.set_text(""); s.b.set_modified(False); s.title()
    def load(s, f):
        try: t = open(f, encoding="utf-8").read() if os.path.exists(f) else ""
        except (OSError, UnicodeDecodeError): say("Diese Datei ist kein Text oder nicht lesbar"); return
        s.f = f; s.b.begin_not_undoable_action(); s.b.set_text(t); s.b.end_not_undoable_action(); s.b.set_modified(False); s.b.set_language(s.G.LanguageManager.get_default().guess_language(f, None)); s.st.set_text(f); s.title()
    def pick(s, save):
        d = Gtk.FileChooserDialog(title=tr("Speichern" if save else "Öffnen"), transient_for=s.w, action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN, use_header_bar=0); d.add_button(tr("Abbrechen"), 0); d.add_button(tr("Speichern" if save else "Öffnen"), 1); d.set_do_overwrite_confirmation(True); save and d.set_current_name("Notiz.txt"); r = d.run(); f = d.get_filename(); d.destroy(); return f if r == 1 else None
    def ask_open(s):
        if s.leave(): f = s.pick(False); f and s.load(f)
    def save(s):
        f = s.f or s.pick(True)
        if not f: return
        try: open(f, "w", encoding="utf-8").write(s.b.get_text(s.b.get_start_iter(), s.b.get_end_iter(), True)); s.f = f; s.b.set_modified(False); s.st.set_text("Gespeichert: " + f); s.title()
        except OSError as e: say("Speichern hat nicht geklappt", e.strerror)
# ------------------------------------------------------------------ secret mode
def pin_hash(p, salt): import hashlib; return hashlib.pbkdf2_hmac("sha256", p.encode(), salt.encode(), 60000).hex()
def pin_ok(t):
    v = conf("geheim")
    return bool(re.fullmatch(r"\d{4,10}", t)) and ":" in v and pin_hash(t, v.split(":")[0]) == v.split(":")[1]
class Geheim:
    """opened by typing the secret PIN into the calculator: rain of signs, neon look and a hidden game"""
    def __init__(s, a):
        import cairo; gi.require_version("PangoCairo", "1.0"); from gi.repository import PangoCairo; s.cr, s.PC = cairo, PangoCairo; s.w = window("Geheim-Modus", 1000, 700); s.a = Gtk.DrawingArea(); s.a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK); s.w.add(s.a); s.a.connect("draw", s.draw); s.a.connect("button-press-event", lambda w, e: s.click(e.x, e.y)); s.a.connect("motion-notify-event", lambda w, e: setattr(s, "m", (e.x, e.y))); s.w.connect("key-press-event", lambda w, e: s.key(e.keyval, 1)); s.w.connect("key-release-event", lambda w, e: s.key(e.keyval, 0)); s.t0 = s.t = time.time(); s.m = (0, 0); s.col = {}; s.btn = []; s.mode = "menu"; s.down = set(); s.w.show_all(); s.w.fullscreen(); s.solo = a[0] if a else ""; a and (s.start() if a[0] == "spiel" else setattr(s, "mode", a[0])); GLib.timeout_add(33, s.step)
    def text(s, c, t, font, x, y, col, mid=True):
        l = s.a.create_pango_layout(tr(t)); l.set_font_description(Pango.FontDescription(font)); w, h = l.get_pixel_size(); c.move_to(x - w / 2 if mid else x, y); c.set_source_rgba(*col); s.PC.show_layout(c, l); return w, h
    def draw(s, w, c):
        W, H = w.get_allocated_width(), w.get_allocated_height(); s.size = (W, H); n = time.time() - s.t0; c.set_source_rgb(.012, .02, .03); c.paint(); c.select_font_face("Noto Sans Mono", 0, 1); c.set_font_size(17); Z = "TIGER0123456789<>#/+*"
        for i in range(0, W // 20 + 1): # falling signs
            v = s.col.setdefault(i, (random.uniform(110, 330), random.uniform(0, H * 2), random.randint(9, 24))); y = (n * v[0] + v[1]) % (H + v[2] * 20)
            for k in range(v[2]): f = 1 - k / v[2]; c.set_source_rgba(*((.85, 1, 1) if k == 0 else (.05, .95, .85) if i % 5 else (1, .15, .75)), (.95 if k == 0 else f * .5) * (.55 if s.mode == "menu" else 1 if s.mode == "regen" else .16)); c.move_to(i * 20, y - k * 20); c.show_text(Z[(i * 7 + k * 3 + int(n * 3 + i)) % len(Z)])
        if s.mode == "spiel": s.game(c, W, H); return
        if s.mode == "regen": return
        g = s.cr.RadialGradient(W / 2, H * .45, 30, W / 2, H * .45, 560); g.add_color_stop_rgba(0, 0, .02, .04, .88); g.add_color_stop_rgba(1, 0, .02, .04, 0); c.set_source(g); c.paint(); j = random.uniform(-3, 3) if int(n * 9) % 11 == 0 else 0
        for d, col in ((-3 + j, (1, .1, .7, .75)), (3 - j, (0, .95, 1, .75)), (0, (1, 1, 1, 1))): s.text(c, "SECRET MODE", "Noto Sans Black 62", W / 2 + d, H * .2, col)
        s.text(c, "Pssst! Nur wer die PIN kennt, kommt hier rein.", "Noto Sans 15", W / 2, H * .2 + 100, (.7, 1, .98, .85)); s.btn = []; 
        for i, (t, f) in enumerate((("NORMALER DESKTOP" if SECRET else "GEHEIMEN DESKTOP ÖFFNEN", s.neon), ("GEHEIMSPIEL STARTEN", s.start), ("VERLASSEN", s.w.destroy))):
            x, y, w_, h_ = W / 2 - 190, H * .47 + i * 78, 380, 58; hot = x < s.m[0] < x + w_ and y < s.m[1] < y + h_; rrect(c, x, y, w_, h_, 29); c.set_source_rgba(0, .9, .95, .30 if hot else .10); c.fill_preserve(); c.set_source_rgba(0, 1, .95, 1 if hot else .6); c.set_line_width(2); c.stroke(); s.text(c, t, "Noto Sans Bold 14", W / 2, y + 17, (.9, 1, 1, 1)); s.btn.append((x, y, w_, h_, f))
    def click(s, x, y):
        if s.mode == "menu": [f() for a, b, w, h, f in s.btn if a < x < a + w and b < y < b + h][:1]
        elif s.mode == "regen": s.w.destroy()
        elif s.over: s.start()
        else: s.shoot()
        return True
    def neon(s):
        """into the secret desktop or back; the shell starts again with the other look"""
        try: os.remove(SFLAG) if SECRET else open(SFLAG, "w").close()
        except OSError: pass
        WM().send("say reload"); GLib.timeout_add(500, lambda: s.w.destroy() and False)
    def key(s, k, d):
        if k == Gdk.KEY_Escape and d: s.w.destroy() if s.mode in ("menu", "regen") or s.solo else setattr(s, "mode", "menu"); return True
        if s.mode != "spiel": return False
        if d and k in (Gdk.KEY_space, Gdk.KEY_Up): s.start() if s.over else s.shoot()
        (s.down.add if d else s.down.discard)({Gdk.KEY_a: Gdk.KEY_Left, Gdk.KEY_d: Gdk.KEY_Right}.get(k, k)); return True
    # the game: a tiger claw shoots meteors
    def start(s): s.mode = "spiel"; s.over = False; s.x = .5; s.pts = 0; s.life = 3; s.sh = []; s.me = []; s.sp = []; s.nx = 0; s.t = time.time(); s.ms = s.m[0]
    def shoot(s): len(s.sh) < 6 and s.sh.append([s.x, .87])
    def step(s):
        n = time.time(); d = min(.06, n - s.t); s.t = n
        if s.mode == "spiel" and not s.over and hasattr(s, "size"):
            s.x = max(.03, min(.97, s.x + ((Gdk.KEY_Right in s.down) - (Gdk.KEY_Left in s.down)) * d * .75))
            if s.m[0] != s.ms: s.ms = s.m[0]; s.x = max(.03, min(.97, s.m[0] / s.size[0]))
            for q in s.sh: q[1] -= d * 1.1
            for q in s.me: q[1] += d * q[3]; q[0] += d * q[4]
            for q in s.sp: q[0] += q[2] * d; q[1] += q[3] * d; q[4] -= d * 1.6
            if n > s.nx: s.nx = n + max(.28, 1.05 - s.pts * .012); s.me.append([random.uniform(.06, .94), -.05, random.uniform(.020, .040), random.uniform(.13, .22) + s.pts * .0022, random.uniform(-.04, .04)])
            r = s.size[0] / s.size[1]
            for m in s.me[:]:
                h = next((q for q in s.sh if abs(q[0] - m[0]) < m[2] + .006 and abs(q[1] - m[1]) < m[2] * r + .02), None)
                if h: s.sh.remove(h); s.me.remove(m); s.pts += 1; s.sp += [[m[0], m[1], random.uniform(-.25, .25), random.uniform(-.35, .35), 1] for _ in range(16)]
                elif m[1] > .97: s.me.remove(m); s.life -= 1; s.over = s.life <= 0
            s.sh = [q for q in s.sh if q[1] > -.03]; s.sp = [q for q in s.sp if q[4] > 0]
            if s.over and s.pts > int(conf("geheimrekord", "0") or 0): conf_set("geheimrekord", str(s.pts))
        s.a.queue_draw(); return True
    def game(s, c, W, H):
        for x, y, r, *_ in s.me: c.new_path(); c.arc(x * W, y * H, r * W, 0, 7); c.set_source_rgba(1, .12, .7, .22); c.fill_preserve(); c.set_source_rgba(1, .3, .85, 1); c.set_line_width(3); c.stroke()
        for x, y in s.sh: c.set_source_rgba(0, 1, .95, 1); rrect(c, x * W - 2.5, y * H - 14, 5, 26, 2.5); c.fill()
        for x, y, _, _, l in s.sp: c.new_path(); c.set_source_rgba(1, .75, .25, l); c.arc(x * W, y * H, 2 + 3 * l, 0, 7); c.fill()
        X, Y = s.x * W, H * .92; c.set_line_cap(s.cr.LINE_CAP_ROUND)
        for k in (-1, 0, 1): c.set_source_rgba(1, .55, .12, 1); c.set_line_width(9 - abs(k) * 2); c.move_to(X + k * 17 - 5, Y + 20); c.curve_to(X + k * 17, Y, X + k * 16 + 4, Y - 10, X + k * 15 + 6, Y - 26 + abs(k) * 8); c.stroke()
        s.text(c, tr("Punkte: {}     Rekord: {}").format(s.pts, max(s.pts, int(conf("geheimrekord", "0") or 0))), "Noto Sans Bold 16", 24, 20, (.9, 1, 1, 1), False); s.text(c, "♥ " * max(0, s.life), "Noto Sans 18", W - 60, 18, (1, .3, .6, 1))
        if s.over: s.text(c, "GAME OVER", "Noto Sans Black 54", W / 2, H * .36, (1, .3, .75, 1)); s.text(c, "Klick oder Leertaste: noch einmal  ·  Esc: zurück", "Noto Sans 15", W / 2, H * .36 + 92, (.8, 1, 1, .9))
class Code:
    """secret writing: turn a text into a code and back"""
    MO = dict(zip("abcdefghijklmnopqrstuvwxyz0123456789", ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. ----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----.".split()))
    EM = dict(zip("abcdefghijklmnopqrstuvwxyz", "🐯🐼🦊🐸🐵🐶🐱🐰🐻🐨🦁🐮🐷🐔🐧🦉🐴🦄🐝🐢🐙🦋🐬🦖🐌🐞"))
    def __init__(s, a):
        s.w = window("Geheimschrift", 760, 520); v = box(True, 12); v.set_border_width(20); s.w.add(v); h = box(False, 10); v.pack_start(h, False, False, 0); s.k = Gtk.ComboBoxText(); [s.k.append(k, tr(n)) for k, n in (("tiger", "Tiger-Code (mit Schlüssel)"), ("morse", "Morse"), ("tiere", "Tier-Schrift"), ("rueck", "Rückwärts"), ("bin", "Computer-Zahlen"))]; s.k.set_active(0); h.pack_start(s.k, True, True, 0); s.key = Gtk.Entry(placeholder_text=tr("Schlüssel-Wort")); h.pack_start(s.key, True, True, 0); s.a, s.b = Gtk.TextView(wrap_mode=3, left_margin=12, top_margin=10), Gtk.TextView(wrap_mode=3, left_margin=12, top_margin=10)
        v.pack_start(label("Dein Text", "h2"), False, False, 0); v.pack_start(cls(box(False, 0, scroll(s.a), expand=True), "card"), True, True, 0); r = box(False, 10, button("↓  GEHEIM MACHEN", lambda: s.go(1)), button("↑  LESBAR MACHEN", lambda: s.go(0), "gray"), button("Kopieren", lambda: Gtk.Clipboard.get_default(Gdk.Display.get_default()).set_text(s.get(s.b), -1), "gray")); r.set_halign(3); v.pack_start(r, False, False, 0); v.pack_start(label("Geheimer Text", "h2"), False, False, 0); v.pack_start(cls(box(False, 0, scroll(s.b), expand=True), "card"), True, True, 0); s.k.connect("changed", lambda *_: s.key.set_visible(s.k.get_active_id() == "tiger")); s.w.show_all()
    def get(s, t): b = t.get_buffer(); return b.get_text(b.get_start_iter(), b.get_end_iter(), True)
    def go(s, hide):
        t = s.get(s.a if hide else s.b); k = s.k.get_active_id(); f = getattr(s, k); 
        try: r = f(t, hide)
        except (ValueError, OverflowError): r = tr("Das lässt sich nicht lesen.")
        (s.b if hide else s.a).get_buffer().set_text(r)
    def tiger(s, t, h):
        key = [ord(c) for c in (s.key.get_text() or "tiger")]; o = []; i = 0
        for c in t:
            for A in ("abcdefghijklmnopqrstuvwxyzäöüß", "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ"):
                if c in A: c = A[(A.index(c) + (key[i % len(key)] % 26 + i % 7 + 1) * (1 if h else -1)) % len(A)]; i += 1; break
            o.append(c)
        return "".join(o)
    def morse(s, t, h):
        if h: t = t.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss"); return " / ".join(" ".join(s.MO[c] for c in w if c in s.MO) for w in t.split())
        R = {v: k for k, v in s.MO.items()}; return " ".join("".join(R.get(c, "?") for c in w.split()) for w in t.split("/"))
    def tiere(s, t, h): R = s.EM if h else {v: k for k, v in s.EM.items()}; return "".join(R.get(c, c) for c in (t.lower() if h else t))
    def rueck(s, t, h): return t[::-1]
    def bin(s, t, h): return " ".join(f"{b:08b}" for b in t.encode()) if h else bytes(int(x, 2) for x in t.split()).decode(errors="replace")
class Malen:
    """neon drawing with mirrors, like a kaleidoscope"""
    COL = [(.05, 1, .95), (1, .2, .75), (1, .75, .2), (.45, 1, .35), (.65, .45, 1), (1, 1, 1)]
    def __init__(s, a):
        import cairo; s.cr = cairo; s.w = window("Neon-Malen", 900, 640); v = box(True, 0); s.w.add(v); t = cls(box(False, 8), "tool"); v.pack_start(t, False, False, 0); s.col = 0; s.n = 8; s.size = 4; s.im = None; s.p = None; s.hue = 0
        for i, c in enumerate(s.COL): d = Gtk.DrawingArea(); d.set_size_request(24, 24); d.connect("draw", lambda w, k, c=c: (k.arc(12, 12, 10, 0, 7), k.set_source_rgb(*c), k.fill()) and False); b = cls(Gtk.Button(), "flat", "round"); b.add(d); b.connect("clicked", lambda *_, i=i: setattr(s, "col", i)); t.pack_start(b, False, False, 0)
        t.pack_start(button("REGENBOGEN", lambda: setattr(s, "col", -1)), False, False, 0); m = Gtk.ComboBoxText(); [m.append(str(k), n) for k, n in ((1, tr("Kein Spiegel")), (2, "2 ×"), (4, "4 ×"), (8, "8 ×"), (16, "16 ×"))]; m.set_active_id("8"); m.connect("changed", lambda w: setattr(s, "n", int(w.get_active_id()))); t.pack_start(m, False, False, 0); z = Gtk.Scale.new_with_range(0, 1, 20, 1); z.set_draw_value(False); z.set_size_request(110, -1); z.set_value(4); z.connect("value-changed", lambda w: setattr(s, "size", w.get_value())); t.pack_start(z, False, False, 0); t.pack_end(button("Speichern", s.save), False, False, 0); t.pack_end(button("Leer", s.clear, "gray"), False, False, 0)
        s.a = Gtk.DrawingArea(); s.a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK); s.a.connect("draw", s.draw); s.a.connect("button-press-event", lambda w, e: s.line(e, True)); s.a.connect("motion-notify-event", lambda w, e: s.line(e, False)); s.a.connect("size-allocate", lambda *_: s.fit()); v.pack_start(s.a, True, True, 0); s.w.show_all()
    def fit(s):
        W, H = max(1, s.a.get_allocated_width()), max(1, s.a.get_allocated_height())
        if s.im and (s.im.get_width(), s.im.get_height()) == (W, H): return
        n = s.cr.ImageSurface(s.cr.FORMAT_RGB24, W, H); c = s.cr.Context(n); c.set_source_rgb(.015, .02, .04); c.paint()
        if s.im: c.set_source_surface(s.im, (W - s.im.get_width()) / 2, (H - s.im.get_height()) / 2); c.paint()
        s.im = n
    def clear(s): s.im = None; s.fit(); s.a.queue_draw()
    def draw(s, w, c): s.fit(); c.set_source_surface(s.im, 0, 0); c.paint()
    def line(s, e, new):
        if new or not s.p: s.p = (e.x, e.y)
        import colorsys; s.hue += .006; q = colorsys.hsv_to_rgb(s.hue % 1, .85, 1) if s.col < 0 else s.COL[s.col]; c = s.cr.Context(s.im); W, H = s.im.get_width() / 2, s.im.get_height() / 2; c.set_operator(s.cr.OPERATOR_ADD); c.set_line_cap(s.cr.LINE_CAP_ROUND); rot = max(1, s.n // 2)
        for i in range(rot):
            for f in ((1, -1) if s.n > 1 else (1,)):
                c.save(); c.translate(W, H); c.rotate(i * 2 * math.pi / rot); c.scale(1, f)
                for wd, al in ((s.size * 4, .05), (s.size * 2, .12), (s.size, .8)): c.set_line_width(wd); c.set_source_rgba(*q, al); c.move_to(s.p[0] - W, s.p[1] - H); c.line_to(e.x - W + .1, e.y - H); c.stroke()
                c.restore()
        s.p = (e.x, e.y); s.a.queue_draw(); return True
    def save(s):
        d = GLib.get_user_special_dir(4) or os.path.expanduser("~"); f = os.path.join(d, time.strftime("Neon_%Y-%m-%d_%H-%M-%S.png"))
        try: s.im.write_to_png(f); say("Gespeichert: ", f)
        except (OSError, s.cr.Error) as e: say("Das hat nicht geklappt", str(e))
class Hacker:
    """just for show: whatever keys are pressed, it looks like a film hacker at work. Does nothing at all"""
    def __init__(s, a):
        s.w = window("Hacker-Show", 860, 560); s.t = Gtk.TextView(editable=False, monospace=True, cursor_visible=False, left_margin=14, top_margin=12, wrap_mode=2); s.sc = scroll(s.t); s.w.add(s.sc); s.src = open(os.path.realpath(__file__), encoding="utf-8").read().replace(";", "\n   "); s.i = random.randint(0, len(s.src) // 2); s.t.modify_font(Pango.FontDescription("Noto Sans Mono 11")); s.w.connect("key-press-event", s.key); s.put(tr("Drück wild auf die Tasten! (Alles nur Show, es passiert nichts.)") + "\n\n"); s.w.show_all()
    def put(s, t): b = s.t.get_buffer(); b.insert(b.get_end_iter(), t); GLib.idle_add(lambda: s.sc.get_vadjustment().set_value(s.sc.get_vadjustment().get_upper()) and False)
    def key(s, w, e):
        if e.keyval == Gdk.KEY_Escape: s.w.destroy(); return True
        n = random.randint(4, 14); s.put(s.src[s.i:s.i + n]); s.i = (s.i + n) % (len(s.src) - 20)
        if random.random() < .012: s.put("\n\n>>> " + random.choice(("ZUGRIFF ERLAUBT", "FIREWALL: 100 %", "TIGER-SATELLIT VERBUNDEN", "CODE GEKNACKT")) + " <<<\n\n")
        return True
# ------------------------------------------------------------------ calculator
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
def calc(t):
    def ev(n):
        if isinstance(n, ast.Expression): return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.UnaryOp): return OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 200 or abs(a) > 1e6): raise OverflowError
            return OPS[type(n.op)](a, b)
        raise ValueError
    t = re.sub(r"(\d+(?:[.,]\d+)?)%", r"(\1/100)", t).replace("×", "*").replace("÷", "/").replace("−", "-").replace(",", ".").replace("^", "**")
    r = ev(ast.parse(t, mode="eval")); return f"{round(r, 10):.12g}".replace(".", ",")
class Calc:
    def __init__(s, a):
        s.w = window("Rechner", 340, 500); v = box(True, 12); v.set_border_width(16); s.w.add(v); s.old = label("", "dim", x=1); s.e = cls(Gtk.Entry(xalign=1), "calcout"); s.e.set_width_chars(8); s.e.connect("activate", lambda *_: s.eq()); v.pack_start(s.old, False, False, 0); v.pack_start(s.e, False, False, 0); g = Gtk.Grid(row_spacing=8, column_spacing=8, row_homogeneous=True, column_homogeneous=True); v.pack_start(g, True, True, 0)
        for i, k in enumerate("C ( ) ÷ 7 8 9 × 4 5 6 − 1 2 3 + 0 , ← =".split()): b = button(k, lambda k=k: s.p(k), "key", *([] if k in "÷×−+=" else ["gray"])); b.set_can_focus(False); g.attach(b, i % 4, i // 4, 1, 1)
        s.w.show_all(); s.e.grab_focus()
    def p(s, k):
        t = s.e.get_text(); t = "" if t == "Geht nicht" else t
        if k == "C": s.e.set_text(""); s.old.set_text("")
        elif k == "←": s.e.set_text(t[:-1])
        elif k == "=": s.eq(); return
        else: s.e.set_text(t + k)
        s.e.set_position(-1)
    def eq(s):
        t = s.e.get_text()
        if not t: return
        if pin_ok(t): s.e.set_text(""); s.old.set_text(""); go("tiger-geheim"); return
        try: r = calc(t)
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError, KeyError, TypeError): r = "Geht nicht"
        s.old.set_text(t + " ="); s.e.set_text(r); s.e.set_position(-1)
# ------------------------------------------------------------------ terminal
class Term:
    def __init__(s, args):
        gi.require_version("Vte", "2.91"); from gi.repository import Vte; w = window("Terminal", 860, 520); t = Vte.Terminal(); t.set_scrollback_lines(10000); t.set_font(Pango.FontDescription("Noto Sans Mono 11")); c = lambda h: (lambda r: (r.parse(h), r)[1])(Gdk.RGBA()); t.set_colors(c("#f3e9e1"), c("#120d0a"), [c(x) for x in "#1c1512 #ff5230 #9ccc65 #ffb347 #6fa8dc #d48bd0 #6cc7c0 #d9cbc0 #6b594d #ff7a5c #b6e07f #ffd07a #92c1ee #e6abe2 #92dcd6 #ffffff".split()]); t.set_color_cursor(c("#ff7a18")); d = args[0] if args and os.path.isdir(args[0]) else os.path.expanduser("~"); cmd = args[1:] if args and args[0] == "-e" else [os.environ.get("SHELL") or "/bin/bash"]
        t.spawn_async(Vte.PtyFlags.DEFAULT, d, cmd, [k + "=" + x for k, x in os.environ.items()] + ["TIGER_HELLO=1", "TERM=xterm-256color", "COLORTERM=truecolor"], GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, None); t.connect("child-exited", lambda *_: w.destroy()); t.connect("window-title-changed", lambda *_: w.set_title(t.get_window_title() or "Terminal"))
        def key(_, e):
            if e.state & Gdk.ModifierType.CONTROL_MASK and e.state & Gdk.ModifierType.SHIFT_MASK:
                if e.keyval == Gdk.KEY_C: t.copy_clipboard_format(Vte.Format.TEXT); return True
                if e.keyval == Gdk.KEY_V: t.paste_clipboard(); return True
        t.connect("key-press-event", key); b = box(False, 0); b.set_border_width(10); b.pack_start(t, True, True, 0); w.add(b); w.show_all()
# ------------------------------------------------------------------ snake
class Snake:
    N, M = 24, 17
    def __init__(s, a):
        s.w = window("Snake", 700, 580); v = box(True, 8); v.set_border_width(12); s.w.add(v); h = box(False, 10); s.l = label("", "h2"); h.pack_start(s.l, False, False, 0); h.pack_end(button("Neues Spiel", s.new), False, False, 0); v.pack_start(h, False, False, 0); s.a = Gtk.DrawingArea(); s.a.connect("draw", s.draw); v.pack_start(s.a, True, True, 0); s.w.connect("key-press-event", s.key); s.best = int(conf("snake", "0") or 0); s.gen = 0; s.new(); s.w.show_all()
    def new(s): s.b = [(8 - i, 8) for i in range(4)]; s.d = (1, 0); s.q = []; s.pts = 0; s.on = False; s.dead = False; s.food(); s.gen += 1; g = s.gen; GLib.timeout_add(120, s.step, g); s.text(); s.a.queue_draw()
    def food(s): s.f = random.choice([(x, y) for x in range(s.N) for y in range(s.M) if (x, y) not in s.b])
    def text(s): s.l.set_text(f"Punkte: {s.pts}     Rekord: {s.best}")
    def key(s, w, e):
        d = {Gdk.KEY_Up: (0, -1), Gdk.KEY_w: (0, -1), Gdk.KEY_Down: (0, 1), Gdk.KEY_s: (0, 1), Gdk.KEY_Left: (-1, 0), Gdk.KEY_a: (-1, 0), Gdk.KEY_Right: (1, 0), Gdk.KEY_d: (1, 0)}.get(e.keyval)
        if d:
            if not s.dead:
                s.on = True; l = s.q[-1] if s.q else s.d
                if (d[0] + l[0], d[1] + l[1]) != (0, 0) and len(s.q) < 3: s.q.append(d)
            return True
        if e.keyval in (Gdk.KEY_space, Gdk.KEY_Return):
            if s.dead: s.new()
            else: s.on = not s.on; s.a.queue_draw()
            return True
    def step(s, g):
        if g != s.gen: return False
        if s.on and not s.dead:
            if s.q: s.d = s.q.pop(0)
            h = (s.b[0][0] + s.d[0], s.b[0][1] + s.d[1])
            if not (0 <= h[0] < s.N and 0 <= h[1] < s.M) or h in s.b[:-1]:
                s.dead = True
                if s.pts > s.best: s.best = s.pts; conf_set("snake", str(s.best))
            else:
                s.b.insert(0, h)
                if h == s.f: s.pts += 1; s.food()
                else: s.b.pop()
            s.text(); s.a.queue_draw()
        return True
    def draw(s, a, c):
        W, H = a.get_allocated_width(), a.get_allocated_height(); z = min(W / s.N, H / s.M); c.translate((W - z * s.N) / 2, (H - z * s.M) / 2)
        for x in range(s.N):
            for y in range(s.M): c.set_source_rgb(*((.115, .09, .075) if (x + y) % 2 else (.135, .105, .088))); c.rectangle(x * z, y * z, z + .5, z + .5); c.fill()
        c.set_source_rgb(.91, .2, .1); c.arc((s.f[0] + .5) * z, (s.f[1] + .55) * z, z * .36, 0, 7); c.fill(); c.set_source_rgb(.5, .75, .3); c.rectangle((s.f[0] + .47) * z, (s.f[1] + .06) * z, z * .08, z * .2); c.fill()
        for i, (x, y) in enumerate(reversed(s.b)):
            hd = i == len(s.b) - 1; c.set_source_rgb(*((1, .7, .28) if hd else (1, .48, .09) if i % 3 else (.12, .07, .04))); r = z * .28; X, Y, w = x * z + 1, y * z + 1, z - 2; c.new_sub_path(); c.arc(X + w - r, Y + r, r, -1.571, 0); c.arc(X + w - r, Y + w - r, r, 0, 1.571); c.arc(X + r, Y + w - r, r, 1.571, 3.1416); c.arc(X + r, Y + r, r, 3.1416, 4.712); c.close_path(); c.fill()
            if hd: c.set_source_rgb(0, 0, 0); [(c.arc(x * z + z * (.5 + s.d[0] * .2 - s.d[1] * k), y * z + z * (.5 + s.d[1] * .2 + s.d[0] * k), z * .09, 0, 7), c.fill()) for k in (.2, -.2)]
        if not s.on or s.dead:
            c.set_source_rgba(0, 0, 0, .5); c.rectangle(0, 0, z * s.N, z * s.M); c.fill(); c.set_source_rgb(1, .55, .2); c.select_font_face("Noto Sans", 0, 1)
            for t, sz, dy in ((("Game Over" if s.dead else "Snake"), 44, -10), ("Leertaste: noch einmal" if s.dead else "Pfeiltaste zum Starten", 20, 30)): c.set_font_size(sz); e = c.text_extents(tr(t)); c.move_to(z * s.N / 2 - e[2] / 2, z * s.M / 2 + dy); c.show_text(tr(t)); c.set_source_rgb(.95, .91, .88)
# ------------------------------------------------------------------ installer
def uname_from(n): n = n.strip().lower(); [n := n.replace(a, b) for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), (" ", "-"))]; n = re.sub(r"[^a-z0-9_-]", "", n).lstrip("0123456789-_"); return n[:30]
def user_problem(name, user, a, b):
    import pwd
    if not user: return "Gib einen Namen ein."
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,30}", user) or ":" in name: return "Der Anmelde-Name darf nur kleine Buchstaben und Zahlen haben."
    if any(p.pw_name == user for p in pwd.getpwall()): return "Dieser Anmelde-Name ist schon vergeben."
    if len(a) < 4: return "Das Passwort braucht mindestens 4 Zeichen."
    if a != b: return "Die beiden Passwörter sind nicht gleich."
    return ""
class UserForm(Gtk.Box):
    """name, login name and password; used by the installer and the settings"""
    def __init__(s, changed=lambda: None):
        super().__init__(orientation=1, spacing=9); s.auto = True; s.e = {}
        for k, t, h in (("name", "Dein Name", ""), ("user", "Anmelde-Name", "wird von allein ausgefüllt"), ("a", "Passwort oder PIN", "mindestens 4 Zeichen"), ("b", "Noch einmal", "")):
            e = s.e[k] = Gtk.Entry(placeholder_text=tr(h)); e.set_visibility(k in ("name", "user")); g = box(False, 12); l = label(t, "h2"); l.set_size_request(190, -1); g.pack_start(l, False, False, 0); g.pack_start(e, True, True, 0); s.pack_start(g, False, False, 0)
        s.why = label(" ", "orange", "small"); s.pack_start(s.why, False, False, 0)
        def ch(k):
            if k == "name" and s.auto: s.lock = True; s.e["user"].set_text(uname_from(s.e["name"].get_text())); s.lock = False
            if k == "user" and not getattr(s, "lock", False): s.auto = False
            s.why.set_text((s.problem() or " ") if any(e.get_text() for e in s.e.values()) else " "); changed()
        for k, e in s.e.items(): e.connect("changed", lambda *_, k=k: ch(k))
    def get(s, k): t = s.e[k].get_text(); return t.strip() if k in ("name", "user") else t
    def problem(s): return user_problem(s.get("name"), s.get("user"), s.get("a"), s.get("b"))
class Setup:
    """own installer: disk -> user -> check -> copy"""
    def __init__(s, a):
        s.w = window("TigerCoreOS installieren", 720, 600); s.w.set_resizable(False); s.w.connect("delete-event", lambda *_: s.busy); s.busy = False; s.disk = None; v = box(True, 0); s.w.add(v); h = cls(box(False, 16, icon(SHARE + "/mark.png", 54), box(True, 0, label("TigerCoreOS 27", "h1"), label("In vier Schritten auf deinen PC", "dim"))), "tool"); s.dots = box(False, 8); s.dots.set_valign(3); h.pack_end(s.dots, False, False, 8); v.pack_start(h, False, False, 0)
        s.st = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, transition_duration=260); s.st.set_border_width(26); v.pack_start(s.st, True, True, 0); f = box(False, 12); f.set_border_width(20); v.pack_end(f, False, False, 0); s.back = button("Zurück", lambda: s.show(s.n - 1), "gray"); s.next = button("Weiter", s.go_on, "big"); f.pack_start(s.back, False, False, 0); f.pack_end(s.next, False, False, 0)
        p = box(True, 12); p.pack_start(label("1. Wohin soll TigerCoreOS?", "h1"), False, False, 0); s.dl = box(True, 10); p.pack_start(scroll(s.dl), True, True, 0); s.st.add_named(p, "0")
        p = box(True, 14); p.pack_start(label("2. Nutzer anlegen", "h1"), False, False, 0); p.pack_start(label("Mit diesem Nutzer meldest du dich an. Er darf auch Programme installieren und Updates machen. Merk dir das Passwort gut!", "dim", wrap=True, chars=74), False, False, 0); s.form = UserForm(lambda: s.check()); p.pack_start(s.form, False, False, 6); s.st.add_named(p, "1")
        p = box(True, 14); p.pack_start(label("3. Alles richtig?", "h1"), False, False, 0); s.sum = box(True, 10); p.pack_start(s.sum, False, False, 0); s.sure = Gtk.CheckButton(label=tr("Ja, alles auf dieser Festplatte darf gelöscht werden")); s.sure.connect("toggled", lambda *_: s.check()); p.pack_start(s.sure, False, False, 8); s.st.add_named(p, "2")
        p = box(True, 16); s.ph = label("4. Wird installiert", "h1", x=.5); s.pt = label("", "dim", x=.5, wrap=True, chars=66); s.pt.set_justify(Gtk.Justification.CENTER); s.pb = cls(Gtk.ProgressBar(), "bigbar"); s.pp = label("0 %", "h1", "orange", x=.5); p.pack_start(icon(SHARE + "/mark.png", 120), False, False, 16)
        for x in (s.ph, s.pt, s.pb, s.pp): p.pack_start(x, False, False, 0)
        s.st.add_named(p, "3"); s.w.show_all(); s.disks(); s.show(0)
    def disks(s):
        first = None
        try: gap = json.loads(run("pkexec", "/usr/libexec/tigercore-install", "--frei") or "{}")
        except ValueError: gap = {}
        lead = Gtk.RadioButton(); first = lead; s.keep = lead # hidden first button: nothing is chosen before the user chooses
        for d in json.loads(run("lsblk", "-J", "-b", "-o", "NAME,PATH,TYPE,SIZE,RO,MODEL,TRAN,MOUNTPOINTS,FSTYPE,LABEL") or '{"blockdevices":[]}')["blockdevices"]:
            # NAME above is needed: without it lsblk does not put the partitions under their disk and a full disk looks empty
            c = d.get("children", []); full = bool(c or d.get("fstype")) or any(re.fullmatch(re.escape(os.path.basename(d["path"])) + r"p?\d+", x) for x in os.listdir("/sys/class/block")); mp = [m for x in [d] + c for m in x.get("mountpoints") or [] if m]
            if d["type"] != "disk" or d["ro"] or d["path"].startswith(("/dev/zram", "/dev/loop", "/dev/fd")) or any(m.startswith("/run/initramfs") for m in mp) or d["size"] < 2**30: continue
            fs = {x.get("fstype") for x in c}; lock = "BitLocker" in fs; fr = gap.get(d["path"], 0)
            if c and fr >= 20 * 2**30 or c and lock:
                r = Gtk.RadioButton.new_from_widget(first); first = first or r; r.set_valign(3); r.path, r.neben, r.data = d["path"], True, False; r.txt = tr("Neben Windows" if not fs & {"ext4", "btrfs", "xfs", "crypto_LUKS", "LVM2_member"} else "Neben Windows und Linux") + f"  ({human(fr)})" if "ntfs" in fs else tr("In den freien Platz") + f"  ({human(fr)})"; r.set_sensitive(not lock); r.win = False; r.connect("toggled", lambda r: s.pick(r)); b = cls(Gtk.EventBox(), "card"); h = box(False, 14, r, icon("drive-multidisk", 40), box(True, 2, label(("Neben Windows und Linux" if fs & {"ext4", "btrfs", "xfs", "crypto_LUKS", "LVM2_member"} else "Neben Windows") if "ntfs" in fs or lock else "In den freien Platz", "h2"), label("Geht noch nicht: Windows ist mit BitLocker verschlüsselt." if lock else f"Alles andere bleibt. Nimmt nur den freien Platz: {human(fr)}", "orange" if lock else "dim", wrap=True, chars=60))); h.set_border_width(14); b.add(h); b.connect("button-press-event", lambda *_, r=r: r.get_sensitive() and r.set_active(True)); s.dl.pack_start(b, False, False, 0)
            elif fs & {"ntfs", "ext4", "btrfs", "xfs", "crypto_LUKS", "LVM2_member"} and d.get("tran") != "usb": # say why "beside" is missing
                h = box(False, 14, icon("drive-multidisk", 40), box(True, 2, label("Neben Windows und Linux: geht noch nicht", "h2"), label("Auf dieser Festplatte ist kein freier Platz. Mach zuerst in Windows mindestens 40 GB frei (Datenträgerverwaltung, Volume verkleinern).", "orange", wrap=True, chars=60))); h.set_border_width(14); b = cls(Gtk.EventBox(), "card"); b.add(h); s.dl.pack_start(b, False, False, 0)
            hint = "Achtung: Hier ist Windows drauf!" if fs & {"ntfs", "BitLocker"} else "Hier sind schon Daten drauf. Sie werden alle gelöscht!" if full else "Leer"; small = d["size"] < 10 * 2**30
            r = Gtk.RadioButton.new_from_widget(first); first = first or r; r.set_valign(3); r.path, r.txt = d["path"], f"{(d.get('model') or 'Festplatte').strip()}, {human(d['size'])}"; r.set_sensitive(not small); r.data = full; r.win = full; r.connect("toggled", lambda r: s.pick(r)); b = cls(Gtk.EventBox(), "card"); h = box(False, 14, r, icon("drive-harddisk", 40), box(True, 2, label((d.get("model") or "Festplatte").strip(), "h2"), label(f"{human(d['size'])}  ·  {'zu klein, es braucht 10 GB' if small else hint}", "orange" if full else "dim"))); h.set_border_width(14); b.add(h); b.connect("button-press-event", lambda *_, r=r: r.get_sensitive() and r.set_active(True)); s.dl.pack_start(b, False, False, 0)
        if not s.dl.get_children(): s.dl.pack_start(label("Keine Festplatte gefunden.", "dim"), False, False, 0)
        s.dl.show_all()
    def pick(s, r):
        if r.get_active(): s.disk = r; s.win = getattr(r, "win", False); s.sure.set_active(False)
        s.check()
    n = 0
    def check(s): s.next.set_sensitive([bool(s.disk), not s.form.problem(), s.sure.get_active(), not s.busy][s.n])
    def show(s, n):
        s.n = n; s.st.set_visible_child_name(str(n)); s.back.set_visible(n in (1, 2)); s.next.set_visible(n < 3); s.next.set_label("INSTALLIEREN" if n == 2 else "Weiter")
        for c in s.dots.get_children(): s.dots.remove(c)
        for i in range(4): l = cls(label(str(i + 1), x=.5), "step", *(["on"] if i <= n else [])); s.dots.pack_start(l, False, False, 0)
        s.dots.show_all()
        if n == 1: s.form.e["name"].grab_focus()
        if n == 2:
            for c in s.sum.get_children(): s.sum.remove(c)
            for i, a, b in (("drive-harddisk", "Festplatte", s.disk.txt), ("avatar-default", "Nutzer", f"{s.form.get('name') or s.form.get('user')}  ({s.form.get('user')})")): s.sum.pack_start(cls(box(False, 14, icon(i, 34), box(True, 0, label(a, "dim", "small"), label(b, "h2"))), "card"), False, False, 0)
            nb = getattr(s.disk, "neben", False); s.sure.set_label("Ja, in den freien Platz installieren" if nb else "Ja, alles auf dieser Festplatte darf gelöscht werden")
            if nb: s.sum.pack_start(label("Es wird nichts gelöscht. Beim Start kannst du dein System auswählen. Mach vorher trotzdem eine Sicherung.", "orange", wrap=True, chars=70), False, False, 0)
            else: s.sum.pack_start(label("Die ganze Festplatte wird gelöscht und mit TigerCoreOS beschrieben. Das kann man nicht rückgängig machen.", "orange", wrap=True, chars=70), False, False, 0)
            s.sum.show_all()
        s.check()
    def go_on(s):
        if s.n < 2: s.show(s.n + 1); return
        if s.n == 3: down(); return
        if s.win and not getattr(s.disk, "neben", False) and not ask(s.w, "Wirklich ALLES löschen?", "Auf dieser Festplatte ist schon etwas drauf. Alle Systeme und ALLE Dateien darauf (auch Windows oder Linux Mint) sind danach für immer weg.", ok="Alles löschen", red=True): return
        s.busy = True; s.show(3); j = json.dumps(dict(disk=s.disk.path, mode="neben" if getattr(s.disk, "neben", False) else "ganz", voll=s.win, name=s.form.get("name"), user=s.form.get("user"), password=s.form.get("a"), host="tigercore", lang=conf("lang"))); s.err = "Der Installer hat plötzlich aufgehört."; s.fin = False
        def w():
            p = subprocess.Popen(["pkexec", "/usr/libexec/tigercore-install"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True); p.stdin.write(j); p.stdin.close()
            for l in p.stdout: GLib.idle_add(lambda l=l.strip(): s.line(l) and False)
            return p.wait()
        bg(w, lambda r: s.end())
    def line(s, l):
        if l.startswith("P "): _, n, t = l.split(" ", 2); s.pb.set_fraction(int(n) / 100); s.pp.set_text(n + " %"); s.pt.set_text(t + " …")
        elif l.startswith("FEHLER "): s.err = l[7:]
        elif l == "FERTIG": s.fin = True
    def end(s):
        s.busy = False
        if s.fin: s.ph.set_text("Fertig!"); s.pt.set_text("TigerCoreOS ist jetzt fest installiert. Nach dem Neustart meldest du dich mit deinem Nutzer an."); s.next.set_label("NEU STARTEN"); s.next.show(); s.next.set_sensitive(True)
        else: s.ph.set_text("Das hat nicht geklappt"); s.pt.set_text("Grund: " + s.err); s.n = 2; s.back.show()
# ------------------------------------------------------------------ fireworks
class Firework:
    """fireworks over a tiger night sky with a countdown to the new year; click or space launches rockets"""
    COL = [(1, .48, .09), (1, .72, .25), (1, .25, .08), (1, .93, .75), (.55, .85, 1), (.75, .5, 1), (.55, 1, .55)]
    def __init__(s, a):
        import cairo; gi.require_version("PangoCairo", "1.0"); from gi.repository import PangoCairo; s.cr, s.PC = cairo, PangoCairo; s.w = window("Feuerwerk", 980, 620); s.a = Gtk.DrawingArea(); s.a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); s.a.connect("draw", s.draw); s.a.connect("button-press-event", lambda w, e: s.rocket(e.x, e.y)); s.w.connect("key-press-event", lambda w, e: s.rocket() if e.keyval == Gdk.KEY_space else None); s.w.add(s.a)
        s.r = []; s.p = []; s.t = time.time(); s.next = 0; s.stars = [(random.random(), random.random() * .8, random.random()) for _ in range(120)]; s.w.show_all(); GLib.timeout_add(33, s.step)
    def rocket(s, x=None, y=None):
        W, H = max(300, s.a.get_allocated_width()), max(200, s.a.get_allocated_height()); x = x if x is not None else random.uniform(.12, .88) * W; y = y if y is not None else random.uniform(.12, .5) * H; s.r.append([x + random.uniform(-40, 40), H, x, y, random.choice(s.COL), 0.0]); return True
    def bang(s, x, y, c):
        kind = random.random(); n = 150; s.f = getattr(s, "f", []); s.f.append([x, y, c, 1.0])
        for i in range(n):
            an = i / n * 2 * math.pi; v = 330 * math.sqrt(random.random()) if kind < .6 else random.choice((330, 200)) if kind < .8 else 150 + 190 * abs(math.sin(an * 2.5)); s.p.append([x, y, math.cos(an) * v, math.sin(an) * v, 1.0, random.uniform(.42, .75), c if random.random() < .8 else (1, .95, .85)])
        s.p = s.p[-1500:]
    def step(s):
        n = time.time(); d = min(.06, n - s.t); s.t = n; party = time.localtime().tm_mon == 1 and time.localtime().tm_mday == 1 and time.localtime().tm_hour == 0
        if n > s.next: s.rocket(); s.next = n + random.uniform(.25, .7) if party else n + random.uniform(.45, 1.1)
        for r in s.r[:]:
            r[5] += d / .8
            if r[5] >= 1: s.r.remove(r); s.bang(r[2], r[3], r[4])
        for q in s.p: q[0] += q[2] * d; q[1] += q[3] * d; k = .955; q[2] *= k; q[3] = q[3] * k + 95 * d; q[4] -= q[5] * d
        for q in getattr(s, "f", []): q[3] -= d * 2.2
        s.f = [q for q in getattr(s, "f", []) if q[3] > 0]; s.p = [q for q in s.p if q[4] > 0]; s.a.queue_draw(); return True
    def text(s, c, t, font, W, y, col, al=1):
        l = s.a.create_pango_layout(tr(t)); l.set_font_description(Pango.FontDescription(font)); w, h = l.get_pixel_size(); c.move_to((W - w) / 2, y); c.set_source(col) if hasattr(col, "add_color_stop_rgb") else c.set_source_rgba(*col, al); s.PC.show_layout(c, l); return h
    def draw(s, w, c):
        cr = s.cr; W, H = w.get_allocated_width(), w.get_allocated_height(); g = cr.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, .03, .015, .05); g.add_color_stop_rgb(.6, .08, .03, .05); g.add_color_stop_rgb(1, .24, .08, .02); c.set_source(g); c.paint()
        for x, y, z in s.stars: c.set_source_rgba(1, .95, .85, .25 + .5 * abs(math.sin(s.t * (.4 + z) + z * 9))); c.rectangle(x * W, y * H, 1 + z, 1 + z); c.fill()
        c.set_operator(cr.OPERATOR_ADD); c.set_line_cap(cr.LINE_CAP_ROUND)
        for x0, y0, x, y, col, f in s.r: e = 1 - (1 - f) ** 2; X, Y = x0 + (x - x0) * e, y0 + (y - y0) * e; c.set_source_rgba(1, .8, .45, .9); c.set_line_width(2.4); c.move_to(X, Y); c.line_to(X - (x - x0) * .05, Y + 26 * (1 - f) + 6); c.stroke()
        for x, y, col, l in getattr(s, "f", []): g = cr.RadialGradient(x, y, 0, x, y, 300); g.add_color_stop_rgba(0, *col, .55 * l * l); g.add_color_stop_rgba(1, *col, 0); c.set_source(g); c.arc(x, y, 300, 0, 7); c.fill()
        for x, y, vx, vy, l, _, col in s.p:
            al = min(1, l * 1.6); X, Y = x - vx * .17, y - vy * .17; c.set_source_rgba(*col, al * .28); c.set_line_width(2 + 5 * l); c.move_to(x, y); c.line_to(X, Y); c.stroke(); c.set_source_rgba(*col, al); c.set_line_width(1 + 2.2 * l); c.move_to(x, y); c.line_to((x + X) / 2, (y + Y) / 2); c.stroke()
            if l > .55 or random.random() < .12: c.set_source_rgba(1, .97, .9, al); c.arc(x, y, .8 + 1.5 * l, 0, 7); c.fill()
        c.set_operator(cr.OPERATOR_OVER); t = time.localtime(); y = H * .60; g = cr.LinearGradient(W * .3, y, W * .7, y + 90); g.add_color_stop_rgb(0, 1, .84, .45); g.add_color_stop_rgb(.5, 1, .55, .14); g.add_color_stop_rgb(1, 1, .30, .06)
        if t.tm_mon == 1 and t.tm_mday == 1: s.text(c, "FROHES NEUES JAHR", "Noto Sans SemiBold 18", W, y - 34, (1, .92, .85), .9); s.text(c, str(t.tm_year), "Noto Sans Black 74", W, y, g)
        else:
            left = int(time.mktime((t.tm_year + 1, 1, 1, 0, 0, 0, 0, 0, -1)) - time.time()); d, r = divmod(max(0, left), 86400); s.text(c, f"BIS {t.tm_year + 1}", "Noto Sans SemiBold 18", W, y - 34, (1, .92, .85), .9); s.text(c, (f"{d} Tage  " if d > 1 else "1 Tag  " if d else "") + f"{r // 3600:02}:{r // 60 % 60:02}:{r % 60:02}", "Noto Sans Black 64", W, y, g)
        s.text(c, "Klick irgendwo hin für eine Rakete", "Noto Sans 11", W, H - 34, (1, .9, .8), .55)
# ------------------------------------------------------------------ settings
DESKALL = [("0", "Nur Haupt-Bildschirm"), ("1", "Überall die gleichen"), ("2", "Auf die Bildschirme verteilt")]
ui_light = lambda: conf("hell") == "1"
class Settings:
    def __init__(s, args):
        s.w = window("Einstellungen", 940, 640); h = box(False, 0); s.w.add(h); side = cls(box(True, 1), "side"); side.set_size_request(200, -1); h.pack_start(side, False, False, 0); s.c = Gtk.Box(); s.c.set_border_width(22); h.pack_start(s.c, True, True, 0); s.b = {}; s.tim = 0
        s.find = Gtk.Entry(placeholder_text=tr("Einstellung suchen …")); s.find.connect("changed", lambda *_: s.filter()); side.pack_start(s.find, False, False, 6); lst = box(True, 1); side.pack_start(scroll(lst), True, True, 0); s.words = {}
        fs = {"look": s.look, "desk": s.desk, "dock": s.dock, "bar": s.bar, "windows": s.windows, "text": s.text_, "night": s.night, "gaming": lambda v: __import__("play").gaming(s, v), "code": lambda v: __import__("play").coding(s, v), "grub": s.grub, "lang": s.lang, "users": s.users, "internet": s.internet, "sound": s.sound, "screen": s.screen, "mouse": s.mouse, "keys": s.keys, "notes": s.notes, "start": s.start, "defs": s.defs, "power": s.power, "disk": s.disk, "time": s.time, "schutz": s.schutz, "secret": s.secret, "update": s.update, "about": s.about, "punkte": lambda v: __import__("zeit").punkte(s, v)}
        for k, n, i, f, w in ((k, n, i, fs[k], w) for k, n, i, w in PAGES): b = cls(Gtk.Button(), "flat"); b.add(box(False, 10, icon(i, 22), label(n))); b.connect("clicked", lambda *_, k=k, f=f: s.show(k)); lst.pack_start(b, False, False, 0); s.b[k] = (b, f); s.words[k] = (n + " " + tr(n) + " " + w).lower()
        s.w.show_all(); s.show(args[0] if args and args[0] in s.b else "look"); s.b[s.page][0].grab_focus()
    def lang(s, v):
        s.head(v, "Sprache", "Die wichtigsten Texte gibt es in 11 Sprachen. Bei allen anderen Sprachen sind Datum und Wochentage übersetzt und der Rest ist Englisch."); l = LangList(lambda c: (set_lang(c), os.execv(sys.executable, [sys.executable, os.path.realpath(__file__), "tiger-settings", "lang"])), conf("lang") or "de"); l.set_size_request(-1, 460); v.pack_start(l, True, True, 0)
    def schutz(s, v):
        s.head(v, "Schutz", "TigerSchutz prüft deine Dateien auf Viren."); v.pack_start(box(False, 10, button("TigerSchutz öffnen", lambda: go("tiger-schutz"))), False, False, 0); s.switch(v, "Downloads prüfen", "Jede neue Datei wird von allein geprüft", conf("autoscan", "1") == "1", lambda x: conf_set("autoscan", "1" if x else "0"))
    def filter(s):
        q = s.find.get_text().lower().strip(); hit = [k for k in s.b if q in s.words[k]]; [s.b[k][0].set_visible(k in hit) for k in s.b]
        if q and hit and s.page not in hit: s.show(hit[0])
    def show(s, k):
        s.page = k
        for n, (b, _) in s.b.items(): (b.get_style_context().add_class if n == k else b.get_style_context().remove_class)("on")
        for c in s.c.get_children(): s.c.remove(c); c.destroy()
        v = box(True, 14); s.c.pack_start(scroll(v), True, True, 0); s.b[k][1](v); s.c.show_all()
    # ---- short forms: one line = one setting that is stored and used at once
    def sw(s, v, t, d, k, df="1"): s.switch(v, t, d, conf(k, df) == "1", lambda x: (conf_set(k, "1" if x else "0"), s.tell("say reload")))
    def sl(s, v, t, d, k, a, b, df, step=1): s.slider(v, t, d, a, b, int(conf(k, str(df)) or df), lambda x: (conf_set(k, f"{x:.0f}"), s.tell("say reload")), step)
    def ch(s, v, t, d, k, opts, df): s.choice(v, t, d, opts, conf(k, df) or df, lambda x: (conf_set(k, x), s.tell("say reload")))
    def sub(s, v, t): l = label(t, "h2"); l.set_margin_top(8); v.pack_start(l, False, False, 0)
    def dock(s, v):
        s.head(v, "Dock", "Zieh ein Symbol mit der Maus nach links oder rechts, um es zu verschieben."); s.sw(v, "Dock auf allen Bildschirmen", "Jeder Bildschirm bekommt sein eigenes Dock", "dockall", "0"); s.sw(v, "Dock immer anzeigen", "Aus: Es ist weg, wenn ein Fenster darüber liegt. Die Tiger-Taste holt es zurück.", "dockstay"); s.sw(v, "Dock mit der Maus holen", "An: Ein verstecktes Dock kommt, wenn die Maus ganz unten ist", "dockmaus", "0"); s.sl(v, "Größe der Dock-Symbole", "Die Symbole unten in der Leiste", "docksize", 34, 50, 46); s.sw(v, "Symbole wachsen", "wenn die Maus im Dock drüber geht", "dockzoom"); s.sw(v, "Symbole hüpfen", "wenn eine App startet", "dockhop"); s.sw(v, "Namen anzeigen", "über dem Symbol unter der Maus", "docknames")
        s.line(v, "Dock zurücksetzen", "Alle Symbole wie am Anfang", button("Zurücksetzen", lambda: (conf_set("dock", ""), s.tell("say reload")), "gray"))
    def bar(s, v):
        s.head(v, "Leiste und Uhr"); s.sw(v, "Datum in der Leiste", "neben der Uhrzeit", "bardate"); s.sw(v, "Sekunden anzeigen", "in der Leiste oben", "sec", "0"); s.sw(v, "12-Stunden-Uhr", "3:30 PM statt 15:30", "h12", "0"); s.sl(v, "Größe vom Logo", "oben links, gilt nach dem nächsten Anmelden", "logo", 16, 28, 24); s.sub(v, "Uhr auf dem Desktop"); e = Gtk.Entry(text=conf("spruch"), placeholder_text=tr("zum Beispiel: Hallo Chef!"), max_length=34, width_chars=22); e.connect("changed", lambda w: (conf_set("spruch", w.get_text().strip()), s.tell("say reload"))); s.line(v, "Dein Spruch", "statt Guten Tag", e); s.sw(v, "Uhr anzeigen", "Das Glas-Fenster auf dem Desktop", "widget"); s.ch(v, "Platz", "Wo die Uhr steht", "widgetpos", [("rechts", "Rechts"), ("mitte", "Mitte"), ("links", "Links")], "rechts"); s.sw(v, "Prozessor, RAM und Speicher", "die drei Kreise unter der Uhr", "widgetvals")
    def windows(s, v):
        s.head(v, "Fenster"); s.sw(v, "Animationen", "Fenster gleiten beim Öffnen und Schließen", "anim"); s.ch(v, "Tempo der Animationen", "", "slow", [("45", "Turbo"), ("70", "Schnell"), ("100", "Normal"), ("170", "Langsam"), ("400", "Zeitlupe")], "100"); s.ch(v, "Knöpfe am Fenster", "Schließen, Groß, Klein", "side", [("0", "Rechts"), ("1", "Links")], "0")
    def night(s, v):
        s.head(v, "Nachtlicht", "Wärmere Farben, angenehmer für die Augen am Abend."); s.sl(v, "Stärke", "Ganz links ist aus", "night", 0, 100, 0, 5)
    def notes(s, v):
        s.head(v, "Nachrichten"); s.sw(v, "Nicht stören", "Apps zeigen keine Nachrichten, TigerCoreOS schon", "dnd", "0"); s.ch(v, "Wie lange sie bleiben", "", "notetime", [("3", "3 Sekunden"), ("6", "6 Sekunden"), ("12", "12 Sekunden"), ("30", "30 Sekunden")], "6"); s.line(v, "Ausprobieren", "", button("Test-Nachricht", lambda: say("Hallo!", "So sehen Nachrichten aus."), "gray"))
    def text_(s, v):
        s.head(v, "Schrift", "Gilt für Programme, die du neu öffnest."); fam = {f.get_name() for f in s.w.get_pango_context().list_families()}; s.ch(v, "Schriftart", "", "font", [(f, f) for f in ("Noto Sans", "Noto Serif", "Noto Sans Mono", "Droid Sans", "C059", "Nimbus Sans", "URW Gothic", "Z003") if f in fam], "Noto Sans"); s.choice(v, "Schriftgröße", "", [("0.9", "Klein"), ("1", "Normal"), ("1.15", "Groß"), ("1.3", "Sehr groß"), ("1.5", "Riesig")], conf("text", "1") or "1", lambda x: conf_set("text", x)); s.sw(v, "Fette Schrift", "Alles ist besser lesbar", "bold", "0"); s.sw(v, "Breite Scroll-Leisten", "leichter zu treffen", "bigscroll", "0"); s.sw(v, "Blinkender Strich", "beim Schreiben", "blink")
    def start(s, v):
        s.head(v, "Autostart", "Diese Apps starten nach dem Anmelden von allein."); d = os.path.expanduser("~/.config/autostart")
        def put(a, on):
            t = os.path.join(d, a.get_id()); os.makedirs(d, exist_ok=True)
            try: shutil.copy(a.get_filename(), t) if on else os.path.exists(t) and os.remove(t)
            except OSError as e: say("Das hat nicht geklappt", e.strerror or "")
        for a in apps(): s.switch(v, dn(a), tr(a.get_description() or ""), os.path.exists(os.path.join(d, a.get_id())), lambda x, a=a: put(a, x))
    def defs(s, v):
        s.head(v, "Standard-Apps", "Womit Dateien und Links geöffnet werden.")
        for t, m in (("Internet", "x-scheme-handler/https"), ("Bilder", "image/png"), ("Musik", "audio/mpeg"), ("Videos", "video/mp4"), ("Texte", "text/plain"), ("PDF", "application/pdf"), ("E-Mail", "x-scheme-handler/mailto")):
            al = [a for a in Gio.AppInfo.get_all_for_type(m) if a.get_id()]; cur = Gio.AppInfo.get_default_for_type(m, False)
            if not al: continue
            ms = {"x-scheme-handler/https": ["x-scheme-handler/https", "x-scheme-handler/http", "text/html"], "image/png": ["image/png", "image/jpeg", "image/gif", "image/webp"], "video/mp4": ["video/mp4", "video/x-matroska", "video/webm"], "audio/mpeg": ["audio/mpeg", "audio/ogg", "audio/flac", "audio/x-wav"]}.get(m, [m])
            def st(i, ms=ms):
                for q in ms:
                    try: Gio.DesktopAppInfo.new(i).set_as_default_for_type(q)
                    except (TypeError, GLib.Error): pass
            s.choice(v, t, "", [(a.get_id(), dn(a)) for a in al], cur.get_id() if cur else "", st)
    def secret(s, v):
        import secrets; on = ":" in conf("geheim"); s.head(v, "Geheim-Modus", "Denk dir eine geheime PIN aus. Tippst du sie in den Rechner und drückst =, öffnet sich etwas Geheimes."); e = [Gtk.Entry(visibility=False, placeholder_text=tr(t), input_purpose=Gtk.InputPurpose.DIGITS) for t in ("Geheime PIN", "Noch einmal")]; c = cls(box(True, 10, label("PIN ändern" if on else "PIN erstellen", "h2"), *e), "card"); why = label("4 bis 10 Zahlen. Nimm nicht deine Anmelde-PIN.", "dim", "small"); c.pack_start(why, False, False, 0)
        def save():
            a, b = (x.get_text() for x in e)
            if not re.fullmatch(r"\d{4,10}", a): why.set_text("Die PIN muss 4 bis 10 Zahlen haben."); return
            if a != b: why.set_text("Die beiden PINs sind nicht gleich."); return
            z = secrets.token_hex(8); conf_set("geheim", z + ":" + pin_hash(a, z)); say("Geheime PIN gespeichert", "Tippe sie in den Rechner und drücke =."); s.show("secret")
        r = box(False, 10, button("Speichern", save))
        if on: r.pack_start(button("Ausschalten", lambda: (conf_set("geheim", ""), s.show("secret")), "gray"), False, False, 0)
        c.pack_start(r, False, False, 0); v.pack_start(c, False, False, 0)
    def screens_ask(s):
        import socket; k = socket.socket(socket.AF_UNIX); k.settimeout(2); b = b""; r = []
        try:
            k.connect(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "tigerwm.sock")); k.sendall(b"screens?\n")
            while b"screens.\n" not in b: b += k.recv(65536)
        except OSError: return r
        for l in b.decode(errors="replace").splitlines():
            f = l.split("\t")
            if f[0] == "screen" and len(f) > 9: r.append(dict(n=f[1], model=f[2], x=int(f[3]), y=int(f[4]), w=int(f[5]), h=int(f[6]), main=f[7] == "1", mode=f[8], modes=f[9].split()))
        return r
    def screen(s, v):
        s.head(v, "Bildschirme"); al = s.screens_ask(); nm = lambda q: q["model"] if q["model"] and q["model"] != "Unknown" else q["n"]
        def store(n, **k):
            try: d = json.loads(conf("screens") or "{}")
            except ValueError: d = {}
            if k.get("main"): [x.pop("main", None) for x in d.values()]
            d.setdefault(n, {}).update(k); conf_set("screens", json.dumps(d)); s.tell("say reload"); GLib.timeout_add(700, lambda: s.page == "screen" and s.show("screen") or False)
        if al:
            a = Gtk.DrawingArea(); a.set_size_request(-1, 170); v.pack_start(cls(box(True, 0, a), "card"), False, False, 0)
            def draw(w, c):
                x0, y0 = min(q["x"] for q in al), min(q["y"] for q in al); W, H = max(q["x"] + q["w"] for q in al) - x0, max(q["y"] + q["h"] for q in al) - y0; k = min((w.get_allocated_width() - 20) / W, 150 / H); ox, oy = (w.get_allocated_width() - W * k) / 2, (170 - H * k) / 2
                for i, q in enumerate(al): x, y, z, h = ox + (q["x"] - x0) * k + 3, oy + (q["y"] - y0) * k + 3, q["w"] * k - 6, q["h"] * k - 6; rrect(c, x, y, z, h, 10); c.set_source_rgba(1, .5, .12, .75 if q["main"] else .22); c.fill_preserve(); c.set_source_rgba(1, .8, .55, .9); c.set_line_width(1.5); c.stroke(); c.set_source_rgb(1, 1, 1); c.select_font_face("Noto Sans", 0, 1); c.set_font_size(26); e = c.text_extents(str(i + 1)); c.move_to(x + z / 2 - e[2] / 2, y + h / 2 + 9); c.show_text(str(i + 1))
            a.connect("draw", lambda w, c: draw(w, c) and False)
        m = next((q for q in al if q["main"]), None)
        for i, q in enumerate(al):
            s.sub(v, f"{i + 1}. {nm(q)}"); f = lambda z: "{} × {}, {} Hz".format(*z.replace("@", "x").split("x")[:2], round(int(z.split("@")[1]) / 1000)); ms = list(dict.fromkeys([q["mode"]] + q["modes"]))
            if len(ms) > 1: s.choice(v, "Auflösung", "", [(z, f(z)) for z in ms], q["mode"], lambda z, n=q["n"]: store(n, mode=z))
            else: v.pack_start(label(f(q["mode"]), "dim"), False, False, 0)
            if len(al) > 1:
                if q["main"]: s.line(v, "Haupt-Bildschirm", "Hier sind Leiste und Dock", label("Aktiv", "orange"))
                else:
                    s.line(v, "Haupt-Bildschirm", "Leiste und Dock hierher holen", button("Nehmen", lambda n=q["n"]: store(n, main=1))); P = dict(rechts=(m["x"] + m["w"], m["y"]), links=(m["x"] - q["w"], m["y"]), oben=(m["x"], m["y"] - q["h"]), unten=(m["x"], m["y"] + m["h"]), gleich=(m["x"], m["y"])); cur = next((k for k, z in P.items() if z == (q["x"], q["y"])), "rechts")
                    s.choice(v, "Wo steht er?", "vom Haupt-Bildschirm aus gesehen", [("links", "Links"), ("rechts", "Rechts"), ("oben", "Oben"), ("unten", "Unten"), ("gleich", "Gleiches Bild")], cur, lambda k, n=q["n"], P=P: store(n, x=P[k][0], y=P[k][1]))
        if len(al) > 1: s.sub(v, "Alle Bildschirme"); s.sw(v, "Dock auf allen Bildschirmen", "Jeder Bildschirm bekommt sein eigenes Dock", "dockall", "0"); s.ch(v, "Symbole auf mehreren Bildschirmen", "Verteilt: zieh sie einfach hinüber", "deskall", DESKALL, "0")
        if len(al) == 1: v.pack_start(label("Steck einen zweiten Bildschirm an, dann kannst du ihn hier einstellen.", "dim", wrap=True), False, False, 0)
        b = run("tiger-licht")
        if b.isdigit(): z = Gtk.Scale.new_with_range(0, 5, 100, 1); z.set_draw_value(False); z.set_value(int(b)); z.connect("value-changed", lambda w: go(["tiger-licht", f"{w.get_value():.0f}"])); v.pack_start(cls(box(True, 8, label("Helligkeit", "h2"), z), "card"), False, False, 0)
    # ---- more pages
    def head(s, v, t, d=""): v.pack_start(label(t, "h1"), False, False, 0); d and v.pack_start(label(d, "dim", wrap=True, chars=62), False, False, 0)
    def line(s, v, t, d, w): h = cls(box(False, 14, box(True, 1, label(t, "h2"), label(d, "dim", "small", wrap=True, chars=46))), "card"); w.set_valign(3); h.pack_end(w, False, False, 0); v.pack_start(h, False, False, 0)
    def switch(s, v, t, d, on, f): w = Gtk.Switch(active=on); w.connect("notify::active", lambda w, _: f(w.get_active())); s.line(v, t, d, w)
    def slider(s, v, t, d, a, b, val, f, step=1): z = Gtk.Scale.new_with_range(0, a, b, step); z.set_draw_value(False); z.set_size_request(230, -1); z.set_value(val); z.connect("value-changed", lambda w: f(w.get_value())); s.line(v, t, d, z)
    def choice(s, v, t, d, opts, cur, f):
        c = Gtk.ComboBoxText(); [c.append(k, tr(n)) for k, n in opts]; c.set_active_id(cur) or c.set_active(0); c.connect("changed", lambda w: f(w.get_active_id())); s.line(v, t, d, c)
    def tell(s, *l): w = WM(); [w.send(x) for x in l]
    def root(s, d, then=None):
        def done(r):
            if isinstance(r, Exception): say("Das hat nicht geklappt", str(r)); return
            say(r.stdout.strip() or "Das wurde nicht erlaubt."); r.returncode == 0 and then and then()
        allowed(s.w, ["pkexec", "/usr/libexec/tigercore-user"], json.dumps(d), done)
    def users(s, v):
        import pwd, grp; s.head(v, "Benutzer", "Jeder Nutzer hat ein eigenes Passwort und eigene Dateien."); s.line(v, "Dein Profilbild", "Es steht im Startmenü", box(False, 10, face_pic(48), button("Ändern", s.face, "gray"))); me = GLib.get_user_name(); ad = grp.getgrnam("wheel").gr_mem
        for p in sorted((p for p in pwd.getpwall() if 1000 <= p.pw_uid < 60000), key=lambda p: p.pw_uid):
            n = p.pw_gecos.split(",")[0] or p.pw_name; h = box(False, 8); h.pack_start(button("Passwort", lambda u=p.pw_name: s.pw(u), "gray"), False, False, 0); h.pack_start(button("Name", lambda u=p.pw_name, n=n: s.rename(u, n), "gray"), False, False, 0); ia = p.pw_name in ad; q = button("Admin" if ia else "Normal", lambda u=p.pw_name, n=n, ia=ia: s.role(u, n, ia), *([] if ia else ["gray"]), tip="Klick: Admin oder normaler Nutzer"); h.pack_start(q, False, False, 0)
            if p.pw_name != me: h.pack_start(button("", lambda u=p.pw_name, n=n: ask(s.w, f"{n} löschen?", "Alle Dateien von diesem Nutzer werden auch gelöscht.", ok="Löschen", red=True) and s.root(dict(do="del", user=u), lambda: s.page == "users" and s.show("users")), "gray", icon="user-trash-symbolic", size=16, tip="Löschen"), False, False, 0)
            s.line(v, n + ("  (du)" if p.pw_name == me else ""), p.pw_name + ("  ·  Admin, darf alles ändern" if p.pw_name in ad else "  ·  normaler Nutzer"), h)
        c = cls(box(True, 12, label("Neuen Nutzer anlegen", "h2")), "card"); v.pack_start(c, False, False, 0); f = UserForm(); c.pack_start(f, False, False, 0); a = Gtk.CheckButton(label=tr("Admin: darf Programme installieren und alles ändern")); c.pack_start(a, False, False, 0)
        def add():
            w = f.problem()
            if w: f.why.set_text(w); return
            s.root(dict(do="add", user=f.get("user"), name=f.get("name"), password=f.get("a"), admin=a.get_active()), lambda: s.page == "users" and s.show("users"))
        c.pack_start(box(False, 0, button("Nutzer anlegen", add)), False, False, 0)
    def role(s, u, n, ia):
        me = u == GLib.get_user_name(); t = (f"{n} wird ein normaler Nutzer", "Programme installieren und das System ändern geht dann nur noch mit dem Passwort von einem Admin." + (" Das bist du selbst!" if me else "")) if ia else (f"{n} wird Admin", "Ein Admin darf alles: Programme installieren, Nutzer ändern und löschen.")
        if ask(s.w, *t, ok="JA"): s.root(dict(do="role", user=u, admin=not ia), lambda: s.page == "users" and s.show("users"))
    def rename(s, u, n):
        x = ask(s.w, "Neuer Name", "So heißt der Nutzer überall. Zum Anmelden bleibt es derselbe.", entry=n)
        if x and x.strip(): s.root(dict(do="name", user=u, name=x.strip()), lambda: s.page == "users" and s.show("users"))
    def face(s):
        x = s.pickimg()
        if x:
            try: b = GdkPixbuf.Pixbuf.new_from_file(x); q = min(b.get_width(), b.get_height()); b.new_subpixbuf((b.get_width() - q) // 2, (b.get_height() - q) // 2, q, q).scale_simple(256, 256, GdkPixbuf.InterpType.BILINEAR).savev(os.path.expanduser("~/.config/tiger-profil.png"), "png", [], []); s.tell("say reload"); s.show("users")
            except GLib.Error as e: say("Das Bild geht nicht", e.message)
    def mypw(s):
        """own PIN or password: old and new in one window, without another question"""
        d = Gtk.Dialog(title=tr("PIN oder Passwort ändern"), transient_for=s.w, modal=True, use_header_bar=0); b = d.get_content_area(); b.set_border_width(22); b.set_spacing(12); b.add(label("PIN oder Passwort ändern", "h2")); b.add(label("Damit meldest du dich an und erlaubst Sachen. Nur Zahlen sind auch gut.", "dim", wrap=True, chars=42)); e = [Gtk.Entry(visibility=False) for _ in range(3)]; [b.add(box(True, 4, label(n, "small"), x)) for n, x in zip(("Jetzige PIN oder Passwort", "Neue PIN oder Passwort", "Neue noch einmal"), e)]; why = label("", "orange", wrap=True, chars=42); b.add(why); go_ = button("Ändern", lambda: do()); b.add(go_)
        def do(*_):
            o, n, m = [x.get_text() for x in e]
            if not o: why.set_text("Gib zuerst die jetzige PIN ein."); e[0].grab_focus(); return
            if len(n) < 4: why.set_text("Die neue braucht mindestens 4 Zeichen."); e[1].grab_focus(); return
            if n != m: why.set_text("Die beiden neuen sind nicht gleich."); e[2].grab_focus(); return
            if not go_.get_sensitive(): return
            go_.set_sensitive(False); why.set_text("Einen Moment …")
            def done(r):
                x = ((getattr(r, "stdout", "") or "").strip().splitlines() or ["Das hat nicht geklappt."])[-1]; go_.set_sensitive(True)
                if getattr(r, "returncode", 1) == 0: d.response(1); say("PIN oder Passwort", x)
                else: why.set_text(x)
            bg(lambda: subprocess.run(["pkexec", "/usr/libexec/tigercore-mypw"], input=o + "\n" + n + "\n", capture_output=True, text=True), done)
        [x.connect("activate", do) for x in e]; d.show_all(); d.run(); d.destroy()
    def pw(s, u):
        if u == GLib.get_user_name(): s.mypw(); return
        d = Gtk.Dialog(title=tr("Neues Passwort"), transient_for=s.w, modal=True, use_header_bar=0); b = d.get_content_area(); b.set_border_width(22); b.set_spacing(12); b.add(label(f"Neues Passwort für {u}", "h2")); e = [Gtk.Entry(visibility=False, placeholder_text=tr(t)) for t in ("Neues Passwort", "Noch einmal")]; [b.add(x) for x in e]; b.add(button("Ändern", lambda: d.response(1))); e[1].connect("activate", lambda *_: d.response(1)); d.show_all(); r = d.run(); p = [x.get_text() for x in e]; d.destroy()
        if r != 1: return
        if len(p[0]) < 4 or p[0] != p[1]: say("Passwort nicht geändert", "Beide müssen gleich sein und mindestens 4 Zeichen haben."); return
        s.root(dict(do="passwd", user=u, password=p[0]))
    def desk(s, v):
        s.head(v, "Desktop"); s.sw(v, "Apps auf dem Desktop", "Rechtsklick auf eine App: Auf den Desktop", "desk"); s.ch(v, "Symbole auf mehreren Bildschirmen", "Verteilt: zieh sie einfach hinüber", "deskall", DESKALL, "0"); s.sl(v, "Größe der Symbole", "auf dem Desktop", "deskicon", 32, 96, 56, 4); s.sw(v, "Lebendiger Hintergrund", "Funken, Schnee, Sterne oder Blasen, passend zum Bild. Steht beim Spielen still.", "live"); s.sw(v, "Ein Klick öffnet", "statt Doppelklick", "oneclick", "0"); s.sw(v, "Uhr auf dem Desktop", "Mehr dazu unter Leiste und Uhr", "widget"); s.ch(v, "Hintergrund wechselt", "von allein", "wallslide", [("0", "Nie"), ("1", "Jede Minute"), ("10", "Alle 10 Minuten"), ("60", "Jede Stunde")], "0")
    def mouse(s, v):
        s.head(v, "Maus"); s.sub(v, "Maus-Style"); g = Gtk.FlowBox(max_children_per_line=5, min_children_per_line=5, halign=1, selection_mode=0, row_spacing=6, column_spacing=6); v.pack_start(g, False, False, 0); cur_, siz = pointer()
        def style(n=None, z=None):
            n and conf_set("maus", n); z and conf_set("mausgr", str(z)); t = Gtk.Settings.get_default(); t.set_property("gtk-cursor-theme-name", pointer()[0]); t.set_property("gtk-cursor-theme-size", pointer()[1]); s.tell(pointer_env()); s.tell("say reload"); s.show("mouse")
        for n, t in POINTERS:
            try: p = GdkPixbuf.Pixbuf.new_from_file_at_size(f"/usr/share/icons/{n}/bild.png", 46, 46)
            except GLib.Error: continue
            b = cls(Gtk.Button(), "flat", *(["on"] if n == cur_ else [])); q = box(True, 6, Gtk.Image.new_from_pixbuf(p), label(t, "small", x=.5)); q.set_size_request(84, 76); q.set_border_width(4); b.add(q); b.connect("clicked", lambda *_, n=n: style(n)); g.add(b)
        s.choice(v, "Größe der Maus", "Sofort sichtbar. Offene Apps übernehmen es beim nächsten Öffnen.", [("24", "Klein"), ("32", "Normal"), ("48", "Groß"), ("64", "Riesig")], str(siz), lambda x: style(z=x)); s.sub(v, "Bewegung"); f = lambda k: lambda x: (conf_set(k, f"{x:.0f}" if isinstance(x, float) else "1" if x else "0"), s.tell("say reload"))
        sp = lambda x: "Schnecke" if x < -60 else "Langsam" if x < -10 else "Normal" if x <= 10 else "Schnell" if x < 110 else "Turbo" if x < 260 else "ULTRA-TURBO"; cur = int(conf("mspeed", "0") or 0); z = Gtk.Scale.new_with_range(0, -100, 400, 10); z.set_draw_value(False); z.set_size_request(270, -1); z.set_value(cur); z.add_mark(0, Gtk.PositionType.BOTTOM, None); zl = label(sp(cur), "orange", x=1); z.connect("value-changed", lambda w: (zl.set_text(sp(w.get_value())), f("mspeed")(w.get_value()))); s.line(v, "Geschwindigkeit", "Von Schnecke bis Ultra-Turbo", box(True, 2, z, zl)); s.switch(v, "Für Linkshänder", "Linke und rechte Taste tauschen", conf("mleft") == "1", f("mleft")); s.switch(v, "Scrollen umdrehen", "So wie am Handy", conf("mnatural") == "1", f("mnatural")); s.ch(v, "Doppelklick", "Wie viel Zeit du dafür hast", "dbl", [("250", "Kurz"), ("400", "Normal"), ("700", "Lang"), ("1100", "Sehr lang")], "400")
    def keys(s, v):
        s.head(v, "Tastatur"); s.choice(v, "Sprache der Tastatur", "", [("de", "Deutsch"), ("at", "Österreich"), ("ch", "Schweiz"), ("us", "Englisch (USA)"), ("gb", "Englisch (UK)"), ("fr", "Französisch"), ("tr", "Türkisch"), ("pl", "Polnisch"), ("es", "Spanisch"), ("it", "Italienisch"), ("ua", "Ukrainisch"), ("ru", "Russisch")], conf("kbd") or (run("sh", "-c", "localectl status | sed -n 's/.*X11 Layout: //p'").split(",")[0] or "de"), lambda x: (conf_set("kbd", x), s.tell("say reload")))
        s.sl(v, "Tempo beim Gedrückthalten", "Wie schnell sich Buchstaben wiederholen", "rate", 5, 80, 28); s.sl(v, "Wartezeit davor", "bis die Wiederholung anfängt", "delay", 150, 1000, 450, 50)
        s.sw(v, "Kopiertes merken", "Die letzten 20 Texte, mit Tiger + V. Nur bis zum Abmelden.", "clips")
        v.pack_start(label("Tastenkürzel", "h2"), False, False, 4); g = Gtk.Grid(column_spacing=22, row_spacing=9)
        for i, (a, b) in enumerate((("Tiger-Taste", "Startmenü"), ("Tiger + E", "Dateien"), ("Tiger + T", "Terminal"), ("Tiger + I", "Einstellungen"), ("Tiger + D", "Schreibtisch zeigen"), ("Tiger + Pfeile", "Fenster groß, klein, links, rechts"), ("Alt + Tab", "Fenster wechseln"), ("Alt + F4", "Fenster schließen"), ("F11", "Vollbild an und aus"), ("Druck", "Bildschirmfoto"), ("Tiger + Leertaste", "Super-Suche"), ("Tiger + G", "FPS-Anzeige im Spiel"), ("Tiger + V", "Zuletzt Kopiertes"), ("Tiger + Punkt", "Emojis"), ("Ecken und Ränder", "Fenster dorthin ziehen: halb oder Viertel"))): g.attach(label(a, "orange"), 0, i, 1, 1); g.attach(label(b), 1, i, 1, 1)
        v.pack_start(cls(box(True, 0, g), "card"), False, False, 0)
    def power(s, v):
        s.head(v, "Energie"); cur = run("tiger-tempo", "get"); av = run("tiger-tempo", "list"); r = None
        for k, t, d in (("power-saver", "Sparen", "Leise und wenig Strom"), ("balanced", "Ausgewogen", "Für jeden Tag"), ("performance", "Volle Leistung", "Am besten für Spiele")):
            b = button("Aktiv" if k == cur else "Nehmen", lambda k=k: (run("tiger-tempo", "set", k), s.show("power")), *(["gray"] if k == cur else [])); b.set_sensitive(k + ":" in av and k != cur); s.line(v, t, d if k + ":" in av else "Gibt es auf diesem PC nicht", b)
    def disk(s, v):
        s.head(v, "Speicher"); seen = set()
        for l in run("df", "-B1", "--output=source,size,used,avail,target", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs", "-x", "efivarfs", "-x", "iso9660").splitlines()[1:]:
            f = l.split(None, 4)
            if len(f) < 5 or f[4].startswith(("/boot", "/run/initramfs", "/run/rootfs")) or f[0] in seen or int(f[1]) < 2**20: continue
            seen.add(f[0]); p = Gtk.ProgressBar(fraction=int(f[2]) / max(1, int(f[1]))); cls(p, "bigbar"); v.pack_start(cls(box(True, 8, label("TigerCoreOS" if f[4] == "/" else os.path.basename(f[4]), "h2"), p, label(f"{human(int(f[3]))} frei von {human(int(f[1]))}", "dim", "small")), "card"), False, False, 0)
        def sweep(): bg(lambda: (subprocess.run(["flatpak", "--user", "uninstall", "--unused", "-y"], capture_output=True), shutil.rmtree(os.path.expanduser("~/.cache/tiger-store"), ignore_errors=True), shutil.rmtree(os.path.expanduser("~/.cache/thumbnails"), ignore_errors=True)), lambda r: say("Aufgeräumt", "Alte Reste sind weg."))
        s.line(v, "Aufräumen", "Löscht alte Reste, die kein Programm mehr braucht. Deine Dateien bleiben.", button("Aufräumen", sweep))
    def grub(s, v):
        """start menu of the PC; the work is done by tigercore-grub as root"""
        s.head(v, "Start-Menü", "Das Menü beim Einschalten vom PC. Hier suchst du aus, welches System startet.")
        try: z = json.load(open("/var/lib/tigercore/grub.json"))
        except (OSError, ValueError): z = dict(an=False, zeit=8, andere=0, bild=False)
        if os.path.exists("/run/initramfs/live"): v.pack_start(label("Das geht erst, wenn TigerCoreOS installiert ist.", "orange"), False, False, 0); return
        st = label("", "orange", wrap=True)
        def do(*a, inp=None):
            st.set_text("Einen Moment …"); allowed(s.w, ["pkexec", "/usr/libexec/tigercore-grub", *a], inp, lambda r: (say("Start-Menü", "Fertig. Du siehst es beim nächsten Einschalten.") if getattr(r, "returncode", 1) == 0 else say("Start-Menü", ((getattr(r, "stdout", "") or "").strip().splitlines() or ["Das wurde nicht erlaubt."])[-1]), s.page == "grub" and s.show("grub")))
        try: pic = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(SHARE + "/grub/vorschau.jpg", 380, 240)); pic.set_halign(1); v.pack_start(pic, False, False, 0)
        except GLib.Error: pass
        s.switch(v, "Eigenes TigerCore-Menü", "Mit Bild und Logos. Aus: das einfache Menü mit Text.", z["an"], lambda on: do("an" if on else "aus"))
        s.choice(v, "So lange warten", "Danach startet TigerCoreOS von allein", [(str(x), f"{x} Sekunden") for x in (3, 5, 8, 15, 30)], str(z["zeit"]), lambda x: do("zeit", x))
        def own():
            import base64
            try: p = GdkPixbuf.Pixbuf.new_from_file(conf("wallpaper") or SHARE + "/wallpaper.png"); k = max(1920 / p.get_width(), 1080 / p.get_height()); p = p.scale_simple(round(p.get_width() * k), round(p.get_height() * k), GdkPixbuf.InterpType.BILINEAR); q = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, p.get_width(), p.get_height()); q.fill(0x000000ff); p.composite(q, 0, 0, p.get_width(), p.get_height(), 0, 0, 1, 1, GdkPixbuf.InterpType.NEAREST, 150); do("bild", inp=base64.b64encode(q.save_to_bufferv("jpeg", ["quality"], ["88"])[1]).decode())
            except GLib.Error as e: say("Das Bild geht nicht", e.message)
        s.line(v, "Bild", "Gerade: " + ("dein eigenes" if z["bild"] else "Tiger"), box(False, 8, button("Mein Hintergrund", own, "gray"), button("Tiger", lambda: do("tigerbild"), "gray"))); v.pack_start(st, False, False, 0)
        v.pack_start(label(f"Andere Systeme auf diesem PC im Menü: {z['andere']}", "dim"), False, False, 0)
    def look(s, v):
        s.head(v, "Aussehen", "Ein Klick auf einen Look ändert Bild und Farben zusammen."); s.looks(v); s.sub(v, "Farbe von TigerCoreOS"); s.colours(v); s.ch(v, "Stil", "Klar ist ruhig und schlicht. Glas glänzt.", "stil", [("klar", "Klar"), ("glas", "Tiger-Glas")], "klar"); s.sw(v, "Heller Modus", "Helle Fenster statt dunkle", "hell", "0"); s.sl(v, "Runde Ecken", "Ganz links sind Fenster eckig", "ecken", 0, 24, 12 if plain() else 17); s.sl(v, "Tiger-Glas", "Links klar, rechts kräftig", "glas", 0, 100, 100, 5); s.sub(v, "Hintergrund"); g = Gtk.FlowBox(max_children_per_line=3, min_children_per_line=3, halign=1, selection_mode=0, row_spacing=6, column_spacing=6); v.pack_start(g, False, False, 0); d = SHARE + "/wallpapers"
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            p = os.path.join(d, f); b = cls(Gtk.Button(), "flat"); im = Gtk.DrawingArea(); im.set_size_request(172, 98); pic = Gdk.cairo_surface_create_from_pixbuf(small(p, 172, 98), 1, None); im.connect("draw", lambda w, c, pic=pic: (rrect(c, 1, 1, 170, 96, 16), c.set_source_surface(pic, 0, 0), c.fill_preserve(), c.set_source_rgba(1, .85, .7, .45), c.set_line_width(1.2), c.stroke()) and False); b.add(im); b.connect("clicked", lambda *_, p=p: s.wall(p)); g.add(b)
        v.pack_start(label("Farbe beim Markieren", "h2"), False, False, 0); row = box(False, 8); v.pack_start(row, False, False, 0); cur = "#%02x%02x%02x" % tuple(round(x * 255) for x in mark()); dots = []
        def setm(h): conf_set("mark", h); mark_css(); s.tell("say reload"); [d.queue_draw() for d in dots]
        def dot(w, c, h): x, y, q = w.get_allocated_width() / 2, w.get_allocated_height() / 2, [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]; c.arc(x, y, 14, 0, 7); c.set_source_rgb(*q); c.fill(); on = "#%02x%02x%02x" % tuple(round(x * 255) for x in mark()) == h; c.arc(x, y, 18, 0, 7); c.set_source_rgba(1, 1, 1, .95 if on else .12); c.set_line_width(2.4); c.stroke()
        for n, h in MARKS: da = Gtk.DrawingArea(); da.set_size_request(40, 40); da.connect("draw", lambda w, c, h=h: dot(w, c, h) and False); dots.append(da); b = cls(Gtk.Button(), "flat", "round"); b.add(da); b.set_tooltip_text(n); b.connect("clicked", lambda *_, h=h: setm(h)); row.pack_start(b, False, False, 0)
        cb = Gtk.ColorButton(); cb.set_tooltip_text("Eigene Farbe"); cb.set_valign(3); co = Gdk.RGBA(); co.parse(cur); cb.set_rgba(co); cb.connect("color-set", lambda w: setm("#%02x%02x%02x" % tuple(int(round(x * 255)) for x in (w.get_rgba().red, w.get_rgba().green, w.get_rgba().blue)))); row.pack_start(cb, False, False, 6)
        v.pack_start(label("Sperrbildschirm", "h2"), False, False, 0); lg = Gtk.FlowBox(max_children_per_line=6, min_children_per_line=6, halign=1, selection_mode=0, row_spacing=4, column_spacing=4); v.pack_start(lg, False, False, 0)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            p = os.path.join(d, f); b = cls(Gtk.Button(), "flat"); im = Gtk.DrawingArea(); im.set_size_request(84, 52); pic = Gdk.cairo_surface_create_from_pixbuf(small(p, 84, 52), 1, None); im.connect("draw", lambda w, c, pic=pic: (rrect(c, 1, 1, 82, 50, 11), c.set_source_surface(pic, 0, 0), c.fill_preserve(), c.set_source_rgba(1, .85, .7, .45), c.set_line_width(1.2), c.stroke()) and False); b.add(im); b.connect("clicked", lambda *_, p=p: s.lock(p)); lg.add(b)
        def lown(): x = s.pickimg(); x and s.lock(x)
        v.pack_start(box(False, 8, button("Eigenes Bild …", lown, "gray"), button("Wie am Anfang", lambda: s.lock(None), "gray")), False, False, 0)
        def own():
            c = Gtk.FileChooserDialog(title=tr("Bild wählen"), transient_for=s.w, action=0, use_header_bar=0); c.add_button(tr("Abbrechen"), 0); c.add_button(tr("Nehmen"), 1); fl = Gtk.FileFilter(); fl.add_pixbuf_formats(); c.set_filter(fl); r = c.run(); f = c.get_filename(); c.destroy()
            if r == 1 and f:
                t = os.path.expanduser("~/.config/tiger-hintergrund.png")
                try: GdkPixbuf.Pixbuf.new_from_file_at_scale(f, 2560, 1440, True).savev(t, "png", [], []); s.wall(t)
                except GLib.Error as e: say("Das Bild geht nicht", e.message)
        v.pack_start(box(False, 0, button("Eigenes Bild …", own)), False, False, 0)
    def looks(s, v):
        """a picture, a colour and the mode with one click"""
        g = Gtk.FlowBox(max_children_per_line=4, min_children_per_line=4, halign=1, selection_mode=0, row_spacing=8, column_spacing=8); v.pack_start(g, False, False, 0); w = walls(); cur = (conf("wallpaper") or w + "/1-Tiger.png", conf("hell") == "1")
        for n, f, l in (("ULTIMATE", "12-Ultimate", 0), ("Tiger", "1-Tiger", 0), ("Ozean", "2-Eis", 0), ("Galaxie", "3-Lila", 0), ("Vulkan", "4-Magma", 0), ("Dschungel", "5-Dschungel", 0), ("Gold", "6-Gold", 0), ("Nordlicht", "7-Nordlicht", 0), ("Abendrot", "8-Abendrot", 0), ("Weltall", "9-Weltall", 0), ("Neon", "10-Neon", 0), ("Seide", "11-Seide", 0), ("Wolke", "2-Eis", 1), ("Sommer", "1-Tiger", 1)):
            p = f"{w}/{f}.png"
            if not os.path.exists(p): continue
            pic = Gdk.cairo_surface_create_from_pixbuf(small(p, 126, 80), 1, None); h = wall_hue(p) or 24; a = Gtk.DrawingArea(); a.set_size_request(126, 80); on = (p, bool(l)) == cur
            def draw(_, c, pic=pic, h=h, l=l, on=on):
                q = lambda L, S: colorsys.hls_to_rgb(h / 360, L, S); rrect(c, 1.5, 1.5, 123, 77, 15); c.set_source_surface(pic, 0, 0); c.fill_preserve(); c.set_source_rgba(*((1, 1, 1, 1) if on else (1, 1, 1, .28))); c.set_line_width(3 if on else 1.2); c.stroke(); rrect(c, 24, 16, 78, 42, 8); c.set_source_rgb(*q(.95 if l else .09, .35)); c.fill_preserve(); c.set_source_rgba(*q(.6, .9), .5); c.set_line_width(1); c.stroke(); rrect(c, 32, 26, 34, 5, 2.5); c.set_source_rgba(*((.15, .1, .1, .7) if l else (1, 1, 1, .8))); c.fill(); rrect(c, 32, 37, 24, 12, 6); c.set_source_rgb(*q(.55, .95)); c.fill(); return False
            a.connect("draw", draw); b = cls(Gtk.Button(), "flat"); b.add(box(True, 4, a, label(n, "small", x=.5)))
            def take(*_, p=p, l=l, n=n): n == "ULTIMATE" and (conf_set("maus", "TigerCore-Gold"), s.tell(pointer_env())); conf_set("farbe", "#e0a526" if n == "ULTIMATE" else "auto"); conf_set("mark", ""); conf_set("hell", str(l)); s.wall(p); s.tell("say reload"); css_load(); s.show("look")
            b.connect("clicked", take); g.add(b)
    def colours(s, v):
        row = box(False, 6); v.pack_start(row, False, False, 0); cur = conf("farbe", "auto") or "auto"
        def take(f): conf_set("farbe", f); conf_set("mark", ""); s.tell("say reload"); css_load(); s.show("look")
        b = button("Passend zum Bild", lambda: take("auto"), *([] if cur == "auto" else ["gray"])); b.set_valign(3); row.pack_start(b, False, False, 0)
        for n, h in (("Tiger-Orange", "orange"), ("Rot", "#ff2a1c"), ("Pink", "#ff2f92"), ("Lila", "#9b4dff"), ("Blau", "#1f8bff"), ("Türkis", "#12c8c0"), ("Grün", "#33c04a"), ("Gold", "#f2b705")):
            q = [int((h if h[0] == "#" else "#ff7a18")[i:i + 2], 16) / 255 for i in (1, 3, 5)]; a = Gtk.DrawingArea(); a.set_size_request(38, 38)
            def dot(_, c, q=q, h=h): g = cairo.LinearGradient(0, 4, 0, 34); g.add_color_stop_rgb(0, *[min(1, x + .22) for x in q]); g.add_color_stop_rgb(1, *q); c.arc(19, 19, 13, 0, 7); c.set_source(g); c.fill(); c.arc(19, 19, 17, 0, 7); c.set_source_rgba(*((.1, .1, .1) if ui_light() else (1, 1, 1)), .95 if cur == h else .14); c.set_line_width(2.4); c.stroke(); return False
            a.connect("draw", dot); b = cls(Gtk.Button(), "flat", "round"); b.add(a); b.set_tooltip_text(tr(n)); b.connect("clicked", lambda *_, h=h: take(h)); row.pack_start(b, False, False, 0)
        cb = Gtk.ColorButton(); cb.set_tooltip_text(tr("Eigene Farbe")); cb.set_valign(3); co = Gdk.RGBA(); co.parse(cur if cur[0] == "#" else "#ff7a18"); cb.set_rgba(co); cb.connect("color-set", lambda w: take("#%02x%02x%02x" % tuple(int(round(x * 255)) for x in (w.get_rgba().red, w.get_rgba().green, w.get_rgba().blue)))); row.pack_start(cb, False, False, 6)
    def pickimg(s):
        c = Gtk.FileChooserDialog(title=tr("Bild wählen"), transient_for=s.w, action=0, use_header_bar=0); c.add_button(tr("Abbrechen"), 0); c.add_button(tr("Nehmen"), 1); fl = Gtk.FileFilter(); fl.add_pixbuf_formats(); c.set_filter(fl); r = c.run(); f = c.get_filename(); c.destroy(); return f if r == 1 else None
    def lock(s, p):
        """picture of the lock screen; the helper only takes finished JPEG data"""
        import base64
        def w():
            j = {}
            if p:
                a = GdkPixbuf.Pixbuf.new_from_file(p); k = min(1, 2560 / a.get_width(), 1600 / a.get_height()); a = a.scale_simple(max(1, int(a.get_width() * k)), max(1, int(a.get_height() * k)), 2); q = GdkPixbuf.Pixbuf.new(0, False, 8, a.get_width(), a.get_height()); q.fill(0x0d0b0aff); a.composite(q, 0, 0, a.get_width(), a.get_height(), 0, 0, 1, 1, 0, 255); m = q.scale_simple(max(1, q.get_width() // 26), max(1, q.get_height() // 26), 2).scale_simple(max(1, q.get_width() // 5), max(1, q.get_height() // 5), 2).scale_simple(q.get_width() // 2 or 1, q.get_height() // 2 or 1, 2); dk = GdkPixbuf.Pixbuf.new(0, True, 8, m.get_width(), m.get_height()); dk.fill(0x0d0b0a70); dk.composite(m, 0, 0, m.get_width(), m.get_height(), 0, 0, 1, 1, 0, 255)
                j = {n: base64.b64encode(x.save_to_bufferv("jpeg", ["quality"], ["90"])[1]).decode() for n, x in (("bild", q), ("weich", m))}
            return subprocess.run(["pkexec", "/usr/libexec/tigercore-lock"], input=json.dumps(j), capture_output=True, text=True)
        bg(w, lambda r: say("Sperrbildschirm geändert", "Du siehst ihn beim nächsten Anmelden.") if getattr(r, "returncode", 1) == 0 else say("Das hat nicht geklappt", str(getattr(r, "stderr", "") or r)[:160]))
    def wall(s, p):
        conf_set("wallpaper", p); w = WM(); w.send("wallpaper " + p)
        if conf("farbe", "auto") == "auto": s.tell("say reload"); css_load()
    def internet(s, v):
        v.pack_start(label("Internet", "h1"), False, False, 0); st = label(run("nmcli", "-t", "-f", "CONNECTION", "device").split("\n")[0] or "Nicht verbunden", "dim"); v.pack_start(st, False, False, 0); l = box(True, 6); l.pack_start(label("WLANs werden gesucht …", "dim"), False, False, 0); v.pack_start(l, False, False, 0)
        def fill(r):
            if s.page != "internet" or isinstance(r, Exception): return
            for c in l.get_children(): l.remove(c)
            seen = set()
            for z in r.splitlines():
                p = re.split(r"(?<!\\):", z)
                if len(p) < 4 or not p[1] or p[1] in seen: continue
                n = p[1].replace("\\:", ":"); seen.add(p[1]); q = int(p[2] or 0); b = cls(Gtk.Button(), "flat", *(["on"] if p[0] == "*" else [])); b.add(box(False, 12, icon("network-wireless-signal-" + ("excellent" if q > 75 else "good" if q > 50 else "ok" if q > 25 else "weak") + "-symbolic", 20), label(n + ("   · verbunden" if p[0] == "*" else "")))); b.connect("clicked", lambda *_, n=n, sec=p[3], on=p[0] == "*": on or s.join(n, sec)); l.pack_start(b, False, False, 0)
            if not seen: l.pack_start(label("Kein WLAN gefunden. Mit Kabel geht es von allein." if "wifi" in run("nmcli", "-t", "-f", "TYPE", "device").split() else "Auf diesem PC wurde keine WLAN-Karte erkannt. Mit Kabel geht es von allein.", "dim", wrap=True), False, False, 0)
            l.show_all()
        bg(lambda: run("nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list"), fill); v.pack_start(box(False, 0, button("Noch einmal suchen", lambda: (run("nmcli", "device", "wifi", "rescan"), GLib.timeout_add(3000, lambda: s.page == "internet" and s.show("internet") and False)), "gray")), False, False, 0)
    def join(s, n, sec):
        known = n in run("nmcli", "-t", "-f", "NAME", "connection").splitlines(); pw = None
        if sec and sec != "--" and not known:
            d = Gtk.Dialog(title=tr("WLAN-Passwort"), transient_for=s.w, modal=True, use_header_bar=0); b = d.get_content_area(); b.set_border_width(20); b.set_spacing(12); b.add(label(n, "h2")); e = Gtk.Entry(visibility=False); e.connect("activate", lambda *_: d.response(1)); b.add(e); b.add(button("Verbinden", lambda: d.response(1))); d.show_all(); r = d.run(); pw = e.get_text(); d.destroy()
            if r != 1: return
        def w():
            if known: return subprocess.run(["nmcli", "connection", "up", "id", n], capture_output=True, text=True, timeout=60)
            return subprocess.run(["nmcli", "--ask", "device", "wifi", "connect", n] if pw else ["nmcli", "device", "wifi", "connect", n], input=(pw or "") + "\n", capture_output=True, text=True, timeout=60)
        bg(w, lambda r: (say("Verbunden mit " + n) if getattr(r, "returncode", 1) == 0 else say("Verbinden hat nicht geklappt", "Stimmt das Passwort?"), s.page == "internet" and s.show("internet")))
    def sound(s, v):
        v.pack_start(label("Ton", "h1"), False, False, 0)
        for n, d in (("Lautstärke", "@DEFAULT_AUDIO_SINK@"), ("Mikrofon", "@DEFAULT_AUDIO_SOURCE@")):
            f = run("wpctl", "get-volume", d).split(); c = cls(box(True, 8, label(n, "h2")), "card"); v.pack_start(c, False, False, 0)
            if len(f) < 2: c.pack_start(label("Kein Gerät gefunden", "dim"), False, False, 0); continue
            z = Gtk.Scale.new_with_range(0, 0, 100, 1); z.set_draw_value(False); z.set_value(float(f[1]) * 100); z.connect("value-changed", lambda w, d=d: go(["wpctl", "set-volume", d, f"{w.get_value():.0f}%"])); c.pack_start(z, False, False, 6)
        v.pack_start(box(False, 0, button("Mehr Ton-Einstellungen", lambda: go("pavucontrol"), "gray")), False, False, 0)
    def time(s, v):
        v.pack_start(label("Uhrzeit", "h1"), False, False, 0); v.pack_start(label(time.strftime("%H:%M") + "   " + date(time.localtime()), "h2"), False, False, 0); z = run("timedatectl", "show", "-p", "Timezone", "--value"); s.choice(v, "Zeitzone", "", [(x, x.replace("_", " ")) for x in run("timedatectl", "list-timezones").split()] or [(z, z)], z, lambda x: bg(lambda: subprocess.run(["timedatectl", "set-timezone", x], capture_output=True), lambda r: s.page == "time" and s.show("time"))); h = box(False, 12, label("Uhr automatisch stellen")); w = Gtk.Switch(active=run("timedatectl", "show", "-p", "NTP", "--value") == "yes", valign=3); w.connect("notify::active", lambda w, _: go(["timedatectl", "set-ntp", "true" if w.get_active() else "false"])); h.pack_start(w, False, False, 0); v.pack_start(h, False, False, 0)
    def update(s, v):
        n = len(updates()["list"]); v.pack_start(label("Updates", "h1"), False, False, 0); v.pack_start(label(f"{n} Updates sind bereit." if n else "TigerCoreOS sucht von allein nach Updates.", wrap=True), False, False, 0); v.pack_start(box(False, 10, button("Update-Fenster öffnen", lambda: go("tiger-update"))), False, False, 0)
    def about(s, v):
        v.pack_start(icon(SHARE + "/badge.png", 96), False, False, 6); v.pack_start(label("TigerCoreOS 27", "h1", x=.5), False, False, 0); v.pack_start(label("von LUKII · Version " + next((l.split("=")[1].strip().strip(chr(34)) for l in open("/etc/os-release") if l.startswith("BUILD_ID")), "27"), "dim", x=.5), False, False, 0); cpu = next((l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "?"); mem = int(open("/proc/meminfo").readline().split()[1]) * 1024
        for a, b in (("Prozessor", cpu), ("Arbeitsspeicher", human(mem)), ("Kern", "Linux " + os.uname().release.split("-")[0])): v.pack_start(cls(box(True, 2, label(a, "dim", "small"), label(b, wrap=True)), "card"), False, False, 0)
        e = Gtk.Entry(text=os.uname().nodename); e.set_width_chars(16); s.line(v, "Name von diesem PC", "So heißt er im Netzwerk", box(False, 8, e, button("Ändern", lambda: s.root(dict(do="host", host=e.get_text())))))
        v.pack_start(box(False, 0, button("Lizenzen", lambda: go(["tiger-files", "/usr/share/licenses"]), "gray")), False, False, 0)
# ------------------------------------------------------------------ app store
CAT = {
"Beliebt": "com.valvesoftware.Steam com.mojang.Minecraft org.vinegarhq.Sober com.discordapp.Discord com.spotify.Client org.videolan.VLC com.obsproject.Studio org.libreoffice.LibreOffice org.gimp.GIMP com.google.Chrome com.brave.Browser org.kde.kdenlive com.rtosta.zapzap org.onlyoffice.desktopeditors org.libretro.RetroArch",
"Minecraft": "com.mojang.Minecraft com.modrinth.ModrinthApp org.prismlauncher.PrismLauncher com.lunarclient.LunarClient net.labymod.LabyMod gg.norisk.NoRiskClientLauncherV3 com.moulberry.PandoraLauncher app.xmcl.voxelum com.atlauncher.ATLauncher io.gdevs.GDLauncher page.codeberg.JakobDev.jdMinecraftLauncher io.mrarm.mcpelauncher net.blockbench.Blockbench io.github.Querz.mcaselector",
"Spiele": "com.valvesoftware.Steam com.mojang.Minecraft net.supertuxkart.SuperTuxKart org.luanti.luanti com.play0ad.zeroad org.supertuxproject.SuperTux org.gnome.Chess org.kde.kpat org.gnome.Mines org.freeciv.Freeciv org.openttd.OpenTTD io.openrct2.OpenRCT2 net.sourceforge.ExtremeTuxRacer org.armagetronad.ArmagetronAdvanced org.frozen_bubble.frozen-bubble org.srb2.SRB2 org.srb2.SRB2Kart org.kartkrew.RingRacers org.hedgewars.Hedgewars org.wesnoth.Wesnoth org.widelands.Widelands com.simutrans.Simutrans io.github.endless_sky.endless_sky com.endlessnetwork.aqueducts org.gnome.Sudoku org.gnome.Mahjongg org.gnome.Quadrapassel org.gnome.Nibbles org.gnome.TwentyFortyEight org.gnome.Tetravex org.gnome.Aisleriot org.kde.kblocks org.kde.ksnakeduel org.kde.bomber org.kde.kbreakout org.kde.granatier org.kde.kmines",
"Launcher und Co": "com.valvesoftware.Steam org.prismlauncher.PrismLauncher com.heroicgameslauncher.hgl net.lutris.Lutris org.vinegarhq.Sober org.vinegarhq.Vinegar io.itch.itch net.davidotek.pupgui2 page.kramo.Cartridges com.moonlight_stream.Moonlight dev.lizardbyte.app.Sunshine io.github.streetpea.Chiaki4deck com.parsecgaming.parsec org.libretro.RetroArch org.DolphinEmu.dolphin-emu net.pcsx2.PCSX2 org.duckstation.DuckStation org.ppsspp.PPSSPP io.mgba.mGBA com.snes9x.Snes9x",
"Kreativ": "org.gimp.GIMP org.kde.krita org.blender.Blender org.inkscape.Inkscape org.godotengine.Godot com.github.PintaProject.Pinta org.kde.kolourpaint com.orama_interactive.Pixelorama com.github.libresprite.LibreSprite net.blockbench.Blockbench org.pencil2d.Pencil2D org.synfig.SynfigStudio io.github.OpenToonz org.darktable.Darktable com.rawtherapee.RawTherapee org.upscayl.Upscayl com.github.huluti.Curtail org.freecad.FreeCAD org.openscad.OpenSCAD com.prusa3d.PrusaSlicer com.ultimaker.cura com.bambulab.BambuStudio",
"Video": "org.kde.kdenlive com.obsproject.Studio org.videolan.VLC com.stremio.Stremio fr.handbrake.ghb org.shotcut.Shotcut org.openshot.OpenShot org.pitivi.Pitivi io.github.jliljebl.Flowblade org.gnome.gitlab.YaLTeR.VideoTrimmer io.github.seadve.Kooha io.mpv.Mpv org.kde.haruna io.github.celluloid_player.Celluloid org.gnome.Showtime tv.kodi.Kodi tv.plex.PlexDesktop org.jellyfin.JellyfinDesktop org.bunkus.mkvtoolnix-gui",
"Musik": "org.audacityteam.Audacity io.lmms.LMMS com.spotify.Client org.kde.elisa org.gnome.Rhythmbox3 org.strawberrymusicplayer.strawberry org.mixxx.Mixxx org.musescore.MuseScore org.hydrogenmusic.Hydrogen org.ardour.Ardour fm.reaper.Reaper com.bitwig.BitwigStudio org.gnome.Podcasts de.haeckerfelix.Shortwave org.gnome.SoundRecorder com.github.neithern.g4music org.gnome.Lollypop org.clementine_player.Clementine org.atheme.audacious org.gnome.Decibels com.github.wwmm.easyeffects org.musicbrainz.Picard org.nickvision.tagger",
"Schule": "org.libreoffice.LibreOffice org.geogebra.GeoGebra org.kde.gcompris edu.mit.Scratch org.kde.marble org.stellarium.Stellarium com.github.xournalpp.xournalpp net.ankiweb.Anki org.tuxpaint.Tuxpaint org.onlyoffice.desktopeditors md.obsidian.Obsidian net.cozic.joplin_desktop com.github.flxzt.rnote com.vixalien.sticky io.github.alainm23.planify org.kde.okular com.github.jeromerobert.pdfarranger com.github.johnfactotum.Foliate com.calibre_ebook.calibre org.kde.ktouch org.kde.kgeography org.kde.kbruch org.kde.khangman org.kde.kturtle org.kde.kalzium org.kde.minuet org.kde.parley org.kde.kwordquiz org.turbowarp.TurboWarp app.drey.Dialect org.gnome.Maps org.zotero.Zotero",
"Internet": "org.mozilla.Thunderbird org.qbittorrent.qBittorrent com.google.Chrome org.chromium.Chromium com.brave.Browser com.vivaldi.Vivaldi com.opera.Opera com.microsoft.Edge app.zen_browser.zen io.gitlab.librewolf-community net.mullvad.MullvadBrowser org.gnome.Epiphany com.nextcloud.desktopclient.nextcloud com.dropbox.Client com.github.zocker_160.SyncThingy com.transmissionbt.Transmission com.protonvpn.www com.bitwarden.desktop",
"Reden": "com.discordapp.Discord org.telegram.desktop org.signal.Signal us.zoom.Zoom com.github.IsmaelMartinez.teams_for_linux com.slack.Slack im.riot.Riot org.gnome.Fractal com.rtosta.zapzap info.mumble.Mumble com.teamspeak.TeamSpeak com.teamspeak.TeamSpeak3 dev.vencord.Vesktop org.ferdium.Ferdium com.viber.Viber org.jitsi.jitsi-meet",
"Programmieren": "com.visualstudio.code com.jetbrains.PyCharm-Community com.jetbrains.IntelliJ-IDEA-Community org.godotengine.Godot com.unity.UnityHub io.github.shiftey.Desktop org.filezillaproject.Filezilla org.kde.kate com.vscodium.codium dev.zed.Zed org.thonny.Thonny io.gdevelop.ide org.love2d.love2d cc.arduino.IDE2 com.google.AndroidStudio com.jetbrains.WebStorm com.jetbrains.CLion com.jetbrains.Rider com.jetbrains.PhpStorm org.gnome.Builder org.geany.Geany org.codeblocks.codeblocks org.eclipse.Java com.sublimetext.three io.neovim.nvim com.getpostman.Postman rest.insomnia.Insomnia io.dbeaver.DBeaverCommunity org.sqlitebrowser.sqlitebrowser com.axosoft.GitKraken org.gnome.gitg io.podman_desktop.PodmanDesktop net.werwolv.ImHex org.processing.processingide org.wireshark.Wireshark",
"Werkzeuge": "com.usebottles.bottles org.keepassxc.KeePassXC com.github.tchx84.Flatseal org.gnome.Boxes org.localsend.localsend_app org.gnome.FileRoller com.rustdesk.RustDesk com.anydesk.Anydesk org.remmina.Remmina io.missioncenter.MissionCenter net.nokyan.Resources org.openrgb.OpenRGB org.flameshot.Flameshot org.ksnip.ksnip org.bleachbit.BleachBit com.github.qarmin.czkawka org.gnome.baobab org.kde.filelight io.github.peazip.PeaZip org.cryptomator.Cryptomator org.gnome.DejaDup org.freefilesync.FreeFileSync org.raspberrypi.rpi-imager org.fedoraproject.MediaWriter io.github.flattool.Warehouse it.mijorus.gearlever org.gnome.Calendar org.gnome.Contacts org.gnome.Weather org.gnome.clocks org.gnome.Snapshot com.geeks3d.furmark"}
CPIC = {"Minecraft": "minecraft", "Beliebt": "starred", "Spiele": "applications-games", "Launcher und Co": "input-gaming", "Kreativ": "applications-graphics", "Video": "applications-multimedia", "Musik": "multimedia-audio-player", "Schule": "applications-education", "Internet": "applications-internet", "Reden": "internet-chat", "Programmieren": "applications-development", "Werkzeuge": "applications-utilities", "Meine Apps": "folder-download"}
NAMES = {"net.labymod.LabyMod": ("LabyMod", "Minecraft mit vielen Extras"), "com.moulberry.PandoraLauncher": ("Pandora Launcher", "Schlank und schnell"), "app.xmcl.voxelum": ("XMCL", "Viele Versionen und Modpacks"), "gg.norisk.NoRiskClientLauncherV3": ("NoRisk Client", "PvP-Client aus Deutschland"), "io.gdevs.GDLauncher": ("GDLauncher", "Modpacks von CurseForge"), "page.codeberg.JakobDev.jdMinecraftLauncher": ("jdMinecraftLauncher", "Sieht aus wie der alte Launcher"), "io.mrarm.mcpelauncher": ("Bedrock Launcher", "Die Handy-Version am PC spielen"), "io.github.Querz.mcaselector": ("MCA Selector", "Teile deiner Welt löschen oder kopieren"), "com.valvesoftware.Steam": ("Steam", "Spiele kaufen und spielen"), "com.mojang.Minecraft": ("Minecraft", "Der Launcher für die Java Edition"), "com.discordapp.Discord": ("Discord", "Reden mit Freunden"), "com.spotify.Client": ("Spotify", "Musik hören"), "org.videolan.VLC": ("VLC", "Spielt fast jedes Video ab"), "com.obsproject.Studio": ("OBS Studio", "Bildschirm aufnehmen und streamen"), "org.libreoffice.LibreOffice": ("LibreOffice", "Texte, Tabellen, Präsentationen"), "org.gimp.GIMP": ("GIMP", "Bilder bearbeiten"), "com.google.Chrome": ("Google Chrome", "Browser von Google"), "org.prismlauncher.PrismLauncher": ("Prism Launcher", "Minecraft mit Mods"), "com.heroicgameslauncher.hgl": ("Heroic", "Epic Games und GOG"), "net.lutris.Lutris": ("Lutris", "Spiele aus vielen Quellen"), "net.supertuxkart.SuperTuxKart": ("SuperTuxKart", "Lustiges Kart-Rennen"), "org.luanti.luanti": ("Luanti", "Freie Klötzchenwelt"), "com.play0ad.zeroad": ("0 A.D.", "Strategie in der Antike"), "org.supertuxproject.SuperTux": ("SuperTux", "Hüpfspiel mit Pinguin"), "org.gnome.Chess": ("Schach", "Gegen den PC spielen"), "org.kde.kpat": ("KPatience", "Kartenspiele"), "org.gnome.Mines": ("Minen", "Minenfeld aufdecken"), "org.kde.krita": ("Krita", "Malen und Zeichnen"), "org.blender.Blender": ("Blender", "3D-Filme und Modelle"), "org.inkscape.Inkscape": ("Inkscape", "Logos und Grafiken"), "org.kde.kdenlive": ("Kdenlive", "Videos schneiden"), "org.audacityteam.Audacity": ("Audacity", "Ton aufnehmen und schneiden"), "io.lmms.LMMS": ("LMMS", "Eigene Musik bauen"), "org.godotengine.Godot": ("Godot", "Eigene Spiele machen"), "org.geogebra.GeoGebra": ("GeoGebra", "Mathe und Geometrie"), "org.kde.gcompris": ("GCompris", "Lernspiele für Kinder"), "edu.mit.Scratch": ("Scratch", "Programmieren mit Blöcken"), "org.kde.marble": ("Marble", "Globus und Karten"), "org.stellarium.Stellarium": ("Stellarium", "Sterne anschauen"), "com.github.xournalpp.xournalpp": ("Xournal++", "Handschrift und PDF"), "net.ankiweb.Anki": ("Anki", "Vokabeln lernen"), "org.tuxpaint.Tuxpaint": ("Tux Paint", "Malen für Kinder"), "org.mozilla.Thunderbird": ("Thunderbird", "E-Mail"), "org.telegram.desktop": ("Telegram", "Nachrichten"), "org.signal.Signal": ("Signal", "Sichere Nachrichten"), "us.zoom.Zoom": ("Zoom", "Videoanrufe"), "com.github.IsmaelMartinez.teams_for_linux": ("Teams for Linux", "Microsoft Teams"), "org.kde.elisa": ("Elisa", "Musik abspielen"), "org.gnome.Rhythmbox3": ("Rhythmbox", "Musiksammlung"), "com.stremio.Stremio": ("Stremio", "Filme und Serien"), "fr.handbrake.ghb": ("HandBrake", "Videos umwandeln"), "org.strawberrymusicplayer.strawberry": ("Strawberry", "Musiksammlung"), "com.visualstudio.code": ("VS Code", "Programmieren"), "com.jetbrains.PyCharm-Community": ("PyCharm", "Python programmieren"), "com.jetbrains.IntelliJ-IDEA-Community": ("IntelliJ IDEA", "Java programmieren"), "com.unity.UnityHub": ("Unity Hub", "Spiele mit Unity"), "io.github.shiftey.Desktop": ("GitHub Desktop", "Code hochladen"), "org.filezillaproject.Filezilla": ("FileZilla", "Dateien auf Server laden"), "org.kde.kate": ("Kate", "Text und Code"), "com.usebottles.bottles": ("Bottles", "Windows-Programme starten"), "org.keepassxc.KeePassXC": ("KeePassXC", "Passwörter sicher merken"), "com.github.tchx84.Flatseal": ("Flatseal", "Rechte von Apps ändern"), "org.gnome.Boxes": ("Boxen", "Virtuelle Maschinen"), "org.qbittorrent.qBittorrent": ("qBittorrent", "Torrents laden"), "org.localsend.localsend_app": ("LocalSend", "Dateien ans Handy schicken"), "org.gnome.FileRoller": ("Archive", "ZIP-Dateien öffnen"), "org.chromium.Chromium": ("Chromium", "Freier Browser"), "org.freeciv.Freeciv": ("Freeciv", "Ein Reich durch die Geschichte führen"), "org.openttd.OpenTTD": ("OpenTTD", "Züge, Busse und Flugzeuge"), "io.openrct2.OpenRCT2": ("OpenRCT2", "Freizeitpark bauen"), "net.sourceforge.ExtremeTuxRacer": ("Extreme Tux Racer", "Pinguin rutscht den Berg runter"), "org.armagetronad.ArmagetronAdvanced": ("Armagetron", "Rennen mit Lichtspuren"), "org.frozen_bubble.frozen-bubble": ("Frozen Bubble", "Bunte Kugeln abschießen"), "org.srb2.SRB2": ("Sonic Robo Blast 2", "Schnelles Hüpfspiel von Fans"), "org.srb2.SRB2Kart": ("SRB2Kart", "Kart-Rennen von Fans"), "org.kartkrew.RingRacers": ("Ring Racers", "Rasantes Kart-Rennen"), "org.hedgewars.Hedgewars": ("Hedgewars", "Igel gegen Igel"), "org.wesnoth.Wesnoth": ("Battle for Wesnoth", "Fantasy-Strategie"), "org.widelands.Widelands": ("Widelands", "Siedlung aufbauen"), "com.simutrans.Simutrans": ("Simutrans", "Verkehr planen"), "io.github.endless_sky.endless_sky": ("Endless Sky", "Mit dem Raumschiff handeln"), "com.endlessnetwork.aqueducts": ("Aqueducts", "Wasserrohre verbinden"), "org.gnome.Sudoku": ("Sudoku", "Zahlenrätsel"), "org.gnome.Mahjongg": ("Mahjongg", "Gleiche Steine finden"), "org.gnome.Quadrapassel": ("Quadrapassel", "Fallende Blöcke stapeln"), "org.gnome.Nibbles": ("Nibbles", "Schlange mit Freunden"), "org.gnome.TwentyFortyEight": ("2048", "Zahlen zusammenschieben"), "org.gnome.Tetravex": ("Tetravex", "Kacheln richtig legen"), "org.gnome.Aisleriot": ("Solitär", "Über 80 Kartenspiele"), "org.kde.kblocks": ("KBlocks", "Fallende Blöcke"), "org.kde.ksnakeduel": ("KSnakeDuel", "Duell mit Lichtspuren"), "org.kde.bomber": ("Bomber", "Flieger gegen Hochhäuser"), "org.kde.kbreakout": ("KBreakOut", "Mauer mit Ball zerstören"), "org.kde.granatier": ("Granatier", "Labyrinth mit Bomben"), "org.kde.kmines": ("KMines", "Minen suchen"), "com.modrinth.ModrinthApp": ("Modrinth", "Minecraft-Mods mit einem Klick"), "com.lunarclient.LunarClient": ("Lunar Client", "Minecraft mit mehr FPS"), "com.atlauncher.ATLauncher": ("ATLauncher", "Minecraft-Modpacks"), "org.vinegarhq.Sober": ("Sober", "Roblox spielen"), "org.vinegarhq.Vinegar": ("Vinegar", "Roblox Studio"), "io.itch.itch": ("itch", "Tausende kleine Spiele"), "net.davidotek.pupgui2": ("ProtonUp-Qt", "Mehr Windows-Spiele in Steam"), "page.kramo.Cartridges": ("Cartridges", "Alle Spiele an einem Ort"), "com.moonlight_stream.Moonlight": ("Moonlight", "Spiele vom anderen PC streamen"), "dev.lizardbyte.app.Sunshine": ("Sunshine", "Diesen PC zum Streamen freigeben"), "io.github.streetpea.Chiaki4deck": ("Chiaki", "PlayStation übers Netz spielen"), "com.parsecgaming.parsec": ("Parsec", "Mit Freunden zusammen spielen"), "org.libretro.RetroArch": ("RetroArch", "Alte Konsolen in einem Programm"), "org.DolphinEmu.dolphin-emu": ("Dolphin", "GameCube und Wii"), "net.pcsx2.PCSX2": ("PCSX2", "PlayStation 2"), "org.duckstation.DuckStation": ("DuckStation", "PlayStation 1"), "org.ppsspp.PPSSPP": ("PPSSPP", "PSP"), "io.mgba.mGBA": ("mGBA", "Game Boy Advance"), "com.snes9x.Snes9x": ("Snes9x", "Super Nintendo"), "com.github.PintaProject.Pinta": ("Pinta", "Einfach malen"), "org.kde.kolourpaint": ("KolourPaint", "Malen wie früher"), "com.orama_interactive.Pixelorama": ("Pixelorama", "Pixelbilder und Animationen"), "com.github.libresprite.LibreSprite": ("LibreSprite", "Figuren für Spiele malen"), "net.blockbench.Blockbench": ("Blockbench", "3D-Modelle für Minecraft"), "org.pencil2d.Pencil2D": ("Pencil2D", "Zeichentrick machen"), "org.synfig.SynfigStudio": ("Synfig", "2D-Animationen"), "io.github.OpenToonz": ("OpenToonz", "Zeichentrick für Profis"), "org.darktable.Darktable": ("darktable", "Fotos entwickeln"), "com.rawtherapee.RawTherapee": ("RawTherapee", "Fotos entwickeln"), "org.upscayl.Upscayl": ("Upscayl", "Kleine Bilder groß und scharf"), "com.github.huluti.Curtail": ("Curtail", "Bilder kleiner machen"), "org.freecad.FreeCAD": ("FreeCAD", "Bauteile konstruieren"), "org.openscad.OpenSCAD": ("OpenSCAD", "3D-Teile aus Code"), "com.prusa3d.PrusaSlicer": ("PrusaSlicer", "Für 3D-Drucker"), "com.ultimaker.cura": ("Cura", "Für 3D-Drucker"), "com.bambulab.BambuStudio": ("Bambu Studio", "Für Bambu-Drucker"), "org.shotcut.Shotcut": ("Shotcut", "Videos schneiden"), "org.openshot.OpenShot": ("OpenShot", "Videos schneiden, ganz leicht"), "org.pitivi.Pitivi": ("Pitivi", "Videos schneiden"), "io.github.jliljebl.Flowblade": ("Flowblade", "Videos schneiden für Profis"), "org.gnome.gitlab.YaLTeR.VideoTrimmer": ("Video Trimmer", "Video kürzen"), "io.github.seadve.Kooha": ("Kooha", "Bildschirm aufnehmen"), "io.mpv.Mpv": ("mpv", "Spielt alles ab"), "org.kde.haruna": ("Haruna", "Schöner Videoplayer"), "io.github.celluloid_player.Celluloid": ("Celluloid", "Einfacher Videoplayer"), "org.gnome.Showtime": ("Showtime", "Videos anschauen"), "tv.kodi.Kodi": ("Kodi", "Kino auf dem Fernseher"), "tv.plex.PlexDesktop": ("Plex", "Filme vom eigenen Server"), "org.jellyfin.JellyfinDesktop": ("Jellyfin", "Passt zum Jellyfin-Server"), "org.bunkus.mkvtoolnix-gui": ("MKVToolNix", "Videos zusammenfügen"), "org.mixxx.Mixxx": ("Mixxx", "DJ sein"), "org.musescore.MuseScore": ("MuseScore", "Noten schreiben"), "org.hydrogenmusic.Hydrogen": ("Hydrogen", "Schlagzeug am PC"), "org.ardour.Ardour": ("Ardour", "Tonstudio"), "fm.reaper.Reaper": ("REAPER", "Tonstudio"), "com.bitwig.BitwigStudio": ("Bitwig Studio", "Musik produzieren"), "org.gnome.Podcasts": ("Podcasts", "Podcasts hören"), "de.haeckerfelix.Shortwave": ("Shortwave", "Radio aus aller Welt"), "org.gnome.SoundRecorder": ("Aufnahme", "Stimme aufnehmen"), "com.github.neithern.g4music": ("Gapless", "Schöner Musikplayer"), "org.gnome.Lollypop": ("Lollypop", "Musiksammlung"), "org.clementine_player.Clementine": ("Clementine", "Musiksammlung"), "org.atheme.audacious": ("Audacious", "Kleiner Musikplayer"), "org.gnome.Decibels": ("Decibels", "Ton abspielen"), "com.github.wwmm.easyeffects": ("Easy Effects", "Besserer Klang und Bass"), "org.musicbrainz.Picard": ("Picard", "Lieder richtig benennen"), "org.nickvision.tagger": ("Tagger", "Infos von Liedern ändern"), "org.onlyoffice.desktopeditors": ("ONLYOFFICE", "Word, Excel und PowerPoint öffnen"), "md.obsidian.Obsidian": ("Obsidian", "Notizen verbinden"), "net.cozic.joplin_desktop": ("Joplin", "Notizen"), "com.github.flxzt.rnote": ("Rnote", "Mit dem Stift schreiben"), "com.vixalien.sticky": ("Klebezettel", "Bunte Zettel"), "io.github.alainm23.planify": ("Planify", "Hausaufgaben und Aufgaben"), "org.kde.okular": ("Okular", "PDF lesen und markieren"), "com.github.jeromerobert.pdfarranger": ("PDF Arranger", "PDF-Seiten sortieren"), "com.github.johnfactotum.Foliate": ("Foliate", "E-Books lesen"), "com.calibre_ebook.calibre": ("calibre", "Büchersammlung"), "org.kde.ktouch": ("KTouch", "Tippen lernen"), "org.kde.kgeography": ("KGeography", "Länder und Hauptstädte"), "org.kde.kbruch": ("KBruch", "Brüche üben"), "org.kde.khangman": ("KHangMan", "Wörter raten"), "org.kde.kturtle": ("KTurtle", "Programmieren mit Schildkröte"), "org.kde.kalzium": ("Kalzium", "Alle chemischen Elemente"), "org.kde.minuet": ("Minuet", "Musik verstehen"), "org.kde.parley": ("Parley", "Vokabeln"), "org.kde.kwordquiz": ("KWordQuiz", "Vokabeln abfragen"), "org.turbowarp.TurboWarp": ("TurboWarp", "Scratch in schnell"), "app.drey.Dialect": ("Dialect", "Übersetzen"), "org.gnome.Maps": ("Karten", "Landkarte"), "org.zotero.Zotero": ("Zotero", "Quellen für Referate"), "com.brave.Browser": ("Brave", "Browser mit Werbeblocker"), "com.vivaldi.Vivaldi": ("Vivaldi", "Browser zum Anpassen"), "com.opera.Opera": ("Opera", "Browser"), "com.microsoft.Edge": ("Edge", "Browser von Microsoft"), "app.zen_browser.zen": ("Zen", "Ruhiger, schöner Browser"), "io.gitlab.librewolf-community": ("LibreWolf", "Firefox ohne Sammeln von Daten"), "net.mullvad.MullvadBrowser": ("Mullvad Browser", "Schützt vor Verfolgung"), "org.gnome.Epiphany": ("Web", "Kleiner Browser"), "com.nextcloud.desktopclient.nextcloud": ("Nextcloud", "Passt zum Nextcloud-Server"), "com.dropbox.Client": ("Dropbox", "Dateien in der Cloud"), "com.github.zocker_160.SyncThingy": ("SyncThingy", "Ordner überall gleich"), "com.transmissionbt.Transmission": ("Transmission", "Torrents laden"), "com.protonvpn.www": ("Proton VPN", "Sicher im fremden WLAN"), "com.bitwarden.desktop": ("Bitwarden", "Passwörter auf allen Geräten"), "com.slack.Slack": ("Slack", "Für Teams"), "im.riot.Riot": ("Element", "Chat über Matrix"), "org.gnome.Fractal": ("Fractal", "Chat über Matrix"), "com.rtosta.zapzap": ("ZapZap", "WhatsApp am PC"), "info.mumble.Mumble": ("Mumble", "Passt zum Mumble-Server"), "com.teamspeak.TeamSpeak": ("TeamSpeak", "Reden beim Zocken"), "com.teamspeak.TeamSpeak3": ("TeamSpeak 3", "Der Klassiker"), "dev.vencord.Vesktop": ("Vesktop", "Discord mit Extras"), "org.ferdium.Ferdium": ("Ferdium", "Alle Chats in einem Fenster"), "com.viber.Viber": ("Viber", "Nachrichten"), "org.jitsi.jitsi-meet": ("Jitsi Meet", "Videoanrufe ohne Konto"), "com.vscodium.codium": ("VSCodium", "VS Code ganz frei"), "dev.zed.Zed": ("Zed", "Sehr schneller Editor"), "org.thonny.Thonny": ("Thonny", "Python für Anfänger"), "io.gdevelop.ide": ("GDevelop", "Spiele ohne Code bauen"), "org.love2d.love2d": ("LÖVE", "Spiele in Lua"), "cc.arduino.IDE2": ("Arduino", "Kleine Elektronik steuern"), "com.google.AndroidStudio": ("Android Studio", "Apps fürs Handy"), "com.jetbrains.WebStorm": ("WebStorm", "Webseiten für Profis"), "com.jetbrains.CLion": ("CLion", "C und C++"), "com.jetbrains.Rider": ("Rider", "C# und Unity"), "com.jetbrains.PhpStorm": ("PhpStorm", "PHP"), "org.gnome.Builder": ("Builder", "Programme für Linux"), "org.geany.Geany": ("Geany", "Kleiner Editor"), "org.codeblocks.codeblocks": ("Code::Blocks", "C und C++"), "org.eclipse.Java": ("Eclipse", "Java"), "com.sublimetext.three": ("Sublime Text", "Schneller Editor"), "io.neovim.nvim": ("Neovim", "Editor für die Tastatur"), "com.getpostman.Postman": ("Postman", "Schnittstellen testen"), "rest.insomnia.Insomnia": ("Insomnia", "Schnittstellen testen"), "io.dbeaver.DBeaverCommunity": ("DBeaver", "Datenbanken ansehen"), "org.sqlitebrowser.sqlitebrowser": ("SQLite Browser", "Kleine Datenbanken"), "com.axosoft.GitKraken": ("GitKraken", "Git mit Bildern"), "org.gnome.gitg": ("gitg", "Git ansehen"), "io.podman_desktop.PodmanDesktop": ("Podman Desktop", "Container verwalten"), "net.werwolv.ImHex": ("ImHex", "In Dateien reinschauen"), "org.processing.processingide": ("Processing", "Kunst aus Code"), "org.wireshark.Wireshark": ("Wireshark", "Netzwerk verstehen"), "com.rustdesk.RustDesk": ("RustDesk", "PC aus der Ferne steuern"), "com.anydesk.Anydesk": ("AnyDesk", "PC aus der Ferne steuern"), "org.remmina.Remmina": ("Remmina", "Fernsteuerung für Profis"), "io.missioncenter.MissionCenter": ("Mission Center", "CPU, RAM und Grafik anzeigen"), "net.nokyan.Resources": ("Ressourcen", "Was läuft gerade?"), "org.openrgb.OpenRGB": ("OpenRGB", "Bunte Lichter am PC"), "org.flameshot.Flameshot": ("Flameshot", "Bildschirmfotos bemalen"), "org.ksnip.ksnip": ("ksnip", "Bildschirmfotos"), "org.bleachbit.BleachBit": ("BleachBit", "Müll löschen"), "com.github.qarmin.czkawka": ("Czkawka", "Doppelte Dateien finden"), "org.gnome.baobab": ("Festplatten-Karte", "Was braucht so viel Platz?"), "org.kde.filelight": ("Filelight", "Platz als buntes Bild"), "io.github.peazip.PeaZip": ("PeaZip", "ZIP, 7z und RAR"), "org.cryptomator.Cryptomator": ("Cryptomator", "Dateien verschlüsseln"), "org.gnome.DejaDup": ("Datensicherung", "Sicherungen machen"), "org.freefilesync.FreeFileSync": ("FreeFileSync", "Ordner vergleichen"), "org.raspberrypi.rpi-imager": ("Raspberry Pi Imager", "Karten für den Raspberry Pi"), "org.fedoraproject.MediaWriter": ("Media Writer", "USB-Sticks zum Installieren"), "io.github.flattool.Warehouse": ("Warehouse", "Apps verwalten"), "it.mijorus.gearlever": ("Gear Lever", "AppImages einbauen"), "org.gnome.Calendar": ("Kalender", "Termine"), "org.gnome.Contacts": ("Kontakte", "Adressbuch"), "org.gnome.Weather": ("Wetter", "Wie wird das Wetter?"), "org.gnome.clocks": ("Uhren", "Wecker, Stoppuhr und Timer"), "org.gnome.Snapshot": ("Kamera", "Fotos mit der Webcam"), "com.geeks3d.furmark": ("FurMark", "Grafikkarte testen")}
HERO = {"com.mojang.Minecraft": "Bauen, graben, überleben. Passt zu deinem eigenen Minecraft-Server.", "org.kde.krita": "Male wie ein Profi, mit hunderten Pinseln.", "org.blender.Blender": "Baue eigene 3D-Welten und Trickfilme.", "net.supertuxkart.SuperTuxKart": "Kart-Rennen mit Freunden, auch zu zweit an einem PC.", "org.godotengine.Godot": "Programmiere dein erstes eigenes Spiel.", "org.stellarium.Stellarium": "Hol dir den ganzen Sternenhimmel auf den PC.", "org.vinegarhq.Sober": "Damit läuft Roblox auf TigerCoreOS.", "org.kde.kdenlive": "Schneide Videos mit Effekten und Musik.", "org.mixxx.Mixxx": "Werde DJ mit zwei Plattentellern.", "net.blockbench.Blockbench": "Baue eigene Figuren und Blöcke für Minecraft.", "org.openttd.OpenTTD": "Baue ein riesiges Netz aus Zügen und Flugzeugen.", "org.turbowarp.TurboWarp": "Deine Scratch-Spiele, nur viel schneller."}
HUB = "https://dl.flathub.org/repo/flathub.flatpakrepo"
def tile(i, n, z=56):
    """own picture for an app as long as the real one is not loaded: its first letters on a colour of its own"""
    h = sum(ord(x) * (k + 3) for k, x in enumerate(i)) % 360 / 360; q = z * 2; f = cairo.ImageSurface(cairo.FORMAT_ARGB32, q, q); c = cairo.Context(f); g = cairo.LinearGradient(0, 0, q, q); g.add_color_stop_rgb(0, *colorsys.hls_to_rgb(h, .56, .72)); g.add_color_stop_rgb(1, *colorsys.hls_to_rgb((h + .06) % 1, .32, .75)); rrect(c, 4, 4, q - 8, q - 8, q * .24); c.set_source(g); c.fill_preserve(); c.set_source_rgba(1, 1, 1, .35); c.set_line_width(2); c.stroke()
    w = n.split(); t = (w[0][0] + w[1][0] if len(w) > 1 else n[:2]).strip() or "?"; c.select_font_face("Noto Sans", 0, 1); c.set_font_size(q * .40); e = c.text_extents(t); c.move_to(q / 2 - e[2] / 2 - e[0], q / 2 - e[3] / 2 - e[1]); c.set_source_rgb(1, 1, 1); c.show_text(t)
    im = Gtk.Image.new_from_pixbuf(Gdk.pixbuf_get_from_surface(f, 0, 0, q, q).scale_simple(z, z, GdkPixbuf.InterpType.BILINEAR)); return im
class Store:
    """own store on top of flatpak; everything is installed for this user only"""
    def __init__(s, a):
        s.w = window("App-Store", 1000, 640); h = box(False, 0); s.w.add(h); side = cls(box(True, 4), "side"); side.set_size_request(190, -1); h.pack_start(side, False, False, 0); s.nav = {}; s.jobs = {}; s.cards = {}; s.inst = set(); s.ready = None; s.gen = 0; s.lock = threading.Lock()
        for n in list(CAT) + ["Meine Apps"]: b = cls(Gtk.Button(), "flat"); b.add(box(False, 10, icon(CPIC[n], 22), label(n, ell=18))); b.connect("clicked", lambda *_, n=n: s.show(n)); side.pack_start(b, False, False, 0); s.nav[n] = b
        side.pack_end(button("Alle aktualisieren", s.update, "gray"), False, False, 0); v = box(True, 0); h.pack_start(v, True, True, 0); t = cls(box(False, 8), "tool"); v.pack_start(t, False, False, 0); s.q = Gtk.Entry(placeholder_text=tr("Alle Apps durchsuchen …")); s.q.connect("activate", lambda *_: s.search()); t.pack_start(s.q, True, True, 0); t.pack_start(button("Suchen", s.search), False, False, 0)
        s.st = label("", "dim", "small", ell=90); s.st.set_margin_start(16); s.st.set_margin_top(8); s.go = button("Internet einrichten", lambda: go("tiger-settings internet"), "gray"); s.go.set_no_show_all(True); h = box(False, 8); h.pack_start(s.st, True, True, 0); h.pack_end(s.go, False, False, 14); v.pack_start(h, False, False, 0); s.f = Gtk.FlowBox(max_children_per_line=3, min_children_per_line=2, homogeneous=True, selection_mode=0, row_spacing=10, column_spacing=10, valign=Gtk.Align.START, margin=14); s.hero = cls(box(False, 22), "card", "hero"); s.hero.set_margin_start(14); s.hero.set_margin_end(14); s.hero.set_margin_top(12); s.hst = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT, transition_duration=420); s.hero.pack_start(s.hst, True, True, 0); s.head = label("", "h1"); s.head.set_margin_start(20); s.head.set_margin_top(12); o = box(True, 0, s.hero, s.head, s.f); v.pack_start(scroll(o), True, True, 0); s.hn = 0; s.best = list(HERO); random.shuffle(s.best); s.w.show_all(); s.turn(); GLib.timeout_add_seconds(7, s.turn); s.show("Beliebt"); bg(s.setup, s.setup_done)
        if os.path.ismount("/run/initramfs/live") or "rd.live.image" in open("/proc/cmdline").read(): s.live = True; s.st.set_text("Noch nicht installiert: Kleine Apps gehen, sind nach dem Neustart aber wieder weg.")
        else: s.live = False
    def setup(s):
        r = subprocess.run(["flatpak", "--user", "remote-add", "--if-not-exists", "flathub", HUB], capture_output=True, text=True, timeout=90); s.scan()
        if r.returncode: raise RuntimeError(r.stderr.strip().split("\n")[-1])
        subprocess.run(["flatpak", "--user", "update", "--appstream", "flathub"], capture_output=True, timeout=300)
    def scan(s): s.inst = set(run("flatpak", "list", "--app", "--columns=application").split())
    def setup_done(s, r):
        was = s.ready; s.ready = not isinstance(r, Exception); s.go.hide()
        if s.ready:
            if was is False: s.st.set_text("")
            s.show(s.page) if s.page in CAT or s.page == "Meine Apps" else s.refresh(); return
        on = run("nmcli", "-t", "-g", "STATE", "general") == "connected"; s.st.set_text("Der Store antwortet gerade nicht. Ich versuche es gleich noch einmal." if on else "Kein Internet. Verbinde dich mit dem WLAN, dann lädt der Store von allein."); s.st.set_tooltip_text(str(r)[:300]); s.go.set_visible(not on); s.refresh()
        GLib.timeout_add_seconds(8, lambda: s.w.get_visible() and not s.ready and bg(s.setup, s.setup_done) and False) # again by itself until it works
    def turn(s):
        """next app in the big picture"""
        if not s.w.get_visible() and s.hn: return False
        if s.hn and (s.page != "Beliebt" or not s.w.is_active()): return True # quiet while nobody looks
        i = s.best[s.hn % len(s.best)]; s.hn += 1; n, d = NAMES[i]; im = tile(i, n, 96); b = button("ANSEHEN", lambda: s.one(i)); b.set_halign(1); k = box(False, 24, im, box(True, 4, label("Tipp für dich", "dim", "small"), label(n, "h1"), label(HERO[i], wrap=True, chars=56), b)); k.show_all(); s.pic(i, im, None, 96); s.hst.add(k); s.hst.set_visible_child(k)
        old = s.hst.get_children()[:-1]; GLib.timeout_add(700, lambda: [(s.hst.remove(c), c.destroy()) for c in old if c.get_parent()] and False); return True
    def one(s, i): s.page = "?"; [b.get_style_context().remove_class("on") for b in s.nav.values()]; s.hero.hide(); s.head.set_text(NAMES[i][0]); s.head.show(); s.fill([(i, *NAMES[i])])
    def show(s, n):
        s.page = n; s.hero.set_visible(n == "Beliebt"); s.head.set_text(n if n != "Beliebt" else "Beliebte Apps")
        for k, b in s.nav.items(): (b.get_style_context().add_class if k == n else b.get_style_context().remove_class)("on")
        if n == "Meine Apps":
            mine = []
            for l in run("flatpak", "list", "--app", "--columns=application,name").splitlines(): p = l.split("\t"); mine.append((p[0], p[-1], NAMES.get(p[0], ("", ""))[1]))
            s.fill(mine, "Hier ist noch nichts. Hol dir etwas aus dem Store!")
        elif n in CAT: s.fill([(i, *NAMES[i]) for i in CAT[n].split()])
    def fill(s, items, empty=""):
        s.gen += 1; s.cards = {}
        for c in s.f.get_children(): s.f.remove(c); c.destroy()
        for i, n, d in items:
            im = tile(i, n); b = button("…", lambda i=i, n=n: s.act(i, n)); r = button("", lambda i=i, n=n: s.remove(i, n), "gray", icon="user-trash-symbolic", size=16, tip="Entfernen"); p = Gtk.ProgressBar(); p.set_no_show_all(True); r.set_no_show_all(True); t = box(True, 2, label(n, "h2", ell=17), label(d, "dim", "small", wrap=True, chars=22)); k = cls(box(True, 10), "card"); k.pack_start(box(False, 12, im, t), True, True, 0); k.pack_start(p, False, False, 0); z = box(False, 8); z.pack_start(b, True, True, 0); z.pack_start(r, False, False, 0); k.pack_start(z, False, False, 0); s.f.add(k); s.cards[i] = (b, r, p); s.pic(i, im, s.gen)
        if not items and empty: s.f.add(label(empty, "dim"))
        s.f.show_all(); s.refresh()
    def pic(s, i, im, g, z=56):
        d = os.path.expanduser("~/.cache/tiger-store"); f = f"{d}/{i}.png"; loc = os.path.expanduser(f"~/.local/share/flatpak/appstream/flathub/x86_64/active/icons/128x128/{i}.png")
        def w():
            for x in (loc, f):
                if os.path.exists(x) and os.path.getsize(x): return x
            import urllib.request; os.makedirs(d, exist_ok=True); open(f + ".part", "wb").write(urllib.request.urlopen(f"https://dl.flathub.org/repo/appstream/x86_64/icons/128x128/{i}.png", timeout=15).read()); os.rename(f + ".part", f); return f
        def ok(r):
            if g not in (s.gen, None) or not isinstance(r, str): return
            try: im.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(r, z, z))
            except GLib.Error: pass
        bg(w, ok)
    def refresh(s):
        for i, (b, r, p) in s.cards.items():
            j = s.jobs.get(i); on = i in s.inst; b.set_label(j[0] if j else "ÖFFNEN" if on else "HOLEN"); b.set_sensitive(not j); r.set_no_show_all(False); r.show_all() if on and not j else r.hide(); p.set_visible(bool(j)); j and (p.set_fraction(j[1]) if j[1] is not None else p.pulse())
    def job(s, i, n, args, doing, done):
        s.jobs[i] = ["Wartet …" if s.lock.locked() else doing, 0.0]; s.refresh(); err = []; inst = args[0] == "install"
        def w():
            with s.lock:
                for n in range(3):
                    if i in s.jobs: s.jobs[i][:] = [doing if not n else "Neuer Versuch …", 0.0]; GLib.idle_add(lambda: s.refresh() and False)
                    if inst and not s.ready:
                        try: s.setup(); s.ready = True
                        except Exception as e: err.append(str(e)); time.sleep(4); continue
                    rc = one()
                    if rc == 0 or i in s.inst and inst: return 0
                    t = err[-1].lower() if err else ""
                    if not inst or any(x in t for x in ("no space", "not enough", "nothing matches", "no remote refs", "not found in remote")): return rc
                    if "corrupt" in t or "checksum" in t or "missing" in t: subprocess.run(["flatpak", "--user", "repair"], capture_output=True)
                    time.sleep(3 + 5 * n)
                return 1
        def why():
            t = "\n".join(err).lower()
            if any(x in t for x in ("no space", "not enough")): return "Der Speicher ist voll. Lösche etwas und versuch es noch einmal."
            if any(x in t for x in ("nothing matches", "no remote refs", "not found in remote")): return "Diese App gibt es im Store gerade nicht."
            if any(x in t for x in ("resolve", "connect", "timeout", "timed out", "network", "download", "curl")): return "Keine Verbindung zum Store. Prüfe das Internet."
            return (err or ["?"])[-1][:200]
        def one():
            pr = subprocess.Popen(["flatpak", "--user", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "LC_ALL": "C.UTF-8", "FLATPAK_FANCY_OUTPUT": "0"}); b = b""
            while True:
                c = os.read(pr.stdout.fileno(), 4096)
                if not c: break
                b = (b + c)[-3000:]; m = re.findall(rb"(\d{1,3})\s?%", b)
                if m: GLib.idle_add(lambda x=int(m[-1]) / 100: (i in s.jobs and s.jobs[i].__setitem__(1, x), s.refresh()) and False)
            err.append(b.decode(errors="replace").strip().split("\n")[-1]); pr.wait(); s.scan(); return pr.returncode
        def end(r):
            s.jobs.pop(i, None)
            if r == 0: say(done.format(n))
            else: say(f"{n}: Das hat nicht geklappt", why())
            s.show(s.page) if s.page == "Meine Apps" else s.refresh()
        bg(w, end)
    def act(s, i, n):
        if i in s.inst: go(["flatpak", "run", i]); return
        fr = shutil.disk_usage(os.path.expanduser("~")).free
        if fr < 2 * 2**30 and not ask(s.w, "Wenig Platz", f"Es sind nur noch {human(fr)} frei. Große Apps wie Steam passen dann nicht." + (" Installiere TigerCoreOS zuerst, dann ist mehr Platz." if s.live else ""), ok="Trotzdem holen"): return
        s.job(i, n, ["install", "-y", "--or-update", "flathub", i], "Wird geholt …", "{} ist fertig! Du findest es im Startmenü.")
    def remove(s, i, n):
        if ask(s.w, f"{n} entfernen?", "Die App wird gelöscht.", ok="Entfernen", red=True): s.job(i, n, ["uninstall", "-y", i], "Wird entfernt …", "{} wurde entfernt.")
    def update(s): s.st.set_text("Apps werden aktualisiert …"); bg(lambda: subprocess.run(["flatpak", "--user", "update", "-y"], capture_output=True, text=True).returncode, lambda r: s.st.set_text("Alle Apps sind aktuell." if r == 0 else "Aktualisieren hat nicht geklappt."))
    def search(s):
        q = s.q.get_text().strip()
        if not q: s.show("Beliebt"); return
        s.page = "?"; [b.get_style_context().remove_class("on") for b in s.nav.values()]; s.hero.hide(); s.head.set_text("Suche"); s.st.set_text("Suche läuft …")
        def done(r):
            if s.page != "?": return
            it = []
            for l in (r if isinstance(r, str) else "").splitlines():
                p = l.split("\t")
                if len(p) > 2 and "." in p[2] and p[2] not in [x[0] for x in it]: it.append((p[2], NAMES.get(p[2], (p[0],))[0], p[1]))
            if not it: it = [(i, *NAMES[i]) for i in NAMES if q.lower() in " ".join(NAMES[i]).lower()]
            s.st.set_text(f"{len(it)} Treffer für „{q}“"); s.fill(it[:60], "Nichts gefunden.")
        bg(lambda: run("flatpak", "--user", "search", "--columns=name,description,application", q), done)
# ------------------------------------------------------------------ first start: hello and language
class LangList(Gtk.Box):
    """all languages with a search field; calls done(code)"""
    def __init__(s, done, cur=""):
        super().__init__(orientation=1, spacing=12); s.done = done; s.q = Gtk.Entry(placeholder_text="Sprache suchen  ·  Search language"); s.q.set_icon_from_icon_name(0, "system-search-symbolic"); s.pack_start(s.q, False, False, 0); s.l = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE, activate_on_single_click=True); full = set(ldata()["texts"]) | {"de"}; pick = None
        for c, n, d, e in ldata()["langs"]:
            r = Gtk.ListBoxRow(); r.code = c; r.keys = [x.lower() for x in (n, d, e, c)]; b = box(False, 12); b.set_border_width(7); a = Gtk.Label(label=n, xalign=0); cls(a, "h2"); b.pack_start(a, False, False, 4); g = Gtk.Label(label=d if tr.lang.startswith("de") else e, xalign=1); cls(g, "dim", "small"); b.pack_end(g, False, False, 4); r.add(b); s.l.add(r)
            if c == cur: pick = r
        s.t = ""; s.l.set_filter_func(lambda r: any(s.t in k for k in r.keys)); s.l.connect("row-activated", lambda _, r: done(r.code)); s.q.connect("changed", lambda *_: s.find()); s.q.connect("activate", lambda *_: s.first()); s.sc = scroll(s.l); s.pack_start(s.sc, True, True, 0); pick and s.l.select_row(pick)
    def find(s): s.t = s.q.get_text().strip().lower(); s.l.invalidate_filter(); s.sc.get_vadjustment().set_value(0)
    def first(s):
        h = [r for r in s.l.get_children() if any(s.t in k for k in r.keys)]; h.sort(key=lambda r: (s.t not in r.keys, not any(k.startswith(s.t) for k in r.keys)))
        m = s.l.get_selected_row()
        if s.t and h: s.done(h[0].code)
        elif m: s.done(m.code) # Enter takes the highlighted language
def set_lang(c):
    conf_set("lang", c); w = WM(); w.send("say reload")
class Hallo:
    """like switching on a new phone: "hello" in many languages until a key or a click, then the language list"""
    def __init__(s, a):
        import cairo; gi.require_version("PangoCairo", "1.0"); from gi.repository import PangoCairo; s.cr, s.PC = cairo, PangoCairo; s.w = window("Hallo", 1000, 700); s.w.set_decorated(False); s.st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=350); s.w.add(s.st); s.a = Gtk.DrawingArea(); s.a.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); s.a.connect("draw", s.draw); s.a.connect("button-press-event", lambda *_: s.pick()); s.st.add_named(s.a, "hallo"); s.t0 = time.time(); s.on = True; s.pic = None; s.words = ldata()["hello"]
        s.hk = s.w.connect("key-press-event", lambda *_: s.pick()); s.w.show_all(); s.w.fullscreen(); GLib.timeout_add(33, lambda: s.on and (s.a.queue_draw() or True))
    def back(s, W, H):
        """dark tiger wallpaper, drawn once per size"""
        if not s.pic or s.pic[0] != (W, H):
            f = s.cr.ImageSurface(s.cr.FORMAT_RGB24, W, H); c = s.cr.Context(f)
            try: p = GdkPixbuf.Pixbuf.new_from_file(SHARE + "/wallpaper.png"); k = max(W / p.get_width(), H / p.get_height()); q = p.scale_simple(max(1, int(p.get_width() * k / 14)), max(1, int(p.get_height() * k / 14)), GdkPixbuf.InterpType.BILINEAR); c.scale(14, 14); Gdk.cairo_set_source_pixbuf(c, q, 0, 0); c.paint(); c.identity_matrix()
            except GLib.Error: pass
            c.set_source_rgba(.04, .02, .015, .66); c.paint(); s.pic = ((W, H), f)
        return s.pic[1]
    def draw(s, w, c):
        W, H = w.get_allocated_width(), w.get_allocated_height(); c.set_source_surface(s.back(W, H), 0, 0); c.paint(); t = time.time() - s.t0; D = 2.1; n = int(t / D); f = t / D - n; al = max(0, min(1, f * 4, (1 - f) * 4)); l = w.create_pango_layout(s.words[n % len(s.words)]); l.set_font_description(Pango.FontDescription(f"Noto Sans Light {max(40, int(W / 13))}")); tw, th = l.get_pixel_size(); x, y = (W - tw) / 2, (H - th) / 2 - 30 + (1 - min(1, f * 4)) * 14
        g = s.cr.RadialGradient(W / 2, H / 2 - 30, 10, W / 2, H / 2 - 30, W * .42); g.add_color_stop_rgba(0, 1, .45, .1, .26 * al); g.add_color_stop_rgba(1, 1, .4, .1, 0); c.set_source(g); c.paint(); g = s.cr.LinearGradient(x, y, x + tw, y + th); g.add_color_stop_rgba(0, 1, .90, .62, al); g.add_color_stop_rgba(.5, 1, .62, .22, al); g.add_color_stop_rgba(1, 1, .36, .08, al); c.move_to(x, y); c.set_source(g); s.PC.show_layout(c, l)
        hint = ("Klicken oder Taste drücken", "Click or press a key", "Clique ou appuie sur une touche", "Haz clic o pulsa una tecla")[n % 4]; l = w.create_pango_layout(hint); l.set_font_description(Pango.FontDescription("Noto Sans 14")); tw, _ = l.get_pixel_size(); c.move_to((W - tw) / 2, H - 92); c.set_source_rgba(1, .92, .85, .45 + .3 * math.sin(t * 2.4)); s.PC.show_layout(c, l)
    def pick(s):
        if not s.on: return True
        s.on = False; s.w.disconnect(s.hk); v = box(True, 14); v.set_halign(3); v.set_valign(3); v.set_size_request(560, 600); v.pack_start(icon(SHARE + "/mark.png", 76), False, False, 0); h = Gtk.Label(label="Sprache  ·  Language  ·  Langue"); cls(h, "h1"); v.pack_start(h, False, False, 0); l = LangList(s.done, conf("lang") or "de"); v.pack_start(l, True, True, 0); s.st.add_named(v, "sprache"); v.show_all(); s.st.set_visible_child_name("sprache"); l.q.grab_focus(); return True
    def done(s, c):
        live = "rd.live.image" in open("/proc/cmdline").read(); live and conf_set("willkommen", "1"); set_lang(c) # on the stick the window with "install now" follows, whatever language was picked
        if live: GLib.timeout_add(900, lambda: go("tiger-welcome") or False)
        GLib.timeout_add(1100, lambda: s.w.destroy() and False)
# ------------------------------------------------------------------ TigerSchutz
QUA = os.path.expanduser("~/.local/share/tigercore/quarantaene")
def scan(paths, tick=None, stop=None):
    """clamscan over files; returns (number of files, [(file, name of the virus)], error)"""
    n, bad, err = 0, [], ""
    p = subprocess.Popen(["clamscan", "-r", "--no-summary", "--stdout", "--max-filesize=400M", "--max-scansize=400M", "--exclude-dir=^/(proc|sys|dev)", "--exclude-dir=" + re.escape(QUA), "--exclude-dir=/\\.cache/", "--", *paths], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    for l in p.stdout:
        l = l.rstrip("\n")
        if l.endswith(" FOUND"): f, v = l[:-6].rsplit(": ", 1); bad.append((f, v))
        if ": " in l and not l.startswith(("LibClamAV", "Loading")): n += 1; tick and n % 5 == 0 and tick(n)
        if stop and stop(): p.terminate(); break
    e = p.stderr.read(); rc = p.wait()
    if rc == 2 and not n: err = (e.strip().splitlines() or ["?"])[-1][:160]
    return n, bad, err
def jail(f):
    """move a dangerous file where nothing can start it any more"""
    os.makedirs(QUA, mode=0o700, exist_ok=True); t = os.path.join(QUA, time.strftime("%Y%m%d-%H%M%S-") + os.path.basename(f) + ".gesperrt"); shutil.move(f, t); os.chmod(t, 0o000)
class Schutz:
    """antivirus on top of ClamAV plus an overview of the other protections"""
    def __init__(s, a):
        if a and a[0] == "--leise": s.quiet(a[1:]); return
        s.w = window("TigerSchutz", 700, 660); v = box(True, 12); v.set_border_width(24); s.w.add(scroll(v)); s.stop = False; s.w.connect("destroy", lambda *_: setattr(s, "stop", True)); s.busy = False; s.pic = icon("security-high", 84); s.h = label("", "h1", x=.5); s.t = label("", "dim", x=.5, wrap=True, chars=62); s.t.set_justify(Gtk.Justification.CENTER); s.bar = cls(Gtk.ProgressBar(), "bigbar"); s.bar.set_no_show_all(True)
        for x in (s.pic, s.h, s.t, s.bar): v.pack_start(x, False, False, 0)
        r = box(False, 12); r.set_halign(3); s.go = button("JETZT PRÜFEN", lambda: s.start([os.path.expanduser("~")]), "big"); s.dl = button("Nur Downloads", lambda: s.start([GLib.get_user_special_dir(2) or os.path.expanduser("~/Downloads")]), "gray"); r.pack_start(s.go, False, False, 0); r.pack_start(s.dl, False, False, 0); v.pack_start(r, False, False, 4); s.l = box(True, 10); v.pack_start(s.l, False, False, 0)
        s.c = box(True, 10); v.pack_start(s.c, False, False, 0); s.w.show_all(); s.state()
    def quiet(s, fs):
        fs = [f for f in fs if os.path.isfile(f)]
        def done(r):
            for f, v in r[1] if isinstance(r, tuple) else []:
                try: jail(f); say(tr("Achtung: {} gefunden!").format(v), os.path.basename(f) + "\n" + tr("Die Datei wurde gesperrt."))
                except OSError as e: say(tr("Achtung: {} gefunden!").format(v), f)
            Gtk.main_quit()
        bg(lambda: scan(fs), done)
    def ready(s): return bool(shutil.which("clamscan")) and any(os.path.exists(f"/var/lib/clamav/{x}") for x in ("main.cvd", "main.cld", "daily.cvd", "daily.cld"))
    def state(s):
        for c in s.c.get_children(): s.c.remove(c); c.destroy()
        up = updates(); fw = run("systemctl", "is-active", "firewalld") == "active"; se = run("getenforce") == "Enforcing"; ok = s.ready(); last = conf("scan"); s.dl.set_visible(ok); s.go.set_label("JETZT PRÜFEN" if ok else "ANTIVIRUS EINRICHTEN"); bad = not ok or not fw or bool(up["list"]); s.pic.set_from_icon_name("security-medium" if bad else "security-high", 6)
        s.h.set_text("Dein PC ist geschützt" if ok and fw else "Fast fertig"); s.t.set_text((tr("Zuletzt geprüft: {}").format(last) if last else tr("Noch nie geprüft")) if ok else "Das Antivirus wird erst eingerichtet. Dafür brauchst du Internet.")
        for i, a, b, on in (("security-high", "Antivirus", "Neue Downloads werden von allein geprüft." if ok else "Noch nicht eingerichtet", ok), ("network-wired", "Firewall", "Aktiv. Fremde kommen von außen nicht rein." if fw else "Ausgeschaltet", fw), ("system-software-update", "Updates", "Dein System ist aktuell." if not up["list"] else "Neue Updates sind da.", not up["list"]), ("dialog-password", "Zugriffsschutz", "Programme dürfen nur, was sie sollen." if se else "Ausgeschaltet", se)):
            h = box(False, 14, icon(i, 36), box(True, 1, label(a, "h2"), label(b, "dim", "small", wrap=True, chars=52))); h.pack_end(icon("emblem-ok-symbolic" if on else "dialog-warning-symbolic", 20), False, False, 4); s.c.pack_start(cls(h, "card"), False, False, 0)
        s.c.pack_start(label("Kein Antivirus findet alles. Lade Programme nur aus dem App-Store oder von der offiziellen Seite.", "dim", "small", wrap=True, chars=84), False, False, 0); s.c.show_all()
    def setup(s):
        s.busy = True; s.go.set_sensitive(False); s.bar.show(); s.h.set_text("Virenliste wird geladen …"); s.t.set_text("Das dauert beim ersten Mal ein paar Minuten."); GLib.timeout_add(60, lambda: s.busy and (s.bar.pulse() or True))
        def done(r):
            s.busy = False; s.bar.hide(); s.go.set_sensitive(True); s.state()
            if getattr(r, "returncode", 1): s.h.set_text("Das hat nicht geklappt"); s.t.set_text((getattr(r, "stdout", "") or tr("Das wurde nicht erlaubt.")).strip().split("\n")[-1])
        allowed(s.w, ["pkexec", "/usr/libexec/tigercore-schutz"], None, done)
    def start(s, paths):
        if s.busy: return
        if not s.ready(): s.setup(); return
        s.busy = True; s.stop = False; s.go.set_sensitive(False); s.dl.set_sensitive(False); s.bar.show(); s.h.set_text("Wird geprüft …"); s.t.set_text("Virenliste wird geladen …"); GLib.timeout_add(60, lambda: s.busy and (s.bar.pulse() or True)); [s.l.remove(c) for c in s.l.get_children()]
        def done(r):
            if s.stop: return
            s.busy = False; s.bar.hide(); s.go.set_sensitive(True); s.dl.set_sensitive(True)
            if isinstance(r, Exception) or r[2]: s.h.set_text("Das hat nicht geklappt"); s.t.set_text(str(r) if isinstance(r, Exception) else r[2]); return
            conf_set("scan", time.strftime("%d.%m.%Y %H:%M")); s.state(); n, bad, _ = r; s.t.set_text(tr("{} Dateien geprüft.").format(n))
            if not bad: s.h.set_text("Kein Virus gefunden"); return
            s.h.set_text(tr("Achtung: {} gefunden!").format(len(bad))); s.pic.set_from_icon_name("security-low", 6)
            for f, v in bad[:50]: s.row(f, v)
            s.l.show_all()
        bg(lambda: scan(paths, lambda n: GLib.idle_add(lambda: s.busy and s.t.set_text(tr("{} Dateien geprüft.").format(n)) and False), lambda: s.stop), done)
    def row(s, f, v):
        h = cls(box(False, 12, icon("dialog-warning", 34), box(True, 1, label(os.path.basename(f), "h2", ell=34), label(v + "  ·  " + os.path.dirname(f), "dim", "small", ell=52))), "card")
        def do():
            try: jail(f); s.l.remove(h); say("Die Datei wurde gesperrt.", os.path.basename(f))
            except OSError as e: say("Das hat nicht geklappt", e.strerror or "")
        b = button("Sperren", do, "red"); b.set_valign(3); h.pack_end(b, False, False, 0); s.l.pack_start(h, False, False, 0)
# ------------------------------------------------------------------ install .rpm / .deb / .AppImage
def deb_info(f):
    """control fields of a .deb (an ar archive with control.tar inside) without starting anything of it"""
    import io, tarfile
    try:
        with open(f, "rb") as h:
            if h.read(8) != b"!<arch>\n": return {}
            while True:
                q = h.read(60)
                if len(q) < 60: return {}
                n, z = q[:16].decode("ascii", "replace").strip().rstrip("/"), int(q[48:58])
                if not n.startswith("control.tar"): h.seek(z + z % 2, 1); continue
                if z > 20 << 20: return {}
                b = h.read(z); break
        if n.endswith(".zst"): import ctypes; z = ctypes.CDLL("libzstd.so.1"); z.ZSTD_decompress.restype = ctypes.c_size_t; z.ZSTD_decompress.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t]; o = ctypes.create_string_buffer(1 << 25); k = z.ZSTD_decompress(o, len(o), b, len(b)); b = o.raw[:k] if k <= len(o) else b""
        with tarfile.open(fileobj=io.BytesIO(b)) as a: t = a.extractfile(next(m for m in a if m.isfile() and os.path.basename(m.name) == "control" and m.size < 1 << 20)).read().decode(errors="replace")
    except (OSError, ValueError, StopIteration, tarfile.TarError, subprocess.SubprocessError): return {}
    d = {}; k = ""
    for l in t.splitlines():
        if l[:1] in " \t" and k: d[k] += "\n" + l.strip()
        elif ":" in l: k, v = l.split(":", 1); d[k] = v.strip()
    return d
class Install:
    def __init__(s, args):
        f = s.f = os.path.abspath(args[0]) if args else ""; s.w = window("Programm installieren", 520, 400); v = box(True, 14); v.set_border_width(26); s.w.add(v); l = f.lower(); s.v = v; n = os.path.basename(f); v.pack_start(icon("package-x-generic", 72), False, False, 0); s.h = label(n, "h2", x=.5, wrap=True); v.pack_start(s.h, False, False, 0)
        if not os.path.isfile(f): t, ok = "Die Datei gibt es nicht.", None
        elif l.endswith(".deb"): t, ok = s.deb_look()
        elif l.endswith((".exe", ".msi")): t, ok = "Das ist ein Windows-Programm. Hol dir Bottles aus dem App-Store, damit laufen viele davon.", ("APP-STORE ÖFFNEN", lambda: (go("tiger-store"), s.w.destroy()))
        elif l.endswith(".flatpakref"): t, ok = "Eine App aus dem Internet-Store.", ("INSTALLIEREN", s.ref)
        elif l.endswith(".rpm"): i = run("rpm", "-qp", "--qf", "%{NAME} %{VERSION}\n%{SUMMARY}", f); s.h.set_text(i.split("\n")[0] or n); t, ok = (i.split("\n") + [""])[1], ("INSTALLIEREN", s.rpm)
        else: t, ok = "Dieses Programm läuft ohne Installation.", ("STARTEN", s.appimage)
        v.pack_start(label(t, "dim", x=.5, wrap=True), False, False, 0)
        if ok: v.pack_start(label("Achtung: Fremde Programme können Viren enthalten. Mach nur weiter, wenn die Datei von der offiziellen Seite ist.", "orange", x=.5, wrap=True), False, False, 0)
        r = box(False, 10); r.set_halign(3); v.pack_end(r, False, False, 0); s.b = ok and button(*ok); ok and r.pack_start(s.b, False, False, 0); r.pack_start(button("Schließen", s.w.destroy, "gray"), False, False, 0); s.w.show_all()
    # .deb: these programs are made for Ubuntu and friends. They live in a small Ubuntu beside the system (distrobox), so they find everything they need and cannot break TigerCoreOS
    BOX, IMG, LIST = "tiger-deb", "quay.io/toolbx/ubuntu-toolbox:24.04", os.path.expanduser("~/.config/tiger-deb.json")
    def deb_look(s):
        d = deb_info(s.f); s.pkg = d.get("Package", ""); s.h.set_text(" ".join((s.pkg, d.get("Version", ""))).strip() or os.path.basename(s.f))
        if not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", s.pkg): return "Diese .deb-Datei ist kaputt. Lade sie noch einmal.", None
        if d.get("Architecture") not in ("amd64", "all"): return "Dieses Programm ist für einen anderen Prozessor gemacht.", None
        return (d.get("Description", "").split("\n")[0] or "Ein Programm als .deb."), (("ENTFERNEN", s.deb_off) if s.pkg in s.debs() else ("INSTALLIEREN", s.deb))
    def debs(s):
        try: return json.load(open(s.LIST))
        except (OSError, ValueError): return []
    def deb(s):
        s.b.set_sensitive(False)
        if not (shutil.which("distrobox") and shutil.which("podman")): s.h.set_text("Der Baukasten für .deb wird installiert. Das passiert nur einmal …"); allowed(s.w, ["pkexec", "/usr/libexec/tigercore-extra", "deb"], None, lambda r: s.deb2() if getattr(r, "returncode", 1) == 0 else s.deb_end(RuntimeError(((getattr(r, "stdout", "") or "").strip().splitlines() or ["Das wurde nicht erlaubt."])[-1]))); return
        s.deb2()
    def box(s, *c, t=3600): return subprocess.run(["distrobox", "enter", "-T", "-n", s.BOX, "--", *c], capture_output=True, text=True, errors="replace", timeout=t, stdin=subprocess.DEVNULL)
    def deb2(s):
        note = lambda x: GLib.idle_add(lambda: s.h.set_text(x) and False)
        def w():
            f = s.f; home = os.path.expanduser("~")
            if not f.startswith(home + "/"): f = home + "/.cache/tiger.deb"; shutil.copyfile(s.f, f)
            if subprocess.run(["podman", "container", "exists", s.BOX]).returncode:
                if shutil.disk_usage(home).free < 4 * 2**30: raise RuntimeError("Dafür müssen 4 GB frei sein.")
                note("Die Umgebung für .deb wird geladen. Das dauert ein paar Minuten, aber nur beim ersten Mal …"); r = subprocess.run(["distrobox", "create", "--yes", "--name", s.BOX, "--image", s.IMG, "--no-entry"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
                if r.returncode: raise RuntimeError("Das Laden hat nicht geklappt. Prüfe das Internet.")
            note("Die Umgebung startet …")
            if s.box("true").returncode: raise RuntimeError("Die Umgebung für .deb startet nicht. Versuch es noch einmal.")
            note("Das Programm wird installiert …"); s.box("sudo", "apt-get", "update", "-q"); r = s.box("sudo", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", "--", f)
            if r.returncode: raise RuntimeError(((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1][:200])
            s.box("sh", "-c", 'dpkg -L "$1" | grep "/applications/.*[.]desktop$" | while read -r x; do distrobox-export --app "$x" </dev/null; done', "sh", s.pkg); os.makedirs(os.path.dirname(s.LIST), exist_ok=True); json.dump(sorted({*s.debs(), s.pkg}), open(s.LIST, "w"))
        bg(w, s.deb_end)
    def deb_end(s, r):
        if isinstance(r, Exception): s.h.set_text(tr("Hat nicht geklappt: ") + str(r)); s.b.set_sensitive(True)
        else: s.h.set_text("Fertig! Du findest es im Startmenü.")
    def deb_off(s):
        s.b.set_sensitive(False); s.h.set_text("Wird entfernt …")
        def w():
            s.box("sh", "-c", 'dpkg -L "$1" | grep "/applications/.*[.]desktop$" | while read -r x; do distrobox-export --app "$x" --delete </dev/null; done', "sh", s.pkg); r = s.box("sudo", "apt-get", "remove", "-y", "--", s.pkg)
            if r.returncode: raise RuntimeError(((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1][:200])
            json.dump([x for x in s.debs() if x != s.pkg], open(s.LIST, "w"))
        bg(w, lambda r: s.deb_end(r) if isinstance(r, Exception) else s.h.set_text("Das Programm ist weg."))
    def rpm(s):
        s.b.set_sensitive(False); s.h.set_text("Wird installiert …"); allowed(s.w, ["pkcon", "-y", "-p", "--allow-untrusted", "install-local", s.f], None, lambda r: s.h.set_text("Fertig! Du findest es im Startmenü." if getattr(r, "returncode", 1) == 0 else "Hat nicht geklappt: " + ((r.stderr or r.stdout).strip().split("\n")[-1] if hasattr(r, "stdout") else str(r))))
    def ref(s):
        s.b.set_sensitive(False); s.h.set_text("Wird installiert …"); bg(lambda: subprocess.run(["flatpak", "--user", "install", "-y", "--from", s.f], capture_output=True, text=True), lambda r: s.h.set_text("Fertig! Du findest es im Startmenü." if getattr(r, "returncode", 1) == 0 else tr("Hat nicht geklappt: ") + ((r.stderr or r.stdout).strip().split("\n")[-1] if hasattr(r, "stdout") else str(r))))
    def appimage(s):
        try: os.chmod(s.f, os.stat(s.f).st_mode | 0o100)
        except OSError as e: s.h.set_text(e.strerror); return
        os.environ["APPIMAGE_EXTRACT_AND_RUN"] = "1"; go([s.f]); s.w.destroy() # works without the old fuse library
# ------------------------------------------------------------------ welcome
class Welcome:
    def __init__(s, a):
        s.w = window("Willkommen", 560, 470); v = box(True, 14); v.set_border_width(28); s.w.add(v); v.pack_start(icon(SHARE + "/mark.png", 90), False, False, 0); v.pack_start(label("Willkommen bei TigerCoreOS", "h1", x=.5), False, False, 0); v.pack_start(label("Installiere TigerCoreOS jetzt fest, dann bleiben deine Sachen und Updates da. Oder schau dich erst um.", "dim", x=.5, wrap=True), False, False, 0)
        for t, d in (("Tiger-Taste (Windows-Taste)", "öffnet das Startmenü"), ("Fenster an den Rand ziehen", "teilt den Bildschirm"), ("Alt + Tab", "wechselt das Fenster")): h = box(False, 10, label(t, "orange"), label(d)); h.set_halign(3); v.pack_start(h, False, False, 0)
        r = box(False, 10); r.set_halign(3); v.pack_end(r, False, False, 0); r.pack_start(button("Jetzt installieren", s.inst), False, False, 0); r.pack_start(button("Erst umschauen", s.w.destroy, "gray"), False, False, 0); s.w.show_all()
    def inst(s): go("tiger-setup"); s.w.destroy()
# ------------------------------------------------------------------ updates
NICE = {"kernel": "Linux-Kern", "firefox": "Firefox", "tigercore": "TigerCoreOS", "glibc": "Grundbausteine", "systemd": "Startsystem", "NetworkManager": "Internet", "pipewire": "Ton", "wireplumber": "Ton", "flatpak": "App-Technik", "wlroots": "Oberfläche", "gtk3": "Oberfläche", "mesa": "Grafik", "linux-firmware": "Treiber", "openssl": "Sicherheit", "gnutls": "Sicherheit", "ca-certificates": "Sicherheit"}
def version(): return next((l.split("=")[1].strip().strip(chr(34)) for l in open("/etc/os-release") if l.startswith("BUILD_ID")), "27")
class Update:
    """window behind the small button in the corner; the work itself is done by the system services tigercore-update*"""
    def __init__(s, a):
        import cairo; gi.require_version("PangoCairo", "1.0"); from gi.repository import PangoCairo; s.cr, s.PC = cairo, PangoCairo; s.live = "rd.live.image" in open("/proc/cmdline").read() or bool(os.environ.get("TIGER_LIVE_TEST")); s.w = window("Update", 640, 590); s.w.set_resizable(False); v = box(True, 0); s.w.add(v); s.a = Gtk.DrawingArea(); s.a.set_size_request(640, 222); s.a.connect("draw", s.draw); v.pack_start(s.a, False, False, 0)
        s.h = label("", "h1", x=.5); s.t = label("", "dim", x=.5, wrap=True, chars=58); s.t.set_justify(Gtk.Justification.CENTER); v.pack_start(s.h, False, False, 0); v.pack_start(s.t, False, False, 6); s.bar = Gtk.ProgressBar(); s.bar.set_no_show_all(True); cls(s.bar, "bigbar"); s.bar.set_margin_start(70); s.bar.set_margin_end(70); s.bar.set_margin_top(10); v.pack_start(s.bar, False, False, 0); r = box(False, 12); r.set_halign(3); r.set_margin_top(8); r.set_margin_bottom(16); v.pack_start(r, False, False, 0); s.go = button("", s.act, "big"); s.two = button("", s.act2, "gray"); s.two.set_no_show_all(True); os.makedirs(os.path.expanduser("~/.cache"), exist_ok=True); open(os.path.expanduser("~/.cache/tigercore-update-later"), "w").write(str(time.time())); r.pack_start(s.go, False, False, 0); r.pack_start(s.two, False, False, 0)
        s.l = box(True, 10); s.l.set_margin_start(26); s.l.set_margin_end(26); s.l.set_margin_bottom(22); v.pack_start(scroll(s.l), True, True, 0); s.p = 0.0; s.goal = 0.0; s.turn = 0.0; s.t0 = 0; s.mode = ""; s.sig = None; s.w.show_all(); s.set("start"); GLib.timeout_add(33, s.tick); GLib.timeout_add(900, s.poll); s.poll(); s.search()
    def ring(s): return s.mode in ("suche", "laden")
    def tick(s):
        s.p += (s.goal - s.p) * .12
        if s.ring(): s.turn += .09
        if s.mode == "suche" or s.mode == "laden" and s.p < .02: s.bar.set_pulse_step(.03); s.bar.pulse()
        elif s.mode in ("laden", "bereit", "fertig"): s.bar.set_fraction(min(1, s.p))
        if s.ring() or abs(s.goal - s.p) > .002: s.a.queue_draw()
        return True
    def draw(s, w, c):
        cr = s.cr; W, H = 640, 222; g = cr.RadialGradient(0, 0, 8, 0, 0, 112); [g.add_color_stop_rgba(k / 10, 1, .50 - k * .02, .12, .52 * (1 - k / 10) ** 2) for k in range(11)]; c.save(); c.translate(W / 2, 111); c.scale(2.8, 1); c.set_source(g); plain() or c.paint(); c.restore(); x, y, r = W / 2, 112, 74
        c.set_line_width(12); c.set_line_cap(cr.LINE_CAP_ROUND); c.set_source_rgba(0, 0, 0, .38); c.arc(x, y, r, 0, 7); c.stroke(); g = cr.LinearGradient(x - r, y - r, x + r, y + r); g.add_color_stop_rgb(0, 1, .84, .45); g.add_color_stop_rgb(.5, 1, .52, .12); g.add_color_stop_rgb(1, .95, .22, .03); c.set_source(g); a = -math.pi / 2
        if s.mode == "suche" or s.mode == "laden" and s.p < .02: c.arc(x, y, r, a + s.turn, a + s.turn + 1.5); c.stroke()
        elif s.p > .01: c.arc(x, y, r, a, a + s.p * 2 * math.pi); c.stroke()
        if s.mode == "laden" and s.p >= .02: l = s.a.create_pango_layout(f"{s.p * 100:.0f}%"); l.set_font_description(Pango.FontDescription("Noto Sans Black 30")); tw, th = l.get_pixel_size(); c.move_to(x - tw / 2, y - th / 2); c.set_source_rgb(1, .95, .9); s.PC.show_layout(c, l)
        else:
            if not hasattr(s, "mark"): s.mark = Gdk.cairo_surface_create_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(SHARE + "/mark.png", 184, 184), 1, None)
            c.save(); c.translate(x - 46, y - 46); c.scale(.5, .5); c.set_source_surface(s.mark, 0, 0); c.paint(); c.restore()
    def set(s, m, why=""):
        if (m, why) == s.sig: return
        s.sig = (m, why); s.mode = m; n = len(s.up); H = {"start": ("TigerCoreOS 27", "Version " + version(), "NACH UPDATES SUCHEN"), "suche": ("Suche läuft …", "TigerCoreOS schaut nach neuen Updates.", ""), "aktuell": ("Alles aktuell", f"Du hast die neueste Version ({version()}).", "NOCH EINMAL SUCHEN"), "da": ("1 Update ist da" if n == 1 else f"{n} Updates sind da", (f"Davon {s.sec()} für die Sicherheit. " if s.sec() else "") + "Zum Fertigmachen startet der PC neu. Vorher fragen wir dich.", "JETZT UPDATEN"), "live": (f"{n} Updates gefunden", "TigerCoreOS läuft gerade noch von der ISO. Installiere es zuerst, dann kannst du updaten.", "NOCH EINMAL SUCHEN"), "laden": ("Update wird geladen", "Du kannst weiter machen. Lass den PC an und mit dem Internet verbunden.", ""), "bereit": ("Update ist bereit!", "Speichere deine Sachen. Beim Neustart wird es eingebaut.", "JETZT NEU STARTEN"), "fertig": ("Update ist drin!", "Starte einmal neu, dann ist alles aktiv.", "JETZT NEU STARTEN"), "fehler": ("Das hat nicht geklappt", "Grund: " + why, "NOCH EINMAL")}[m]
        s.h.set_text(H[0]); s.t.set_text(H[1]); s.go.set_label(H[2]); s.go.set_visible(bool(H[2])); s.bar.set_visible(m in ("suche", "laden", "bereit", "fertig")); two = {"da": "Heute um 23 Uhr", "bereit": "Später", "fertig": "Später"}.get(m); s.two.set_label(two or ""); s.two.set_visible(bool(two)); s.goal = {"aktuell": 1.0, "bereit": 1.0, "fertig": 1.0}.get(m, s.goal if m == "laden" else 0.0); s.a.queue_draw(); s.fill()
    up = []
    def sec(s): return sum(len(x) > 2 for x in s.up)
    def row(s, i, a, b): s.l.pack_start(cls(box(False, 14, icon(i, 34), box(True, 1, label(a, "h2"), label(b, "dim", "small", wrap=True, chars=58))), "card"), False, False, 0)
    def fill(s):
        for c in s.l.get_children(): s.l.remove(c); c.destroy()
        if s.mode in ("da", "live", "laden", "bereit") and s.up:
            g = {}; rest = 0
            for n, v, *sc in s.up:
                k = "Sicherheit" if sc else next((NICE[k] for k in NICE if n == k or n.startswith(k + "-")), None)
                if k: g.setdefault(k, v)
                else: rest += 1
            for k, v in g.items(): s.row("security-high", "Sicherheit", f"{s.sec()} wichtige Sicherheits-Updates" if s.sec() > 1 else "Ein wichtiges Sicherheits-Update") if k == "Sicherheit" and s.sec() else s.row({"Firefox": "firefox", "TigerCoreOS": SHARE + "/badge.png", "Sicherheit": "security-high", "Internet": "network-wireless", "Ton": "audio-volume-high"}.get(k, "system-software-update"), k, "neue Version " + v)
            if rest: s.row("package-x-generic", f"{rest} weitere Systemteile" if g else f"{rest} Systemteile" if rest > 1 else "1 Systemteil", "Kleine Verbesserungen und behobene Fehler")
        else:
            try: new = [l.strip().split("|") for l in open(SHARE + "/neu.txt") if "|" in l]
            except OSError: new = []
            if new: s.l.pack_start(label("Neu in Version " + version(), "orange"), False, False, 2)
            for i, a, b in new: s.row(i if i.startswith("/") or not i.endswith(".png") else SHARE + "/" + i, a, b)
        s.l.show_all()
    def unit(s, u): return subprocess.run(["systemctl", "start", "--no-block", u], capture_output=True, text=True)
    def search(s):
        s.t0 = time.time(); r = s.unit("tigercore-update-check.service")
        if r.returncode: s.set("fehler", "Die Suche wurde nicht erlaubt."); s.t0 = 0
        else: s.set("suche")
    def act(s):
        if s.mode == "da" or s.mode == "fehler" and s.up and not s.live:
            s.t0 = time.time(); s.goal = s.p = 0.0; r = s.unit("tigercore-update.service")
            if r.returncode: s.set("fehler", "Das Update wurde nicht erlaubt. Melde dich mit dem Haupt-Benutzer an.")
            else: s.wait = time.time(); s.set("laden")
        elif s.mode in ("bereit", "fertig"): down()
        else: s.search()
    def act2(s):
        if s.mode in ("bereit", "fertig"): s.w.destroy(); return
        r = s.unit("tigercore-update-23.timer"); s.t.set_text("Alles klar! Das Update kommt heute um 23 Uhr. Lass den PC dafür an." if r.returncode == 0 else "Das wurde nicht erlaubt."); s.two.hide()
    def fresh(s, f):
        try: return os.path.getmtime(os.path.join(UPD, f)) >= s.t0 - 1
        except OSError: return False
    def poll(s):
        u = updates(); s.up = u["list"]; st = u["state"]; ck = u["check"]
        if s.mode in ("laden", "start") and st.startswith("laden") and (s.mode == "start" or s.fresh("update-state")): m = re.search(r"(\d+)", st); s.goal = max(s.goal, int(m[1]) / 100 if m else 0); s.set("laden")
        elif s.mode == "laden" and st == "fertig" and s.fresh("update-state"): s.set("fertig")
        elif s.mode in ("laden", "start") and st == "bereit" and (s.mode == "start" or s.fresh("update-state")): s.set("bereit")
        elif s.mode == "laden" and s.fresh("update-state") and st == "nichts": s.up = []; s.set("aktuell")
        elif s.mode == "laden" and s.fresh("update-state") and st.startswith("fehler"): s.set("fehler", st[7:] or "unbekannt")
        elif s.mode == "suche" and s.fresh("check-state") and ck != "suche": s.set("fehler", ck[7:] or "unbekannt") if ck.startswith("fehler") else s.set(("live" if s.live else "da") if s.up else "aktuell")
        elif s.mode == "suche" and time.time() - s.t0 > 240: s.set("fehler", "Die Suche dauert zu lange. Prüfe das Internet.")
        return True
T = {"tiger-handy": lambda a: __import__("handy").Handy(a), "tiger-3d": lambda a: __import__("play").Ask3D(a), "tiger-geheim": Geheim, "tiger-meteor": lambda a: Geheim(["spiel"]), "tiger-regen": lambda a: Geheim(["regen"]), "tiger-code": Code, "tiger-malen": Malen, "tiger-hacker": Hacker, "tiger-hallo": Hallo, "tiger-schutz": Schutz, "tiger-feuerwerk": Firework, "tiger-setup": Setup, "tiger-update": Update, "tiger-files": Files, "tiger-editor": Editor, "tiger-calc": Calc, "tiger-terminal": Term, "tiger-snake": Snake, "tiger-settings": Settings, "tiger-install": Install, "tiger-welcome": Welcome, "tiger-store": Store, "tiger-fern": lambda a: __import__("netz").Fern(a), "tiger-server": lambda a: __import__("netz").Server(a)}
def main():
    n = os.path.basename(sys.argv[0]); a = sys.argv[1:]
    if n not in T and a: n, a = a[0], a[1:]
    init(n); a = [x[7:] if x.startswith("file://") else x for x in a]; app = T[n]([GLib.uri_unescape_string(x) or x if "%" in x and not os.path.exists(x) else x for x in a]); Gtk.main()
if __name__ == "__main__": main()
