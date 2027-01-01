"""Shared parts of the TigerCoreOS surface: look, icons, window manager link."""
import cairo, colorsys, gi, json, os, math, re, socket, subprocess, sys
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio, GdkPixbuf, Pango
SHARE = "/usr/share/tigercore"
CSS = """
* { font-family: "Noto Sans"; -gtk-icon-shadow: none; text-shadow: none; outline: none; }
window, .bgd { background-color: #130e0b; background-image: radial-gradient(ellipse farthest-corner at 88% -12%,rgba(255,125,35,.26),rgba(255,125,35,0) 52%), radial-gradient(ellipse farthest-corner at 0% 112%,rgba(255,80,20,.13),rgba(255,80,20,0) 46%), linear-gradient(155deg,#2a1a12 0%,#17100c 38%,#0f0b09 100%); color: #f7ede5; }
window.glass { background-color: transparent; background-image: none; } .bar, .pop, .toast { background: none; border: none; } .pop { padding: 22px; } .toast { padding: 16px 18px; }
label { color: #f7ede5; } .dim { color: #c4b0a2; } .small { font-size: 12px; } .h1 { font-size: 30px; font-weight: 800; letter-spacing: -.4px; } .h2 { font-size: 16px; font-weight: 700; } .clock { font-weight: 700; font-size: 14px; } .orange { color: #ff9d4a; font-weight: 600; }
button { background-color: transparent; background-image: linear-gradient(to bottom,#ff9b3d,#ff7417); color: #1a0b03; border: 1px solid rgba(20,6,0,.70); border-radius: 19px; box-shadow: inset 0 1px 0 rgba(255,245,230,.38), 0 4px 14px rgba(255,100,10,.20); padding: 7px 20px; font-weight: 700; min-height: 22px; transition: background-image 140ms ease, box-shadow 140ms ease; }
button label { color: #1a0b03; } button:hover { background-image: linear-gradient(to bottom,#ffb466,#ff8a33); box-shadow: inset 0 1px 0 rgba(255,250,240,.55), 0 3px 16px rgba(255,120,20,.50); } button:active { background-image: linear-gradient(to bottom,#e0610c,#ef6f14); box-shadow: inset 0 2px 5px rgba(70,15,0,.55); }
button:disabled { background-image: linear-gradient(to bottom,#4a372b,#3a2a20); box-shadow: none; } button:disabled label { color: #a59182; } button:focus { box-shadow: inset 0 1px 0 rgba(255,245,230,.38), 0 0 0 2px rgba(255,185,110,.65); }
button.flat { color: #f7ede5; background-image: none; background-color: transparent; border: none; box-shadow: none; padding: 7px 12px; border-radius: 16px; font-weight: 500; transition: background-color 150ms ease; } button.flat label { color: #f7ede5; } button.flat:hover { background-color: rgba(255,165,90,.20); } button.flat:active { background-color: rgba(255,130,40,.38); }
button.flat.on { background-image: linear-gradient(to right,rgba(255,140,40,.62),rgba(255,95,15,.26)); box-shadow: inset 0 1px 0 rgba(255,220,180,.32); } button.flat.on label { color: #fff; font-weight: 700; }
button.gray { color: #f7ede5; background-image: linear-gradient(to bottom,rgba(255,215,180,.19),rgba(255,190,140,.08)); border: 1px solid rgba(255,205,160,.24); box-shadow: inset 0 1px 0 rgba(255,235,215,.16); } button.gray label { color: #f7ede5; font-weight: 600; } button.gray:hover { background-image: linear-gradient(to bottom,rgba(255,205,160,.34),rgba(255,170,100,.18)); } button.gray:disabled label { color: #8d7b6e; }
button.red { background-image: linear-gradient(to bottom,#ff6a45,#e8330c); } button.tile { border-radius: 24px; padding: 12px 8px; } button.big { font-size: 17px; padding: 13px 42px; border-radius: 27px; }
button.key { font-size: 21px; border-radius: 18px; }
entry { background-image: none; background-color: rgba(0,0,0,.34); color: #f7ede5; border: 1px solid rgba(255,215,180,.20); border-radius: 19px; padding: 8px 14px; box-shadow: inset 0 2px 5px rgba(0,0,0,.35); caret-color: #ff8a2e; min-height: 24px; } entry:focus { border-color: #ff8a2e; box-shadow: inset 0 2px 5px rgba(0,0,0,.35), 0 0 0 2px rgba(255,130,40,.30); } entry selection, textview text selection { background-color: #ff7a18; color: #150b05; }
.card { background-color: rgba(255,195,145,.07); background-image: linear-gradient(165deg,rgba(255,215,180,.13),rgba(255,190,140,.03) 60%); border: 1px solid rgba(255,205,165,.17); border-radius: 24px; padding: 18px 20px; box-shadow: inset 0 1px 0 rgba(255,240,225,.16), 0 7px 18px rgba(0,0,0,.24); transition: background-color 200ms ease, border-color 200ms ease, box-shadow 200ms ease; } .card:hover { background-color: rgba(255,170,100,.13); border-color: rgba(255,165,90,.48); box-shadow: inset 0 1px 0 rgba(255,240,225,.22), 0 10px 26px rgba(0,0,0,.32); }
.hero { background-image: radial-gradient(ellipse farthest-corner at 92% 0%,rgba(255,190,110,.55),rgba(255,140,50,0) 58%), linear-gradient(120deg,rgba(255,110,25,.62),rgba(190,45,10,.34) 62%,rgba(90,25,10,.30)); border-color: rgba(255,205,165,.38); border-radius: 28px; padding: 24px 28px; } .hero:hover { background-image: radial-gradient(ellipse farthest-corner at 92% 0%,rgba(255,200,125,.66),rgba(255,140,50,0) 62%), linear-gradient(120deg,rgba(255,120,35,.70),rgba(200,50,12,.40) 62%,rgba(100,30,12,.34)); }
scale trough { background-color: rgba(0,0,0,.42); background-image: none; border: 1px solid rgba(255,205,165,.14); border-radius: 8px; min-height: 10px; } scale highlight { background-image: linear-gradient(to right,#ff5a0a,#ffb14e); border: none; border-radius: 8px; } scale slider { background-color: #fff; background-image: linear-gradient(to bottom,#fff,#ffd9b4); border: none; border-radius: 50%; min-width: 20px; min-height: 18px; margin: -7px; box-shadow: 0 2px 6px rgba(0,0,0,.45); }
switch { background-color: rgba(0,0,0,.42); background-image: none; border: 1px solid rgba(255,205,165,.25); border-radius: 16px; } switch:checked { background-image: linear-gradient(to bottom,#ff9b3d,#ff7417); border-color: #0a0503; } switch slider { background-color: #fff; background-image: linear-gradient(to bottom,#fff,#ffe0c4); border: 1px solid #0a0503; border-radius: 50%; min-width: 22px; min-height: 22px; box-shadow: 0 1px 4px rgba(0,0,0,.4); } switch image { color: transparent; }
progressbar trough { background-color: rgba(0,0,0,.42); background-image: none; border: none; border-radius: 6px; min-height: 9px; } progressbar progress { background-image: linear-gradient(to right,#ff5a0a,#ffc060); border: none; border-radius: 6px; min-height: 9px; }
scrolledwindow, viewport, iconview, list, treeview, textview, textview text { background-color: transparent; background-image: none; color: #f7ede5; border: none; } iconview:selected, list row:selected { background-color: rgba(255,130,40,.40); color: #fff; border-radius: 16px; } list row { border-radius: 14px; padding: 5px; } list row:hover { background-color: rgba(255,150,70,.12); }
scrollbar { background-color: transparent; border: none; } scrollbar slider { background-color: rgba(255,170,110,.38); border-radius: 6px; min-width: 6px; min-height: 30px; border: none; } scrollbar slider:hover { background-color: #ff8a2e; }
menu, .context-menu { background-color: #241813; background-image: linear-gradient(to bottom,#352218,#1c130f); border: 1px solid rgba(255,190,130,.34); border-radius: 16px; padding: 7px; } menuitem { padding: 8px 16px; border-radius: 10px; color: #f7ede5; } menuitem:hover { background-image: linear-gradient(to right,#ff8a2e,#ff6410); } menuitem:hover label { color: #1a0b03; }
calendar { background-color: rgba(0,0,0,.20); background-image: none; color: #f7ede5; border: none; border-radius: 16px; padding: 8px; } calendar:selected { background-image: linear-gradient(to bottom,#ff9b3d,#ff7417); color: #150b05; border-radius: 9px; } calendar.header, calendar.button { background-color: transparent; background-image: none; color: #f7ede5; border: none; box-shadow: none; }
progressbar.bigbar trough, progressbar.bigbar progress { min-height: 16px; border-radius: 9px; } progressbar.bigbar trough { border: 1px solid rgba(255,215,180,.14); } progressbar.bigbar progress { box-shadow: inset 0 1px 0 rgba(255,245,225,.75); }
.bar button.flat { padding: 1px 10px; min-height: 22px; border-radius: 9px; margin: 2px 0; } .bar .clock { font-size: 13px; }
.step { background-color: rgba(255,205,160,.14); border-radius: 50%; min-width: 30px; min-height: 30px; font-weight: 700; } .step.on { background-image: linear-gradient(to bottom,#ffb14e,#f2590a); color: #1a0b03; }
check, radio { background-color: rgba(0,0,0,.4); background-image: none; border: 2px solid rgba(255,190,130,.55); min-width: 18px; min-height: 18px; color: #1a0b03; box-shadow: none; } check { border-radius: 6px; } radio { border-radius: 50%; } check:checked, radio:checked { background-image: linear-gradient(to bottom,#ffb14e,#f2590a); border-color: #0a0503; } combobox button { background-image: linear-gradient(to bottom,rgba(255,215,180,.19),rgba(255,190,140,.08)); border: 1px solid rgba(255,205,160,.24); } combobox button label, combobox button cellview { color: #f7ede5; }
.chip { background-color: rgba(255,205,160,.17); border-radius: 50%; min-width: 38px; min-height: 38px; } .chip image { color: #ffe9d6; margin: 0 9px; }
button.switchtile { background-image: linear-gradient(to bottom,rgba(255,215,180,.15),rgba(255,190,140,.06)); border: 1px solid rgba(255,205,160,.20); border-radius: 30px; padding: 9px 11px; box-shadow: inset 0 1px 0 rgba(255,235,215,.16); } button.switchtile:hover { background-image: linear-gradient(to bottom,rgba(255,205,160,.30),rgba(255,170,100,.15)); } button.switchtile label { color: #f7ede5; } button.switchtile .tt { font-weight: 700; font-size: 13px; } button.switchtile .ts { font-size: 11px; font-weight: 400; color: #d3bfb0; }
button.switchtile.on { background-image: linear-gradient(135deg,#ffa34a,#ff6d14); border: 1px solid rgba(20,6,0,.6); box-shadow: inset 0 1px 0 rgba(255,245,230,.38), 0 3px 12px rgba(255,100,10,.35); } button.switchtile.on label, button.switchtile.on .ts { color: #1a0b03; } button.switchtile.on .chip { background-color: rgba(26,11,3,.85); } button.switchtile.on .chip image { color: #ffb14e; }
button.round { border-radius: 50%; padding: 7px; min-width: 24px; min-height: 24px; }
.side { background-image: linear-gradient(170deg,rgba(255,130,40,.17),rgba(0,0,0,.22) 55%); border-right: 1px solid rgba(255,190,140,.13); padding: 14px 12px; } .tool { padding: 12px 14px; border-bottom: 1px solid rgba(255,190,140,.12); background-image: linear-gradient(to bottom,rgba(255,170,100,.07),rgba(255,170,100,0)); }
tooltip { background-color: #1c130f; border: 1px solid rgba(255,170,100,.6); border-radius: 12px; } .calcout { font-size: 38px; font-weight: 700; }
"""
# ---- languages: the sources are German, lang.json holds the other texts
CONF = os.path.expanduser("~/.config/tigercore.ini")
def conf(key, default=""):
    k = GLib.KeyFile()
    try: k.load_from_file(CONF, GLib.KeyFileFlags.NONE); return k.get_string("Tiger", key)
    except GLib.Error: return default
