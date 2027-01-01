"""game mode of the shell: notices a game in front, makes room for it and puts everything back afterwards"""
import glob, re, subprocess, threading, time
from ui import *
LIVE = "rd.live.image" in open("/proc/cmdline").read(); GAME = re.compile(r"^minecraft|^net-minecraft|labymod|lunar ?client|badlion|^feather|^steam_app_|gamescope|sober|roblox|\.exe$|^hl2|^csgo|^cs2|supertux|0 ?a\.?d|xonotic|osu|factorio|terraria|stardew|luanti|minetest", re.I); NOT = re.compile(r"launcher|firefox|chrom|browser|edge|opera|brave|vivaldi|discord|code|vlc|mpv|^tiger-|^steam$|^heroic|^lutris|prism", re.I)
def is_game(w):
    if NOT.search(w["app"]): return False
    return bool(GAME.search(w["app"]) or re.match(r"(Minecraft|LabyMod)[ *\d|]", w["title"]) and not re.search(r"launcher", w["title"], re.I))
def temp():
    """(processor, graphics card) in degrees, None when unknown"""
    c = g = None
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            n = open(h + "/name").read().strip()
            if n in ("coretemp", "k10temp", "zenpower"): c = int(open(h + "/temp1_input").read()) // 1000
            elif n in ("amdgpu", "nouveau", "radeon", "xe"): g = int(open(h + "/temp1_input").read()) // 1000
        except (OSError, ValueError): pass
    if os.path.exists("/proc/driver/nvidia/version"):
        try: g = int(subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=4).stdout.split()[0])
        except (OSError, ValueError, IndexError, subprocess.SubprocessError): pass
    return c, g
def nvidia_asleep():
    """a card that could do much more: NVIDIA inside, but its driver is missing"""
    if os.path.exists("/proc/driver/nvidia/version") or LIVE: return False
    for d in glob.glob("/sys/bus/pci/devices/*"):
        try:
            if open(d + "/vendor").read().strip() == "0x10de" and open(d + "/class").read().startswith("0x03") and int(open(d + "/device").read(), 16) >= 0x1340: return True
        except (OSError, ValueError): pass
    return False
def gl_packs():
    """the graphics part that Flatpak games need, it must match the driver exactly; without it they run on the processor"""
    try: v = re.search(r"(\d+\.\d+(?:\.\d+)?)", open("/proc/driver/nvidia/version").readline().split("Module")[-1])[1].replace(".", "-")
    except (OSError, TypeError): return []
    try: have = subprocess.run(["flatpak", "list", "--runtime", "--columns=application"], capture_output=True, text=True, timeout=20).stdout.split()
    except (OSError, subprocess.SubprocessError): return []
    return [x for x in (f"org.freedesktop.Platform.GL.nvidia-{v}", f"org.freedesktop.Platform.GL32.nvidia-{v}") if x not in have]
def gl_get():
    r = [subprocess.run(["flatpak", "--user", "install", "-y", "--noninteractive", "flathub", x], capture_output=True).returncode for x in gl_packs()]; return not any(r)
