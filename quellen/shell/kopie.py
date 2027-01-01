"""popup of the shell: what was copied lately, and emojis. Everything stays in the memory and is gone after logging out."""
from ui import *
LAST = 20; EMO = {"Gesichter": "😀😃😄😁😆😅😂🤣😊😇🙂🙃😉😍🥰😘😋😛😜🤪🤓😎🥳😏😒😞😔😢😭😤😠😡🤯😳🥺😱😨😴🤔🤫🤭🙄😬🤐🥴🤢🤠😈👻💀👽🤖💩", "Hände und Herzen": "👍👎👌✌️🤞🤟🤘👊✊👏🙌🙏💪👋🤝👀❤️🧡💛💚💙💜🖤🤍💔💕💯", "Tiere und Natur": "🐯🐅🐱🐶🦊🐻🐼🐸🐵🦁🐰🐹🐷🐔🦄🐝🦋🐢🐙🦈🌈☀️🌙⭐🔥⚡❄️🌊🌸🌲", "Essen": "🍕🍔🍟🌭🍿🍩🍪🎂🍫🍓🍉🍎🍌🥨🥞🍝🍣🧃☕", "Dinge": "🎮🕹️🎧🎵🎬📷💻⌨️🖱️📱🔋💡🚀✈️🚗⚽🏀🏆🥇🎉🎁🔔🔒🔑✅❌❓❗➡️⬅️⬆️⬇️💬"}
def parts(t):
    """single emojis; the sign that colours them belongs to the one before"""
    r = []
    for c in t:
        if c == "\ufe0f" and r: r[-1] += c
        else: r.append(c)
    return r
class Clips:
    def __init__(s, sh):
        s.sh = sh; s.l = []; s.tab = "k"; s.w = shell_window("tiger:quick"); s.v = cls(box(True, 12), "pop"); s.v.set_size_request(430, 520); s.w.add(s.v); s.w.connect("key-press-event", lambda w, e: sh.hide() or True if e.keyval == Gdk.KEY_Escape else False)
    def take(s):
        """the window manager has put the copied text down"""
        p = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "tiger-kopie")
        try: t = open(p, encoding="utf-8", errors="replace").read(); os.unlink(p)
        except OSError: return
        if conf("clips", "1") != "1" or not t.strip(): return
        t in s.l and s.l.remove(t); s.l.insert(0, t); del s.l[LAST:]; s.sh.open is s and s.tab == "k" and s.open()
    def put(s, t): Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(t, -1); s.sh.hide()
    def show(s, t): s.tab = t; s.open()
    def open(s):
        for c in s.v.get_children(): s.v.remove(c); c.destroy()
        h = box(False, 8)
        for k, n in (("k", "Kopiert"), ("e", "Emojis")): h.pack_start(button(n, lambda k=k: s.show(k), *([] if k == s.tab else ["gray"])), True, True, 0)
        s.v.pack_start(h, False, False, 0); b = box(True, 6)
        if s.tab == "e":
            for n, t in EMO.items():
                b.pack_start(label(n, "dim", "small"), False, False, 2); g = Gtk.FlowBox(max_children_per_line=9, min_children_per_line=9, homogeneous=True, selection_mode=0); b.pack_start(g, False, False, 0)
                for x in parts(t): e = cls(Gtk.Button(), "flat"); l = Gtk.Label(); l.set_markup(f'<span size="x-large">{x}</span>'); e.add(l); e.connect("clicked", lambda *_, x=x: s.put(x)); g.add(e)
        elif not s.l: b.pack_start(label("Noch nichts kopiert." if conf("clips", "1") == "1" else "Das Merken ist aus. Einstellungen, Tastatur.", "dim", wrap=True, chars=40), False, False, 10)
        for t in s.l if s.tab == "k" else []:
            q = [x.strip() for x in t.strip().splitlines() if x.strip()]; l = Gtk.Label(label="\n".join(q[:3]), xalign=0); l.set_ellipsize(Pango.EllipsizeMode.END); l.set_max_width_chars(46); e = cls(Gtk.Button(), "flat"); e.add(l); e.connect("clicked", lambda *_, t=t: s.put(t)); b.pack_start(cls(box(True, 0, e), "card"), False, False, 0)
        s.v.pack_start(scroll(b), True, True, 0); f = box(False, 8, label("Anklicken, dann mit Strg + V einfügen", "dim", "small")); s.tab == "k" and s.l and f.pack_end(button("Alles vergessen", lambda: (s.l.clear(), s.open()), "gray"), False, False, 0); s.v.pack_start(f, False, False, 0); s.w.show_all()
