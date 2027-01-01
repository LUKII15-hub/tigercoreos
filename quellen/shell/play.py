"""Settings pages "Gaming" and "Programmieren" and the question after the first start with the graphics card."""
import hashlib, shutil, urllib.request
from apps import *
from ui import *
import spiel
K = os.path.expanduser("~/.config/tigercore-3d"); NV = "/usr/libexec/tigercore-nvidia"; PRISM = "org.prismlauncher.PrismLauncher"; PACK = "https://api.modrinth.com/v2/project/fabulously-optimized/version?include_changelog=false&featured=true"
def touch(f): os.makedirs(os.path.dirname(f), exist_ok=True); open(f, "w").close()
def drop(*f): [os.path.exists(x) and os.unlink(x) for x in f]
class Ask3D:
    """like after changing the screen: without an answer everything goes back"""
    def __init__(s, a):
        s.n = 50; s.w = window("3D-Grafik", 480, 260); s.w.set_resizable(False); s.w.set_keep_above(True); v = box(True, 14); v.set_border_width(26); s.w.add(v); s.t = label("", "dim", x=.5, wrap=True, chars=46); s.t.set_justify(Gtk.Justification.CENTER); r = box(False, 10, button("Ja, sieht gut aus", s.yes), button("Nein, zurück", s.no, "gray")); r.set_halign(3)
        v.pack_start(icon("video-display", 56), False, False, 0); v.pack_start(label("Siehst du alles richtig?", "h1", x=.5), False, False, 0); v.pack_start(s.t, False, False, 0); v.pack_end(r, False, False, 0); s.w.show_all(); s.tick(); GLib.timeout_add_seconds(1, s.tick)
    def tick(s):
        s.n -= 1; s.t.set_text(tr("Deine Grafikkarte malt jetzt das Bild. Ohne Antwort geht es in {} Sekunden zurück.").format(s.n))
        if s.n <= 0: s.no(); return False
        return True
    def yes(s): touch(K + "-ok"); go(["flatpak", "--user", "update", "-y"]); s.w.destroy() # apps get the matching graphics part
    def no(s): touch(K + "-aus"); WM().send("quit"); s.w.destroy()
def nv():
    try: return json.load(open("/var/lib/tigercore/grafik.json"))
    except (OSError, ValueError): return {}
def stream(args, line, done):
    """runs something long; every line goes to the window"""
    def w():
        p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, errors="replace"); last = ""
        for l in p.stdout:
            l = l.strip()
            if l.startswith("# "): GLib.idle_add(lambda l=l: line(l[2:] + " …") and False)
            elif l: last = l
        return p.wait(), last
    bg(w, lambda r: done(*(r if isinstance(r, tuple) else (1, str(r)))))
def minecraft(note):
    """Prism Launcher with the modpack Fabulously Optimized (Sodium and friends) in its newest finished version"""
    if PRISM not in run("flatpak", "list", "--app", "--columns=application").split():
        note("Der Prism Launcher wird geholt …"); subprocess.run(["flatpak", "--user", "remote-add", "--if-not-exists", "flathub", HUB], capture_output=True, timeout=90)
        if subprocess.run(["flatpak", "--user", "install", "-y", "flathub", PRISM], capture_output=True).returncode: raise RuntimeError("Der Launcher ließ sich nicht holen. Prüfe das Internet.")
    note("Das schnellste Minecraft wird gesucht …"); v = json.load(urllib.request.urlopen(urllib.request.Request(PACK, headers={"User-Agent": "LUKII15-hub/tigercoreos"}), timeout=40)); v = sorted((x for x in v if x["version_type"] == "release"), key=lambda x: x["date_published"])[-1]; f = next(x for x in v["files"] if x["primary"])
    if not f["url"].startswith("https://cdn.modrinth.com/"): raise RuntimeError("Das Paket kommt von einer fremden Seite.")
    go(["flatpak", "run", PRISM, "--import", f["url"]]); return v["game_versions"][-1]
