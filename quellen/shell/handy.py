"""Connect the phone: a small page in the home network, opened with a QR code. Photos, files and text go both ways.
The address holds a long random word and is only valid as long as the window is open; received files go to Downloads/Handy and are never opened by themselves."""
import ctypes, http.server, ipaddress, secrets, threading, urllib.parse
from apps import *
from ui import *
from netz import my_ip, head, put, last_line, EXTRA
PORT = 8073; BIG = 8 * 2**30
PAGE = """<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TigerCoreOS</title><style>
*{box-sizing:border-box;margin:0}body{background:#161311;color:#f6eee8;font:17px/1.45 system-ui,sans-serif;padding:22px 18px 40px;max-width:560px;margin:auto}h1{font-size:26px;margin-bottom:2px}p{color:#b9ada5}.k{background:#231e1b;border-radius:18px;padding:18px;margin-top:16px}h2{font-size:18px;margin-bottom:10px}label,button,a.b{display:block;width:100%;border:0;border-radius:14px;background:#e8640c;color:#fff;font:600 18px system-ui;padding:17px;text-align:center;text-decoration:none}button{margin-top:10px}input{display:none}textarea{width:100%;height:92px;border-radius:12px;border:1px solid #4a403a;background:#161311;color:inherit;font:inherit;padding:12px}.z{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-top:1px solid #382f2a;overflow-wrap:anywhere}.z a{color:#ffb070}progress{width:100%;height:10px;margin-top:12px;accent-color:#e8640c}</style>
<h1>TigerCoreOS</h1><p data-t="0"></p><div class="k"><h2 data-t="1"></h2><label><span data-t="2"></span><input id="f" type="file" multiple></label><progress id="p" max="1" value="0" hidden></progress><div id="l"></div></div>
<div class="k"><h2 data-t="3"></h2><textarea id="x" maxlength="50000"></textarea><button id="s" data-t="4"></button></div><div class="k"><h2 data-t="5"></h2><div id="r"></div></div>
<script>
const D=["Dein Handy ist mit dem PC verbunden.","Zum PC schicken","Fotos und Dateien wählen","Text oder Link","An den PC senden","Vom PC","Noch nichts da. Wähle am PC Dateien aus.","fertig","Fehler","Gesendet!"],E=["Your phone is connected to the PC.","Send to the PC","Choose photos and files","Text or link","Send to the PC","From the PC","Nothing here yet. Choose files on the PC.","done","error","Sent!"],T=navigator.language.startsWith("de")?D:E,$=i=>document.getElementById(i);
document.querySelectorAll("[data-t]").forEach(e=>e.textContent=T[e.dataset.t]);const row=(a,b)=>{const d=document.createElement("div");d.className="z";const n=document.createElement("span");n.textContent=a;d.append(n,b);return d};
const up=f=>new Promise(ok=>{const s=document.createElement("b");s.textContent="…";$("l").prepend(row(f.name,s));const q=new XMLHttpRequest;q.open("PUT","rein?name="+encodeURIComponent(f.name));$("p").hidden=false;q.upload.onprogress=e=>{$("p").value=e.loaded/e.total};q.onloadend=()=>{s.textContent=q.status==200?"✓ "+T[7]:T[8];$("p").hidden=true;ok()};q.send(f)});
$("f").onchange=async e=>{for(const f of[...e.target.files])await up(f);e.target.value=""};$("s").onclick=async()=>{const t=$("x").value;if(!t.trim())return;const r=await fetch("text",{method:"POST",body:t}).catch(()=>0);$("s").textContent=r&&r.ok?T[9]:T[8];if(r&&r.ok)$("x").value="";setTimeout(()=>$("s").textContent=T[4],1800)};
let o="";const li=async()=>{try{const j=await(await fetch("liste")).json(),k=JSON.stringify(j);if(k!=o){o=k;$("r").replaceChildren(...(j.length?j.map(x=>{const a=document.createElement("a");a.href="raus/"+x[0];a.download=x[1];a.textContent=x[2];return row(x[1],a)}):[Object.assign(document.createElement("p"),{textContent:T[6]})]))}}catch(e){}};li();setInterval(li,3000);
</script></html>"""
def qr(t):
    """squares of a QR code as rows of True/False, made by libqrencode"""
    class Q(ctypes.Structure): _fields_ = [("version", ctypes.c_int), ("width", ctypes.c_int), ("data", ctypes.POINTER(ctypes.c_ubyte))]
    l = ctypes.CDLL("libqrencode.so.4"); l.QRcode_encodeString8bit.restype = ctypes.POINTER(Q); l.QRcode_encodeString8bit.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int]; l.QRcode_free.argtypes = [ctypes.POINTER(Q)]; q = l.QRcode_encodeString8bit(t.encode(), 0, 1)
    if not q: return []
    n = q.contents.width; r = [[bool(q.contents.data[y * n + x] & 1) for x in range(n)] for y in range(n)]; l.QRcode_free(q); return r
