#!/usr/bin/python3
"""Password window for administrator tasks (polkit agent)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from ui import *
gi.require_version("Polkit", "1.0"); gi.require_version("PolkitAgent", "1.0")
from gi.repository import Polkit, PolkitAgent, GObject
class Agent(PolkitAgent.Listener):
    def do_initiate_authentication(s, action, msg, ico, details, cookie, idents, cancel, cb, data=None):
        t = Gio.Task.new(s, cancel, cb, data); s.ask(msg, cookie, idents, t, cancel)
    def do_initiate_authentication_finish(s, res): return res.propagate_boolean()
    def ask(s, msg, cookie, idents, task, cancel):
        me = GLib.get_user_name(); ids = {i.get_name() if isinstance(i, Polkit.UnixUser) else i.to_string(): i for i in idents}; who = ids.get(me) or idents[0]; name = who.get_name() if isinstance(who, Polkit.UnixUser) else ""
        w = Gtk.Window(title=tr("Erlaubnis nötig")); w.set_resizable(False); w.set_keep_above(True); b = box(True, 12); b.set_border_width(24); w.add(b); b.pack_start(box(False, 14, icon("dialog-password", 48), box(True, 2, label("Darf TigerCoreOS das machen?", "h2"), label(msg, "dim", wrap=True))), False, False, 0); b.pack_start(label("Passwort von " + name), False, False, 0); e = Gtk.Entry(visibility=False); b.pack_start(e, False, False, 0); err = label("", "orange"); b.pack_start(err, False, False, 0); r = box(False, 10); b.pack_start(r, False, False, 0); st = {"done": False}
        def end(ok):
            if st["done"]: return
            st["done"] = True; w.destroy(); task.return_boolean(ok) if ok else task.return_error(GLib.Error("abgebrochen", "polkit-error-quark", 1))
        def new():
            x = st["s"] = PolkitAgent.Session.new(who, cookie); x.connect("request", lambda *_: st.update(req=True)); x.connect("show-error", lambda _, t: err.set_text(t))
            def comp(_, ok):
                if ok: end(True)
                elif not st["done"]: err.set_text("Das Passwort stimmt nicht."); e.set_text(""); e.set_sensitive(True); e.grab_focus(); new()
            x.connect("completed", comp); x.initiate()
        def go_(*_): e.set_sensitive(False); err.set_text(""); st["s"].response(e.get_text())
        e.connect("activate", go_); r.pack_start(button("Erlauben", go_), False, False, 0); r.pack_start(button("Abbrechen", lambda: (end(False), st["s"].cancel()), "gray"), False, False, 0); w.connect("delete-event", lambda *_: end(False)); cancel and cancel.connect(lambda *_: end(False)); new(); w.show_all(); e.grab_focus()
if __name__ == "__main__":
    init("tiger-agent"); a = Agent(); a.register(PolkitAgent.RegisterFlags.NONE, Polkit.UnixSession.new_for_process_sync(os.getpid(), None), "/org/tigercore/Agent", None); Gtk.main()