def gaming(s, v):
    s.head(v, "Gaming", "Alles, was Spiele schneller macht."); d = nv(); drv = os.path.exists("/proc/driver/nvidia/version"); st = label("", "orange", wrap=True, chars=70); turbo = os.environ.get("TIGER_TURBO"); card = d.get("karte") or re.sub(r".*: ", "", next((l for l in run("lspci").splitlines() if "VGA" in l or "3D" in l), "?"))
    def refresh(): s.page == "gaming" and s.show("gaming")
    def nvgo(on):
        q = ("Der Treiber kommt direkt von NVIDIA. Das dauert etwa 5 bis 15 Minuten. Danach startest du den PC neu. Falls das Bild einmal schwarz bleibt: Im Start-Menü „einfache Grafik“ nehmen.", "EINBAUEN") if on else ("Danach läuft wieder der einfache Treiber. Spiele sind dann langsam.", "ENTFERNEN")
        if not ask(s.w, "NVIDIA-Treiber", q[0], ok=q[1], red=not on): return
        b.set_sensitive(False); st.set_text("Wird vorbereitet …"); drop(K + "-aus", K + "-ok")
        def done(c, t): say("NVIDIA-Treiber", t or "Das wurde nicht erlaubt."); refresh()
        stream(["pkexec", NV, "an" if on else "aus"], st.set_text, done)
    ok = bool(turbo); why = "Deine Grafikkarte malt die Spiele. So soll es sein!" if ok else "Der Treiber ist eingebaut. Starte den PC neu, dann geht es los." if d.get("an") and not drv else "Spiele malt gerade der Prozessor. Das ist sehr langsam, in Minecraft oft nur 5 bis 20 FPS. Klick unten auf Einbauen und starte danach neu." if d.get("passt") or spiel.nvidia_asleep() else "Spiele malt gerade der Prozessor. Das ist langsam. Schalte unten „Grafikkarte benutzen“ ein und melde dich neu an."
    v.pack_start(cls(box(False, 14, icon("emblem-default" if ok else "dialog-warning", 40), box(True, 2, label("Volle Kraft" if ok else "Deine Grafikkarte schläft", "h2"), label(why, "dim", "small", wrap=True, chars=60))), "card"), False, False, 0)
    if turbo == "nvidia":
        def packs(r):
            if isinstance(r, Exception) or not r or s.page != "gaming": return
            def get(): gb.set_sensitive(False); st.set_text("Wird geladen …"); bg(spiel.gl_get, lambda r: (say("Gaming", "Fertig. Starte das Spiel neu." if r is True else "Das Laden hat nicht geklappt. Prüfe das Internet."), refresh()))
            gb = button("HOLEN", get); s.line(v, "Grafik für Apps aus dem Store fehlt", "Ohne dieses Teil laufen Spiele aus dem App-Store weiter langsam.", gb); v.show_all()
        bg(spiel.gl_packs, packs)
    b = button("Entfernen" if d.get("an") else "EINBAUEN", lambda: nvgo(not d.get("an")), *(["gray"] if d.get("an") else [])); what = "NVIDIA-Treiber läuft. Volle Kraft!" if drv else "Eingebaut. Starte den PC neu, dann läuft er." if d.get("an") else "Gerade läuft nur ein langsamer Ersatz-Treiber. Der echte macht Spiele viel schneller." if d.get("passt") else "Der Treiber ist im System schon drin."
    if d.get("passt") or d.get("an"): s.line(v, card, what, b)
    else: s.line(v, card, what, label(""))
    v.pack_start(st, False, False, 0)
    if d.get("secure") and not drv: v.pack_start(label("Secure Boot ist an. Schalte es im BIOS aus, sonst darf der Treiber nicht starten.", "orange", wrap=True, chars=70), False, False, 0)
    def three(on):
        if on: drop(K + "-aus", K + "-ok"); touch(K)
        else: drop(K); touch(K + "-aus")
        say("3D-Grafik", "Gilt, wenn du dich ab- und wieder anmeldest.")
    s.switch(v, "Grafikkarte benutzen", "Bild und Spiele kommen von der Grafikkarte. Klappt es nicht, schaltet es von allein zurück.", bool(turbo), three)
    s.sub(v, "Game-Modus"); s.sw(v, "Game-Modus von allein", "Beim Spielen: voller Takt, keine Nachrichten, kein Nachtlicht. Danach ist alles wie vorher.", "gamemodus"); s.sw(v, "FPS und Temperatur zeigen", "Oben links im Spiel. Schnell an und aus: Tiger + G. Gezählt wird, was der Bildschirm zeigt.", "fpshud", "0")
    p = run("tiger-tempo", "get"); s.switch(v, "Voller Prozessor", "Immer schnellster Takt. Braucht etwas mehr Strom.", p == "performance", lambda on: go(["tiger-tempo", "set", "performance" if on else "balanced"]))
    def mc():
        m.set_sensitive(False); st.set_text("Einen Moment …")
        def done(r): m.set_sensitive(True); st.set_text(tr("Das hat nicht geklappt: ") + str(r) if isinstance(r, Exception) else tr("Der Launcher fragt jetzt, ob er Minecraft {} dazunehmen soll. Klick auf OK.").format(r))
        bg(lambda: minecraft(lambda t: GLib.idle_add(lambda: st.set_text(t) and False)), done)
    m = button("EINRICHTEN", mc); s.line(v, "Schnelles Minecraft", "Mit Sodium und anderen Mods für mehr FPS. Dein Minecraft-Konto brauchst du trotzdem.", m)
    def tune(f, t): n = f(); say("Minecraft", tr(t).format(n) if n else "Nichts geändert. Starte Minecraft einmal, dann gibt es die Einstellungen.")
    s.line(v, "Minecraft und LabyMod schnell einstellen", "Weniger Sichtweite, VSync aus, schnelle Grafik. Mach Minecraft vorher zu.", box(False, 6, button("SCHNELL", lambda: tune(spiel.mc_fast, "Fertig, {} Mal eingestellt. Viel Spaß!")), button("Zurück", lambda: tune(spiel.mc_back, "Wieder wie vorher ({} Mal)."), "gray")))
    s.sub(v, "So holst du die meisten FPS")
    for t in ("Sichtweite auf 6 bis 8 Chunks stellen. Das bringt am meisten.", "VSync aus und „Max. Bildrate“ auf Unbegrenzt.", "Vollbild mit F11, andere Programme zu.", "Wichtig: Mehr Bilder, als dein Bildschirm pro Sekunde zeigt, kann man nicht sehen. 144 ruckelfreie sind besser als 1000 mit Aussetzern."): v.pack_start(label("•  " + tr(t), "dim", wrap=True, chars=76), False, False, 0)
    s.line(v, "Mehr Spiele", "Steam, Sober, Heroic und viele andere", button("App-Store", lambda: go("tiger-store"), "gray"))