LJ = {}
def ldata():
    if not LJ:
        try: LJ.update(json.load(open(SHARE + "/lang.json", encoding="utf-8")))
        except (OSError, ValueError): LJ.update(texts={}, langs=[["de", "Deutsch", "Deutsch", "German"]], dates={}, hello=["Hallo"])
    return LJ
SFLAG = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "tiger-secret") # gone after a restart
SECRET = os.path.exists(SFLAG)
NEON = {"#ff9b3d": "#2ff3ea", "#ff7417": "#0fb9d8", "#ffb466": "#8dfff8", "#ff8a33": "#25d5ee", "#e0610c": "#0a8fb0", "#ef6f14": "#10a9c8", "#ff9d4a": "#3df5ec", "#ff8a2e": "#12e6e0", "#ff5a0a": "#ff2fa8", "#ffb14e": "#2ff3ea", "#ffc060": "#12e6e0", "#f2590a": "#0fb9d8", "#ffa34a": "#2ff3ea", "#ff6d14": "#0fb9d8", "#ff6410": "#0fb9d8", "#2a1a12": "#0b1a33", "#17100c": "#070d1c", "#0f0b09": "#04070f", "#130e0b": "#060b17", "#241813": "#0a1428", "#352218": "#10203c", "#1c130f": "#070d1c", "rgba(255,140,40,": "rgba(255,47,168,", "rgba(255,95,15,": "rgba(120,60,255,", "rgba(255,130,40,": "rgba(18,230,224,", "rgba(255,205,165,": "rgba(120,235,255,", "rgba(255,205,160,": "rgba(120,235,255,", "rgba(255,215,180,": "rgba(140,240,255,", "rgba(255,190,140,": "rgba(90,200,255,", "rgba(255,170,100,": "rgba(255,60,190,", "rgba(255,195,145,": "rgba(90,200,255,", "rgba(255,190,130,": "rgba(90,220,255,"}
# ---- look: one colour for everything, dark or light
LIGHT = False; NAME = ""
def plain(): return conf("stil", "klar") != "glas" and not SECRET # the quiet standard look; "glas" is the shiny one
def walls(): return os.path.join(SHARE, "wallpapers")
def small(p, w, h):
    """little picture of a wallpaper; the big ones take half a second each to open"""
    q = os.path.join(SHARE, "klein", os.path.basename(p)[:-4] + ".jpg") if os.path.dirname(p) == walls() else ""
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(q if q and os.path.exists(q) else p, w, h, False)
def wall_hue(p):
    """strongest colour of a picture as an angle, None for grey pictures"""
    try: b = small(p, 48, 27)
    except GLib.Error: return None
    d, n, r = b.get_pixels(), b.get_n_channels(), b.get_rowstride(); x = y = w = 0
    for j in range(b.get_height()):
        for i in range(b.get_width()):
            k = j * r + i * n; h, l, s = colorsys.rgb_to_hls(d[k] / 255, d[k + 1] / 255, d[k + 2] / 255); g = s * (1 - abs(2 * l - 1)); g *= g; x += math.cos(h * 2 * math.pi) * g; y += math.sin(h * 2 * math.pi) * g; w += g
    return None if w < 12 or math.hypot(x, y) < .25 * w else round(math.degrees(math.atan2(y, x))) % 360
