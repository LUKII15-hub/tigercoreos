#!/usr/bin/python3
"""Password window for administrator tasks (polkit agent)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from ui import *
gi.require_version("Polkit", "1.0"); gi.require_version("PolkitAgent", "1.0")
from gi.repository import Polkit, PolkitAgent, GObject
XML = """<node><interface name="org.freedesktop.PolicyKit1.AuthenticationAgent">
<method name="BeginAuthentication"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{ss}" direction="in"/><arg type="s" direction="in"/><arg type="a(sa{sv})" direction="in"/></method>
<method name="CancelAuthentication"><arg type="s" direction="in"/></method></interface></node>"""
PK, PATH = "org.freedesktop.PolicyKit1", "/org/tigercore/Agent"
class Agent:
    """speaks with polkit directly over D-Bus. The ready-made listener class loses a pointer when used from Python and crashed exactly when the password was right"""
    def __init__(s):
        s.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None); s.open = {}; s.bus.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], s.call, None, None)
        sid = Polkit.UnixSession.new_for_process_sync(os.getpid(), None).get_session_id(); s.sub = ("unix-session", {"session-id": GLib.Variant("s", sid)}); Gio.bus_watch_name_on_connection(s.bus, PK, Gio.BusNameWatcherFlags.AUTO_START, lambda c, n, o: s.register(o), lambda *_: setattr(s, "owner", None))
    def register(s, owner):
        s.owner = owner # also again after polkit was restarted
        try: s.bus.call_sync(PK, "/org/freedesktop/PolicyKit1/Authority", PK + ".Authority", "RegisterAuthenticationAgent", GLib.Variant("((sa{sv})ss)", (s.sub, os.environ.get("LANG", "de_DE.UTF-8"), PATH)), None, 0, 10000, None)
        except GLib.Error as e: print("register:", e.message, file=sys.stderr, flush=True); GLib.timeout_add_seconds(2, Gtk.main_quit)
    def call(s, bus, sender, path, iface, method, par, inv):
        if sender != s.owner: inv.return_dbus_error(PK + ".Error.Failed", "nur polkit"); return
        if method == "CancelAuthentication": s.open.get(par.unpack()[0], lambda *_: None)(False); inv.return_value(None); return
        action, msg, ico, details, cookie, idents = par.unpack(); ids = [Polkit.UnixUser.new(d["uid"]) for k, d in idents if k == "unix-user"]
        if not ids: inv.return_dbus_error(PK + ".Error.Failed", "niemand darf das"); return
        def done(ok): s.open.pop(cookie, None); inv.return_value(None) if ok else inv.return_dbus_error(PK + ".Error.Cancelled", "abgebrochen")
        s.ask(msg, cookie, ids, done)
    def ask(s, msg, cookie, idents, done):
        me = GLib.get_user_name(); ids = {i.get_name() if isinstance(i, Polkit.UnixUser) else i.to_string(): i for i in idents}; who = ids.get(me) or idents[0]; name = who.get_name() if isinstance(who, Polkit.UnixUser) else ""
        w = Gtk.Window(title=tr("Erlaubnis nötig")); w.set_resizable(False); w.set_keep_above(True); h = box(False, 26); h.set_border_width(24); w.add(h); b = box(True, 12); b.set_size_request(330, -1); h.pack_start(b, True, True, 0)
        b.pack_start(box(False, 14, icon("dialog-password", 48), box(True, 2, label("Darf TigerCoreOS das machen?", "h2", wrap=True, chars=28), label(msg, "dim", wrap=True, chars=34))), False, False, 0); b.pack_start(label(tr("Deine PIN oder dein Passwort, so wie beim Anmelden:") if name == me else tr("PIN oder Passwort von {}:").format(name), wrap=True, chars=40), False, False, 4)
        e = Gtk.Entry(visibility=False); e.set_icon_from_icon_name(1, "view-reveal-symbolic"); e.set_icon_tooltip_text(1, tr("Zeigen")); e.connect("icon-press", lambda *_: e.set_visibility(not e.get_visibility())); b.pack_start(e, False, False, 0); err = label("", "orange", wrap=True, chars=40); b.pack_start(err, False, False, 0); r = box(False, 10); b.pack_end(r, False, False, 0); st = {"done": False, "req": False, "text": None}
        def end(ok):
            if st["done"]: return
            st["done"] = True; w.destroy(); done(ok)
        def asked(*_): # the answer only counts after the question
            st["req"] = True
            if st["text"] is not None: t, st["text"] = st["text"], None; st["req"] = False; st["s"].response(t)
        def new():
            st["req"] = False; x = st["s"] = PolkitAgent.Session.new(who, cookie); x.connect("request", asked); x.connect("show-error", lambda _, t: err.set_text(t))
            def comp(_, ok):
                if ok: end(True)
                elif not st["done"]: err.set_text("Das stimmt nicht. Nimm dieselbe PIN oder dasselbe Passwort wie beim Anmelden."); wait(False); e.set_text(""); e.grab_focus(); new()
            x.connect("completed", comp); x.initiate()
        def wait(on): [x.set_sensitive(not on) for x in (e, yes, pad)]; yes.set_label("Prüfe …" if on else "Erlauben")
        def go_(*_):
            if not e.get_text(): err.set_text("Gib zuerst deine PIN oder dein Passwort ein."); e.grab_focus(); return
            if not yes.get_sensitive(): return
            wait(True); err.set_text(""); st["text"] = e.get_text(); st["req"] and asked()
        def key(k):
            if k == "<": e.set_text(e.get_text()[:-1])
            elif k == "ok": go_(); return
            else: e.set_text(e.get_text() + k)
            e.grab_focus_without_selecting(); e.set_position(-1)
        pad = Gtk.Grid(row_spacing=8, column_spacing=8, valign=Gtk.Align.CENTER); h.pack_start(pad, False, False, 0)
        for i, k in enumerate("1 2 3 4 5 6 7 8 9 < 0 ok".split()): q = button("" if k == "<" else "OK" if k == "ok" else k, lambda k=k: key(k), *(["key"] if k == "ok" else ["gray", "key"]), **({"icon": "edit-clear-symbolic"} if k == "<" else {})); q.set_size_request(58, 48); q.set_can_focus(False); pad.attach(q, i % 3, i // 3, 1, 1)
        yes = button("Erlauben", go_); e.connect("activate", go_); r.pack_start(yes, False, False, 0); r.pack_start(button("Abbrechen", lambda: (end(False), st["s"].cancel()), "gray"), False, False, 0); w.connect("delete-event", lambda *_: end(False)); s.open[cookie] = lambda *_: (end(False), st['s'].cancel()); km = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
        def caps(*_):
            if km.get_caps_lock_state(): err.set_text("Die Feststelltaste ist an. Alles wird GROSS geschrieben.")
            elif "Feststelltaste" in err.get_text(): err.set_text("")
        hid = km.connect("state-changed", caps); w.connect("destroy", lambda *_: km.disconnect(hid)); new(); w.show_all(); caps(); e.grab_focus()
if __name__ == "__main__":
    init("tiger-agent"); a = Agent(); Gtk.main()
