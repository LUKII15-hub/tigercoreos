"""Remote control of other PCs and Tiger-Server."""
import concurrent.futures, glob, hashlib, secrets, shutil, threading, time, urllib.request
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
HOME = os.path.expanduser("~/TigerServer"); META = os.environ.get("TIGER_MC_URL", "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")
KIND = {"mc": ("Minecraft-Server", "Spielt zusammen auf eurer eigenen Welt (Java Edition).", "applications-games", 25565, "minecraft"), "web": ("Webseite", "Zeigt deine eigene Webseite im Heimnetz.", "applications-internet", 8080, "webseite"), "file": ("Dateien teilen", "Dateien vom Handy oder anderen PC holen und schicken, mit PIN.", "folder-publicshare", 8090, "geteilt")}
SITE = """<!doctype html>\n<html lang="de">\n<meta charset="utf-8">\n<title>Meine Webseite</title>\n<style>\n  body { background: #17100c; color: #ffeede; font-family: sans-serif; text-align: center; padding: 60px; }\n  h1 { color: #ff8a2a; font-size: 48px; }\n</style>\n<h1>Hallo!</h1>\n<p>Das ist meine eigene Webseite. Sie läuft auf TigerCoreOS.</p>\n<p>Ändere die Datei index.html, dann ändert sich auch diese Seite.</p>\n</html>\n"""
class Server:
    """servers as services of the user: they keep running when the window is closed and stop when he logs out"""
    def __init__(s, a):
        s.w = window("Tiger-Server", 760, 700); v = box(True, 12); v.set_border_width(24); s.w.add(scroll(v)); s.c = {}; s.ip = my_ip(); put(v, head("tiger-server", "Tiger-Server", "Such dir aus, was dein PC für euch sein soll. Alles läuft nur in eurem Netz zu Hause.")); s.st = label("", "orange", wrap=True, chars=72)
        for k, (n, d, i, p, f) in KIND.items():
            b = button("STARTEN", lambda k=k: s.press(k)); t = label(d, "dim", "small", wrap=True, chars=52); o = box(False, 8); z = box(True, 10, box(False, 14, icon(i, 44), box(True, 1, label(n, "h2"), t))); z.get_children()[0].pack_end(b, False, False, 0); b.set_valign(3); put(z, o); put(v, cls(z, "card")); s.c[k] = (b, t, o)
            put(o, button("Ordner öffnen", lambda f=f: (os.makedirs(f"{HOME}/{f}", exist_ok=True), go(["tiger-files", f"{HOME}/{f}"])), "gray"))
            if k == "web": put(o, button("Ansehen", lambda: go(["xdg-open", "http://localhost:8080"]), "gray"))
            if k == "file": put(o, button("Neue PIN", lambda: (conf_set("serverpin", ""), s.pin(), s.stop("file") if s.on("file") else s.look()), "gray"))
            if k == "mc":
                m = int(open("/proc/meminfo").readline().split()[1]) // 2**20; s.ram = Gtk.ComboBoxText(); [s.ram.append(str(x), f"{x} GB RAM") for x in (2, 3, 4, 6, 8, 12) if x <= max(2, m * 2 // 3)]; s.ram.set_active_id(conf("mcram", "4")) or s.ram.set_active(0); s.ram.connect("changed", lambda w: conf_set("mcram", w.get_active_id())); s.cmd = Gtk.Entry(placeholder_text=tr("Befehl, zum Beispiel: say Hallo")); s.cmd.connect("activate", lambda *_: s.send()); put(o, s.ram); o.pack_start(s.cmd, True, True, 0)
        put(v, s.st); s.log = Gtk.TextView(editable=False, monospace=True, cursor_visible=False, left_margin=12, top_margin=8, wrap_mode=2); s.ls = scroll(s.log); s.ls.set_size_request(-1, 170); x = Gtk.Expander(label=tr("Was der Minecraft-Server sagt")); x.add(s.ls); s.x = x; put(v, x, label("Für Freunde außerhalb von zu Hause müsste man am Router etwas öffnen. Mach das nur mit deinen Eltern.", "dim", "small", wrap=True, chars=86)); s.w.show_all(); s.busy = None; s.look(); GLib.timeout_add(2000, s.look)
    def on(s, k): return run("systemctl", "--user", "is-active", f"tiger-server-{k}") in ("active", "activating", "deactivating")
    def pin(s):
        p = conf("serverpin")
        if not p: p = f"{secrets.randbelow(900000) + 100000}"; conf_set("serverpin", p)
        return p
    def look(s):
        if not s.w.get_visible(): return False
        s.ip = my_ip() or s.ip
        for k, (b, t, o) in s.c.items():
            on = s.on(k); b.set_label("WARTET …" if s.busy == k else "STOPPEN" if on else "STARTEN"); b.set_sensitive(s.busy != k); c = b.get_style_context(); (c.add_class if on else c.remove_class)("gray"); a = s.ip or "localhost"; t.set_text(tr("Läuft! Adresse: ") + {"mc": a, "web": f"http://{a}:8080", "file": f"http://{a}:8090   Name: tiger   PIN: " + (s.pin() if k == "file" else "")}[k] if on else KIND[k][1]); t.set_selectable(on)
            if k == "mc": s.cmd.set_sensitive(on)
        if s.x.get_expanded():
            try:
                with open(f"{HOME}/minecraft/logs/latest.log", errors="replace") as f: x = f.read()[-6000:]
            except OSError: x = ""
            b = s.log.get_buffer(); b.get_text(*b.get_bounds(), False) == x or (b.set_text(x), GLib.idle_add(lambda: s.ls.get_vadjustment().set_value(1e9) and False))
        return True
    def send(s):
        t = s.cmd.get_text().strip().lstrip("/"); s.cmd.set_text("")
        if not t: return
        try: f = os.open(f"{HOME}/minecraft/.befehl", os.O_WRONLY | os.O_NONBLOCK); os.write(f, (t + "\n").encode()); os.close(f); s.x.set_expanded(True)
        except OSError: s.st.set_text("Der Server ist noch nicht bereit.")
    def press(s, k):
        if s.busy: return
        if s.on(k): s.stop(k); return
        if k == "mc" and not os.path.exists(f"{HOME}/minecraft/eula.txt") and not ask(s.w, "Minecraft-Server", "Für den Server gelten die Regeln von Minecraft (EULA). Du findest sie auf minecraft.net/eula. Lies sie mit deinen Eltern. Seid ihr einverstanden?", ok="JA, WIR SIND EINVERSTANDEN"): return
        s.busy = k; s.st.set_text("Wird vorbereitet …"); s.look(); bg(lambda: s.prepare(k), lambda r: s.ready(k, r))
    def note(s, t): GLib.idle_add(lambda: s.st.set_text(t) and False)
    def prepare(s, k):
        """runs beside the window; returns what still has to be installed (java version) or None"""
        d = f"{HOME}/{KIND[k][4]}"; os.makedirs(d, exist_ok=True)
        if port_open("127.0.0.1", KIND[k][3], .5): raise RuntimeError("Ein anderes Programm benutzt diesen Platz schon.")
        if k == "web" and not os.listdir(d): open(d + "/index.html", "w").write(SITE)
        if k != "mc": return None
        get = lambda u, t=30: urllib.request.urlopen(u, timeout=t); jar = d + "/server.jar"; inf = d + "/.version.json"
        try:
            m = json.load(get(META)); old = json.load(open(inf)) if os.path.exists(inf) and os.path.exists(jar) else {}; v = old.get("id") or m["latest"]["release"] # a world stays with its version
            if not old:
                j = json.load(get(next(x["url"] for x in m["versions"] if x["id"] == v))); q = j["downloads"]["server"]; h = hashlib.sha1(); n = 0
                with get(q["url"], 60) as r, open(jar + ".teil", "wb") as f:
                    while True:
                        b = r.read(1 << 18)
                        if not b: break
                        f.write(b); h.update(b); n += len(b); s.note(tr("Minecraft {} wird geladen: ").format(v) + f"{n * 100 // max(1, q['size'])} %")
                if h.hexdigest() != q["sha1"]: os.unlink(jar + ".teil"); raise RuntimeError("Der Download war kaputt. Versuch es noch einmal.")
                os.replace(jar + ".teil", jar); old = {"id": v, "java": j.get("javaVersion", {}).get("majorVersion", 21)}; json.dump(old, open(inf, "w"))
        except (OSError, KeyError, ValueError, StopIteration) as e:
            if not (os.path.exists(inf) and os.path.exists(jar)): raise RuntimeError("Minecraft ließ sich nicht laden. Prüfe das Internet.") from e
            old = json.load(open(inf))
        open(d + "/eula.txt", "w").write("eula=true\n"); p = d + "/server.properties"
        if not os.path.exists(p): open(p, "w").write("motd=TigerCoreOS Server\nmax-players=10\nonline-mode=true\nserver-port=25565\nenable-rcon=false\nenable-query=false\n")
        return None if s.java(old["java"]) else old["java"]
    def java(s, n):
        for f in sorted(glob.glob("/usr/lib/jvm/*/bin/java")):
            m = re.search(r"-(\d+)", f.split("/")[4])
            if m and int(m[1]) >= int(n): return f
    def ready(s, k, r):
        if isinstance(r, Exception): s.busy = None; s.st.set_text(str(r)); s.look(); return
        if r: s.st.set_text("Java wird installiert …"); allowed(s.w, ["pkexec", EXTRA, "java", str(25 if int(r) > 21 else r)], None, lambda x: s.ready(k, None if s.java(r) else RuntimeError(last_line(x, "Das wurde nicht erlaubt.")))); return
        s.st.set_text("Die Firewall wird geöffnet …"); allowed(s.w, ["pkexec", EXTRA, "auf", str(KIND[k][3])], None, lambda x: s.launch(k, getattr(x, "returncode", 1) == 0))
    def launch(s, k, fw):
        d = f"{HOME}/{KIND[k][4]}"; u = f"tiger-server-{k}"; run("systemctl", "--user", "reset-failed", u); c = ["systemd-run", "--user", "--quiet", "--collect", "--unit=" + u, "-p", "TimeoutStopSec=90", "-p", "KillMode=mixed", "-p", "NoNewPrivileges=yes"]
        if k == "mc": c += ["/usr/libexec/tigercore-mc", d, s.ram.get_active_id() or "2", s.java(json.load(open(d + "/.version.json"))["java"])]
        else: c += ["--setenv=TIGER_PIN=" + (s.pin() if k == "file" else ""), "/usr/libexec/tigercore-web", "webseite" if k == "web" else "dateien", d, str(KIND[k][3])]
        r = subprocess.run(c, capture_output=True, text=True); s.busy = None; s.st.set_text("Das hat nicht geklappt: " + r.stderr.strip()[-120:] if r.returncode else ("Der Server startet. Beim ersten Mal baut Minecraft die Welt, das dauert ein paar Minuten." if k == "mc" else "Der Server läuft.") if fw else "Der Server läuft, aber nur auf diesem PC. Die Firewall wurde nicht geöffnet."); k == "mc" and s.x.set_expanded(True); s.look()
    def stop(s, k):
        s.busy = k; s.st.set_text("Der Server wird beendet und alles gespeichert …"); s.look()
        def done(r): s.busy = None; s.st.set_text("Der Server ist aus."); s.look()
        bg(lambda: (subprocess.run(["systemctl", "--user", "stop", f"tiger-server-{k}"], capture_output=True, timeout=120), subprocess.run(["pkexec", "--disable-internal-agent", EXTRA, "zu", str(KIND[k][3])], capture_output=True, timeout=60)), done)