def shift():
    """how far the warm colours are turned: 0 = tiger orange"""
    f = conf("farbe", "auto")
    if SECRET or f == "orange": return 0
    if f.startswith("#"):
        try: r, g, b = (int(f[i:i + 2], 16) / 255 for i in (1, 3, 5)); h = colorsys.rgb_to_hls(r, g, b)[0] * 360
        except ValueError: return 0
    else:
        w = conf("wallpaper")
        if conf("farbevon") != w or not conf("farbewert"): q = wall_hue(w or os.path.join(walls(), "1-Tiger.png")); conf_set("farbewert", "24" if q is None else str(q)); conf_set("farbevon", w)
        h = float(conf("farbewert", "24") or 24)
    d = round(h - 24) % 360; return 0 if d < 9 or d > 351 else d
_sh = [None]
def tint(r, g, b, *a):
    """a warm colour in the colour of the system"""
    if _sh[0] is None: _sh[0] = shift()
    if not _sh[0]: return (r, g, b, *a)
    h, l, s = colorsys.rgb_to_hls(r, g, b); h = (h + _sh[0] / 360) % 1; k = max(0, 1 - abs(h * 360 - 132) / 62); return (*colorsys.hls_to_rgb(h, l * (1 - .14 * k) if s > .5 else l, s * (1 - .30 * k)), *a) # green shines strongest to the eye: a little calmer
