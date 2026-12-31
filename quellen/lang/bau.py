"""texts + babel -> overlay2/usr/share/tigercore/lang.json"""
import json
from babel import Locale
rows = [l.rstrip("\n").split("|") for l in open("lang/kern.txt")]; head = rows[0][1:]
T = {h: {} for h in head}
for r in rows[1:]:
    for h, t in zip(head, r[1:]): T[h][r[0]] = t
for l in open("lang/en.txt"):
    a, b = l.rstrip("\n").split("|"); T["en"].setdefault(a, b)
codes = """de en fr es it pt nl pl tr ru uk ar fa he ur ps ku ckb sd ug hi bn pa gu mr ne ta te kn ml si or as sa th lo km my ka hy am ti ja ko zh zh_Hant yue vi id ms jv su fil ceb el bg mk sr sr_Latn hr bs sl sk cs hu ro sq lt lv et fi sv nb nn da is fo ga gd cy br kw gv eu ca gl ast oc rm lb fy gsw nds hsb dsb be kk ky uz tg tk az mn tt ce os ba cv sw ha yo ig zu xh af so om rw rn lg ln sn st tn ts wo ff bm ee ak mg mt eo ia yi haw mi to qu gn ks kok mai doi mni sat lij sc fur pt_BR es_MX en_GB fr_CA nso ss ve nr ki kln luo mas mer kam guz ses dje kab zgh sg nd ii bo dz chr""".split()
name = {"tl": 0}; L = []; D = {}
de, en = Locale("de"), Locale("en")
for c in dict.fromkeys(codes):
    try: l = Locale.parse(c)
    except Exception: continue
    n = l.get_display_name(l) or l.english_name
    if n.isascii() and l.language not in ("en",) and n == c: continue
    L.append([c, (n if c == "ka" else n[:1].upper() + n[1:]), l.get_display_name(de) or "", l.english_name or ""])
    f = str(l.date_formats["full"].pattern)
    D[c] = dict(d=[l.days["format"]["wide"][i] for i in range(7)], a=[l.days["format"]["abbreviated"][i] for i in range(7)], m=[l.months["format"]["wide"][i] for i in range(1, 13)], b=[l.months["format"]["abbreviated"][i] for i in range(1, 13)], md=1 if f.find("M") < f.find("d", f.find("M") if False else 0) and f.find("M") >= 0 else 0)
    if c.startswith(("zh", "ja", "yue")): D[c]["md"] = 2
    if c.startswith("ko"): D[c]["md"] = 3
hello = "Hallo|Hello|Bonjour|Hola|Ciao|Olá|Merhaba|Привіт|Привет|Cześć|مرحبا|你好|こんにちは|안녕하세요|नमस्ते|Γειά σου|שלום|Hej|Hei|Halló|Ahoj|Szia|Salut|Здравей|Bok|Zdravo|Sveiki|Labas|Tere|سلام|สวัสดี|Xin chào|Halo|Kamusta|Habari|Sawubona|გამარჯობა|Բարեւ|ሰላም|হ্যালো|வணக்கம்|హలో|سلام علیکم|Сәлем|Salom|Salam|Сайн уу|Dia dhuit|Helo|Kaixo|Përshëndetje|Saluton|Aloha|Kia ora|မင်္ဂလာပါ|សួស្តី|ආයුබෝවන්|Moien|Grüezi|Moin".split("|")
json.dump(dict(texts=T, langs=L, dates=D, hello=hello), open("overlay2/usr/share/tigercore/lang.json", "w"), ensure_ascii=False, separators=(",", ":")); print(len(L), {k: len(v) for k, v in T.items()}); print([x[1] for x in L][:200])
