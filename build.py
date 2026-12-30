#!/usr/bin/env python3
"""Şablon arşivi derleyici.

Kaynak : sablonlar/*.yaml + moduller/*.yaml
Çıktı  : dist/sablonlar.json          (editör / PatoLIS için çözülmüş tek dosya)
         dist/metin/<id>_<seviye>.txt (Enlil'e yapıştırmalık düz metin; kisa/standart/tam)
         dist/Sablon_Arsivi.md / .docx (elle kullanım için basılı arşiv)
         dist/rapor-editoru.json      (rapor editörünün içe aktarma biçimi; sitede indir/ altında)

Seviye: 0 = gizli (yalnız tanı satırını besler), 1 = çekirdek (ICCR core / CAP required),
        2 = standart, 3 = geniş (isteğe bağlı / araştırma).
"""
import copy, glob, html, json, os, re, shutil, subprocess, sys
import yaml

KOK = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(KOK, "dist")
SEVIYE_AD = {1: "kisa", 2: "standart", 3: "tam"}
TIPLER = {"secim", "coklu", "metin", "sayi", "olcu", None}
ANAHTARLAR = {"id", "etiket", "seviye", "tip", "secenekler", "serbest", "kalip", "birim", "kosul", "kosul_alan",
              "not", "alt", "gizli", "etiketsiz", "_kaynak_modul"}


def modulleri_yukle():
    mod = {}
    for f in glob.glob(os.path.join(KOK, "moduller", "*.yaml")):
        ad = os.path.splitext(os.path.basename(f))[0]
        for k, v in (yaml.safe_load(open(f, encoding="utf-8")) or {}).items():
            mod[f"{ad}.{k}"] = v
    return mod


def coz(alanlar, mod, yol):
    """modul: referanslarını açar, ezmeleri uygular, alt alanları özyinelemeli çözer."""
    cikti = []
    for a in alanlar or []:
        if "modul" in a:
            ref = a["modul"]
            if ref not in mod:
                sys.exit(f"HATA {yol}: bilinmeyen modül '{ref}'")
            yeni = copy.deepcopy(mod[ref])
            yeni.update({k: v for k, v in a.items() if k != "modul"})
            yeni["_kaynak_modul"] = ref
            a = yeni
        else:
            a = copy.deepcopy(a)
        if "alt" in a:
            a["alt"] = coz(a["alt"], mod, yol)
        cikti.append(a)
    return cikti


def dogrula(s, yol):
    idler = []

    def gez(alanlar):
        for a in alanlar:
            for zorunlu in ("id", "etiket", "seviye"):
                if zorunlu not in a:
                    sys.exit(f"HATA {yol}: '{a.get('etiket', a)}' alanında '{zorunlu}' eksik")
            if a.get("tip") not in TIPLER:
                sys.exit(f"HATA {yol}: {a['id']} geçersiz tip {a.get('tip')}")
            if a.get("tip") in ("secim", "coklu") and not a.get("secenekler"):
                sys.exit(f"HATA {yol}: {a['id']} seçenek listesi boş")
            fazla = set(a) - ANAHTARLAR
            if fazla:
                sys.exit(f"HATA {yol}: {a['id']} tanınmayan anahtar {fazla} (tırnak eksik olabilir)")
            if not re.fullmatch(r"[a-z0-9_]+", a["id"]):
                sys.exit(f"HATA {yol}: id yalnız küçük ASCII harf/rakam/alt çizgi olmalı: {a['id']}")
            idler.append(a["id"])
            gez(a.get("alt", []))

    gez(s["epikriz"])
    if "tekrar_blok" in s:
        gez(s["tekrar_blok"]["alanlar"])
    ciftler = {i for i in idler if idler.count(i) > 1}
    if ciftler:
        sys.exit(f"HATA {yol}: tekrarlanan id {ciftler}")
    for liste in (s["epikriz"], (s.get("tekrar_blok") or {}).get("alanlar", [])):
        hepsi = {a["id"]: a for a in allfields(liste)}
        for a in hepsi.values():
            kosul_coz(a, hepsi, yol)


# ---------- makroskopi ----------
MAKRO_ANAHTAR = {"id", "etiket", "tip", "secenekler", "birim", "zorunlu", "not"}
TOKEN = re.compile(r"\{(\w+)\}")


KOSUL = re.compile(r"([a-z0-9_]+)\s*(==|!=)\s*([^=]+)")


def kucuk(t):
    return str(t).replace("İ", "i").replace("I", "ı").lower()


def kosul_coz(a, hepsi, yol=""):
    """Alanın koşulunu editörün değerlendireceği biçime çevirir: [{alan, deger: [koşulu sağlayan seçenekler]}].

    "alan == değer" / "alan != değer" doğrudan çözülür; serbest metin koşulda `kosul_alan: {alan: [seçenekte geçen parça]}` gerekir.
    Bağlı alan gizliyse ya da seçimli değilse editörde görünmez, koşul yalnız not olarak kalır (None)."""
    if a.get("kosul_alan"):
        out = []
        for alan, parca in a["kosul_alan"].items():
            b = hepsi.get(alan)
            if not b or b.get("tip") != "secim" or b.get("gizli") or b["seviye"] == 0:
                sys.exit(f"HATA {yol}: {a['id']} kosul_alan '{alan}' görünür bir seçim alanı olmalı")
            for p in parca:
                if not any(kucuk(p) in kucuk(x) for x in b["secenekler"]):
                    sys.exit(f"HATA {yol}: {a['id']} kosul_alan '{p}' {alan} seçeneklerinde yok")
            out.append({"alan": alan, "deger": [str(x) for x in b["secenekler"] if any(kucuk(p) in kucuk(x) for p in parca)]})
        return out
    m = KOSUL.fullmatch(a.get("kosul") or "")
    b = m and hepsi.get(m[1])
    if not b or b.get("tip") != "secim" or b.get("gizli") or b["seviye"] == 0:
        return None
    uyan = [str(x) for x in b["secenekler"] if str(x).startswith(m[3]) or f"({m[3]})" in str(x)]
    if not uyan:
        sys.exit(f"HATA {yol}: {a['id']} koşulundaki '{m[3]}' {m[1]} seçeneklerinde yok; kosul_alan yazın")
    return [{"alan": m[1], "deger": uyan if m[2] == "==" else [str(x) for x in b["secenekler"] if str(x) not in uyan]}]