KEEP = {"1a0b03", "150b05", "0a0503", "ffffff", "ffd9b4", "ffe0c4"}; RED = ("#ff6a45", "#e8330c")
def paint_css(t):
    """turns the colours of the style sheet and, in light mode, makes pale things dark and dark things light"""
    _sh[0] = shift(); r, g, b = tint(1, .46, .09); white = .3 * r + .6 * g + .1 * b < .44
    def col(r, g, b):
        r, g, b = tint(r, g, b); h, l, s = colorsys.rgb_to_hls(r, g, b)
        if LIGHT and not (s > .55 and .28 < l < .74): r, g, b = colorsys.hls_to_rgb(h, 1 - l * .93, s * .7)
        return [max(0, min(255, round(x * 255))) for x in (r, g, b)]
    def hx(m):
        q = m[1].lower(); q = "".join(c * 2 for c in q) if len(q) == 3 else q
        if "#" + q in RED: return m[0]
        if q in ("1a0b03", "150b05") and white: return "#ffffff"
        if q in KEEP: return "#" + q if q not in ("ffd9b4", "ffe0c4") else "#%02x%02x%02x" % tuple(round(x * 255) for x in tint(*(int(q[i:i + 2], 16) / 255 for i in (0, 2, 4))))
        return "#%02x%02x%02x" % tuple(col(*(int(q[i:i + 2], 16) / 255 for i in (0, 2, 4))))
    def ra(m):
        c = [int(x) for x in m[1].split(",")[:3]]; a = m[1].split(",")[3]
        return m[0] if LIGHT and c == [0, 0, 0] and m.start() > 9 and "shadow" in t[max(0, m.start() - 60):m.start()] else "rgba(%d,%d,%d,%s)" % (*col(*(x / 255 for x in c)), a)
    t = re.sub(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", hx, t); t = re.sub(r"rgba\(([\d., ]+)\)", ra, t)
    if LIGHT: o = "#%02x%02x%02x" % tuple(round(x * 255) for x in tint(.74, .29, 0)); t += ".card { background-color: rgba(255,255,255,.62); background-image: none; border-color: rgba(90,45,15,.13); box-shadow: 0 4px 14px rgba(90,45,15,.10); } .card:hover { background-color: rgba(255,255,255,.92); box-shadow: 0 7px 20px rgba(90,45,15,.16); } entry { background-color: rgba(255,255,255,.75); box-shadow: none; border-color: rgba(90,45,15,.24); } .orange { color: %s; } .dim { color: #7a675b; } button.flat.on label { color: #2a1408; } switch { background-color: rgba(90,45,15,.20); } scale trough, progressbar trough { background-color: rgba(90,45,15,.16); } menuitem:hover label { color: %s; }" % (o, "#fff" if white else "#1a0b03")
    if plain(): t += calm_css()
    c = corner(); return t + (".round { border-radius: 0 0 %dpx %dpx; } .round .side { border-radius: 0 0 0 %dpx; }" % (c, c, c) if c else "")
def calm_css():
    """quiet look: flat greys, one accent colour, small corners, no light effects"""
    hx = lambda c: "#%02x%02x%02x" % tuple(round(max(0, min(1, x)) * 255) for x in c); a = tint(.90, .36, .05); acc, hov, act = hx(a), hx([x + .07 for x in a]), hx([x * .84 for x in a]); txa = "#fff" if .3 * a[0] + .6 * a[1] + .1 * a[2] < .66 else "#1c1c1c"; soft = ",".join(str(round(x * 255)) for x in a)
    bg, side, card, line, fg, dim, btn, bth, fld, orange = ("#fafafa", "#ebebeb", "#ffffff", "#d3d3d3", "#242424", "#666666", "#e4e4e4", "#d8d8d8", "#ffffff", hx([x * .78 for x in a])) if LIGHT else ("#242424", "#2c2c2c", "#303030", "#3f3f3f", "#f2f2f2", "#b4b4b4", "#3d3d3d", "#494949", "#1b1b1b", hx([x + .16 for x in a]))
    return f"""
window, .bgd, dialog {{ background-color: {bg}; background-image: none; color: {fg}; }} window.glass {{ background-color: transparent; }} label {{ color: {fg}; }} .dim {{ color: {dim}; }} .orange {{ color: {orange}; font-weight: 500; }} .h1 {{ font-size: 23px; font-weight: 700; letter-spacing: 0; }} .h2 {{ font-size: 14.5px; font-weight: 600; }}
button, button.red, button.switchtile.on, .step.on {{ background-image: none; background-color: {acc}; border: 1px solid {act}; border-radius: 7px; box-shadow: none; padding: 6px 15px; font-weight: 600; transition: background-color 100ms ease; }} button label {{ color: {txa}; }} button:hover {{ background-image: none; background-color: {hov}; box-shadow: none; }} button:active {{ background-image: none; background-color: {act}; box-shadow: none; }} button:focus {{ box-shadow: 0 0 0 2px rgba({soft},.45); }}
button:disabled {{ background-image: none; background-color: {btn}; border-color: {line}; }} button:disabled label {{ color: {dim}; }} button.big {{ font-size: 15px; padding: 9px 26px; border-radius: 8px; }} button.red {{ background-color: #c7342b; border-color: #a3271f; }} button.red label {{ color: #fff; }} button.red:hover {{ background-color: #d8443a; }}
button.gray, combobox button {{ background-image: none; background-color: {btn}; border: 1px solid {line}; box-shadow: none; }} button.gray label {{ color: {fg}; font-weight: 500; }} button.gray:hover, combobox button:hover {{ background-image: none; background-color: {bth}; }} button.key {{ border-radius: 7px; font-size: 19px; }}
button.flat {{ background-image: none; background-color: transparent; border: none; border-radius: 7px; padding: 6px 10px; }} button.flat label {{ color: {fg}; }} button.flat:hover {{ background-color: rgba(128,128,128,.20); }} button.flat:active {{ background-color: rgba(128,128,128,.32); }} button.flat.on {{ background-image: none; background-color: rgba({soft},.24); box-shadow: none; }} button.flat.on label {{ color: {fg}; font-weight: 600; }} button.tile {{ border-radius: 10px; }} button.round {{ border-radius: 50%; }}
entry {{ background-color: {fld}; border: 1px solid {line}; border-radius: 7px; box-shadow: none; padding: 6px 11px; color: {fg}; caret-color: {fg}; }} entry:focus {{ border-color: {acc}; box-shadow: 0 0 0 1px {acc}; }}
.card, .card:hover {{ background-color: {card}; background-image: none; border: 1px solid {line}; border-radius: 10px; padding: 14px 16px; box-shadow: none; }} .hero, .hero:hover {{ background-image: none; background-color: {card}; border-color: {line}; border-radius: 10px; padding: 18px 20px; }}
.side {{ background-image: none; background-color: {side}; border-right: 1px solid {line}; padding: 10px 8px; }} .tool {{ background-image: none; background-color: {side}; border-bottom: 1px solid {line}; padding: 8px 10px; }}
switch {{ background-color: {bth}; border: 1px solid {line}; }} switch:checked {{ background-image: none; background-color: {acc}; border-color: {act}; }} switch slider {{ background-image: none; background-color: #fff; border: none; box-shadow: 0 1px 2px rgba(0,0,0,.35); }}
scale trough, progressbar trough {{ background-color: {bth}; border: none; min-height: 6px; }} scale highlight, progressbar progress {{ background-image: none; background-color: {acc}; min-height: 6px; }} scale slider {{ background-image: none; background-color: #fff; min-width: 17px; min-height: 17px; box-shadow: 0 1px 3px rgba(0,0,0,.45); }} progressbar.bigbar trough, progressbar.bigbar progress {{ min-height: 10px; border-radius: 5px; border: none; box-shadow: none; }}
scrolledwindow, viewport, iconview, list, treeview, textview, textview text {{ color: {fg}; }} list row {{ border-radius: 7px; }} list row:hover {{ background-color: rgba(128,128,128,.15); }} scrollbar slider {{ background-color: rgba(140,140,140,.55); }} scrollbar slider:hover {{ background-color: rgba(140,140,140,.85); }}
menu, .context-menu {{ background-color: {card}; background-image: none; border: 1px solid {line}; border-radius: 9px; padding: 5px; }} menuitem {{ color: {fg}; border-radius: 6px; padding: 6px 13px; }} menuitem:hover {{ background-image: none; background-color: {acc}; }} menuitem:hover label {{ color: {txa}; }} tooltip {{ background-color: #1b1b1b; border: 1px solid #444; border-radius: 6px; }} tooltip label {{ color: #f2f2f2; }}
calendar {{ background-color: transparent; color: {fg}; }} calendar:selected {{ background-image: none; background-color: {acc}; color: {txa}; border-radius: 6px; }} check, radio {{ background-color: {fld}; border: 1px solid {dim}; }} check:checked, radio:checked {{ background-image: none; background-color: {acc}; border-color: {act}; color: {txa}; }} check {{ border-radius: 4px; }}
.chip {{ background-color: rgba(128,128,128,.28); }} .chip image {{ color: {fg}; }} button.switchtile {{ background-image: none; background-color: {btn}; border: 1px solid {line}; border-radius: 10px; box-shadow: none; }} button.switchtile:hover {{ background-image: none; background-color: {bth}; }} button.switchtile .ts {{ color: {dim}; }} button.switchtile.on {{ background-color: {acc}; border-color: {act}; }} button.switchtile.on label, button.switchtile.on .ts {{ color: {txa}; }} button.switchtile.on .chip {{ background-color: rgba(0,0,0,.25); }} button.switchtile.on .chip image {{ color: #fff; }}
.step {{ background-color: {btn}; }} .step.on {{ color: {txa}; }} .bar button.flat {{ padding: 1px 10px; border-radius: 6px; }} .pop {{ padding: 16px; }} notebook, notebook stack {{ background-color: {bg}; }}
"""
NOUNS = {w.lower(): w for w in "Internet Update Updates Server System Windows Festplatte Ordner Datei Dateien Bild App Apps Antivirus PIN PC USB TigerCoreOS Passwort Spiel Neustart Einstellungen Store RAM WLAN Java Minecraft Desktop ALLES GB ISO OK".split()}
def quiet(t):
    """BUTTON TEXT -> Button text in the quiet look"""
    if not isinstance(t, str) or len(t) < 4 or not t.isupper() or not plain(): return t
    r = " ".join(NOUNS.get(w.lower().strip("…,."), w.lower()) if not (w.strip("…,.") in ("OK", "PIN", "PC")) else w for w in t.split(" ")); return r[:1].upper() + r[1:]
def corner():
    try: return max(0, min(24, int(conf("ecken") or (12 if plain() else 17))))
    except ValueError: return 12
def look_line(): return f"look {shift()} {1 if conf('hell') == '1' else 0} {corner()} {conf('glas', '100') or 100} {int(plain())}"
_css = None
def css_load():
    global _css, LIGHT; LIGHT = conf("hell") == "1" and NAME != "tiger-shell" and not SECRET; scr = Gdk.Screen.get_default(); Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", not LIGHT)
    p = Gtk.CssProvider(); p.load_from_data((paint_css(neon_css(CSS)).replace("\"Noto Sans\"", "\"" + (conf("font") or "Noto Sans").replace(chr(34), "") + "\"") + ("label { font-weight: 600; }" if conf("bold") == "1" else "") + ("scrollbar slider { min-width: 12px; }" if conf("bigscroll") == "1" else "")).encode())
    if _css: Gtk.StyleContext.remove_provider_for_screen(scr, _css)
    _css = p; Gtk.StyleContext.add_provider_for_screen(scr, p, 800); mark_css(); [w.queue_draw() for w in Gtk.Window.list_toplevels()]
def rounded(w):
    """lower corners: the window leaves them free, tigerwm draws the frame around"""
    v = w.get_screen().get_rgba_visual()
    if not v or not corner(): return w
    w.set_visual(v); cls(w, "round")
    def state(_, e): c = w.get_style_context(); (c.remove_class if e.new_window_state & (Gdk.WindowState.MAXIMIZED | Gdk.WindowState.FULLSCREEN | Gdk.WindowState.TILED) else c.add_class)("round"); GLib.idle_add(area)
    def area(*_):
        g = w.get_window()
        if not g: return False
        W, H = g.get_width(), g.get_height(); r = cairo.Region(cairo.RectangleInt(0, 0, W, H))
        if w.get_style_context().has_class("round"): c = corner() + 1; [r.subtract(cairo.RectangleInt(x, H - c, c, c)) for x in (0, W - c)]
        g.set_opaque_region(r); return False
    w.connect("window-state-event", state); w.connect_after("size-allocate", area); w.connect("map-event", area); return w
def neon_css(t):
    for a, b in NEON.items() if SECRET else (): t = t.replace(a, b)
    return t
class Tr:
    def __init__(s, lang=""):
        s.lang = lang or "de"; b = s.lang.split("_")[0]; b = {"gsw": "de", "nds": "de", "lb": "de", "hsb": "de", "dsb": "de", "ca": "es", "gl": "es", "ast": "es", "oc": "fr", "br": "fr"}.get(b, b); s.on = b != "de"; s.d = {}; s.p = []; s.pre = []; s.c = {}
        if not s.on: return
        t = ldata()["texts"]; s.d = {**t.get("en", {}), **t.get(b, {})}
        for k in s.d:
            if "{}" in k: s.p.append((re.compile("^" + "(.+?)".join(re.escape(x) for x in k.split("{}")) + "$", re.S), s.d[k]))
            elif k.endswith(": "): s.pre.append(k)
    def __call__(s, t):
        if not s.on or not isinstance(t, str) or not t: return t
        r = s.d.get(t)
        if r is not None: return r
        if t not in s.c:
            if len(s.c) > 3000: s.c.clear()
            r = t
            for x, y in s.p:
                m = x.match(t)
                if m: r = y.format(*[s.d.get(g, g) for g in m.groups()]) if y.count("{}") == len(m.groups()) else t; break
            else:
                for k in s.pre:
                    if t.startswith(k): r = s.d[k] + s(t[len(k):]); break
            s.c[t] = r
        return s.c[t]
tr = Tr(conf("lang"))
def date(t, short=False):
    """day and date in the chosen language; t from time.localtime()"""
    q = ldata()["dates"]; x = q.get(tr.lang) or q.get(tr.lang.split("_")[0]) or q.get("de")
    if not x: return f"{t.tm_mday}.{t.tm_mon}."
    d, m = (x["a"], x["b"]) if short else (x["d"], x["m"]); d, m = d[t.tm_wday], m[t.tm_mon - 1]
    if x["md"] == 2: return f"{t.tm_mon}月{t.tm_mday}日 {d}"
    if x["md"] == 3: return f"{t.tm_mon}월 {t.tm_mday}일 {d}"
    if x["md"]: return f"{d}, {m} {t.tm_mday}"
    dot = "." if tr.lang.split("_")[0] in ("de", "gsw", "da", "nb", "nn", "fi", "cs", "sk", "sl", "hr", "bs", "sr", "et", "lv", "hu", "is", "fo", "lb", "hsb", "dsb") else ""
    if short: return f"{d.rstrip('.')}{'.' if dot else ''} {t.tm_mday}{dot} {m}"
    return f"{d}, {t.tm_mday}{dot} {m}"
def dn(a): return tr(a.get_display_name() or "")
for _c, _f in ((Gtk.Label, "set_text"), (Gtk.Button, "set_label"), (Gtk.Window, "set_title"), (Gtk.Widget, "set_tooltip_text")):
    setattr(_c, _f, (lambda o, q: lambda s, t: o(s, q(tr(t))))(getattr(_c, _f), quiet if _f == "set_label" else lambda t: t))
MARKS = [("Tiger", "#ff7a18"), ("Gold", "#ffc020"), ("Rot", "#f0402c"), ("Pink", "#ff5fa8"), ("Lila", "#a56bff"), ("Blau", "#3d9bff"), ("Türkis", "#22c7c0"), ("Grün", "#58c645"), ("Weiß", "#f2eee9")]
def mark():
    """colour of selections as (r, g, b) between 0 and 1"""
    h = "#12e6e0" if SECRET else conf("mark") or "#%02x%02x%02x" % tuple(round(x * 255) for x in tint(1, .478, .094)); h = h if re.fullmatch(r"#[0-9a-fA-F]{6}", h) else "#ff7a18"; return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
_mp = None
def mark_css():
    global _mp; m = mark(); a = ",".join(str(int(x * 255)) for x in m); fg = "#150b05" if m[0] * .3 + m[1] * .6 + m[2] * .1 > .45 else "#fff"; scr = Gdk.Screen.get_default()
    if _mp: Gtk.StyleContext.remove_provider_for_screen(scr, _mp)
    _mp = Gtk.CssProvider(); _mp.load_from_data(f"entry selection, textview text selection, label selection, selection {{ background-color: rgb({a}); color: {fg}; }} iconview:selected, list row:selected {{ background-color: rgba({a},.45); color: #fff; border-radius: 16px; }} rubberband, .rubberband, iconview rubberband {{ background-color: rgba({a},.22); border: 1.5px solid rgb({a}); border-radius: 6px; }}".encode()); Gtk.StyleContext.add_provider_for_screen(scr, _mp, 850)
def init(name):
    GLib.set_prgname(name); GLib.set_application_name("TigerCoreOS")
    global NAME; NAME = name; s = Gtk.Settings.get_default(); s.set_property("gtk-theme-name", "Adwaita"); s.set_property("gtk-icon-theme-name", "TigerIcons"); s.set_property("gtk-font-name", "Noto Sans 11"); s.set_property("gtk-cursor-theme-name", pointer()[0]); s.set_property("gtk-cursor-theme-size", pointer()[1]); s.set_property("gtk-double-click-time", int(conf("dbl", "400") or 400)); s.set_property("gtk-cursor-blink", conf("blink", "1") == "1"); s.set_property("gtk-overlay-scrolling", conf("bigscroll") != "1"); s.set_property("gtk-enable-animations", conf("anim", "1") != "0")
    try: s.set_property("gtk-xft-dpi", int(96 * 1024 * max(.7, min(1.6, float(conf("text") or 1)))) if name != "tiger-shell" else 96 * 1024)
    except ValueError: pass
    css_load(); last = [look_line() + conf("mark")]
    def seen(*_): # another window changed the look
        n = look_line() + conf("mark"); n != last[0] and (last.__setitem__(0, n), css_load()); return True
    GLib.timeout_add(900, seen)
def cls(w, *c):
    for x in c: w.get_style_context().add_class(x)
    return w
def label(t, *c, **k):
    l = Gtk.Label(label=tr(t), xalign=k.get("x", 0)); cls(l, *c)
    if k.get("wrap"): l.set_line_wrap(True); l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR); l.set_max_width_chars(k.get("chars", 44))
    if k.get("ell"): l.set_ellipsize(Pango.EllipsizeMode.END); l.set_max_width_chars(k["ell"])
    return l
