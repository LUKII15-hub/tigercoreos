"""mouse pointers of TigerCoreOS: ten looks from one set of drawings (own shapes)"""
import io, math, os, shutil, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
OUT = sys.argv[1]; SZ = (24, 32, 48, 64, 96); N = 8
TIG = "M4.2 4.2 L27.2 16.6 L14.6 18.8 L9 28.6 Z"; CLASSIC = "M5 3 L5 25.2 L10.6 20.2 L14.2 28.6 L18.6 26.7 L15 18.5 L22.8 18 Z"; ROUND = "M5.4 4.6 Q4.6 2.9 6.4 3.6 L26.6 13.2 Q28.6 14.4 26.4 15.3 L17.6 18 Q16.6 18.4 16.2 19.4 L12.8 27.8 Q11.8 29.8 10.9 27.6 Z"
# outer rim, inner rim, filling, arrow shape
STY = {"TigerCore-Nacht": ("#ffffff", "#ffffff", "#111111", CLASSIC), "TigerCore-Weiss": ("#1a1a1a", "#1a1a1a", "#ffffff", CLASSIC), "TigerCore-Gold": ("#6b4a08", "#ffe9a0", "url(#gold)", TIG), "TigerCore-Neon": ("#ff2bd0", "#7df9ff", "#160420", ROUND), "TigerCore-Eis": ("#0b66c2", "#d6f4ff", "url(#eis)", ROUND), "TigerCore-Lava": ("#3a0500", "#ffcf4a", "url(#lava)", TIG), "TigerCore-Kralle": ("#1a0d06", "#ffdf9a", "url(#tig)", None), "TigerCore-Pixel": ("#101010", "#101010", "#ffffff", "pixel"), "TigerCore-Schwert": ("#1b1b2a", "#1b1b2a", "#7fe9e0", "sword")}
DEF = '<defs><linearGradient id="gold" x1="0" y1="0" x2=".8" y2="1"><stop offset="0" stop-color="#fff0b0"/><stop offset=".45" stop-color="#eab52f"/><stop offset=".6" stop-color="#c98a12"/><stop offset="1" stop-color="#f6cf5a"/></linearGradient><linearGradient id="eis" x1="0" y1="0" x2=".7" y2="1"><stop offset="0" stop-color="#f4fdff"/><stop offset=".5" stop-color="#8fdcff"/><stop offset="1" stop-color="#3a9cf0"/></linearGradient><linearGradient id="lava" x1="0" y1="0" x2=".5" y2="1"><stop offset="0" stop-color="#ffe15a"/><stop offset=".45" stop-color="#ff6a12"/><stop offset="1" stop-color="#b31205"/></linearGradient><linearGradient id="tig" x1="0" y1="0" x2=".6" y2="1"><stop offset="0" stop-color="#ffc05c"/><stop offset=".5" stop-color="#ff7a18"/><stop offset="1" stop-color="#e8420c"/></linearGradient></defs>'
PX = ["X", "XX", "X.X", "X..X", "X...X", "X....X", "X.....X", "X......X", "X.......X", "X........X", "X.....XXXXX", "X..X..X", "X.X X..X", "XX  X..X", "X    X..X", "     X..X", "      XX"]
SW = ["KKK", "KWWK", "KWCCK", " KWCCK", "  KWCCK", "   KWCCK", "    KWCCK  KK", "     KWCCKKGK", "      KWCKGGK", "       KKGGK", "      KKGGKK", "      KGGKBBK", "       KK KBBK", "           KBBK", "            KK"]
def pix(rows, col, q=1.75, x0=2, y0=1.6): return "".join(f'<rect x="{x0 + i * q:.2f}" y="{y0 + j * q:.2f}" width="{q + .04:.2f}" height="{q + .04:.2f}" fill="{col[c]}"/>' for j, r in enumerate(rows) for i, c in enumerate(r) if c != " ")
def look(o, m, f, shape):
    two = lambda p, w=1.2, fw=3.2: f'<path d="{p}" stroke="{o}" stroke-width="{fw}" stroke-linejoin="round" fill="{o}"/><path d="{p}" stroke="{m}" stroke-width="{w}" stroke-linejoin="round" fill="{f}"/>'
    if shape == "pixel": arrow = pix(PX, {"X": o, ".": f})
    elif shape == "sword": arrow = pix(SW, {"K": o, "W": "#e8fffc", "C": "#54d8cd", "G": "#c9952b", "B": "#7a4a22"}, 1.9)
    elif shape is None: arrow = "".join(two(p, .7, 2.6) for p in ("M4 4 Q8.5 13 5.6 23 Q2.6 13 4 4Z", "M5 3.6 Q16 12.5 16.4 27 Q8.6 16.5 5 3.6Z", "M6 3 Q21 8.5 26 21.5 Q13.5 13.5 6 3Z"))
    else: arrow = two(shape, 1.5, 3.6)
    hand = two("M11.2 17.6 V5.6 C11.2 2.6 15.4 2.6 15.4 5.6 V12.4 C15.8 10.6 19.2 10.8 19.4 13 C20.2 11.8 23 12.2 23.2 14.2 C24.2 13.2 27 13.8 27 16.4 V21.4 C27 26.6 24 29.4 19 29.4 C14.6 29.4 12.8 27.4 11 24.4 L6.6 18.2 C5.2 15.8 8 14 9.8 16Z", .9) + f'<path d="M15.4 12v5.4M19.4 13v4.6M23.2 14.4v3.6" stroke="{o}" stroke-width="1.1" stroke-linecap="round" fill="none"/>'
    def ring(cx, cy, r, i):
        a = i / N * 360; L = 2 * math.pi * r; return f'<g transform="rotate({a:.1f} {cx} {cy})" fill="none" stroke-linecap="round"><circle cx="{cx}" cy="{cy}" r="{r}" stroke="{o}" stroke-width="{r * .62:.2f}"/><circle cx="{cx}" cy="{cy}" r="{r}" stroke="{m if f == o or f[0] == "u" else f}" stroke-width="{r * .3:.2f}" stroke-dasharray="{L * .3:.2f} {L * .7:.2f}"/></g>'
    dbl = lambda r: f'<g transform="rotate({r} 16 16)">' + two("M16 3 L21.5 9.5 L17.8 9.5 L17.8 22.5 L21.5 22.5 L16 29 L10.5 22.5 L14.2 22.5 L14.2 9.5 L10.5 9.5Z", .9) + "</g>"
    fill = m if f[0] == "u" else f; no = f'<g fill="none"><circle cx="16" cy="16" r="10" stroke="{o}" stroke-width="6"/><path d="M9 9L23 23" stroke="{o}" stroke-width="6"/><circle cx="16" cy="16" r="10" stroke="{fill}" stroke-width="3"/><path d="M9 9L23 23" stroke="{fill}" stroke-width="3"/></g>'; h = (2, 2) if shape in ("pixel", "sword") else (5, 3) if shape == CLASSIC else (4, 4)
    return {"default": ([arrow], *h, "left_ptr arrow top_left_arrow"), "pointer": ([hand], 13, 3, "hand hand1 hand2 pointing_hand 9d800788f1b08800ae810202380a0822 e29285e634086352946a0e7090d73106"), "wait": ([ring(16, 16, 9.5, i) for i in range(N)], 16, 16, "watch"), "progress": ([arrow + ring(26, 6.5, 3.9, i) for i in range(N)], *h, "left_ptr_watch half-busy 00000000000000020006000e7e9ffc3f 08e8e1c95fe2fc01f976f1e063a24ccd 3ecb610c1bf2410f44200f48c40d3599"),
        "text": ([two("M11 4 H14.6 L16 5 L17.4 4 H21 V6.6 H17.4 V25.4 H21 V28 H17.4 L16 27 L14.6 28 H11 V25.4 H14.6 V6.6 H11Z", .7)], 16, 16, "xterm ibeam"), "crosshair": ([two("M14.8 3 H17.2 V14.8 H29 V17.2 H17.2 V29 H14.8 V17.2 H3 V14.8 H14.8Z", .7)], 16, 16, "cross tcross"), "not-allowed": ([no], 16, 16, "forbidden no-drop circle crossed_circle 03b6e0fcb3499374a867c041f52298f0"), "all-scroll": ([dbl(0) + dbl(90)], 16, 16, "move fleur size_all"),
        "ns-resize": ([dbl(0)], 16, 16, "n-resize s-resize size_ver sb_v_double_arrow v_double_arrow top_side bottom_side row-resize split_v"), "ew-resize": ([dbl(90)], 16, 16, "e-resize w-resize size_hor sb_h_double_arrow h_double_arrow left_side right_side col-resize split_h"), "nwse-resize": ([dbl(-45)], 16, 16, "nw-resize se-resize size_fdiag top_left_corner bottom_right_corner"), "nesw-resize": ([dbl(45)], 16, 16, "ne-resize sw-resize size_bdiag top_right_corner bottom_left_corner")}