def makro_dogrula(m, mod, yol):
    ids = {}
    for a in m["alanlar"]:
        fazla = set(a) - MAKRO_ANAHTAR
        if fazla or "id" not in a or "etiket" not in a:
            sys.exit(f"HATA {yol} makro: {a} (tanınmayan anahtar {fazla} / id-etiket eksik)")
        if a["id"] in ids:
            sys.exit(f"HATA {yol} makro: tekrarlanan id {a['id']}")
        if not re.fullmatch(r"[a-z0-9_]+", a["id"]):
            sys.exit(f"HATA {yol} makro: id yalnız küçük ASCII harf/rakam/alt çizgi olmalı: {a['id']}")
        ids[a["id"]] = a
    kullanilan = set()
    for v in m["varyantlar"]:
        metinler = list(v.get("metin", [])) + ([v["tekrar"]["metin"]] if "tekrar" in v else [])
        for t in metinler:
            for tok in TOKEN.findall(t):
                if tok not in ids:
                    sys.exit(f"HATA {yol} makro/{v['ad']}: '{{{tok}}}' alan listesinde yok")
                kullanilan.add(tok)
        for o in v.get("ornekleme", []):
            if "kod" not in o or "aciklama" not in o or set(o) - {"kod", "aciklama", "parca", "kaset", "not", "tek"}:
                sys.exit(f"HATA {yol} makro/{v['ad']}: örnekleme satırı hatalı {o}")
    kullanilmayan = [i for i, a in ids.items() if a.get("zorunlu") and i not in kullanilan]
    if kullanilmayan:
        sys.exit(f"HATA {yol} makro: zorunlu ama metinde geçmeyen alan {kullanilmayan}")
    for r in m.get("ek_materyaller", []):
        if r not in mod:
            sys.exit(f"HATA {yol} makro: bilinmeyen ek materyal '{r}'")
    return ids


def makro_token(ids):
    def f(mt):
        a = ids.get(mt.group(1), {})
        s = a.get("secenekler") or []
        if a.get("tip") == "secim" and 0 < len(s) <= 3 and all(len(x) <= 25 for x in s):
            return " / ".join(s)
        return "…"
    return f


def ornekleme_metni(orn, kisa):
    if len(orn) == 1 and orn[0].get("tek"):
        return f"{orn[0]['kod']}…P…K" if kisa else "Tümü … parça … kasette takibe alındı."
    parca = []
    for o in orn:
        p, k = o.get("parca", "…"), o.get("kaset", "…")
        parca.append(f"{o['kod']} ({o['aciklama']}): " + (f"{p}P{k}K" if kisa else f"{p} parça {k} kasette"))
    return ("" if kisa else "Alınan parçalar: ") + ", ".join(parca) + ("" if kisa else " takibe alındı.")


def makro_metni(s, mod, kisa=False):
    m = s["makroskopi"]
    ids = {a["id"]: a for a in m["alanlar"]}
    f = makro_token(ids)
    out = []
    for v in m["varyantlar"]:
        out.append(f"### {v['ad']}")
        out += [(lambda x: x[:1].upper() + x[1:])(TOKEN.sub(f, t)) for t in v.get("metin", [])]
        if "tekrar" in v:
            out.append(TOKEN.sub(f, v["tekrar"]["metin"]) + f"   [{v['tekrar']['etiket']}]")
        if v.get("ornekleme"):
            out.append(ornekleme_metni(v["ornekleme"], kisa))
        out.append("")
    for r in m.get("ek_materyaller", []):
        em = mod[r]
        g = makro_token({a["id"]: a for a in em["alanlar"]})
        t = TOKEN.sub(g, em["metin"])
        if kisa:
            t = t.replace("Tümü … parça … kasette takibe alındı.", "T…P…K")
        out += [f"### Ek materyal: {em['ad']}", t, ""]
    return "\n".join(out).rstrip() + "\n"


# ---------- düz metin üretimi ----------
def deger_metni(a):
    if a.get("kalip"):
        return a["kalip"]
    t = a.get("tip")
    if t in ("secim", "coklu"):
        s = a["secenekler"]
        birlesik = " / ".join(s)
        kisa_sec = all(len(x) <= 4 for x in s) and len(s) <= 10
        return birlesik if kisa_sec or (len(s) <= 6 and len(birlesik) <= 140) else "…"
    if t == "olcu":
        b = a.get("birim", "")
        return f"%…" if b == "%" else f"… {b}".strip()
    return "…" if t else ""


def satirlar(alanlar, seviye, girinti=0):
    out = []
    for a in alanlar:
        if a.get("gizli") or a["seviye"] == 0 or a["seviye"] > seviye:
            continue
        on = "   " * girinti + "- "
        d = deger_metni(a)
        if a.get("etiketsiz"):
            out.append("   " * girinti + (d or "…"))
        else:
            out.append(f"{on}{a['etiket']}:" + (f" {d}" if d else ""))
        out += satirlar(a.get("alt", []), seviye, girinti + 1)
    return out


def tani_metni(s):
    alan = {}

    def topla(al):
        for a in al:
            alan[a["id"]] = a
            topla(a.get("alt", []))

    topla(s["epikriz"])
    out, no = [], 0
    for t in s["tani"]:
        def yerine(m):
            a = alan.get(m.group(1))
            if a and a.get("secenekler") and len(a["secenekler"]) <= 3:
                return " / ".join(x.lower() for x in a["secenekler"])
            return "…"

        t = re.sub(r"\{(\w+)\}", yerine, t)
        if t.startswith("-"):
            out.append("   " + t)
        elif s.get("tani_alternatif"):
            out.append(f"1- {t}")
        else:
            no += 1
            out.append(f"{no}- {t}")
    return out