def button(t, fn, *c, **k):
    b = Gtk.Button(label=quiet(tr(t))) if t else Gtk.Button()
    if k.get("icon"): b.set_image(icon(k["icon"], k.get("size", 20))); b.set_always_show_image(True)
    if k.get("tip"): b.set_tooltip_text(k["tip"])
    cls(b, *c); b.connect("clicked", lambda *_: fn()); return b
PALE = {"view-grid", "weather-clear-night", "network-wireless", "audio-volume-high", "input-mouse", "input-keyboard", "system-shutdown", "user-trash", "drive-harddisk"} # white pictures: in light mode the dark line version
def icon(n, size=24):
    if LIGHT and isinstance(n, str) and n in PALE: n += "-symbolic"
    i = Gtk.Image.new_from_gicon(n, Gtk.IconSize.DIALOG) if isinstance(n, Gio.Icon) else (Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(n, size, size)) if n.startswith("/") else Gtk.Image.new_from_icon_name(n, Gtk.IconSize.DIALOG))
    i.set_pixel_size(size); return i
def box(v=False, s=8, *w, **k):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if v else Gtk.Orientation.HORIZONTAL, spacing=s)
    for x in w: b.pack_start(x, k.get("expand", False), k.get("expand", False), 0)
    return b
def scroll(w, h=True):
    s = Gtk.ScrolledWindow(); s.set_policy(Gtk.PolicyType.NEVER if h else Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC); s.add(w); return s