CODE = (("python", "Python", "Der beste Anfang", "python3-idle", "text-x-python"), ("c", "C und C++", "Schnelle Programme und Spiele", "/usr/bin/g++", "text-x-c++src"), ("java", "Java", "Auch für Minecraft-Plugins", "/usr/bin/javac", "text-x-java"), ("node", "JavaScript", "Node.js für Webseiten und Bots", "/usr/bin/node", "text-x-javascript"), ("git", "Git", "Code speichern und auf GitHub laden", "/usr/bin/git", "git-gui"), ("rust", "Rust", "Modern und sicher", "/usr/bin/cargo", "text-rust"), ("go", "Go", "Einfach und schnell", "/usr/bin/go", "text-x-go"), ("dotnet", "C#", "Für Unity und Programme", "/usr/bin/dotnet", "text-x-csharp"), ("php", "PHP", "Für Webseiten", "/usr/bin/php", "application-x-php"), ("lua", "Lua", "Für Roblox-Übungen und Spiele", "/usr/bin/lua", "text-x-lua"))
def has(x): return os.path.exists(x) if x[0] == "/" else subprocess.run(["rpm", "-q", x], capture_output=True).returncode == 0
NEW = {"python": ("main.py", 'name = input("Wie heißt du? ")\nprint(f"Hallo {name}!")\n\nfor i in range(1, 6):\n    print(i, "mal", i, "ist", i * i)\n', "python3 main.py"), "c": ("main.cpp", '#include <iostream>\nusing namespace std;\n\nint main() {\n    string name;\n    cout << "Wie heißt du? ";\n    getline(cin, name);\n    cout << "Hallo " << name << "!" << endl;\n}\n', "g++ -O2 main.cpp -o main && ./main"), "java": ("Main.java", 'import java.util.Scanner;\n\npublic class Main {\n    public static void main(String[] args) {\n        System.out.print("Wie heißt du? ");\n        String name = new Scanner(System.in).nextLine();\n        System.out.println("Hallo " + name + "!");\n    }\n}\n', "java Main.java"), "node": ("main.js", 'const http = require("http");\n\nhttp.createServer((frage, antwort) => {\n  antwort.setHeader("Content-Type", "text/html; charset=utf-8");\n  antwort.end("<h1>Hallo von meinem eigenen Server!</h1>");\n}).listen(3005, "127.0.0.1", () => console.log("Öffne http://localhost:3005"));\n', "node main.js"), "web": ("index.html", '<!doctype html>\n<html lang="de">\n<meta charset="utf-8">\n<title>Mein Projekt</title>\n<style>\n  body { font-family: sans-serif; text-align: center; padding: 60px; }\n  button { font-size: 24px; padding: 14px 30px; }\n</style>\n<h1>Klick-Spiel</h1>\n<button onclick="punkte++; zahl.textContent = punkte">Klick mich!</button>\n<h2 id="zahl">0</h2>\n<script>let punkte = 0; const zahl = document.getElementById("zahl")</script>\n</html>\n', "xdg-open index.html")}
def coding(s, v):
    s.head(v, "Programmieren", "Ein Klick, und die Sprache ist da."); st = label("", "orange", wrap=True, chars=70); v.pack_start(st, False, False, 0); g = Gtk.FlowBox(max_children_per_line=2, min_children_per_line=2, homogeneous=True, selection_mode=0, row_spacing=8, column_spacing=8); v.pack_start(g, False, False, 0)
    def get(k, n, b):
        b.set_sensitive(False); st.set_text(tr("{} wird eingebaut …").format(n))
        def done(r): ok = getattr(r, "returncode", 1) == 0; st.set_text(tr("{} ist fertig!").format(n) if ok else ((getattr(r, "stdout", "") or "").strip().splitlines() or ["Das wurde nicht erlaubt."])[-1]); b.set_label("DA" if ok else "HOLEN"); b.set_sensitive(not ok)
        allowed(s.w, ["pkexec", "/usr/libexec/tigercore-extra", "code", k], None, done)
    for k, n, t, x, i in CODE:
        on = has(x); b = button("Da" if on else "HOLEN", lambda: 0, *(["gray"] if on else [])); b.set_valign(3); b.set_sensitive(not on); b.connect("clicked", lambda w, k=k, n=n: get(k, n, w)); h = cls(box(False, 12, icon(i, 34), box(True, 1, label(n, "h2"), label(t, "dim", "small", wrap=True, chars=20))), "card"); h.pack_end(b, False, False, 0); g.add(h)
    s.sub(v, "Neues Projekt"); c = Gtk.ComboBoxText(); [c.append(k, n) for k, n in (("python", "Python"), ("web", tr("Webseite")), ("c", "C++"), ("java", "Java"), ("node", "JavaScript"))]; c.set_active(0); e = Gtk.Entry(placeholder_text=tr("Name, zum Beispiel: mein-spiel"))
    def make(*_):
        n = re.sub(r"[^\w .-]", "", e.get_text()).strip(" ."); k = c.get_active_id(); d = os.path.expanduser("~/Projekte/" + n)
        if not n: st.set_text("Gib dem Projekt einen Namen."); return
        if os.path.exists(d): st.set_text("Dieses Projekt gibt es schon."); return
        f, t, cmd = NEW[k]; os.makedirs(d); open(f"{d}/{f}", "w").write(t); open(d + "/Starten.sh", "w").write(f"#!/bin/bash\ncd \"$(dirname \"$0\")\"\n{cmd}\n"); os.chmod(d + "/Starten.sh", 0o755); st.set_text(tr("Fertig! Es liegt in Projekte. Starten im Terminal: {}").format(cmd)); e.set_text(""); code = next((x for x in ("com.visualstudio.code", "com.vscodium.codium") if os.path.isdir(os.path.expanduser("~/.local/share/flatpak/app/" + x))), None)
        go(["flatpak", "run", code, d]) if code else (go(["tiger-files", d]), go(["tiger-editor", f"{d}/{f}"]))
    e.connect("activate", make); r = box(False, 8, c); r.pack_start(e, True, True, 0); r.pack_start(button("Anlegen", make), False, False, 0); v.pack_start(r, False, False, 0); s.line(v, "Programme dafür", "VS Code, PyCharm, Godot, Unity und mehr", button("App-Store", lambda: go("tiger-store"), "gray"))