def png(body, s):
    SH = 'shape-rendering="crispEdges"' if "<rect" in body else ""; return Image.open(io.BytesIO(subprocess.run(["rsvg-convert", "-w", str(s), "-h", str(s)], input=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" {SH}>{DEF}{body}</svg>'.encode(), capture_output=True, check=True).stdout)).convert("RGBA")
def xcur(path, ims):
    """the file format of X11 pointers"""
    toc = b""; dat = b""; pos = 16 + 12 * len(ims)
    for s, x, y, im, d in ims:
        r, g, b, a = im.split(); pre = Image.merge("RGBA", [Image.composite(c, Image.new("L", im.size), Image.new("L", im.size, 255)) for c in (b, g, r)] + [a]).tobytes(); al = a.tobytes(); q = bytearray(pre)
        for i, k in enumerate(al):
            if k < 255: j = i * 4; q[j] = q[j] * k // 255; q[j + 1] = q[j + 1] * k // 255; q[j + 2] = q[j + 2] * k // 255
        toc += struct.pack("<III", 0xfffd0002, s, pos + len(dat)); dat += struct.pack("<9I", 36, 0xfffd0002, s, 1, s, s, x, y, d) + bytes(q)
    open(path, "wb").write(b"Xcur" + struct.pack("<III", 16, 0x10000, len(ims)) + toc + dat)
def make(t):
    n, a = t; d = f"{OUT}/{n}"; shutil.rmtree(d, ignore_errors=True); os.makedirs(d + "/cursors"); pv = None
    for c, (fr, hx, hy, al) in look(*a).items():
        xcur(f"{d}/cursors/{c}", [(s, int(hx * s / 32), int(hy * s / 32), png(b, s), 80 if len(fr) > 1 else 0) for s in SZ for b in fr])
        for x in al.split(): os.symlink(c, f"{d}/cursors/{x}")
        if c == "default": png(fr[0], 96).save(d + "/bild.png")
    open(d + "/index.theme", "w").write(f"[Icon Theme]\nName={n}\nComment=TigerCoreOS Mauszeiger\nInherits=TigerCore\n"); return n
with ThreadPoolExecutor(2) as p: print(*p.map(make, STY.items()))