def shell_window(title, *c):
    w = Gtk.Window(title=title); w.set_decorated(False); w.set_resizable(False); cls(w, "glass"); w.set_app_paintable(True); v = w.get_screen().get_rgba_visual()
    if v: w.set_visual(v)
    return w
def run(*a):
    try: return subprocess.run(a, capture_output=True, text=True, timeout=12).stdout.strip()
    except Exception: return ""
def go(cmd):
    if isinstance(cmd, str): cmd = ["sh", "-c", cmd]
    try: subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e: print(e, file=sys.stderr)
def down(what="reboot"):
    """show the TigerCoreOS picture right away and keep it until the PC is off"""
    WM().send("ende"); GLib.timeout_add(420, lambda: go(["systemctl", what]) and False)
def launch(app, files=None):
    try: app.launch(files or [], Gdk.Display.get_default().get_app_launch_context()); return True
    except GLib.Error as e: say("Das ließ sich nicht starten", str(e.message)); return False
def say(t, m=""): go(["notify-send", "-a", "TigerCoreOS", tr(t), tr(m)])
class WM:
    """line protocol of tigerwm"""
    def __init__(s, on=None):
        s.on = on; s.buf = b""; s.tmp = []; s.wins = []; s.k = socket.socket(socket.AF_UNIX); s.ok = True
        try: s.k.connect(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "tigerwm.sock"))
        except OSError: s.ok = False; return
        GLib.io_add_watch(s.k.fileno(), GLib.IO_IN | GLib.IO_HUP, s.read)
    def send(s, t):
        if s.ok:
            try: s.k.sendall((t + "\n").encode())
            except OSError: s.ok = False
    def read(s, *_):
        try: d = s.k.recv(65536)
        except OSError: d = b""
        if not d: s.ok = False; s.on and s.on("gone"); return False
        s.buf += d
        while b"\n" in s.buf:
            l, s.buf = s.buf.split(b"\n", 1); l = l.decode(errors="replace")
            if l.startswith("win\t"): f = l.split("\t", 5); s.tmp.append(dict(id=int(f[1]), focus=f[2] == "1", min=f[3] == "1", app=f[4], title=f[5]))
            elif l == "end": s.wins, s.tmp = s.tmp, []; s.on and s.on("windows")
            elif l == "changed": s.send("list")
            else: s.on and s.on(l)
        return True
