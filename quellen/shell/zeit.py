"""Settings page "Zeitmaschine": points to go back to. The work is done by tigercore-punkt as root."""
from apps import *
from ui import *
H = "/usr/libexec/tigercore-punkt"
def punkte(s, v):
    s.head(v, "Zeitmaschine", "Vor jedem Update merkt sich TigerCoreOS, wie alles war. Geht etwas kaputt, gehst du einfach zurück.")
    if os.path.exists("/run/initramfs/live"): v.pack_start(label("Das geht erst, wenn TigerCoreOS installiert ist.", "orange"), False, False, 0); return
    st = label("", "orange", wrap=True, chars=70)
    def do(*a, after=None):
        st.set_text("Einen Moment …")
        def done(r):
            ok = getattr(r, "returncode", 1) == 0; t = ((getattr(r, "stdout", "") or "").strip().splitlines() or ["Das wurde nicht erlaubt."])[-1]
            if ok and after: after(); return
            s.page == "punkte" and s.show("punkte"); say("Zeitmaschine", t)
        allowed(s.w, ["pkexec", H, *a], None, done)
    def back(p):
        if ask(s.w, "Zurück zu diesem Stand?", "Der PC startet neu und holt das System von damals zurück. Das dauert etwa eine Minute. Deine Dateien, Spiele, Apps aus dem Store und dein Passwort bleiben.", ok="ZURÜCK"): do("zurueck", p["id"], after=lambda: down("reboot"))
    def drop(p): ask(s.w, "Diesen Punkt löschen?", "Danach kannst du nicht mehr dorthin zurück.", ok="LÖSCHEN", red=True) and do("weg", p["id"])
    s.line(v, "Jetzt sichern", "Dauert etwa eine halbe Minute und braucht fast keinen Platz.", button("SICHERN", lambda: do("neu", "Von dir gesichert"))); v.pack_start(st, False, False, 0); s.sub(v, "Deine Sicherungspunkte")
    try: ps = json.load(open("/var/lib/tigercore/punkte.json"))
    except (OSError, ValueError): ps = []
    for p in ps:
        t = time.localtime(p["zeit"]); h = cls(box(False, 12, icon("document-revert", 32), box(True, 1, label(tr(p["text"]), "h2"), label(f"{date(t)}, {time.strftime('%H:%M', t)}   ·   Version {p['version']}", "dim", "small"))), "card"); r = box(False, 6, button("Zurück", lambda p=p: back(p)), button("", lambda p=p: drop(p), "gray", icon="user-trash-symbolic", size=16, tip="Löschen")); r.set_valign(3); h.pack_end(r, False, False, 0); v.pack_start(h, False, False, 0)
    if not ps: v.pack_start(label("Noch keiner da. Beim nächsten Update kommt der erste von allein.", "dim", wrap=True), False, False, 0)
    v.pack_start(label("Kommt der Desktop gar nicht mehr? Dann nimm beim Einschalten im Start-Menü „Zeitmaschine“. Es bleiben immer die letzten drei Punkte.", "dim", "small", wrap=True, chars=76), False, False, 0)