def clean(n):
    n = re.sub(r"[\x00-\x1f\x7f/\\:*?\"<>|\u202a-\u202e\u2066-\u2069]", "_", n.strip())[-120:].lstrip(". "); return n or "Datei"
class Haus(http.server.ThreadingHTTPServer): daemon_threads = True; allow_reuse_address = True
class H(http.server.BaseHTTPRequestHandler):
    server_version = "Tiger"; sys_version = ""; protocol_version = "HTTP/1.1"; timeout = 60
    def log_message(s, *a): pass
    def out(s, code, b=b"", typ="text/plain; charset=utf-8", **h):
        s.send_response(code)
        for k, v in {"Content-Type": typ, "Content-Length": str(len(b)), "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY", "Cache-Control": "no-store", **h}.items(): s.send_header(k.replace("_", "-"), v)
        if code >= 400: s.send_header("Connection", "close"); s.close_connection = True
        s.end_headers(); s.wfile.write(b)
    def way(s):
        """rest of the address, only for somebody in the home network who knows the word"""
        a = ipaddress.ip_address(s.client_address[0]); u = urllib.parse.urlsplit(s.path); p = u.path.split("/", 2)
        if not (a.is_private or a.is_loopback) or len(p) < 3 or not secrets.compare_digest(p[1].encode(), s.server.word.encode()): s.out(404); return None, None
        s.server.app.here(s.client_address[0]); return p[2], urllib.parse.parse_qs(u.query)
    def size(s):
        try: return int(s.headers.get("Content-Length", ""))
        except ValueError: return -1
    def do_GET(s):
        p, q = s.way(); f = s.server.app.files
        if p is None: return
        if p == "": s.out(200, PAGE.encode(), "text/html; charset=utf-8", Content_Security_Policy="default-src 'self' 'unsafe-inline'")
        elif p == "liste": s.out(200, json.dumps([[i, os.path.basename(x), human(os.path.getsize(x))] for i, x in enumerate(f) if os.path.isfile(x)]).encode(), "application/json")
        elif p.startswith("raus/") and p[5:].isdigit() and int(p[5:]) < len(f):
            try: x = open(f[int(p[5:])], "rb")
            except OSError: s.out(404); return
            with x: s.send_response(200); [s.send_header(*k) for k in (("Content-Type", "application/octet-stream"), ("Content-Length", str(os.fstat(x.fileno()).st_size)), ("X-Content-Type-Options", "nosniff"), ("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(os.path.basename(x.name))))]; s.end_headers(); shutil.copyfileobj(x, s.wfile, 2**18)
        else: s.out(404)
    def do_PUT(s):
        p, q = s.way(); n = s.size()
        if p is None: return
        if p != "rein" or not 0 <= n <= BIG: s.out(400); return
        d = s.server.app.dir; os.makedirs(d, exist_ok=True)
        if shutil.disk_usage(d).free < n + 2**29: s.out(507); return
        name = clean((q.get("name") or ["Datei"])[0]); part = os.path.join(d, f".{secrets.token_hex(6)}.part")
        try:
            with open(part, "xb") as f:
                while n > 0:
                    b = s.rfile.read(min(n, 2**18))
                    if not b: raise OSError("weg")
                    f.write(b); n -= len(b)
            a, e = os.path.splitext(name); t = os.path.join(d, name); i = 2
            while True:
                try: os.link(part, t); break
                except FileExistsError: t = os.path.join(d, f"{a} ({i}){e}"); i += 1
            s.out(200); GLib.idle_add(s.server.app.got, t)
        except OSError: s.close_connection = True
        finally: os.path.exists(part) and os.unlink(part)
    def do_POST(s):
        p, q = s.way(); n = s.size()
        if p is None: return
        if p != "text" or not 0 < n <= 200000: s.out(400); return
        t = s.rfile.read(n).decode("utf-8", "replace"); s.out(200); GLib.idle_add(s.server.app.text, t)
class Handy:
    def __init__(s, a):
        s.w = window("Handy verbinden", 760, 640); s.files = []; s.dir = os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD) or os.path.expanduser("~/Downloads"), "Handy"); s.srv = None; s.ip = ""; s.seen = ""; v = box(True, 14); v.set_border_width(24); s.w.add(scroll(v)); put(v, head("phone", "Handy verbinden", "Fotos, Dateien und Text zwischen Handy und PC schicken. Beide müssen im selben WLAN sein."))
        s.pic = Gtk.DrawingArea(); s.pic.set_size_request(250, 250); s.pic.connect("draw", s.draw); s.code = []; s.adr = label("", "dim", "small", wrap=True, chars=34); s.adr.set_selectable(True); s.st = label("Einen Moment …", "orange", wrap=True, chars=34)
        r = box(True, 10, *(label(t, wrap=True, chars=34) for t in ("1. Öffne die Kamera am Handy.", "2. Halte sie auf den Code.", "3. Tippe auf den Link.")), s.st, s.adr); r.set_valign(3); put(v, cls(box(False, 22, s.pic, r), "card"))
        s.out = box(True, 4); put(v, cls(box(True, 10, label("Aufs Handy schicken", "h2"), button("DATEIEN WÄHLEN", s.pick), s.out), "card")); s.inn = box(True, 4); op = button("Ordner öffnen", lambda: (os.makedirs(s.dir, exist_ok=True), go(["tiger-files", s.dir])), "gray"); put(v, cls(box(True, 10, label("Vom Handy bekommen", "h2"), s.inn, op), "card"), label("Der Code gilt nur, solange dieses Fenster offen ist. Zeig ihn nur Leuten, denen du vertraust.", "dim", "small", wrap=True, chars=80))
        s.w.connect("destroy", s.end); s.w.show_all(); bg(lambda: subprocess.run(["pkexec", EXTRA, "handy", "auf"], capture_output=True, text=True), s.start)
    def start(s, r):
        if getattr(r, "returncode", 1) and os.path.exists(EXTRA) and not os.environ.get("TIGER_HANDY_TEST"): s.st.set_text(last_line(r, "Ohne Erlaubnis kommt das Handy nicht durch die Firewall. Mach das Fenster zu und versuch es noch einmal.")); return
        s.ip = my_ip()
        if not s.ip: s.st.set_text(tr("Dein PC ist gerade mit keinem Netz verbunden.")); return
        try: s.srv = Haus((s.ip, PORT), H)
        except OSError: s.st.set_text(tr("Das Fenster ist schon einmal offen.")); return
        s.srv.word = secrets.token_urlsafe(12); s.srv.app = s; threading.Thread(target=s.srv.serve_forever, daemon=True).start(); u = f"http://{s.ip}:{PORT}/{s.srv.word}/"; s.adr.set_text(u); s.st.set_text(tr("Bereit")); s.code = qr(u); s.pic.queue_draw()
    def draw(s, w, c):
        W, H_ = w.get_allocated_width(), w.get_allocated_height(); n = len(s.code); z = min(W, H_); c.set_source_rgb(1, 1, 1); c.rectangle(0, 0, z, z); c.fill()
        if not n: return
        q = z // (n + 6); o = (z - q * n) // 2; c.set_source_rgb(.06, .05, .045); c.set_antialias(1)
        for y, l in enumerate(s.code):
            for x, b in enumerate(l): b and c.rectangle(o + x * q, o + y * q, q, q)
        c.fill()
    def here(s, ip):
        if ip != s.seen: s.seen = ip; GLib.idle_add(lambda: s.st.set_text(tr("Verbunden") + " ✓") and False)
    def line(s, b, t, f=None): h = box(False, 10, label(t, ell=52)); f and h.pack_end(f, False, False, 0); b.pack_start(h, False, False, 0); b.show_all()
    def got(s, p): s.line(s.inn, os.path.basename(p), button("Öffnen", lambda: go(["xdg-open", p]), "gray")) if not os.access(p, os.X_OK) else None; say("Vom Handy bekommen", os.path.basename(p)); return False
    def text(s, t): Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(t, -1); s.line(s.inn, t.strip().replace("\n", " ")[:80], button("Kopieren", lambda: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(t, -1), "gray")); say("Text vom Handy", "Einfügen mit Strg + V"); return False
    def pick(s):
        d = Gtk.FileChooserDialog(title=tr("Dateien fürs Handy"), transient_for=s.w, action=0, use_header_bar=0, select_multiple=True); d.add_button(tr("Abbrechen"), 0); d.add_button(tr("Nehmen"), 1); ok = d.run(); f = d.get_filenames(); d.destroy()
        if ok == 1: [(s.files.append(x), s.line(s.out, f"{os.path.basename(x)}  ·  {human(os.path.getsize(x))}")) for x in f if os.path.isfile(x) and x not in s.files]
    def end(s, *_):
        if s.srv: s.srv.app.files = []; s.srv.word = secrets.token_urlsafe(30); threading.Thread(target=s.srv.shutdown, daemon=True).start()
        go(["sh", "-c", f"pkexec {EXTRA} handy zu"]) if s.srv and os.geteuid() and not os.environ.get("TIGER_HANDY_TEST") else None