PAGES = (("look", "Aussehen", "preferences-desktop-wallpaper", "hintergrund bild farbe markieren sperrbildschirm wallpaper"), ("desk", "Desktop", "user-desktop", "symbole apps uhr"), ("dock", "Dock", "view-grid", "symbole verstecken hüpfen"), ("bar", "Leiste und Uhr", "preferences-system-time", "datum sekunden widget"), ("windows", "Fenster", "preferences-system-windows", "animation knöpfe tempo"), ("text", "Schrift", "preferences-desktop-font", "groß fett schriftart scroll"), ("night", "Nachtlicht", "weather-clear-night", "augen warm blau"), ("gaming", "Gaming", "applications-games", "spiele nvidia treiber fps minecraft grafik 3d schnell labymod fps ruckelt langsam"), ("code", "Programmieren", "applications-development", "python java c++ git projekt code"), ("grub", "Start-Menü", "drive-harddisk", "grub boot windows mint starten auswahl"), ("lang", "Sprache", "preferences-desktop-locale", "language deutsch english"), ("users", "Benutzer", "system-users", "passwort pin konto"), ("internet", "Internet", "network-wireless", "wlan wifi"), ("sound", "Ton", "audio-volume-high", "lautstärke mikrofon"), ("screen", "Bildschirme", "video-display", "monitor auflösung zweiter helligkeit"), ("mouse", "Maus", "input-mouse", "zeiger schnell turbo klick style aussehen größe cursor"), ("keys", "Tastatur", "input-keyboard", "tasten kürzel"), ("notes", "Nachrichten", "preferences-system-notifications", "stören"), ("start", "Autostart", "system-run", "apps starten"), ("defs", "Standard-Apps", "preferences-desktop-default-applications", "browser öffnen"), ("power", "Energie", "battery", "akku leistung gaming"), ("disk", "Speicher", "drive-harddisk", "platz aufräumen"), ("time", "Uhrzeit", "preferences-system-time", "zeitzone"), ("schutz", "Schutz", "security-high", "virus antivirus firewall"), ("secret", "Geheim-Modus", "dialog-password", "pin rechner secret"), ("update", "Updates", "system-software-update", "version"), ("punkte", "Zeitmaschine", "document-revert", "zurück sicherung backup wiederherstellen kaputt"), ("about", "Über", SHARE + "/badge.png", "name pc prozessor"))
LIVES = {"1-Tiger": 1, "2-": 7, "3-": 7, "4-": 7, "5-": 7, "6-": 7, "7-Nordlicht": 2, "8-Abendrot": 4, "9-Weltall": 3, "10-Neon": 5, "11-": 4, "12-Ultimate": 4}
def live_line():
    """which lights belong to the picture: embers, snow, stars, gold dust, neon, bubbles or simple dust"""
    if conf("live", "1") != "1" or SECRET: return "live 0"
    n = os.path.basename(conf("wallpaper") or "1-Tiger.png"); k = 6 if "zean" in n else next((v for a, v in LIVES.items() if n.startswith(a)), 7); return f"live {k}"
