"""Remote control of other PCs and Tiger-Server."""
import concurrent.futures, secrets, shutil, threading, time
import srv
from apps import *
from ui import *
EXTRA = "/usr/libexec/tigercore-extra"
def my_ip():
    k = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: k.connect(("192.0.2.1", 9)); return k.getsockname()[0]
    except OSError: return ""
    finally: k.close()
def port_open(a, p, t=1.2):
    try: socket.create_connection((a, p), t).close(); return True
    except OSError: return False
def last_line(r, d="Das hat nicht geklappt."): return ((getattr(r, "stdout", "") or "").strip().splitlines() or [d])[-1]
def head(pic, t, d): return box(False, 16, icon(pic, 64), box(True, 2, label(t, "h1"), label(d, "dim", wrap=True, chars=60)))
def put(v, *w): [v.pack_start(x, False, False, 0) for x in w]
# ------------------------------------------------------------------ remote control
HELP = (("Windows Pro", "Einstellungen, System, Remotedesktop: einschalten. Anmelden mit dem Namen und Passwort von Windows. Windows Home kann das leider nicht."), ("Linux Mint und Ubuntu", "Ein VNC-Programm wie x11vnc installieren und mit einem Passwort starten."), ("macOS", "Systemeinstellungen, Allgemein, Teilen: Bildschirmfreigabe einschalten."))
class Fern:
    """RDP (Windows) through FreeRDP, VNC (Linux, macOS) in an own window; finds out by itself which one fits"""
    def __init__(s, a):
        s.w = window("Fernsteuerung", 680, 680); v = box(True, 12); v.set_border_width(24); s.w.add(scroll(v)); s.pw = ""; s.busy = False; put(v, head("tiger-fern", "Fernsteuerung", "Bediene einen anderen PC von hier aus. Er muss an sein und im selben Netz."))
        g = Gtk.Grid(column_spacing=16, row_spacing=10); s.e = {}
        for i, (k, n, h) in enumerate((("host", "Name vom PC", "oder die Adresse, 192.168…"), ("user", "Benutzer", "bei VNC oft leer"), ("pw", "Passwort", "vom anderen PC"))):
            e = s.e[k] = Gtk.Entry(hexpand=True, placeholder_text=tr(h)); e.set_visibility(k != "pw"); e.connect("activate", lambda *_: s.start()); g.attach(label(n, "h2"), 0, i, 1, 1); g.attach(e, 1, i, 1, 1)
        s.e["host"].set_text(a[0] if a else conf("fernhost")); s.e["user"].set_text(conf("fernuser")); put(v, cls(box(True, 0, g), "card")); s.st = label("", "dim", wrap=True, chars=66); s.go = button("VERBINDEN", s.start, "big"); r = box(False, 12, s.go, button("PCs suchen", s.search, "gray")); put(v, r, s.st); s.l = box(True, 8); put(v, s.l)
        x = Gtk.Expander(label=tr("So erlaubst du es am anderen PC")); y = box(True, 8); y.set_margin_top(10); x.add(y); [put(y, cls(box(True, 2, label(n, "h2"), label(t, "dim", "small", wrap=True, chars=76)), "card")) for n, t in HELP]; put(v, x, label("Verbinde dich nur mit PCs, die dir gehören oder bei denen du es darfst.", "dim", "small", wrap=True, chars=80)); s.w.show_all()
    def say(s, t, on=False): s.busy = on; s.go.set_sensitive(not on); s.st.set_text(t)
    def find(s, h):
        """name -> (address, kind): tries the names that home routers give"""
        seen = set()
        for n in [h] if re.fullmatch(r"[\d.]+|.*:.*|.*\..*", h) else [h, h + ".fritz.box", h + ".local", h + ".home", h + ".lan", h + ".speedport.ip"]:
            try: ad = [x[4][0] for x in socket.getaddrinfo(n, None, socket.AF_INET, socket.SOCK_STREAM)]
            except (OSError, UnicodeError): continue
            for a in ad:
                if a in seen: continue
                seen.add(a)
                for p in (3389, 5900, 5901):
                    if port_open(a, p, 2): return a, p
        return (next(iter(seen)), 0) if seen else ("", 0)
    def start(s):
        h = s.e["host"].get_text().strip()
        if s.busy: return
        if not h or h.startswith("-") or re.search(r"[\s/]", h): s.say("Gib den Namen vom anderen PC ein."); return
        have = shutil.which("xfreerdp") and glob.glob("/usr/lib64/girepository-1.0/GtkVnc-2.0.typelib")
        if not have:
            s.say("Die Fernsteuerung wird einmal eingerichtet. Das dauert etwa eine Minute …", True); allowed(s.w, ["pkexec", EXTRA, "fern"], None, lambda r: (s.say("") or s.start()) if getattr(r, "returncode", 1) == 0 else s.say(last_line(r, "Das wurde nicht erlaubt."))); return
        s.say("Der PC wird gesucht …", True); bg(lambda: s.find(h), lambda r: s.found(h, r))
    def found(s, h, r):
        a, p = r if isinstance(r, tuple) else ("", 0)
        if not a: s.say("Diesen PC finde ich nicht. Stimmt der Name? Probier sonst die Adresse oder „PCs suchen“."); return
        if not p: s.say("Der PC ist da, lässt aber niemanden rein. Schau unten, wie du es dort erlaubst."); return
        conf_set("fernhost", h); conf_set("fernuser", s.e["user"].get_text().strip()); s.vnc(h, a, p) if p != 3389 else s.rdp(h, a)
    def rdp(s, h, a):
        u, pw = s.e["user"].get_text().strip(), s.e["pw"].get_text()
        if not u or not pw: s.say("Gib noch den Benutzer und das Passwort vom anderen PC ein."); return
        if "\n" in u + pw: return
        s.say("Verbindung wird aufgebaut …", True); m = Gdk.Display.get_default().get_monitor_at_window(s.w.get_window()).get_geometry(); o = ["/v:" + a, "/u:" + u, "/p:" + pw, "/cert:tofu", "/title:" + re.sub(r"[^\w .-]", "", h) + " – Fernsteuerung", "+dynamic-resolution", "+clipboard", "/wm-class:tiger-fern", f"/size:{int(m.width * .8)}x{int((m.height - 150) * .9)}", "/sound", "/log-level:WARN", "/kbd:layout:0x00000407" if (conf("kbd") or "de") == "de" else "/log-filters:com.freerdp:WARN"]
        def w(): return subprocess.run(["xfreerdp", "/args-from:stdin"], input="\n".join(o) + "\n", capture_output=True, text=True, errors="replace") # the password never stands in the list of programs
        def done(r):
            t = ((getattr(r, "stdout", "") or "") + (getattr(r, "stderr", "") or "")).upper(); c = getattr(r, "returncode", 1)
            if "LOGON_FAILURE" in t or "AUTHENTICATION_FAILED" in t or "WRONG_PASSWORD" in t or "ACCOUNT_RESTRICTION" in t: m = "Benutzer oder Passwort stimmt nicht. Ein Windows-Konto ohne Passwort geht nicht, und eine PIN auch nicht."
            elif "HOST KEY VERIFICATION" in t or "CERTIFICATE" in t and "CHANGED" in t: m = "Der andere PC hat sich verändert. Zur Sicherheit wurde nicht verbunden."
            elif c in (0, 1, 2, 3, 4, 5, 11, 12, 13): m = "Verbindung beendet."
            else: m = "Das hat nicht geklappt. Ist die Fernsteuerung dort erlaubt?"
            s.say(m)
        GLib.timeout_add(6000, lambda: s.busy and s.st.set_text("Verbunden. Die Fernsteuerung läuft in einem eigenen Fenster.") and False); bg(w, done)
    def vnc(s, h, a, p):
        gi.require_version("GtkVnc", "2.0"); from gi.repository import GtkVnc; s.say("Verbindung wird aufgebaut …", True); w = Gtk.Window(title=h + " – " + tr("Fernsteuerung")); w.set_default_size(1100, 720); d = GtkVnc.Display(); d.set_scaling(True); d.set_pointer_local(True); d.set_keyboard_grab(False); w.add(d); s.up = False
        def cred(_, l):
            for i in range(l.n_values):
                k = l.get_nth(i); k = k if isinstance(k, int) else getattr(k, "real", k); d.set_credential(k, {GtkVnc.DisplayCredential.PASSWORD: s.e["pw"].get_text(), GtkVnc.DisplayCredential.USERNAME: s.e["user"].get_text()}.get(k, "TigerCoreOS"))
        def end(m): s.say(m); s.end = True; w.destroy()
        s.end = False; d.connect("vnc-auth-credential", cred); d.connect("vnc-initialized", lambda *_: (setattr(s, "up", True), w.show_all(), d.grab_focus(), s.say("Verbunden. Die Fernsteuerung läuft in einem eigenen Fenster.", True))); d.connect("vnc-auth-failure", lambda *_: s.end or end("Das Passwort stimmt nicht.")); d.connect("vnc-auth-unsupported", lambda *_: s.end or end("Diese Art der Anmeldung kann ich noch nicht.")); d.connect("vnc-disconnected", lambda *_: s.end or end("Verbindung beendet." if s.up else "Das hat nicht geklappt. Ist die Fernsteuerung dort erlaubt?")); w.connect("delete-event", lambda *_: (d.close(), False)[1]); d.open_host(a, str(p)); s.win = w, d
    def search(s):
        ip = my_ip()
        if not ip or not re.match(r"(192\.168|10\.|172\.(1[6-9]|2\d|3[01]))", ip): s.say("Kein Heimnetz gefunden. Bist du im WLAN?"); return
        s.say("PCs werden gesucht …", True); base = ip.rsplit(".", 1)[0]
        def one(i):
            a = f"{base}.{i}"; p = next((p for p in (3389, 5900) if a != ip and port_open(a, p, .7)), 0)
            if not p: return None
            try: n = socket.gethostbyaddr(a)[0].split(".")[0]
            except OSError: n = a
            return n, a, p
        def w():
            with concurrent.futures.ThreadPoolExecutor(64) as x: return [r for r in x.map(one, range(1, 255)) if r]
        def done(r):
            [c.destroy() for c in s.l.get_children()]; r = r if isinstance(r, list) else []; s.say("" if r else "Kein PC gefunden, der es erlaubt. Schau unten, wie du es einschaltest.")
            for n, a, p in r: put(s.l, cls(box(False, 14, icon("computer", 34), box(True, 1, label(n, "h2"), label(a + ("  ·  Windows" if p == 3389 else "  ·  VNC"), "dim", "small")), button("Nehmen", lambda a=a, n=n: (s.e["host"].set_text(a), s.e["user"].grab_focus()), "gray")), "card"))
            s.l.show_all()
        bg(w, done)