def rapor_metni(s, seviye):
    mik = []
    if s.get("mikroskopi"):
        if not all(isinstance(x, str) for x in s["mikroskopi"]):
            sys.exit(f"HATA {s['id']}: mikroskopi yalnız metin satırlarından oluşmalı")
        mik = ["MİKROSKOPİ:"] + s["mikroskopi"] + [""]
    out = mik + [s.get("tani_etiket", "TANI") + ":" + ("  [seçeneklerden birini bırakın]" if s.get("tani_alternatif") else "")] + tani_metni(s) + ["", s.get("epikriz_etiket", "EPİKRİZ") + ":", "1-"]
    if "tekrar_blok" in s:
        tb = s["tekrar_blok"]
        out.append(f"- {tb['etiket'].replace('{kor_kodu}', '… (kor kodu)')}:  [{tb['aciklama']}]")
        out += satirlar(tb["alanlar"], seviye, 1)
    out += satirlar(s["epikriz"], seviye)
    return "\n".join(out)


# ---------- rapor editörü aktarımı (fatihfnd/rapor-editoru: "Selçuk Rehberi" hazır şablon grubu) ----------
# Biçim editörün kendi şablon JSON'u: metin {type: modül, name, text, html} · form {type, name, lines}
# · tam rapor {type: '_rapor', name, rapor: {opts, modules}}. Boşluk "…" editörde Tab ile doldurulur.
# Editör bu dosyayı gömülü taşır ve çevrimiçiyken sitedeki indir/rapor-editoru.json'dan günceller.
EDITOR_FORMLAR = ((1, "kısa"), (2, "standart"), (3, "tam"))  # (en geniş seviye, ad)
EDITOR_RAPOR_SEVIYE = 2  # tam rapor şablonundaki epikriz: standart
EDITOR_KAYNAK = "selcuk-patoloji-rehberi"