POINTERS = (("TigerCore", "Tiger"), ("TigerCore-Nacht", "Nacht"), ("TigerCore-Weiss", "Weiß"), ("TigerCore-Gold", "Gold"), ("TigerCore-Neon", "Neon"), ("TigerCore-Eis", "Eis"), ("TigerCore-Lava", "Lava"), ("TigerCore-Kralle", "Kralle"), ("TigerCore-Pixel", "Pixel"), ("TigerCore-Schwert", "Schwert"))
def pointer():
    """(name, size) of the chosen mouse pointer"""
    n = conf("maus") or "TigerCore"; z = conf("mausgr"); return n if os.path.isdir(f"/usr/share/icons/{n}/cursors") else "TigerCore", int(z) if z.isdigit() and 16 <= int(z) <= 96 else 32
def pointer_env():
    """for all programs started from now on: our own, those of others and Flatpaks"""
    n, z = pointer(); os.environ["XCURSOR_THEME"], os.environ["XCURSOR_SIZE"] = n, str(z); d = os.path.expanduser("~/.icons/default"); f = d + "/index.theme"; t = f"[Icon Theme]\nInherits={n}\n"
    try:
        if not os.path.exists(f) or open(f).read() != t: os.makedirs(d, exist_ok=True); open(f, "w").write(t)
        src = Gio.SettingsSchemaSource.get_default().lookup("org.gnome.desktop.interface", True)
        if src: g = Gio.Settings.new("org.gnome.desktop.interface"); g.set_string("cursor-theme", n); g.set_int("cursor-size", z)
    except (OSError, GLib.Error): pass
    return f"cursor {n} {z}"
HIDE = {"liveinst.desktop", *([] if "rd.live.image" in open("/proc/cmdline").read() else ["tiger-setup.desktop"]), "org.gnome.Software.desktop", "org.pulseaudio.pavucontrol.desktop", "nm-connection-editor.desktop", "org.freedesktop.Xwayland.desktop"}
ALIAS = {"anaconda": "liveinst"}
SAPPS = ["tiger-meteor.desktop", "tiger-code.desktop", "tiger-malen.desktop", "tiger-hacker.desktop", "tiger-regen.desktop"]
def apps():
    r = [Gio.DesktopAppInfo.new(i) for i in SAPPS] if SECRET else []
    r += [a for a in Gio.AppInfo.get_all() if a.should_show() and a.get_id() not in HIDE]; return sorted(r, key=lambda a: (a.get_display_name() or "").lower())
def app_for(wid):
    wid = ALIAS.get(wid, wid)
    w = (wid or "").lower()
    for n in (wid, w, w.replace(" ", "-")):
        try: return Gio.DesktopAppInfo.new(n + ".desktop")
        except TypeError: pass
    for a in apps():
        if (a.get_startup_wm_class() or "").lower() == w or a.get_id().lower().rsplit(".desktop", 1)[0].split(".")[-1] == w or os.path.basename(a.get_executable() or "") == w: return a
    return None
def conf_set(key, v):
    k = GLib.KeyFile()
    try: k.load_from_file(CONF, GLib.KeyFileFlags.NONE)
    except GLib.Error: pass
    k.set_string("Tiger", key, v); os.makedirs(os.path.dirname(CONF), exist_ok=True); k.save_to_file(CONF)
def human(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB": return (f"{n:.0f} {u}" if u in ("B", "KB") else f"{n:.1f} {u}").replace(".", ",")
        n /= 1024
def rrect(c, x, y, w, h, r):
    c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2); c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
UPD = os.environ.get("TIGER_UPD_TEST") or "/var/lib/tigercore"
def updates():
    """what the update services wrote down: list of (package, version), state of the search and of the download"""
    def rd(n):
        try: return open(os.path.join(UPD, n)).read().strip()
        except OSError: return ""
    return dict(list=[tuple(l.split("\t")[:3]) for l in rd("update-list").splitlines() if "\t" in l], check=rd("check-state"), state=rd("update-state"))

def face_pic(z):
    """picture of the user, round; without one the first letter"""
    import cairo; a = Gtk.DrawingArea(); a.set_size_request(z, z); a.set_valign(3); f = os.path.expanduser("~/.config/tiger-profil.png"); a.show()
    def draw(w, c):
        c.arc(z / 2, z / 2, z / 2 - 1, 0, 7)
        try: p = Gdk.cairo_surface_create_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(f, z, z, True), 1, None); c.set_source_surface(p, 0, 0); c.fill_preserve()
        except GLib.Error:
            g = cairo.LinearGradient(0, 0, z, z); g.add_color_stop_rgb(0, *tint(1, .70, .31)); g.add_color_stop_rgb(1, *tint(.95, .33, .03)); c.set_source(g); c.fill(); n = GLib.get_real_name(); n = (n if n not in ("", "Unknown") else GLib.get_user_name())[:1].upper(); c.select_font_face("Noto Sans", 0, 1); c.set_font_size(z * .48); e = c.text_extents(n); c.move_to(z / 2 - e[2] / 2 - e[0], z / 2 - e[3] / 2 - e[1]); c.set_source_rgb(1, 1, 1); c.show_text(n); c.new_path(); c.arc(z / 2, z / 2, z / 2 - 1, 0, 7)
        c.set_source_rgba(1, 1, 1, .45); c.set_line_width(1.5); c.stroke(); return False
    a.connect("draw", draw); return a