# ------------------------------------------------------------------ server
class Server:
    """window for srv.py: choose a kind of server, start it, look after it. Servers are services of the user and go on when the window is closed"""
    def __init__(s, a):
        if not srv.state().get("pin") and conf("serverpin"): srv.keep(pin=conf("serverpin"))
        if not srv.state().get("ram") and conf("mcram"): srv.keep(ram=conf("mcram"))
        s.w = window("Tiger-Server", 1080, 720); h = box(False, 0); s.w.add(h); side = cls(box(True, 4), "side"); side.set_size_request(200, -1); h.pack_start(side, False, False, 0); s.nav = {}; s.busy = {}; s.cards = {}; s.on = set(); s.cur = None; s.ip = my_ip(); s.page = "Übersicht"
        for n, i in (("Übersicht", "tiger-server"), ("Spiele", "applications-games"), ("Reden", "internet-chat"), ("Dateien und Medien", "folder-videos"), ("Zusammen arbeiten", "accessories-text-editor"), ("Programmieren", "applications-development"), ("Werkzeuge", "applications-utilities")): b = cls(Gtk.Button(), "flat"); b.add(box(False, 10, icon(i, 22), label(n))); b.connect("clicked", lambda *_, n=n: s.show(n)); side.pack_start(b, False, False, 0); s.nav[n] = b
        v = box(True, 0); h.pack_start(v, True, True, 0); t = cls(box(False, 8), "tool"); v.pack_start(t, False, False, 0); s.q = Gtk.SearchEntry(placeholder_text=tr("Server suchen …")); s.q.connect("search-changed", lambda *_: s.show("?" if s.q.get_text().strip() else s.page if s.page != "?" else "Übersicht")); t.pack_start(s.q, True, True, 0)
        s.st = label("", "orange", wrap=True, chars=90); s.st.set_margin_start(20); s.st.set_margin_top(10); s.st.connect("notify::label", lambda *_: s.st.set_visible(bool(s.st.get_text()))); v.pack_start(s.st, False, False, 0); s.m = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=140); v.pack_start(s.m, True, True, 0); s.list = box(True, 14); s.list.set_border_width(18); s.m.add_named(scroll(s.list), "list"); s.det = box(True, 12); s.det.set_border_width(22); s.m.add_named(scroll(s.det), "det"); s.w.show_all(); s.st.hide(); s.show("Übersicht"); s.tick(); GLib.timeout_add(2000, s.tick)
    # ---- overview
    def show(s, n):
        s.page = n; s.cur = None; s.cards = {}; da = srv.state().get("da", []); q = s.q.get_text().strip().lower()
        for k, b in s.nav.items(): (b.get_style_context().add_class if k == n else b.get_style_context().remove_class)("on")
        for c in s.list.get_children(): s.list.remove(c); c.destroy()
        if n == "Übersicht":
            s.banner(); mine = [x for x in srv.CAT.values() if x["id"] in da]; s.group("Deine Server", mine); s.group("Beliebt", [srv.CAT[i] for i in ("mc", "bedrock", "paper", "terraria", "mumble", "file", "nextcloud", "web", "scribble") if i not in da]); put(s.list, label(tr("Alles läuft nur in eurem Netz zu Hause. Insgesamt gibt es {} Server zur Auswahl.").format(len(srv.CAT)), "dim", "small", wrap=True, chars=90))
        elif n == "?": r = [x for x in srv.CAT.values() if q in " ".join((x["name"], x["text"], x["art"])).lower()]; s.group(f"{len(r)} Treffer", r)
        else: s.group(n, [x for x in srv.CAT.values() if x["art"] == n])
        s.list.show_all(); s.m.set_visible_child_name("list"); s.paint()
    def group(s, t, xs):
        if not xs: return
        f = Gtk.FlowBox(max_children_per_line=3, min_children_per_line=2, homogeneous=True, selection_mode=0, row_spacing=10, column_spacing=10, valign=Gtk.Align.START)
        for x in xs:
            i = x["id"]; b = button("STARTEN", lambda i=i: s.press(i)); d = label("", "small", "orange"); k = cls(box(True, 10), "card"); k.pack_start(box(False, 12, icon(x["icon"], 50), box(True, 2, label(x["name"], "h2", ell=17), label(x["text"], "dim", "small", wrap=True, chars=22), d)), True, True, 0); z = box(False, 8); z.pack_start(b, True, True, 0); z.pack_start(button("Mehr", lambda i=i: s.open(i), "gray"), False, False, 0); k.pack_start(z, False, False, 0); f.add(k); s.cards.setdefault(i, []).append((b, d))
        put(s.list, label(t, "h1" if t in s.nav else "h2"), f)
    def banner(s):
        s.ban = label("", wrap=True, chars=56); s.ban.set_selectable(True); s.dgo = button("ANMACHEN", lambda: s.press("desk")); s.dop = button("Hier öffnen", s.desk_open, "gray"); s.dpin = button("Neue PIN", s.new_pin, "gray"); k = cls(box(False, 20, icon("tiger-server", 92), box(True, 8, label("Server-Desktop", "h1"), s.ban, box(False, 8, s.dgo, s.dop, s.dpin))), "card", "hero"); put(s.list, k)
    def desk_open(s):
        k = secrets.token_urlsafe(24); f = os.open(srv.HOME + "/.desk-key", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(f, k.encode()); os.close(f); go(["xdg-open", "http://localhost:8070/#k=" + k])
    def new_pin(s):
        srv.pin(True); on = s.on & {"file", "desk"}; s.st.set_text("Die PIN ist neu. Alle müssen sich neu anmelden.")
        def w(): [(srv.stop(i), srv.launch(i)) for i in on]
        bg(w, lambda r: s.tick())
    # ---- one server
    def open(s, i):
        s.cur = i; x = srv.CAT[i]
        for c in s.det.get_children(): s.det.remove(c); c.destroy()
        s.b = button("", lambda: s.press(i)); s.see = button("Ansehen", lambda: go(["xdg-open", srv.addr(i, "localhost")[1]]), "gray"); s.info = Gtk.Grid(row_spacing=7, column_spacing=18); da = srv.ready(i)
        put(s.det, box(False, 0, button("← Zurück", lambda: s.show(s.page), "gray")), box(False, 16, icon(x["icon"], 72), box(True, 2, label(x["name"], "h1"), label(x["text"], "dim", wrap=True, chars=60))), box(False, 8, s.b, s.see, button("Ordner öffnen", lambda: (os.makedirs(srv.folder(i), exist_ok=True), go(["tiger-files", srv.folder(i)])), "gray")), cls(s.info, "card"))
        if x.get("ram"): c = Gtk.ComboBoxText(); [c.append(str(r), f"{r} GB RAM") for r in srv.rams()]; c.set_active_id(str(srv.ram())); c.connect("changed", lambda w: srv.keep(ram=w.get_active_id())); put(s.det, box(False, 12, label("Arbeitsspeicher für Minecraft, gilt ab dem nächsten Start"), c))
        t = " ".join(tr(y) for y in ("Leg gleich nach dem ersten Start dein Konto an. Wer zuerst kommt, wird Chef." if x.get("konto") else "", x.get("tipp", "")) if y)
        if t: put(s.det, label(t, "orange", wrap=True, chars=84))
        s.log = Gtk.TextView(editable=False, monospace=True, cursor_visible=False, left_margin=12, top_margin=8, wrap_mode=2); s.ls = scroll(s.log); s.ls.set_size_request(-1, 190); put(s.det, label("Was der Server sagt", "h2"), s.ls); s.cmd = None
        if srv.can_talk(i): s.cmd = Gtk.Entry(placeholder_text=tr("Befehl, zum Beispiel: say Hallo")); s.cmd.connect("activate", lambda *_: s.send()); put(s.det, s.cmd)
        r = box(False, 8)
        if da and x.get("image"): r.pack_start(button("Auf neue Version bringen", lambda: s.renew(i), "gray"), False, False, 0)
        if da: r.pack_start(button("Server entfernen", lambda: s.remove(i), "gray"), False, False, 0)
        put(s.det, r, label("Für Freunde außerhalb von zu Hause muss am Router der Port geöffnet werden. Dann kann jeder im Internet den Server sehen.", "dim", "small", wrap=True, chars=86)); s.det.show_all(); s.m.set_visible_child_name("det"); s.old = None; s.paint()
    def tick(s):
        if not s.w.get_visible(): return False
        def done(r):
            if isinstance(r, tuple): s.on, s.ip = r; s.paint()
        bg(lambda: (srv.running(), my_ip()), done); return True
    def paint(s):
        word = lambda i: "WARTET …" if i in s.busy else "STOPPEN" if i in s.on else "STARTEN"
        def set_b(b, i): b.set_label(tr(word(i))); b.set_sensitive(i not in s.busy); c = b.get_style_context(); (c.add_class if i in s.on else c.remove_class)("gray")
        for i, l in s.cards.items():
            for b, d in l: set_b(b, i); d.set_text(tr("Läuft") if i in s.on else ""); d.set_visible(i in s.on)
        if s.page == "Übersicht" and not s.cur:
            on = "desk" in s.on; set_b(s.dgo, "desk"); on or "desk" in s.busy or s.dgo.set_label(tr("ANMACHEN")); on and "desk" not in s.busy and s.dgo.set_label(tr("AUSMACHEN")); s.dop.set_visible(on); s.dpin.set_visible(on); t = tr("Auf jedem Gerät im Browser öffnen:") + f"  http://{s.ip or 'localhost'}:8070\nPIN:  {srv.pin()}" if on else tr("Ein zweiter Desktop nur für deine Server. Du kommst von jedem Gerät im WLAN drauf: Windows, Linux, macOS, Android und iPhone."); s.ban.get_text() == t or s.ban.set_text(t)
        if s.cur:
            i = s.cur; x = srv.CAT[i]; on = i in s.on; set_b(s.b, i); a, u = srv.addr(i, s.ip); s.see.set_visible(on and bool(u)); pw = srv.ready(i) and (i == "file" or "{pw}" in json.dumps(x.get("env", {}))); rows = [("Zustand", tr("Läuft") if on else tr("Aus")), ("Adresse", a + ("   " + tr("(nur auf diesem PC)") if x.get("lokal") and a else "")), ("Name", x.get("user", "")), ("PIN" if i == "file" else "Passwort", srv.word(i) if pw else "")]; rows = [r for r in rows if r[1]]
            if rows != s.old:
                s.old = rows; [(s.info.remove(c), c.destroy()) for c in s.info.get_children()]
                for n, (k, v) in enumerate(rows): l = label(v, "h2"); l.set_selectable(True); s.info.attach(label(k, "dim"), 0, n, 1, 1); s.info.attach(l, 1, n, 1, 1)
                s.info.show_all()
            if s.cmd: s.cmd.set_sensitive(on)
            t = srv.log(i); b = s.log.get_buffer(); b.get_text(*b.get_bounds(), False) == t or (b.set_text(t), GLib.idle_add(lambda: s.ls.get_vadjustment().set_value(1e9) and False))
    def send(s):
        t, i = s.cmd.get_text(), s.cur; s.cmd.set_text(""); bg(lambda: srv.talk(i, t), lambda r: isinstance(r, str) and r and s.st.set_text(r))
    # ---- on and off
    def note(s, t, *a): GLib.idle_add(lambda: s.st.set_text(tr(t).format(*a) if a else tr(t)) and False)
    def fail(s, i, t): s.busy.pop(i, None); s.st.set_text(tr(str(t))); s.paint()
    def press(s, i):
        if i in s.busy: return
        x = srv.ALL[i]
        if i in s.on:
            s.busy[i] = 1; s.st.set_text("Der Server wird beendet und alles gespeichert …"); s.paint(); fw = [p for p in x["ports"]]; rest = [k for k in s.on if k != i and set(srv.ALL[k]["ports"]) & set(fw)]
            def off(): srv.stop(i); rest or not fw or subprocess.run(["pkexec", "--disable-internal-agent", EXTRA, "zu", i], capture_output=True, timeout=60); return srv.running()
            def done(r): s.on = r if isinstance(r, set) else s.on; s.fail(i, "Der Server ist aus.")
            bg(off, done); return
        if x.get("mc") and not srv.state().get("eula") and not os.path.exists(srv.folder("mc") + "/eula.txt"):
            if not ask(s.w, "Minecraft-Server", "Für den Server gelten die Regeln von Minecraft (EULA). Du findest sie auf minecraft.net/eula. Lies sie durch. Bist du einverstanden?", ok="JA, EINVERSTANDEN"): return
            srv.keep(eula=1)
        if x.get("frage") and not srv.ready(i) and not ask(s.w, x["name"], x["frage"], ok="JA, EINVERSTANDEN"): return
        s.busy[i] = 1; s.st.set_text("Wird vorbereitet …"); s.paint(); s.prep(i)
    def prep(s, i, had=None):
        def done(r):
            if isinstance(r, Exception): s.fail(i, r if isinstance(r, srv.Fehler) else tr("Das hat nicht geklappt: ") + str(r)[-120:]); return
            if r and r == had: s.fail(i, "Das hat nicht geklappt."); return
            if r: s.st.set_text("Java wird installiert …" if r.startswith("java") else "Der Baukasten für Server wird installiert. Das passiert nur einmal …"); allowed(s.w, ["pkexec", EXTRA, *r.split()], None, lambda q: s.prep(i, r) if getattr(q, "returncode", 1) == 0 else s.fail(i, last_line(q, "Das wurde nicht erlaubt."))); return
            s.st.set_text("Die Firewall wird geöffnet …"); more = [k for k in srv.state().get("da", []) if k in srv.ALL] if i == "desk" else [] # the server desktop opens the ports of all own servers, from far away nobody can answer the password question
            if not any(p[0] != "@" for k in [i, *more] for p in srv.ALL[k]["ports"]): s.start(i, True); return
            allowed(s.w, ["pkexec", EXTRA, "auf", *dict.fromkeys([i, *more])], None, lambda q: s.start(i, getattr(q, "returncode", 1) == 0))
        bg(lambda: srv.prepare(i, s.note), done)
    def start(s, i, fw):
        def done(r):
            e, on = r if isinstance(r, tuple) else (str(r), s.on); s.on = on; s.busy.pop(i, None); x = srv.ALL[i]; s.st.set_text(tr("Das hat nicht geklappt: ") + e if e else tr("Der Server läuft, aber nur auf diesem PC. Die Firewall wurde nicht geöffnet.") if not fw else tr("Der Server startet. Beim ersten Mal dauert das ein paar Minuten.") if x.get("gb") or x.get("mc") else tr("Der Server läuft."))
            if i == "desk" or e: s.paint()
            else: s.open(i)
        bg(lambda: (srv.launch(i), srv.running()), done)
    def renew(s, i):
        if i in s.busy: return
        was = i in s.on; s.busy[i] = 1; s.paint()
        def w():
            srv.pull(srv.CAT[i]["image"], s.note)
            if was: srv.stop(i); return srv.launch(i)
        bg(w, lambda r: s.fail(i, r if r else "Der Server hat jetzt die neue Version."))
    def remove(s, i):
        if i in s.busy or not ask(s.w, tr("{} entfernen?").format(srv.CAT[i]["name"]), "Das Programm wird gelöscht. Deine Welten und Dateien bleiben im Ordner TigerServer.", ok="Entfernen", red=True): return
        s.busy[i] = 1; s.paint(); bg(lambda: srv.remove(i), lambda r: (s.busy.pop(i, None), s.st.set_text("Der Server wurde entfernt."), s.show("Übersicht")))