class Spiel:
    def __init__(s, sh):
        s.sh = sh; s.on = False; s.front = False; s.old = None; s.slow = 0; s.told = False; s.txt = ""; s.busy = False; GLib.timeout_add_seconds(3, s.tick)
        if nvidia_asleep() and not os.environ.get("TIGER_TURBO") and int(conf("grafiktipp", "0") or 0) < 3: conf_set("grafiktipp", str(int(conf("grafiktipp", "0") or 0) + 1)); GLib.timeout_add_seconds(12, lambda: s.tip() or False)
        if os.environ.get("TIGER_TURBO") == "nvidia": threading.Thread(target=s.packs, daemon=True).start()
    def packs(s):
        time.sleep(20)
        if gl_packs() and gl_get(): GLib.idle_add(lambda: say("Grafik für Spiele ist da", "Apps aus dem Store benutzen jetzt deine Grafikkarte. Starte offene Spiele neu.") and False)
    def tip(s):
        """a click leads straight to the right page"""
        def w():
            r = subprocess.run(["notify-send", "-a", "TigerCoreOS", "-t", "25000", "-A", "an=" + tr("Zeig mir, wie"), tr("Deine Grafikkarte schläft"), tr("Spiele laufen gerade auf dem Prozessor und sind sehr langsam. Mit dem NVIDIA-Treiber werden sie viel schneller.")], capture_output=True, text=True)
            if r.stdout.strip() == "an": GLib.idle_add(lambda: go("tiger-settings gaming") and False)
        threading.Thread(target=w, daemon=True).start()
    def windows(s, wins):
        g = [w for w in wins if is_game(w)]; s.front = any(w["focus"] for w in g)
        if conf("gamemodus", "1") != "1": g = []
        if bool(g) != s.on: (s.start if g else s.stop)()
        s.hud()
    def hud(s): s.sh.wm.send(f"hud {int(s.front)} {int(conf('fpshud', '0') == '1')} {s.txt}")
    def start(s):
        s.on = True; s.slow = 0; s.old = run("tiger-tempo", "get")
        if s.old and s.old != "performance": go(["tiger-tempo", "set", "performance"])
        s.sh.wm.send("night 0")
    def stop(s):
        s.on = False
        if s.old and s.old != "performance": go(["tiger-tempo", "set", s.old])
        s.sh.wm.send(f"night {conf('night', '0') or 0}")
    def fps(s, n):
        """a game that stays very slow without the graphics card gets one hint"""
        s.slow = s.slow + 1 if 0 < n < 25 else 0
        if s.slow > 15 and not s.told and not os.environ.get("TIGER_TURBO") and nvidia_asleep(): s.told = True; s.tip()
    def tick(s):
        if s.front and conf("fpshud", "0") == "1" and not s.busy:
            s.busy = True
            def w():
                c, g = temp(); s.txt = "   ".join(x for x in (f"CPU {c}°C" if c else "", f"GPU {g}°C" if g else "") if x); s.busy = False; GLib.idle_add(lambda: s.hud() and False)
            threading.Thread(target=w, daemon=True).start()
        return True
# ---- Minecraft: the settings that bring the most pictures per second
FAST = {"renderDistance": 8, "simulationDistance": 5, "maxFps": 260, "enableVsync": "false", "graphicsMode": 0, "fancyGraphics": "false", "entityShadows": "false", "particles": 1, "biomeBlendRadius": 0, "mipmapLevels": 2, "entityDistanceScaling": 0.75, "ofFastRender": "true", "ofFastMath": "true", "ofSmoothFps": "false", "ofDynamicLights": 3}
def mc_files():
    h = os.path.expanduser("~"); r = []
    for p in (".minecraft/options.txt", ".minecraft/optionsof.txt", ".var/app/*/.minecraft/options*.txt", ".var/app/*/data/minecraft/options*.txt", ".var/app/*/data/*/instances/*/minecraft/options.txt", ".var/app/*/data/*/instances/*/.minecraft/options.txt", ".var/app/*/*/*/options.txt", ".local/share/*/options.txt", ".local/share/*/instances/*/*minecraft/options.txt", ".local/share/*/profiles/*/options.txt", ".var/app/*/data/*/profiles/*/options.txt", ".labymod/*/options.txt", ".config/*abymod*/**/options.txt"): r += glob.glob(f"{h}/{p}", recursive="**" in p)
    return sorted({f for f in r if os.path.isfile(f) and not f.endswith("optionsshaders.txt")})
def mc_fast():
    """only values that are there already are changed; the old file stays as options.txt.vorher. Gives the number of changed files"""
    n = 0
    for f in mc_files():
        try: t = open(f, encoding="utf-8", errors="surrogateescape").read()
        except OSError: continue
        out = []
        for l in t.splitlines():
            k, sep, v = l.partition(":")
            if sep and k in FAST and not (k == "renderDistance" and v.isdigit() and int(v) <= 8) and not (v.startswith('"')): l = f"{k}:{FAST[k]}"
            out.append(l)
        q = "\n".join(out) + "\n"
        if q.strip() == t.strip(): continue
        os.path.exists(f + ".vorher") or open(f + ".vorher", "w", encoding="utf-8", errors="surrogateescape").write(t); open(f + ".neu", "w", encoding="utf-8", errors="surrogateescape").write(q); os.replace(f + ".neu", f); n += 1
    return n
def mc_back():
    n = 0
    for f in mc_files():
        if os.path.exists(f + ".vorher"): os.replace(f + ".vorher", f); n += 1
    return n