def html_kac(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def editor_satirlari(alanlar, seviye, derinlik=0, hepsi=None, ust=()):
    """`yildiz`: çekirdek alan (seviye 1), editörde yalnız işaret. `kosul`: hepsi sağlanınca satır görünür; başlığın
    koşulu alt alanlara da geçer."""
    out = []
    hepsi = hepsi or {a["id"]: a for a in allfields(alanlar)}
    for a in alanlar:
        if a.get("gizli") or a["seviye"] == 0 or a["seviye"] > seviye:
            continue
        lab = ("  " if derinlik else "") + a["etiket"]
        t, sec = a.get("tip"), [str(x) for x in a.get("secenekler") or []]
        if t == "secim":
            # "…" içeren seçenek editörde serbest kutuya aktarılıp doldurulur; bunun için other açık olmalı
            l = {"kind": "select", "label": lab, "options": sec, "other": bool(a.get("serbest")) or any("…" in x for x in sec)}
        elif t == "coklu":
            l = {"kind": "multi", "label": lab, "options": sec}
        elif t == "sayi" or (t == "olcu" and not a.get("kalip")):
            l = {"kind": "number", "label": lab, "unit": a.get("birim", "")}
        elif t in ("metin", "olcu"):
            l = {"kind": "input", "label": lab, "placeholder": a.get("kalip", "")}
        else:  # başlık (tip yok): sabit metin satırı, alt alanlar altına girintili
            l = {"kind": "text", "label": "", "html": html_kac(a["etiket"]) + ":"}
        if t:
            l["alan"] = a["id"]  # tanı satırındaki aynı alanla bağlantı
            if a["seviye"] == 1:
                l["yildiz"] = True
        kosul = [*ust, *(k for k in kosul_coz(a, hepsi) or [] if k not in ust)]
        if kosul:
            l["kosul"] = kosul
        out.append(l)
        out += editor_satirlari(a.get("alt", []), seviye, derinlik + 1, hepsi, kosul)
    return out


def editor_form_satirlari(s, seviye):
    out = []
    if "tekrar_blok" in s:
        tb = s["tekrar_blok"]
        out.append({"kind": "text", "label": "", "html": html_kac(tb["etiket"].replace("{kor_kodu}", "… (kor kodu)")) + ":"})
        out += editor_satirlari(tb["alanlar"], seviye, 1)
    return out + editor_satirlari(s["epikriz"], seviye)


def editor_makro_paragraflari(m, v):
    f = makro_token({a["id"]: a for a in m["alanlar"]})
    p = [(lambda x: x[:1].upper() + x[1:])(TOKEN.sub(f, t)) for t in v.get("metin", [])]
    if "tekrar" in v:
        p.append(TOKEN.sub(f, v["tekrar"]["metin"]))
    if v.get("ornekleme"):
        p.append(ornekleme_metni(v["ornekleme"], False))
    return p


EPIKRIZ_NOTU = re.compile(r",?\s*lütfen epikrizi okuyunuz\s*$", re.I)
GLEASON = "Gleason skor … (…+…), grade grup …"
GLEASON_SEC = [f"Gleason skor {a + b} ({a}+{b}), grade grup {g}" for a, b, g in
               ((3, 3, 1), (3, 4, 2), (4, 3, 3), (4, 4, 4), (3, 5, 4), (5, 3, 4), (4, 5, 5), (5, 4, 5), (5, 5, 5))]


# etiketi cümleden çıkarılamayan boşluklar (şablon id → alan etiketleri, sırayla; None = kendi etiketi)
TANI_ETIKET = {"plasenta": ["Gebelik haftası", "Ağırlık", "Persentil"], "boyun-diseksiyonu": [None, "Metastatik lenf nodu", "Toplam lenf nodu"],
               "mide-rezeksiyon": ["Lauren tipi"]}


def tani_alanlari(dx, alan, sid=""):
    """Tanı metnindeki boşlukları etiketli alanlara ayırır: {"t": "{0}, Breslow kalınlığı {1} mm", "alan": [...]}.
    Editör bu alanları tanı kutusunun yerinde gösterir. Alanın id'si varsa epikrizdeki aynı alanla birlikte dolar."""
    t = EPIKRIZ_NOTU.sub("", dx).strip()
    out, parca, son = [], [], 0
    for mt in re.finditer(re.escape(GLEASON) + r"|\{(\w+)\}|…", t):
        a = alan.get(mt.group(1)) if mt.group(1) else None
        if mt.group(0) == GLEASON:
            f = {"etiket": "Gleason", "sec": GLEASON_SEC}
        elif a:
            f = {"id": a["id"], "etiket": a["etiket"]}
            if a.get("secenekler"):
                f["sec"] = [str(x) for x in a["secenekler"]]
        elif mt.group(1):
            f = {"etiket": mt.group(1).replace("_", " ").capitalize()}
        else:  # "…": etiket önündeki ifadeden, yoksa parantezden önceki ifadeden; birim ardındaki sözcüklerden
            on = re.split(r"[,;(…}]", t[:mt.start()])[-1].strip(" /+")
            if not on and t[:mt.start()].rstrip().endswith("("):
                on = re.split(r"[,;(…]", t[:mt.start()].rstrip()[:-1])[-1].strip()
                on = "" if "{" in on else on
            birim = re.split(r"[,;()…{]", t[mt.end():])[0].strip(" /+")
            f = {"etiket": on[:1].upper() + on[1:] if on else (birim[:1].upper() + birim[1:]) or "Değer"}
            if on and birim:
                f["birim"] = birim
        parca.append(t[son:mt.start()] + "{%d}" % len(out))
        son = mt.end()
        out.append(f)
    for f, e in zip(out, TANI_ETIKET.get(sid, []) if len(out) == len(TANI_ETIKET.get(sid, [])) else []):
        f["etiket"] = e or f["etiket"]
    return {"t": "".join(parca) + t[son:], "alan": out} if out else None


def editor_tani_satirlari(s):
    """Her tanı satırı → editörün {dx, lat, loc, proc} satırı (sub: üstteki tanıya bağlı "-" satırı).
    sab: tanı metninin etiketli alanları; latAlan / locAlan / procAlan: bu kutuyu dolduran epikriz alanı."""
    alan = {a["id"]: a for a in allfields(s["epikriz"])}

    def yerine(mt):
        a = alan.get(mt.group(1))
        if a and a.get("secenekler") and len(a["secenekler"]) <= 3:
            return " / ".join(str(x).lower() for x in a["secenekler"])
        return "…"

    def taraf_mi(tok):
        return "sağ" in [str(x).lower() for x in (alan.get(tok) or {}).get("secenekler") or []]

    # "Tanı; [taraf] alındığı yer, alınma şekli" → editörün dx / lat / loc / proc alanları. Tanı metni de ";"
    # içerebildiğinden yer son ";"ten sonradır. Taraf ve tek boşluktan ibaret alınma şekli boş bırakılır:
    # editör kendi listesini önerir, boşsa uyarır.
    rows = []
    for t in s["tani"]:
        alt = t.startswith("-")
        dx, _, yer = t.lstrip("- ").rpartition(";")
        if not _:
            dx, yer = yer, ""
        yer = yer.strip()
        bas = TOKEN.match(yer)
        if bas and taraf_mi(bas.group(1)):
            yer = yer[bas.end():].strip()
        elif yer.lower().startswith("sağ / sol "):
            yer = yer[len("sağ / sol "):]
        loc, virgul, sekil = yer.rpartition(", ")
        if not virgul:
            loc, sekil = yer, ""
        proc = [] if not sekil or TOKEN.fullmatch(sekil) else [TOKEN.sub(yerine, sekil)]
        r = {"dx": html_kac(TOKEN.sub(yerine, dx).strip()), "lat": "", "loc": TOKEN.sub(yerine, loc), "proc": proc, "extra": ""}
        tok = TOKEN.findall(loc)
        if len(tok) == 1 and "…" not in loc and "(" not in loc and (alan.get(tok[0]) or {}).get("secenekler"):
            r.update(loc=re.sub(r"\s+", " ", TOKEN.sub("", loc)).strip(), locAlan=tok[0], locT=loc)
        elif r["loc"] == "…":
            r["loc"] = ""
        if bas and taraf_mi(bas.group(1)):
            r["latAlan"] = bas.group(1)
        if sekil and TOKEN.fullmatch(sekil):
            r["procAlan"] = sekil.strip("{}")
        if not s.get("tani_alternatif") or alt:
            sab = tani_alanlari(dx.strip(), alan, s["id"])
            if sab:
                r["sab"] = sab
        if alt:
            r["sub"] = True
        rows.append(r)
    return rows


def editor_disa_aktar(paket, mod, sistemler, sira, kodlar):
    """Kayıtlarda kaynak/kaynak_id (rehber şablon id'si) ve sistem (organ sistemi) bulunur; editör "bu şablonun"
    seçeneklerini (makroskopi varyantları, tanı alternatifleri, kısa/standart/tam form) bunlarla öne alır.
    Tam rapor şablonunda opts.rehber = şablon id'si."""
    out, ek = [], {}
    p_html = lambda ps: "".join(f"<p>{html_kac(x)}</p>" for x in ps)
    for s in paket:
        if s["id"] == "serbest":
            continue
        ad, etiket = s["baslik"], {"kaynak": EDITOR_KAYNAK, "kaynak_id": s["id"], "sistem": sistemler[s["id"]][0],
                                   "organ": s.get("organ", ""), "kod": kodlar[s["id"]], "baslik": s["baslik"]}  # organ aramada kullanılır ("safra" → Kolesistektomi)
        onceki = None
        for sv, sad in EDITOR_FORMLAR:  # içeriği bir alt seviyeyle aynı olan form yazılmaz
            ls = editor_form_satirlari(s, sv)
            if ls and ls != onceki:
                out.append({"type": "epikriz", "name": f"{ad} ({sad})", "etiket": f"{sad.capitalize()} form", "form": sad,
                            "lines": ls, **etiket})
            onceki = ls
        mik = s.get("mikroskopi") or []
        if mik:
            out.append({"type": "mikro", "name": ad, "etiket": "Mikroskopi kalıbı", "text": "\n".join(mik), "html": p_html(mik), **etiket})
        rows = editor_tani_satirlari(s)
        if s.get("tani_alternatif"):
            # alternatifler tanı modülünün "+ Şablon" menüsüne; raporda tanısı boş tek satır (+ bağlı "-" satırları)
            for r in rows:
                if not r.get("sub"):
                    duz = html.unescape(r["dx"])
                    out.append({"type": "tani", "name": f"{ad}: {duz}", "etiket": duz, "text": duz, "html": r["dx"],
                                "loc": r["loc"], "proc": r["proc"], **etiket})
            ilk = next(r for r in rows if not r.get("sub"))
            sec = [html.unescape(r["dx"]) for r in rows if not r.get("sub")]
            rows = [dict(ilk, dx="", sab={"t": "{0}", "alan": [{"etiket": "Tanı", "sec": sec, "alternatif": True}]})] + [r for r in rows if r.get("sub")]
        satir_std = editor_form_satirlari(s, EDITOR_RAPOR_SEVIYE)
        m = s["makroskopi"]
        vs = m["varyantlar"]
        for vno, v in enumerate(vs):
            vad = ad if len(vs) == 1 else f"{ad} — {v['ad']}"
            ps = editor_makro_paragraflari(m, v)
            out.append({"type": "makro", "name": vad, "etiket": "Makroskopi" if len(vs) == 1 else f"Makroskopi — {v['ad']}",
                        "text": "\n".join(ps), "html": p_html(ps), **etiket})
            moduller = [{"type": "klinik", "html": ""}, {"type": "makro", "html": p_html(ps)}]
            if mik:
                moduller.append({"type": "mikro", "html": p_html(mik)})
            moduller.append({"type": "tani", "rows": rows, "style": "sentence", "num": "1-"})
            moduller.append({"type": "epikriz", "lines": [dict(l, value="", values=[]) for l in satir_std]})
            out.append({"type": "_rapor", "name": vad, "rapor": {"opts": {"rehber": s["id"]}, "modules": moduller},
                        "vno": vno, "vad": v["ad"], **etiket})
        for r in m.get("ek_materyaller", []):
            ek.setdefault(r, []).append(s["id"])
    for r, ids in ek.items():  # ortak ek materyal metinleri bir kez; hangi şablonlarda kullanıldığı "sablonlar"da
        em = mod[r]
        t = TOKEN.sub(makro_token({a["id"]: a for a in em["alanlar"]}), em["metin"])
        out.append({"type": "makro", "name": f"Ek materyal — {em['ad']}", "etiket": f"Ek materyal — {em['ad']}", "text": t, "html": p_html([t]),
                    "kaynak": EDITOR_KAYNAK, "kaynak_id": r, "sistem": "Ek materyal", "sablonlar": ids})
    # editör listeleri bu sırayla gruplar: sitedeki organ sistemi sırası, ek materyaller sonda. Sıralama kararlıdır;
    # sistem içinde şablon ve tanı alternatiflerinin kendi sırası (sık olan önce) korunur.
    out.sort(key=lambda t: sira.index(t["sistem"]) if t["sistem"] in sira else len(sira))
    adlar = [(t["type"], t["name"]) for t in out]
    cift = {x for x in adlar if adlar.count(x) > 1}
    if cift:
        sys.exit(f"HATA editör aktarımı: aynı tür ve adla birden çok şablon {cift}")
    return {"tur": "rapor-editoru-sablon", "surum": 1, "kaynak": EDITOR_KAYNAK, "sablonlar": out}


def kodlari_yukle(paket):
    """kodlar.yaml: şablon id → üç haneli kod. Basılı formda dördüncü hane eklenir:
    (makroskopi varyantı sırası) × 3 + seviye (1 kısa, 2 standart, 3 tam); editörde src/main.js kodCoz() çözer."""
    k = yaml.safe_load(open(os.path.join(KOK, "kodlar.yaml"), encoding="utf-8"))
    idler = {s["id"] for s in paket} - {"serbest"}
    if idler - set(k):
        sys.exit(f"HATA kodlar.yaml: kodu olmayan şablon {idler - set(k)}")
    if any(not isinstance(x, int) or not 100 <= x <= 999 for x in k.values()) or len(set(k.values())) != len(k):
        sys.exit("HATA kodlar.yaml: kodlar üç haneli ve tekil olmalı")
    cok = [s["id"] for s in paket if len((s.get("makroskopi") or {}).get("varyantlar", [])) > 3]
    if cok:
        sys.exit(f"HATA kodlar.yaml: dördüncü hane en çok 3 makroskopi varyantı taşır {cok}")
    return {i: str(k[i]) for i in idler}


# ---------- basılı arşiv (markdown → docx) ----------
def alan_tablosu(alanlar, derinlik=0):
    rows = []
    for a in alanlar:
        sec = "; ".join(a.get("secenekler", [])) or a.get("kalip", "")
        if a.get("serbest"):
            sec += " — (listede yoksa serbest metin)"
        notm = a.get("not", "") + (f" Koşul: {a['kosul']}." if a.get("kosul") else "")
        lvl = {0: "gizli", 1: "çekirdek", 2: "standart", 3: "geniş"}[a["seviye"]]
        rows.append(f"| {'↳ ' * derinlik}{a['etiket']} | {lvl} | {sec.replace('|', '/')} | {notm.strip()} |")
        rows += alan_tablosu(a.get("alt", []), derinlik + 1)
    return rows


def allfields(lst, out=None):
    out = [] if out is None else out
    for a in lst or []:
        out.append(a); allfields(a.get("alt"), out)
    return out


def main():
    mod = modulleri_yukle()
    paket = []
    os.makedirs(os.path.join(DIST, "metin"), exist_ok=True)
    md = ["---", "title: Patoloji Tanı ve Epikriz Şablon Arşivi", "---", "",
          "Seviyeler: **çekirdek** (ICCR core / CAP required), **standart**, **geniş** (isteğe bağlı). "
          "Metin blokları 'standart' seviyede basılmıştır; kısa ve tam sürümler dist/metin klasöründedir.", ""]
    for f in sorted(glob.glob(os.path.join(KOK, "sablonlar", "*.yaml"))):
        s = yaml.safe_load(open(f, encoding="utf-8"))
        s["epikriz"] = coz(s["epikriz"], mod, f)
        if "tekrar_blok" in s:
            s["tekrar_blok"]["alanlar"] = coz(s["tekrar_blok"]["alanlar"], mod, f)
        dogrula(s, f)
        if "makroskopi" in s:
            makro_dogrula(s["makroskopi"], mod, f)
            for kisa, ek in ((False, "makro"), (True, "makro_kisakod")):
                open(os.path.join(DIST, "metin", f"{s['id']}_{ek}.txt"), "w", encoding="utf-8").write(makro_metni(s, mod, kisa))
            s["makroskopi"]["ek_materyaller_cozulmus"] = {r: mod[r] for r in s["makroskopi"].get("ek_materyaller", [])}
        paket.append(s)
        for lv, ad in SEVIYE_AD.items():
            with open(os.path.join(DIST, "metin", f"{s['id']}_{ad}.txt"), "w", encoding="utf-8") as g:
                g.write(rapor_metni(s, lv) + "\n")
        md += [f"# {s['baslik']}", "", "**Kaynaklar:** " + "; ".join(s["kaynaklar"]), ""]
        if s.get("not"):
            md += [f"*Not:* {s['not']}", ""]
        if "makroskopi" in s:
            m = s["makroskopi"]
            md += ["## " + s.get("makro_baslik", "Makroskopi"), "", "```", makro_metni(s, mod).replace("### ", "» "), "```", ""]
            for v in m["varyantlar"]:
                if v.get("ornekleme"):
                    md += [f"**Örnekleme — {v['ad']}**", "", "| Kod | Açıklama | Varsayılan | Not |", "|------|----------------|------|------------------------|"]
                    md += [f"| {o['kod']} | {o['aciklama']} | {o.get('parca','…')}P{o.get('kaset','…')}K | {o.get('not','')} |" for o in v["ornekleme"]]
                    md.append("")
            zor = [a["etiket"] for a in m["alanlar"] if a.get("zorunlu")]
            md += ["**Zorunlu makroskopik veriler:** " + "; ".join(zor), "", "**Yapılacaklar:**", ""]
            md += [f"- [ ] {y}" for y in m.get("yapilacaklar", [])] + [""]
            md += ["## " + s.get("epikriz_baslik", "Tanı ve epikriz"), ""]
        md += ["```", rapor_metni(s, 2), "```", "",
               "| Alan | Seviye | Seçenekler / kalıp | Not |", "|--------------|------|------------------------------|--------------|"]
        if "tekrar_blok" in s:
            md += alan_tablosu(s["tekrar_blok"]["alanlar"])
        md += alan_tablosu(s["epikriz"]) + [""]
    kat = yaml.safe_load(open(os.path.join(KOK, "katalog.yaml"), encoding="utf-8"))
    mevcut = {x["id"] for x in paket}
    km, top, tam = ["# Katalog ve ilerleme", ""], 0, 0
    for p in kat["paketler"]:
        km += [f"## {p['ad']}", ""]
        for sid, ad in p["sablonlar"]:
            top += 1; tam += sid in mevcut
            km.append(f"- [{'x' if sid in mevcut else ' '}] {ad} (`{sid}`)")
        km.append("")
    km.insert(1, f"\n{tam} / {top} şablon tamamlandı.\n")
    open(os.path.join(DIST, "Katalog.md"), "w", encoding="utf-8").write("\n".join(km))
    md += km
    # --- rehber içerikleri (rehber/<id>.yaml, rehber/_genel.yaml) ---
    R_ANAHTAR = {"makroskopi", "notlar", "sik_hatalar", "giris"}
    genel = None
    for f in sorted(glob.glob(os.path.join(KOK, "rehber", "*.yaml"))):
        ad = os.path.splitext(os.path.basename(f))[0]
        r = yaml.safe_load(open(f, encoding="utf-8")) or {}
        if ad == "_genel":
            genel = r
            continue
        hedef = next((x for x in paket if x["id"] == ad), None)
        if not hedef:
            sys.exit(f"HATA {f}: böyle bir şablon yok ({ad})")
        if set(r) - R_ANAHTAR:
            sys.exit(f"HATA {f}: tanınmayan anahtar {set(r) - R_ANAHTAR}")
        for n in r.get("notlar") or []:
            if set(n) != {"baslik", "metin"}:
                sys.exit(f"HATA {f}: her not 'baslik' ve 'metin' içermeli: {n}")
        eski = hedef.get("rehber")
        if isinstance(eski, list):
            r.setdefault("giris", eski)
        hedef["rehber"] = r

    # --- materyal gönderimi (gonderim/_genel.yaml, gonderim/<ad>.yaml): klinik ekiplere dönük ayrı bölüm ---
    def gonderim_bolumleri(f, bolumler):
        if not isinstance(bolumler, list) or not bolumler:
            sys.exit(f"HATA {f}: 'bolumler' boş olamaz")
        for b in bolumler:
            if set(b) - {"baslik", "maddeler", "kanit", "yerel"} or not b.get("baslik") or not b.get("maddeler"):
                sys.exit(f"HATA {f}: her bölümde 'baslik' ve 'maddeler' olmalı; izinli ek anahtarlar 'kanit', 'yerel': {b.get('baslik')}")
            if not all(isinstance(m, str) for m in b["maddeler"] + (b.get("yerel") or [])):
                sys.exit(f"HATA {f}: madde metin olmalı (iki nokta içeren madde tırnak içinde yazılır): {b['baslik']}")
            for k in b.get("kanit") or []:
                if set(k) != {"metin", "kaynak"}:
                    sys.exit(f"HATA {f}: her kanıt 'metin' ve 'kaynak' içermeli: {k}")
    gonderim = None
    gf = os.path.join(KOK, "gonderim", "_genel.yaml")
    if os.path.exists(gf):
        gg = yaml.safe_load(open(gf, encoding="utf-8")) or {}
        if set(gg) - {"baslik", "giris", "sayfalar", "bolumler", "kaynaklar", "formlar"}:
            sys.exit(f"HATA {gf}: tanınmayan anahtar {set(gg) - {'baslik', 'giris', 'sayfalar', 'bolumler', 'kaynaklar', 'formlar'}}")
        gonderim_bolumleri(gf, gg.get("bolumler"))
        for fm in gg.get("formlar") or []:
            if set(fm) != {"ad", "dosya"} or not os.path.exists(os.path.join(KOK, fm["dosya"])):
                sys.exit(f"HATA {gf}: form 'ad' + 'dosya' içermeli ve dosya depoda bulunmalı: {fm}")
        dosyalar = sorted(os.path.splitext(os.path.basename(x))[0] for x in glob.glob(os.path.join(KOK, "gonderim", "*.yaml")))
        dosyalar = [d for d in dosyalar if d != "_genel"]
        sira = gg.get("sayfalar") or []
        if sorted(sira) != dosyalar:
            sys.exit(f"HATA {gf}: 'sayfalar' listesi gonderim/ klasöründeki dosyalarla aynı olmalı: {dosyalar}")
        sayfalar = []
        for ad in sira:
            f = os.path.join(KOK, "gonderim", ad + ".yaml")
            if not re.fullmatch(r"[a-z0-9-]+", ad):
                sys.exit(f"HATA {f}: dosya adında yalnız küçük ASCII harf, rakam ve '-' kullanın")
            g = yaml.safe_load(open(f, encoding="utf-8")) or {}
            if set(g) - {"baslik", "giris", "sablonlar", "bolumler", "kaynaklar"} or not g.get("baslik"):
                sys.exit(f"HATA {f}: 'baslik' gerekli; tanınmayan anahtar {set(g) - {'baslik', 'giris', 'sablonlar', 'bolumler', 'kaynaklar'}}")
            yok = [x for x in g.get("sablonlar") or [] if x not in {p["id"] for p in paket}]
            if yok:
                sys.exit(f"HATA {f}: böyle bir şablon yok {yok}")
            gonderim_bolumleri(f, g.get("bolumler"))
            g["id"] = ad
            sayfalar.append(g)
        gg["sayfalar"] = sayfalar
        gonderim = gg

    # --- İHK rehberi (ihk/_genel.yaml, ihk/antikorlar.yaml, ihk/paneller/<ad>.yaml) ---
    ihk = None
    hf = os.path.join(KOK, "ihk", "_genel.yaml")
    if os.path.exists(hf):
        hg = yaml.safe_load(open(hf, encoding="utf-8")) or {}
        izin = {"baslik", "giris", "paneller", "bolumler", "kaynaklar"}
        if set(hg) - izin:
            sys.exit(f"HATA {hf}: tanınmayan anahtar {set(hg) - izin}")
        gonderim_bolumleri(hf, hg.get("bolumler"))
        af = os.path.join(KOK, "ihk", "antikorlar.yaml")
        ak = yaml.safe_load(open(af, encoding="utf-8")) or {}
        gids = {g["id"] for g in ak.get("gruplar") or []}
        aids = set()
        for a in ak.get("antikorlar") or []:
            if set(a) - {"id", "ad", "grup", "yer", "kullanim", "klon", "kontrol", "katalogda", "not"} or not a.get("ad") or not a.get("kullanim"):
                sys.exit(f"HATA {af}: antikor 'id', 'ad', 'kullanim' içermeli; tanınmayan anahtar: {a.get('id')}")
            if not re.fullmatch(r"[a-z0-9_A-Z]+", a["id"]) or a["id"] in aids:
                sys.exit(f"HATA {af}: geçersiz ya da tekrarlanan id: {a['id']}")
            if a.get("grup") not in gids:
                sys.exit(f"HATA {af}: bilinmeyen grup {a.get('grup')} ({a['id']})")
            aids.add(a["id"])
        dosyalar = sorted(os.path.splitext(os.path.basename(x))[0] for x in glob.glob(os.path.join(KOK, "ihk", "paneller", "*.yaml")))
        if sorted(hg.get("paneller") or []) != dosyalar:
            sys.exit(f"HATA {hf}: 'paneller' listesi ihk/paneller/ klasöründeki dosyalarla aynı olmalı: {dosyalar}")
        paneller = []
        for ad in hg.get("paneller") or []:
            f = os.path.join(KOK, "ihk", "paneller", ad + ".yaml")
            if not re.fullmatch(r"[a-z0-9-]+", ad):
                sys.exit(f"HATA {f}: dosya adında yalnız küçük ASCII harf, rakam ve '-' kullanın")
            p = yaml.safe_load(open(f, encoding="utf-8")) or {}
            izin = {"baslik", "giris", "antikorlar", "istem_seti", "sablonlar", "tablo", "bolumler", "kaynaklar"}
            if set(p) - izin or not p.get("baslik"):
                sys.exit(f"HATA {f}: 'baslik' gerekli; tanınmayan anahtar {set(p) - izin}")
            yok = [x for x in p.get("antikorlar") or [] if x not in aids]
            if yok:
                sys.exit(f"HATA {f}: antikor listesinde olmayan id {yok}")
            yok = [x for x in p.get("sablonlar") or [] if x not in {q["id"] for q in paket}]
            if yok:
                sys.exit(f"HATA {f}: böyle bir şablon yok {yok}")
            t = p.get("tablo")
            if t:
                n = len(t.get("sutunlar") or [])
                if not n or any(len(r) != n for r in t.get("satirlar") or []):
                    sys.exit(f"HATA {f}: tablodaki her satırda sütun sayısı kadar hücre olmalı")
                t["satirlar"] = [[str(c) for c in r] for r in t["satirlar"]]
            if p.get("bolumler"):
                gonderim_bolumleri(f, p["bolumler"])
            p["id"] = ad
            paneller.append(p)
        hg["paneller"] = paneller
        hg["gruplar"] = ak.get("gruplar")
        hg["antikorlar"] = ak.get("antikorlar")
        ihk = hg

    # --- uygulama (tek HTML) ---
    sin = yaml.safe_load(open(os.path.join(KOK, "siniflama.yaml"), encoding="utf-8"))
    eksik = [x["id"] for x in paket if x["id"] not in sin["sablonlar"]]
    if eksik:
        sys.exit(f"HATA siniflama.yaml: sınıflanmamış şablon {eksik}")
    app_sablon = []
    for x in paket:
        y = {k: v for k, v in x.items() if k != "makroskopi"}
        if "makroskopi" in x:
            y["makroskopi"] = {k: v for k, v in x["makroskopi"].items() if k != "ek_materyaller_cozulmus"}
        y["_sistem"], y["_grup"] = sin["sablonlar"][x["id"]]
        app_sablon.append(y)
    # --- paylaşılan şablon sürümleri (sablonlar/varyant/<temel>--<ad>.yaml) ---
    varyantlar = []
    tum = {x["id"]: x for x in paket}
    V_ANAHTAR = {"temel", "ad", "aciklama", "yazar", "alanlar", "sira", "ekle", "tani", "mikroskopi", "varsayilanlar", "makro", "sistem"}
    for f in sorted(glob.glob(os.path.join(KOK, "sablonlar", "varyant", "*.yaml"))):
        ad = os.path.splitext(os.path.basename(f))[0]
        v = yaml.safe_load(open(f, encoding="utf-8")) or {}
        if set(v) - V_ANAHTAR:
            sys.exit(f"HATA {f}: tanınmayan anahtar {set(v) - V_ANAHTAR}")
        if v.get("temel") not in tum or not ad.startswith(v.get("temel", "") + "--"):
            sys.exit(f"HATA {f}: 'temel' geçersiz ya da dosya adı '<temel>--<ad>.yaml' biçiminde değil")
        if not v.get("ad"):
            sys.exit(f"HATA {f}: 'ad' eksik")
        if not re.fullmatch(r"[a-z0-9-]+", ad.split("--", 1)[1]):
            sys.exit(f"HATA {f}: dosya adında yalnız küçük ASCII harf, rakam ve '-' kullanın")
        idler = {a["id"] for a in allfields(tum[v["temel"]]["epikriz"])}
        bilinmeyen = set(v.get("alanlar") or {}) - idler
        if bilinmeyen:
            sys.exit(f"HATA {f}: temel şablonda olmayan alan {bilinmeyen}")
        for a in v.get("ekle") or []:
            if not re.fullmatch(r"x_[a-z0-9_]+", a.get("id", "")) or a["id"] in idler:
                sys.exit(f"HATA {f}: eklenen alan kimliği 'x_' ile başlamalı ve tekil olmalı: {a.get('id')}")
            if a.get("tip") not in TIPLER or not a.get("etiket"):
                sys.exit(f"HATA {f}: eklenen alan geçersiz: {a}")
        mk = v.get("makro")
        if mk:
            tm = tum[v["temel"]].get("makroskopi")
            if not tm:
                sys.exit(f"HATA {f}: temel şablonda makroskopi yok")
            mids = {a["id"] for a in tm["alanlar"]} | {a["id"] for a in mk.get("ekle_alanlar") or []}
            for i, o in (mk.get("varyantlar") or {}).items():
                if int(i) >= len(tm["varyantlar"]):
                    sys.exit(f"HATA {f}: makroskopi varyant numarası geçersiz: {i}")
                for t in (o.get("metin") or []) + [o.get("tekrar") or ""]:
                    eksik = set(TOKEN.findall(t)) - mids
                    if eksik:
                        sys.exit(f"HATA {f}: makroskopi metninde tanınmayan alan {eksik}")
            if set(mk.get("alanlar") or {}) - mids:
                sys.exit(f"HATA {f}: makroskopide olmayan alan {set(mk['alanlar']) - mids}")
        v["key"] = ad.split("--", 1)[1]
        varyantlar.append(v)
    qr = open(os.path.join(KOK, "app", "qrcode.min.js"), encoding="utf-8").read()
    kodlar = kodlari_yukle(paket)
    veri = {"kodlar": kodlar, "sablonlar": app_sablon, "varyantlar": varyantlar, "genel_rehber": genel, "gonderim": gonderim, "ihk": ihk, "makro_moduller": {k: v for k, v in mod.items() if k.startswith("makro.")},
            "siniflama": {"gruplar": sin["gruplar"], "sistemler": sin["sistemler"]},
            "site": yaml.safe_load(open(os.path.join(KOK, "site.yaml"), encoding="utf-8"))}
    js = json.dumps(veri, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = open(os.path.join(KOK, "app", "index.template.html"), encoding="utf-8").read().replace("/*__QRCODE__*/", qr).replace("/*__DATA__*/null", js)
    sb = veri["site"] or {}
    if sb.get("supabase_url") and sb.get("supabase_anon_key"):
        html = html.replace("<!--__SUPABASE__-->", '<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/dist/umd/supabase.min.js"></script>')
    site = os.path.join(KOK, "site")
    os.makedirs(os.path.join(site, "indir"), exist_ok=True)
    open(os.path.join(site, "index.html"), "w", encoding="utf-8").write(html)
    open(os.path.join(site, ".nojekyll"), "w").close()
    if os.path.isdir(os.path.join(KOK, "assets")):
        shutil.copytree(os.path.join(KOK, "assets"), os.path.join(site, "assets"), dirs_exist_ok=True)
    # rapor editörünün derlenmiş tek dosya kopyası (fatihfnd/rapor-editoru → npm run build → dist/index.html)
    if os.path.isfile(os.path.join(KOK, "editor", "index.html")):
        shutil.copytree(os.path.join(KOK, "editor"), os.path.join(site, "editor"), dirs_exist_ok=True)
    json.dump({"surum": 1, "sablonlar": paket}, open(os.path.join(DIST, "sablonlar.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    json.dump(editor_disa_aktar(paket, mod, sin["sablonlar"], sin["sistemler"], kodlar), open(os.path.join(DIST, "rapor-editoru.json"), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(DIST, "Sablon_Arsivi.md"), "w", encoding="utf-8").write("\n".join(md))
    if shutil.which("pandoc"):
        subprocess.run(["pandoc", os.path.join(DIST, "Sablon_Arsivi.md"), "-o",
                        os.path.join(DIST, "Sablon_Arsivi.docx"), "--toc"], check=True)
    else:
        print("uyarı: pandoc yok, docx üretilmedi")
    for ad in ("sablonlar.json", "rapor-editoru.json", "Sablon_Arsivi.docx"):
        if os.path.exists(os.path.join(DIST, ad)):
            shutil.copy(os.path.join(DIST, ad), os.path.join(site, "indir", ad))
    print(f"{len(paket)} şablon derlendi.")


if __name__ == "__main__":
    main()
