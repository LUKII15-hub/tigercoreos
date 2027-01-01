"""Heart of Tiger-Server without any window: used by the program and by the server desktop in the browser.
Servers are services of the user (unit tiger-server-<id>); most of them run in podman containers without root."""
import glob, hashlib, json, os, re, secrets, shlex, shutil, socket, subprocess, time, urllib.request, zipfile
HOME = os.path.expanduser("~/TigerServer"); STATE = HOME + "/.tiger.json"; LOG = HOME + "/.log"; META = os.environ.get("TIGER_MC_URL", "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"); EXTRA = "/usr/libexec/tigercore-extra"
with open(os.environ.get("TIGER_KATALOG", "/usr/share/tigercore/server.json")) as f: ALL = {x["id"]: x for x in json.load(f)}
CAT = {k: v for k, v in ALL.items() if k != "desk"}; ARTS = list(dict.fromkeys(x["art"] for x in CAT.values()))
SITE = """<!doctype html>\n<html lang="de">\n<meta charset="utf-8">\n<title>Meine Webseite</title>\n<style>\n  body { background: #17100c; color: #ffeede; font-family: sans-serif; text-align: center; padding: 60px; }\n  h1 { color: #ff8a2a; font-size: 48px; }\n</style>\n<h1>Hallo!</h1>\n<p>Das ist meine eigene Webseite. Sie läuft auf TigerCoreOS.</p>\n<p>Ändere die Datei index.html, dann ändert sich auch diese Seite.</p>\n</html>\n"""
class Fehler(RuntimeError): pass
def out(*a, t=15):
    try: return subprocess.run(a, capture_output=True, text=True, errors="replace", timeout=t).stdout
    except (OSError, subprocess.TimeoutExpired): return ""
def state():
    try:
        with open(STATE) as f: return json.load(f)
    except (OSError, ValueError): return {}
def keep(**k):
    s = state(); s.update(k); os.makedirs(HOME, exist_ok=True); f = os.open(STATE + ".neu", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(f, "w") as f: json.dump(s, f)
    os.replace(STATE + ".neu", STATE)
def pin(new=False):
    p = state().get("pin")
    if new or not p: p = f"{secrets.randbelow(900000) + 100000}"; keep(pin=p)
    return p
def word(i):
    """password of one server; made once"""
    if i == "file": return pin()
    w = state().get("pw", {})
    if i not in w: w[i] = "".join(secrets.choice("abcdefghkmnpqrstuvwxyz23456789") for _ in range(10)); keep(pw=w)
    return w[i]
def my_ip():
    k = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: k.connect(("192.0.2.1", 9)); return k.getsockname()[0]
    except OSError: return ""
    finally: k.close()
def port_open(a, p, t=.5):
    try: socket.create_connection((a, p), t).close(); return True
    except OSError: return False
def folder(i): return f"{HOME}/{ALL[i].get('dir') or i}"
def ports(i):
    """[(host port or range, tcp/udp, port inside, only for this pc)]"""
    r = []
    for x in ALL[i]["ports"]: a, _, inn = x.partition(">"); h, t = a.lstrip("@").split("/"); r.append((h, t, inn or h, x[0] == "@"))
    return r
def unit(i): return "tiger-server-" + i
def running():
    """set of the servers that are on; a crashed or finished one is not in it"""
    return {l.split()[0][13:-8] for l in out("systemctl", "--user", "list-units", "--plain", "--no-legend", "--state=active,activating,deactivating", "tiger-server-*.service").splitlines() if l.strip()}
def ready(i):
    """was it set up on this pc once? only then the server desktop may start it"""
    return i in state().get("da", [])
def addr(i, ip=None):
    """(what to type in, link or "")"""
    ip = ip or my_ip() or "localhost"; p = ports(i); x = CAT[i]; loc = x.get("lokal")
    if not p: return "", ""
    n = next((q for q in p if loc and q[3]), p[0])[0].split("-")[0]
    if x.get("web"): u = f"http://{'localhost' if loc else ip}:{n}"; return u, u
    return (ip if n == "25565" else f"{'localhost' if loc else ip}:{n}"), ""
def java(n):
    for f in sorted(glob.glob("/usr/lib/jvm/*/bin/java")):
        m = re.search(r"-(\d+)", f.split("/")[4])
        if m and int(m[1]) >= int(n): return f
def memory(): return int(open("/proc/meminfo").readline().split()[1]) / 2**20
def rams(): return [x for x in (2, 3, 4, 6, 8, 12, 16) if x <= max(2, memory() * 2 // 3)]
def ram(): r = rams(); w = int(state().get("ram", 4)); return w if w in r else r[-1] if w > r[-1] else r[0]
def has_podman(): return bool(shutil.which("podman") and shutil.which("pasta")) and re.search(rf"^{re.escape(os.environ.get('USER') or out('id', '-un').strip())}:", open("/etc/subuid").read() if os.path.exists("/etc/subuid") else "", re.M) is not None
def volumes(i): # the folder name on the pc is the last part of the path inside
    v = ALL[i].get("vol", []); return [(x, folder(i) if len(v) == 1 and not ALL[i].get("files", {}) else f"{folder(i)}/{(x.strip('/').split('/')[-1] if len({y.strip('/').split('/')[-1] for y in v}) == len(v) else x.strip('/').replace('/', '-'))}") for x in v] if not (i == "factorio") else [("/factorio", folder(i))]
def fresh(i):
    """is the program of this server already on the pc?"""
    return not ALL[i].get("image") or subprocess.run(["podman", "image", "exists", ALL[i]["image"]], capture_output=True).returncode == 0
def check(i):
    """raises Fehler when it cannot work on this pc"""
    x = ALL[i]
    for h, t, _, _ in ports(i):
        if t == "tcp" and port_open("127.0.0.1", int(h.split("-")[0])): raise Fehler("Ein anderer Server oder ein Programm benutzt diesen Platz schon. Beende ihn zuerst.")
    if memory() < x.get("need", 0) * .92: raise Fehler(f"Dafür braucht dein PC mindestens {x['need']} GB RAM.")
    os.makedirs(HOME, exist_ok=True); fr = shutil.disk_usage(HOME).free / 2**30; g = 1 + (0 if os.path.exists(folder(i)) and ready(i) else x.get("gb", .5 if x.get("image") else 0))
    if fr < g: raise Fehler(f"Dafür ist zu wenig Platz. Es müssen etwa {g:.0f} GB frei sein.")
def prepare(i, note=lambda t: None):
    """downloads and folders; returns a part that root has to install first ("podman" or "java 21") or None"""
    x = ALL[i]; d = folder(i); check(i); os.makedirs(d, exist_ok=True)
    if i == "web" and not os.listdir(d): open(d + "/index.html", "w").write(SITE)
    if i == "mc": return minecraft(d, note)
    if not x.get("image"): return None
    if not has_podman(): return "podman"
    for a, b in volumes(i): os.path.isdir(b) or os.makedirs(b)
    for n, t in x.get("files", {}).items():
        try:
            if not os.path.exists(f"{d}/{n}"): os.makedirs(os.path.dirname(f"{d}/{n}"), exist_ok=True); open(f"{d}/{n}", "w").write(t)
        except PermissionError: pass
    if x.get("zip") and not os.path.exists(f"{d}/{x['zip'][1]}"):
        note("Das Spiel wird geladen …"); z = d + "/.laden.zip"
        try:
            with urllib.request.urlopen(x["zip"][0], timeout=60) as r, open(z, "wb") as f: shutil.copyfileobj(r, f)
            t = d + "/.laden"; shutil.rmtree(t, ignore_errors=True); zipfile.ZipFile(z).extractall(t); os.makedirs(os.path.dirname(f"{d}/{x['zip'][1]}"), exist_ok=True); os.rename(f"{t}/{os.listdir(t)[0]}", f"{d}/{x['zip'][1]}"); os.unlink(z); os.rmdir(t)
        except (OSError, zipfile.BadZipFile, IndexError) as e: raise Fehler("Das Spiel ließ sich nicht laden. Prüfe das Internet.") from e
    if not fresh(i): pull(x["image"], note)
    return None
def pull(img, note):
    for n in range(3):
        p = subprocess.Popen(["podman", "pull", img], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace"); k = 0; last = ""; note("Der Server wird geladen …")
        for l in p.stderr:
            last = l.strip() or last
            if l.startswith("Copying blob"): k += 1; note("Der Server wird geladen … Teil {}", k)
        if p.wait() == 0: return
        if any(t in last for t in ("no space", "manifest unknown", "denied")): break
        time.sleep(3)
    raise Fehler("Die Festplatte ist voll." if "no space" in last else "Diesen Server gibt es gerade nicht zum Laden." if "manifest" in last or "denied" in last else "Der Server ließ sich nicht laden. Prüfe das Internet.")
def minecraft(d, note):
    get = lambda u, t=30: urllib.request.urlopen(u, timeout=t); jar = d + "/server.jar"; inf = d + "/.version.json"
    try:
        m = json.load(get(META)); old = json.load(open(inf)) if os.path.exists(inf) and os.path.exists(jar) else {}; v = old.get("id") or m["latest"]["release"] # a world stays with its version
        if not old:
            j = json.load(get(next(x["url"] for x in m["versions"] if x["id"] == v))); q = j["downloads"]["server"]; h = hashlib.sha1(); n = 0
            with get(q["url"], 60) as r, open(jar + ".teil", "wb") as f:
                while True:
                    b = r.read(1 << 18)
                    if not b: break
                    f.write(b); h.update(b); n += len(b); note(f"Minecraft {v}: {n * 100 // max(1, q['size'])} %")
            if h.hexdigest() != q["sha1"]: os.unlink(jar + ".teil"); raise Fehler("Der Download war kaputt. Versuch es noch einmal.")
            os.replace(jar + ".teil", jar); old = {"id": v, "java": j.get("javaVersion", {}).get("majorVersion", 21)}; json.dump(old, open(inf, "w"))
    except (OSError, KeyError, ValueError, StopIteration) as e:
        if not (os.path.exists(inf) and os.path.exists(jar)): raise Fehler("Minecraft ließ sich nicht laden. Prüfe das Internet.") from e
        old = json.load(open(inf))
    open(d + "/eula.txt", "w").write("eula=true\n"); p = d + "/server.properties"
    if not os.path.exists(p): open(p, "w").write("motd=TigerCoreOS Server\nmax-players=10\nonline-mode=true\nserver-port=25565\nenable-rcon=false\nenable-query=false\n")
    return None if java(old["java"]) else f"java {25 if int(old['java']) > 21 else old['java']}"
def command(i):
    x = ALL[i]; d = folder(i); ip = my_ip() or "localhost"
    if i == "mc": return ["/usr/libexec/tigercore-mc", d, str(ram()), java(json.load(open(d + "/.version.json"))["java"])]
    if i in ("web", "file"): return ["/usr/libexec/tigercore-web", "webseite" if i == "web" else "dateien", d, ports(i)[0][0]]
    if i == "desk": return ["/usr/libexec/tigercore-desk", "8070"]
    c = ["podman", "run", "--rm", "--replace", "--name", "tiger-" + i, "--pull=never", "--log-driver=none", "--hostname", "tiger-" + i]
    if x.get("net") == "host": c += ["--network=host"]
    else:
        for h, t, inn, loc in ports(i): c += ["-p", f"{'127.0.0.1:' if loc else ''}{h}:{inn}/{t}"]
    if x.get("uid"): c += [f"--userns=keep-id:uid={x['uid']},gid={x['uid']}", "--user", f"{x['uid']}:{x['uid']}"]
    for a, b in volumes(i): c += ["-v", f"{b}:{a}:Z" + (",U" if x.get("u") else "")]
    for k, v in x.get("env", {}).items(): c += ["-e", f"{k}=" + v.replace("{pw}", word(i) if "{pw}" in v else "").replace("{ip}", ip).replace("{ram}", str(ram()))]
    return c + (["-t"] if x.get("tty") else []) + [x["image"]] + x.get("args", [])
def launch(i):
    """starts it; returns "" or what went wrong"""
    os.makedirs(LOG, exist_ok=True); u = unit(i); l = f"{LOG}/{i}.log"; os.close(os.open(l, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)); out("systemctl", "--user", "reset-failed", u)
    c = ["systemd-run", "--user", "--quiet", "--collect", "--unit=" + u, "-p", "TimeoutStopSec=90", "-p", "KillMode=mixed", "-p", "StandardOutput=append:" + l, "-p", "StandardError=append:" + l]
    if ALL[i].get("image"): c += ["-p", f"ExecStop=/usr/bin/podman stop -t {60 if ALL[i]["art"] == "Spiele" else 20} tiger-{i}"]
    else: c += ["-p", "NoNewPrivileges=yes"]
    if i in ("file", "desk"): c += ["--setenv=TIGER_PIN=" + pin()]
    r = subprocess.run(c + command(i), capture_output=True, text=True)
    if r.returncode: return r.stderr.strip()[-160:] or "?"
    s = state(); da = s.get("da", []); i in da or keep(da=da + [i]); return ""
def stop(i): subprocess.run(["systemctl", "--user", "stop", unit(i)], capture_output=True, timeout=130)
def log(i, n=6000):
    try:
        with open(f"{LOG}/{i}.log", "rb") as f: f.seek(0, 2); f.seek(max(0, f.tell() - n)); t = f.read().decode(errors="replace")
    except OSError: return ""
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|[^\S\n]*\r(?!\n)|[\x00-\x08\x0b-\x1a\x1c-\x1f]|\x1b.", "", t)
def can_talk(i): return bool(ALL[i].get("mc"))
def talk(i, t):
    """a command for a minecraft server; returns its answer"""
    t = " ".join(t.split()).lstrip("/")[:300]
    if not t: return ""
    if i == "mc":
        try: f = os.open(folder(i) + "/.befehl", os.O_WRONLY | os.O_NONBLOCK); os.write(f, (t + "\n").encode()); os.close(f); return ""
        except OSError: return "Der Server ist noch nicht bereit."
    return (out("podman", "exec", "tiger-" + i, *(["send-command", *t.split()] if i == "bedrock" else ["rcon-cli", t]), t=20) or "").strip()[-400:]
def remove(i):
    """throws the program away, the folder with the worlds stays"""
    stop(i); ALL[i].get("image") and out("podman", "rmi", ALL[i]["image"], t=120); keep(da=[x for x in state().get("da", []) if x != i])
