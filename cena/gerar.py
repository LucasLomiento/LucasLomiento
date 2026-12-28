#!/usr/bin/env python3
"""Desenha o escritório vivo do README: uma cena em pixel art num SVG só, sem JavaScript.

    python3 cena/gerar.py                      lê os dados reais e grava cena/escritorio.svg
    python3 cena/gerar.py --simular x.json -o y.svg   usa os dados do arquivo no lugar dos reais

A cena tem 280x168 pixels lógicos. O que não se mexe vira PNG embutido; o que se mexe é CSS.
"""
import argparse, base64, io, json, math, random, re, sys, urllib.request, zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from PIL import Image, ImageDraw
import desenhos as D

AQUI = Path(__file__).parent
W, H = 280, 168
RIO = timezone(timedelta(hours=-3))
LAT, LON = -22.95, -43.17
JAN = (40, 8, 188, 62)            # a janela: x, y, largura, altura
MESAS = [62, 110, 158, 206]       # centro de cada mesa
TAPETE, PUFE, CENTRO = (146, 151), (180, 154), (134, 163)
CAFE = (248, 130)                 # de pé na frente da máquina
GATO, GABINETE = (87, 153), (27, 114)       # no tapete e em cima do computador
LUGARES = [(212, 144), (36, 161), (240, 158), (62, 146), (134, 143)]     # onde as visitas ficam
PROJETOS = [("norte", "NORTE"), ("escritorio", "OFFICE"), ("resenha", "RESENHA"), ("fio", "FIO")]
USUARIO = "LucasLomiento"
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


# ------------------------------------------------------------------ utilidades
def c(h, a=255):
    h = h.lstrip("#")
    if len(h) == 3: h = "".join(x * 2 for x in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def mistura(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def nova(w=W, h=H):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def ret(d, x, y, w, h, cor):
    if w > 0 and h > 0:
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=cor if isinstance(cor, tuple) else c(cor))


def uri(im):
    b = io.BytesIO()
    cores = im.getcolors(256)
    if cores is not None:                       # poucas cores: paleta, fica bem menor
        pal = [k for _, k in cores]
        idx = {k: i for i, k in enumerate(pal)}
        p = Image.new("P", im.size)
        p.putdata([idx[px] for px in im.get_flattened_data()] if hasattr(im, "get_flattened_data") else [idx[px] for px in im.getdata()])
        p.putpalette([v for k in pal for v in k[:3]])
        p.save(b, "PNG", optimize=True, transparency=bytes(k[3] for k in pal))
    else:
        im.save(b, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def img(im, x=0, y=0, classe="", extra=""):
    k = f' class="{classe}"' if classe else ""
    return f'<image{k} x="{x}" y="{y}" width="{im.width}" height="{im.height}" href="{uri(im)}"{extra}/>'


FONTE = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110",
    "E": "111100110100111", "F": "111100110100100", "G": "011100101101011", "H": "101101111101101",
    "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "O": "010101101101010", "P": "110101110100100", "Q": "010101101110011", "R": "110101110101101",
    "S": "011100010001110", "T": "111010010010010", "U": "101101101101111", "V": "101101101101010",
    "X": "101101010101101", "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111",
    "1": "010110010010111", "2": "110001010100111", "3": "110001010001110", "4": "101101111001001",
    "5": "111100110001110", "6": "011100111101111", "7": "111001010010010", "8": "111101111101111",
    "9": "111101111001110", ",": "00011", "!": "11101", ".": "00001", "-": "000000111000000", "_": "000000000000111", " ": "0" * 15,
    "M": "1000111011101011000110001", "W": "1000110001101011101110001", "N": "10011101101110011001",
}


def texto(d, x, y, s, cor):
    for ch in s.upper():
        g = FONTE.get(ch, FONTE["-"])
        w = len(g) // 5
        for i, b in enumerate(g):
            if b == "1":
                d.point((x + i % w, y + i // w), fill=cor)
        x += w + 1
    return x - 1


def largura(s):
    return sum(len(FONTE.get(ch, FONTE["-"])) // 5 + 1 for ch in s.upper()) - 1


# ------------------------------------------------------------------ céu
def solar(t):
    """Elevação do sol (graus) e ângulo horário (graus, 0 = meio-dia solar)."""
    u = t.astimezone(timezone.utc)
    n = u.timetuple().tm_yday + (u.hour + u.minute / 60) / 24
    b = math.radians(360 / 365 * (n - 81))
    decl = math.radians(23.45 * math.sin(b))
    eot = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)
    ha = (u.hour * 60 + u.minute + eot + 4 * LON) / 4 - 180
    ha = (ha + 180) % 360 - 180
    la = math.radians(LAT)
    e = math.asin(math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(math.radians(ha)))
    return math.degrees(e), ha


def fase_da_lua(t):
    """0 = nova, 0.5 = cheia."""
    ref = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    return ((t - ref).total_seconds() / 86400 / 29.530588853) % 1


CEUS = [  # elevação do sol, cores do alto até o horizonte, mar claro, mar escuro
    (-18, ["#0b1030", "#121a44", "#1d2757", "#2f3a6e"], "#24325f", "#121b3f"),
    (-8,  ["#1a1f4d", "#38306b", "#6d437c", "#b5607a"], "#4b4a7c", "#23264f"),
    (-2,  ["#33407f", "#7a5490", "#e07a72", "#ffb56b"], "#a06a80", "#3f3f70"),
    (5,   ["#4f7fc0", "#8fa8cf", "#f3c69a", "#ffdf9e"], "#7fa3bd", "#3c6a96"),
    (18,  ["#3f8fdc", "#66b0ec", "#9dd3f5", "#d5eefb"], "#4fa3cf", "#2574ac"),
    (90,  ["#2f86dc", "#58a9ec", "#93cff6", "#cfecfb"], "#46a4d2", "#1f70ab"),
]


def paleta_do_ceu(e, nuvens, chuva):
    a = CEUS[0]
    for b in CEUS:
        if e <= b[0]:
            k = 0 if b[0] == a[0] else (e - a[0]) / (b[0] - a[0])
            k = max(0, min(1, k))
            m = lambda p, q: mistura(c(p), c(q), k)
            ceu, clara, escura = [m(p, q) for p, q in zip(a[1], b[1])], m(a[2], b[2]), m(a[3], b[3])
            break
        a = b
    cinza = min(1, (0.75 if chuva else max(0, nuvens - 60) / 100))
    luz = max(0.18, min(1, (e + 10) / 30))
    g = mistura(c("#141a2c"), c("#a9b6c2"), luz)
    return [mistura(x, g, cinza) for x in ceu], mistura(clara, g, cinza * .7), mistura(escura, g, cinza * .5)


def paisagem(est):
    """O que se vê da janela: céu, Pão de Açúcar, Urca, mar e prédios."""
    jx, jy, w, h = JAN
    e, ha = est["sol"], est["ha"]
    ceu, mar1, mar2 = paleta_do_ceu(e, est["nuvens"], est["chuva"])
    im, d = nova(w, h)
    hz = 43
    for y in range(hz):
        for x in range(w):
            p = y / (hz - 1) * 3
            p = min(2.999, max(0, p + (BAYER[y % 4][x % 4] / 15 - .5) * .42))
            i = int(p)
            passo = round((p - i) * 3) / 3
            d.point((x, y), fill=mistura(ceu[i], ceu[i + 1], passo))
    extra = []
    noite = max(0, min(1, (-e - 2) / 10))
    rnd = random.Random(11)
    if noite > .3 and est["nuvens"] < 90 and not est["chuva"]:
        for k in range(46):
            x, y = rnd.randrange(w), int(rnd.random() ** 1.5 * 34)
            forte = rnd.random() < .3
            cor = mistura(ceu[min(2, y // 14)], c("#ffffff" if forte else "#b9c6ff"), noite * (.95 if forte else .5))
            if k % 5 == 0:
                extra.append(f'<rect class="pisca" style="animation-delay:-{rnd.random()*6:.1f}s" x="{jx+x}" y="{jy+y}" width="1" height="1" fill="#fff"/>')
            else:
                d.point((x, y), fill=cor)
    if e > -3 and not est["chuva"]:
        sx, sy = int(w * (.5 + ha / 190)), int(hz + 1 - max(0, e + 3) / 93 * 46)
        halo = mistura(ceu[2], c("#fff3c4"), .5)
        for r, cor in ((8, halo), (5, c("#ffe58a")), (4, c("#fff8d8"))):
            for y in range(-r, r + 1):
                for x in range(-r, r + 1):
                    q = x * x + y * y
                    if q <= r * r + 1 and 0 <= sx + x < w and 0 <= sy + y < hz and (r != 8 or (BAYER[(sy + y) % 4][(sx + x) % 4] < 7)):
                        d.point((sx + x, sy + y), fill=cor)
    f = est["lua"]
    mh = (ha - f * 360 + 180) % 360 - 180
    if abs(mh) < 88 and e < 4 and not est["chuva"] and .03 < f < .97:
        mx, my = int(w * (.5 + mh / 200)), int(hz - 5 - math.cos(math.radians(mh)) * 33)
        k = math.cos(2 * math.pi * f)
        for y in range(-4, 5):
            for x in range(-4, 5):
                if x * x + y * y > 18:
                    continue
                borda = math.sqrt(max(0, 18 - y * y))
                lit = (x < -k * borda * 1 + .01) if f < .5 else (x > k * borda - .01)
                if 0 <= mx + x < w:
                    if lit:
                        cor = c("#d9d6c0") if (x, y) in ((-1, -1), (0, -1), (1, 1), (-2, 1), (2, -2)) else c("#fbf6de")
                    else:
                        cor = mistura(ceu[1], c("#8a93b8"), .25)
                    d.point((mx + x, my + y), fill=cor)
    # mar
    for y in range(hz, h):
        for x in range(w):
            p = (y - hz) / (h - hz - 1)
            p = round(min(1, max(0, p + (BAYER[y % 4][x % 4] / 15 - .5) * .35)) * 4) / 4
            d.point((x, y), fill=mistura(mar1, mar2, p))
    # serra ao fundo, do outro lado da baía
    fundo = mistura(mistura(c("#1b2547"), c("#6f93b0"), max(0, min(1, (e + 8) / 25))), ceu[3], .35)
    for x in range(w):
        a = 3 + 2.2 * math.sin(x / 11) + 1.6 * math.sin(x / 5 + 1) + 2 * math.sin(x / 29 + 2)
        ret(d, x, hz - max(1, int(a)), 1, max(1, int(a)), fundo)
    # Pão de Açúcar e Urca
    dia = max(0, min(1, (e + 7) / 20))
    tom = lambda n, q: mistura(c(n), c(q), dia)
    pedra, pedra2, luzp = tom("#1a1d33", "#7b7468"), tom("#141729", "#5f5a55"), tom("#262a45", "#a3978a")
    mato, mato2 = tom("#121c27", "#3f7a48"), tom("#0e1620", "#2e6040")

    def topo_pao(x):       # paredão íngreme de um lado, ombro mais suave do outro
        if x < 122 or x > 160: return None
        if x < 136: return 45 - 37 * math.sin((x - 122) / 14 * math.pi / 2) ** .8
        if x < 142: return 8 + (x - 136) * .25
        return 9.5 + 34 * ((x - 142) / 18) ** 1.7

    def topo_urca(x):
        if x < 80 or x > 128: return None
        return 45 - 17 * max(0, math.sin((x - 80) / 48 * math.pi)) ** .55

    copas = [[random.Random(a * 97 + b).random() for b in range(70)] for a in range(40)]
    for x in range(76, 166):
        for fun, tipo in ((topo_urca, "u"), (topo_pao, "p")):
            t = fun(x)
            if t is None: continue
            for y in range(int(t), hz + 2):
                r = BAYER[y % 4][x % 4] / 15
                if tipo == "u":
                    cor = mato if copas[y // 2][(x + y // 2 % 2) // 3] < .5 + (hz - y) / 60 else mato2
                    if y - t < 1.2: cor = mistura(cor, luzp, .35)
                else:
                    lado = (x - 122) / 38
                    cor = luzp if lado < .30 + r * .16 else pedra if lado < .62 + r * .2 else pedra2
                    if (x * 7 + y // 6) % 11 == 0: cor = pedra2
                    if y > 33 + r * 6 + abs(x - 141) * -.12: cor = mato if r > .4 else mato2
                    if y - t < 1.2 and 133 < x < 146: cor = mato
                d.point((x, y), fill=cor)
    ret(d, 137, 6, 5, 2, tom("#2b2f4a", "#d9d2c2")); ret(d, 103, 26, 5, 2, tom("#2b2f4a", "#d9d2c2"))
    if noite > .3:
        for p in ((138, 6), (141, 6), (104, 26), (107, 26)): d.point(p, fill=c("#ffd27a"))
    fio = tom("#3a4064", "#55606e")
    for x in range(108, 137):      # o cabo do bondinho
        k = (x - 108) / 29
        d.point((x, round(26 + (7 - 26) * k + 2.2 * math.sin(k * math.pi))), fill=fio)
    # prédios de Botafogo, à esquerda e à direita
    rnd = random.Random(5)
    for x0, x1, alt in ((0, 74, (7, 21)), (166, 188, (6, 17))):
        x = x0
        while x < x1:
            lw = min(rnd.choice((6, 7, 8, 9, 10)), x1 - x)
            queda = 1 - (x - x0) / (x1 - x0) * .6 if x0 == 0 else .5 + (x - x0) / (x1 - x0) * .5
            al = int(rnd.randint(*alt) * queda) + 3
            tons = ("#c9b8a4", "#d8cdbd", "#a8a7b4", "#c79f86", "#b4b9c4")
            cor = mistura(c("#161a34"), c(rnd.choice(tons)), .12 + dia * .88)
            y0 = hz + 4 - al
            ret(d, x, y0, lw, al, cor); ret(d, x + lw - 1, y0, 1, al, mistura(cor, c("#0c1024"), .35))
            ret(d, x, y0, lw, 1, mistura(cor, c("#ffffff"), .15 * dia + .04))
            for wy in range(y0 + 2, hz + 3, 2):
                for wx in range(x + 1, x + lw - 2, 2):
                    if noite > .25:
                        s = rnd.random()
                        if s < .34 - (.2 if est["hora"] < 5 else 0):
                            d.point((wx, wy), fill=c(rnd.choice(("#ffd88a", "#ffc163", "#ffe9b8"))))
                        elif s > .97:
                            extra.append(f'<rect class="apaga" style="animation-delay:-{rnd.random()*20:.1f}s" x="{jx+wx}" y="{jy+wy}" width="1" height="1" fill="#ffd88a"/>')
                        else:
                            d.point((wx, wy), fill=mistura(cor, c("#0c1024"), .3))
                    else:
                        d.point((wx, wy), fill=mistura(cor, c("#4d6a86"), .55))
            x += lw
        ret(d, x0, hz + 4, x1 - x0, 1, tom("#0e1329", "#d9c79e"))
    # brilho na água
    brilho = c("#ffd98a") if noite > .3 else mistura(mar1, c("#ffffff"), .55)
    for k in range(16):
        x, y, l = rnd.randrange(2, w - 8), rnd.randrange(hz + 6, h - 1), rnd.choice((2, 3, 4))
        extra.append(f'<rect class="onda" style="animation-delay:-{rnd.random()*4:.1f}s" x="{jx+x}" y="{jy+y}" width="{l}" height="1" fill="{hexa(brilho)}" opacity=".5"/>')
    bond = f'<g class="bonde"><rect x="{jx+107}" y="{jy+27}" width="3" height="2" fill="{"#ffd27a" if noite>.3 else "#e2604f"}"/></g>'
    vela = "#cdd3ea" if noite > .3 else "#ffffff"
    barco = (f'<g class="barco"><path d="M{jx} {jy+48}h1v-1h0v-4h1v1h1v1h1v2h-3v1h4v1h-1v1h-5v-1h-1v-1z" fill="{vela}"/>'
             f'<rect x="{jx-1}" y="{jy+48}" width="6" height="1" fill="{"#39406a" if noite>.3 else "#8a4b3a"}"/>'
             + (f'<rect x="{jx+1}" y="{jy+42}" width="1" height="1" fill="#ffd27a"/>' if noite > .3 else "") + '</g>')
    nv = []
    n = 0 if est["nuvens"] < 12 else 1 + est["nuvens"] // 18
    corn = mistura(mistura(c("#2b3560"), c("#ffffff"), max(0, min(1, (e + 8) / 22))), ceu[1], .5 if est["chuva"] else .15)
    for k in range(n):
        nm = nuvem(rnd, corn)
        y = rnd.randrange(0, 20)
        dur = rnd.randrange(110, 210)
        nv.append(f'<g class="nuvem" style="animation-duration:{dur}s;animation-delay:-{rnd.random()*dur:.0f}s">' + img(nm, jx - 34, jy + y) + '</g>')
    gotas = ""
    if est["chuva"]:
        q, dq = nova(w, h * 2)
        for k in range(130):
            x, y = rnd.randrange(w), rnd.randrange(h)
            for yy in (y, y + h):
                ret(dq, x, yy, 1, 3, (200, 220, 245, 105))
        gotas = f'<g class="chuva">{img(q, jx, jy - h)}</g>'
    return im, "".join(extra) + "".join(nv) + bond + barco + gotas


def hexa(cor):
    return "#%02x%02x%02x" % cor[:3]


def nuvem(rnd, cor):
    im, d = nova(34, 10)
    claro, sombra = cor, mistura(cor, c("#5b6a94"), .28)
    for _ in range(6):
        x, r = rnd.randrange(6, 27), rnd.randrange(2, 5)
        d.ellipse([x - r, 8 - 2 * r + 1, x + r, 8], fill=claro)
    ret(d, 3, 7, 28, 1, claro); ret(d, 5, 8, 24, 1, sombra)
    return im


# ------------------------------------------------------------------ a sala
def sala(est):
    im, d = nova()
    ret(d, 0, 0, W, 108, "#575074")
    for x in range(0, W, 14):
        ret(d, x, 0, 1, 104, "#534c70")
    ret(d, 0, 0, W, 2, "#3f3957"); ret(d, 0, 2, W, 1, "#665e86")
    ret(d, 0, 101, W, 7, "#4d4668"); ret(d, 0, 101, W, 1, "#6a628a"); ret(d, 0, 106, W, 2, "#3a3450")
    # piso de tábua
    tab = ["#a06c47", "#98653f", "#a87350", "#93603c"]
    y, rnd = 108, random.Random(3)
    for alt in (7, 8, 9, 9, 10, 10, 10):
        x = -rnd.randrange(40)
        while x < W:
            lw, cor = rnd.randrange(38, 62), tab[rnd.randrange(4)]
            ret(d, x, y, lw, alt, cor)
            ret(d, x, y, lw, 1, mistura(c(cor), c("#ffffff"), .1)); ret(d, x + lw - 1, y, 1, alt, "#7a4c2f")
            for _ in range(3):
                ret(d, x + rnd.randrange(2, lw), y + rnd.randrange(2, alt - 1), rnd.randrange(3, 9), 1, mistura(c(cor), c("#6b4028"), .28))
            x += lw
        ret(d, 0, y + alt - 1, W, 1, "#7a4c2f")
        y += alt
    ret(d, 0, 108, W, 2, "#7a4c2f")
    # janela: moldura, vidro vazado e parapeito com o nome das mesas
    jx, jy, w, h = JAN
    ret(d, jx - 4, jy - 4, w + 8, h + 8, "#2e2942"); ret(d, jx - 3, jy - 3, w + 6, h + 6, "#e8dcc8"); ret(d, jx - 1, jy - 1, w + 2, h + 2, "#a99a88")
    im.paste((0, 0, 0, 0), (jx, jy, jx + w, jy + h))
    for x in (jx + 74, jx + 166):
        ret(d, x - 1, jy, 3, h, "#e8dcc8"); ret(d, x + 1, jy, 1, h, "#a99a88")
    ret(d, jx - 7, jy + h + 1, w + 14, 10, "#2e2942"); ret(d, jx - 6, jy + h + 1, w + 12, 9, "#d8c6aa")
    ret(d, jx - 6, jy + h + 1, w + 12, 1, "#f4ead6"); ret(d, jx - 6, jy + h + 9, w + 12, 1, "#a99a88")
    for cx, (_, nome) in zip(MESAS, PROJETOS):
        texto(d, cx - largura(nome) // 2, jy + h + 3, nome, c("#4a4160"))
    # parede da esquerda: painel de contribuições, pôster do oeste, porta e o chapéu no gancho
    ret(d, 4, 5, 27, 25, "#2e2942"); ret(d, 5, 6, 25, 23, "#caa06a")
    im.alpha_composite(D.poster_oeste(), (6, 34))
    px, py = 2, 69
    ret(d, px - 1, py - 1, 21, 40, "#2e2942"); ret(d, px, py, 19, 39, "#8b5a3a"); ret(d, px + 1, py + 1, 17, 38, "#b9774a")
    for yy, hh in ((4, 12), (20, 16)):
        ret(d, px + 4, py + yy, 11, hh, "#a26540"); ret(d, px + 4, py + yy, 11, 1, "#7d4b2f"); ret(d, px + 4, py + yy, 1, hh, "#7d4b2f")
        ret(d, px + 14, py + yy, 1, hh, "#cc8b5c"); ret(d, px + 4, py + yy + hh - 1, 11, 1, "#cc8b5c")
    ret(d, px + 15, py + 20, 2, 2, "#f2c14e")
    ret(d, px - 2, 109, 25, 4, "#5d4a6b"); ret(d, px - 2, 109, 25, 1, "#7a6489"); ret(d, px - 2, 112, 25, 1, "#43344f")
    ret(d, 30, 85, 2, 2, "#2e2942"); im.alpha_composite(D.chapeu(), (24, 86))
    # parede da direita: mariposa, relógio e a estante das coisas dele
    im.alpha_composite(D.mariposa(), (237, 5))
    rx, ry = 268, 14
    for r, cor in ((8, "#2e2942"), (7, "#e8dcc8"), (6, "#fbf7ee")):
        d.ellipse([rx - r, ry - r, rx + r, ry + r], fill=c(cor))
    for a in range(0, 360, 90):
        d.point((round(rx + 5 * math.sin(math.radians(a))), round(ry - 5 * math.cos(math.radians(a)))), fill=c("#8a8198"))
    m, hh = est["minuto"], est["hora"] % 12
    for ang, l, cor in ((m * 6, 5, "#8a8198"), (hh * 30 + m / 2, 3, "#2e2942")):
        d.line([rx, ry, round(rx + l * math.sin(math.radians(ang))), round(ry - l * math.cos(math.radians(ang)))], fill=c(cor))
    d.point((rx, ry), fill=c("#e2604f"))
    for y0 in (51, 75):
        ret(d, 237, y0, 40, 4, "#2e2942"); ret(d, 238, y0, 38, 3, "#b97d4b"); ret(d, 238, y0, 38, 1, "#e0ab74")
    im.alpha_composite(D.cavaleiro(), (239, 34)); im.alpha_composite(D.girafa(), (264, 34))
    im.alpha_composite(D.urso(), (238, 59))
    for x, al, lw, cor in ((252, 12, 3, "#4a86d8"), (255, 14, 3, "#e2604f"), (258, 11, 3, "#efb54a"), (261, 13, 3, "#4bab72")):
        ret(d, x, 75 - al, lw, al, cor); ret(d, x, 75 - al, 1, al, mistura(c(cor), c("#ffffff"), .3)); ret(d, x, 77 - al, lw, 1, "#f1efe9")
    ret(d, 267, 69, 7, 6, "#f1efe9"); ret(d, 273, 69, 1, 6, "#c9c3d2")
    for x, y in ((270, 61), (268, 63), (272, 62), (266, 65), (274, 65), (269, 66), (272, 66), (275, 68), (276, 71)):
        ret(d, x, y, 2, 3, "#3c8f5c"); d.point((x, y), fill=c("#7cd08f"))
    # balcão do café, na altura da cintura
    ret(d, 235, 103, 45, 23, "#2e2942"); ret(d, 236, 104, 44, 6, "#e8dcc8"); ret(d, 236, 104, 44, 1, "#f7f0e2"); ret(d, 236, 109, 44, 1, "#b9aa98")
    ret(d, 236, 110, 44, 14, "#7c6a94")
    for x in (238, 259):
        ret(d, x, 112, 19, 10, "#8a77a4"); ret(d, x, 112, 19, 1, "#a08cba"); ret(d, x, 121, 19, 1, "#675780"); ret(d, x + 7, 114, 5, 1, "#efe4d2")
    cafeteira(d, 256, 87)
    # tapete
    tx, ty = TAPETE
    for y in range(ty - 14, ty + 15):
        k = (y - ty) / 14.5
        l = int(76 * math.sqrt(max(0, 1 - k * k)))
        for x in range(tx - l, tx + l):
            q = math.hypot((x - tx) / 76, k)
            cor = "#3a4f86" if q > .93 else "#e8dcc8" if q > .85 else "#4a68a8" if q > .5 else "#5a7cc0" if q > .44 else "#4a68a8"
            if (x + y) % 2 and .5 < q < .85: cor = "#4562a0"
            d.point((x, y), fill=c(cor))
    # mesas, monitores (a tela vem depois, acesa) e o que cada uma tem em cima
    for cx in MESAS:
        x = cx - 22
        ret(d, x + 2, 125, 42, 2, "#7d5136")
        ret(d, x + 1, 111, 4, 15, "#7d4b2f"); ret(d, x + 39, 111, 4, 15, "#7d4b2f"); ret(d, x + 1, 111, 1, 15, "#9a623f")
        ret(d, x + 5, 111, 34, 5, "#8b5a3a"); ret(d, x + 5, 115, 34, 1, "#6b4028")
        ret(d, x - 1, 103, 46, 10, "#5a3822"); ret(d, x, 104, 44, 6, "#d69a62"); ret(d, x, 104, 44, 1, "#ecb981"); ret(d, x, 110, 44, 2, "#b97d4b")
        ret(d, cx - 5, 104, 10, 2, "#23212e"); ret(d, cx - 2, 101, 4, 4, "#23212e")
        ret(d, cx - 17, 83, 34, 19, "#23212e"); ret(d, cx - 16, 83, 32, 1, "#45415a")
        ret(d, cx - 8, 107, 16, 2, "#3c394b"); ret(d, cx - 8, 107, 16, 1, "#6a6680")
    x = MESAS[1]; ret(d, x + 18, 100, 4, 5, "#c9713f"); ret(d, x + 18, 100, 4, 1, "#e08a55"); ret(d, x + 19, 92, 2, 8, "#4bab72"); ret(d, x + 17, 95, 2, 3, "#4bab72"); ret(d, x + 21, 93, 2, 3, "#6cc78a"); d.point((x + 19, 92), fill=c("#f3a6c0"))
    x = MESAS[2]; ret(d, x - 21, 104, 5, 2, "#2b2b33"); ret(d, x - 19, 97, 1, 7, "#2b2b33"); ret(d, x - 20, 92, 3, 6, "#3d4352"); ret(d, x - 20, 92, 3, 1, "#a9b4c0")
    x = MESAS[3]; ret(d, x - 22, 104, 7, 4, "#6b4028"); ret(d, x - 21, 104, 5, 3, "#efe3c6"); ret(d, x - 20, 105, 3, 1, "#8a7a62")
    # planta grande no canto
    ret(d, 1, 152, 15, 14, "#2e2942"); ret(d, 2, 153, 13, 12, "#d98d5f"); ret(d, 2, 153, 13, 2, "#efae82"); ret(d, 12, 155, 3, 10, "#b86f45")
    for x0, dx, dy, n in ((8, -.35, -1, 22), (8, .3, -1, 20), (8, .8, -.9, 14), (8, -.8, -.8, 10), (8, 0, -1, 26)):
        for k in range(n):
            x, y = x0 + dx * k + (k / n) ** 2 * dx * 5, 152 + dy * k * (1 - .25 * k / n)
            l = 1 + int(3.2 * math.sin(k / n * math.pi))
            ret(d, round(x) - l // 2, round(y), l + 1, 1, "#3c8f5c" if k % 3 else "#2f7a4d"); d.point((round(x), round(y)), fill=c("#7cd08f"))
    v = D.violao(); im.alpha_composite(v, (264, H - 2 - v.height))
    return im


def cafeteira(d, x, y):
    """Máquina de expresso: corpo, bico, bandeja e o porta-filtro."""
    ret(d, x, y, 19, 18, "#23212e"); ret(d, x + 1, y + 1, 17, 15, "#d8584c"); ret(d, x + 1, y + 1, 17, 2, "#ef7e70"); ret(d, x + 16, y + 3, 2, 13, "#b5423a")
    ret(d, x + 3, y + 7, 12, 9, "#23212e"); ret(d, x + 6, y + 7, 6, 2, "#c9c6d4"); ret(d, x + 8, y + 9, 2, 1, "#8d8a9b")
    ret(d, x + 2, y + 16, 14, 1, "#c9c6d4"); ret(d, x + 3, y + 4, 2, 2, "#f1efe9"); ret(d, x + 6, y + 4, 1, 1, "#f1efe9")


def gabinete():
    """O gabinete branco com moldura de madeira, onde o gato gosta de deitar."""
    im, d = nova(22, 19)
    ret(d, 0, 0, 22, 18, "#241a24"); ret(d, 1, 1, 20, 2, "#d9a669"); ret(d, 1, 1, 20, 1, "#f0c58e")
    ret(d, 1, 3, 9, 14, "#dfe5ee"); ret(d, 2, 4, 7, 11, "#1d2030"); ret(d, 3, 5, 5, 5, "#3a4a78"); ret(d, 4, 6, 3, 3, "#1d2030"); ret(d, 3, 11, 5, 1, "#6a5cc0"); ret(d, 3, 13, 5, 1, "#2f3450")
    ret(d, 10, 3, 1, 14, "#c18a50"); ret(d, 11, 3, 10, 14, "#f0f3f8")
    for y in range(4, 16):
        for x in range(12, 20):
            if (x + y) % 2: d.point((x, y), fill=c("#b4bccb"))
    ret(d, 11, 16, 10, 1, "#c6cedb"); ret(d, 2, 18, 3, 1, "#241a24"); ret(d, 17, 18, 3, 1, "#241a24")
    return im


def cadeira():
    """Cadeira preta de tela, de costas. O encosto fica entre a gente e quem senta."""
    im, d = nova(20, 21)
    ret(d, 5, 0, 10, 11, "#15141c"); ret(d, 4, 1, 12, 9, "#15141c"); ret(d, 5, 1, 10, 9, "#2c2a38")
    for y in range(2, 9):
        for x in range(5, 15):
            if (x + y) % 2: d.point((x, y), fill=c("#403d50"))
    ret(d, 5, 1, 10, 1, "#575369"); ret(d, 9, 2, 2, 9, "#1c1a26")
    ret(d, 3, 11, 14, 3, "#15141c"); ret(d, 4, 11, 12, 1, "#3a3748")
    ret(d, 9, 14, 2, 3, "#8d8a9b"); ret(d, 4, 17, 12, 1, "#15141c"); ret(d, 2, 18, 4, 1, "#15141c"); ret(d, 14, 18, 4, 1, "#15141c"); ret(d, 9, 18, 2, 2, "#15141c")
    ret(d, 1, 19, 3, 2, "#2c2a38"); ret(d, 16, 19, 3, 2, "#2c2a38")
    return im


def pufe():
    im, d = nova(36, 22)
    d.ellipse([0, 3, 35, 21], fill=c("#7a2f3a")); d.ellipse([1, 2, 34, 19], fill=c("#d8584c")); d.ellipse([4, 1, 30, 13], fill=c("#e8705f")); d.ellipse([9, 3, 26, 11], fill=c("#c94b43"))
    return img(im, PUFE[0] - 18, PUFE[1] - 15)


def lampiao(acesa):
    """Poste de ferro com globo de vidro e vaga-lumes dentro."""
    im, d = nova(15, 40)
    ret(d, 7, 14, 1, 23, "#15141c"); ret(d, 6, 14, 1, 23, "#3c394b"); ret(d, 3, 37, 9, 2, "#15141c"); ret(d, 4, 36, 7, 1, "#3c394b")
    for x, y in ((4, 17), (3, 18), (3, 19), (4, 20), (5, 20), (9, 17), (10, 18), (10, 19), (9, 20), (8, 20), (5, 34), (4, 35), (8, 34), (9, 35)): d.point((x, y), fill=c("#15141c"))
    ret(d, 6, 0, 2, 2, "#15141c"); ret(d, 4, 2, 6, 1, "#15141c"); ret(d, 3, 12, 8, 2, "#15141c")
    d.ellipse([1, 2, 12, 13], fill=c("#15141c")); d.ellipse([2, 3, 11, 12], fill=c("#fff3c9" if acesa else "#cfe3e6"))
    d.ellipse([3, 4, 8, 9], fill=c("#fffdf0" if acesa else "#e6f3f4")); ret(d, 4, 2, 6, 1, "#15141c")
    luzes = "".join(f'<rect class="vaga{k}" x="{x}" y="{y}" width="1" height="1" fill="{"#f0a83a" if acesa else "#7fae9a"}"/>' for k, (x, y) in enumerate(((228, 97), (231, 94))))
    return img(im, 224, 87) + luzes


# ------------------------------------------------------------------ telas dos projetos
def telas():
    w, h = 32, 15
    r = []
    # Norte: abas na lateral e a página mudando de cor com o espaço
    t, d = nova(w * 4, h)
    for q, (ceu, mar) in enumerate((("#9fd0f5", "#2b6cf5"), ("#ffc89a", "#d8584c"), ("#c5b4f5", "#6a4fc4"), ("#a8e6c4", "#2f8f63"))):
        x = q * w
        ret(d, x, 0, w, h, "#16171d"); ret(d, x + 9, 1, 22, 13, ceu); ret(d, x + 9, 8, 22, 6, mar)
        ret(d, x + 9, 8, 22, 1, mistura(c(mar), c("#ffffff"), .35)); ret(d, x + 24, 3, 3, 3, "#fff6d6")
        for k in range(5): ret(d, x + 11 + k * 4 + q % 2, 10 + k % 2 * 2, 2, 1, mistura(c(mar), c("#ffffff"), .5))
        for k in range(5): ret(d, x + 1, 2 + k * 2 + (k > 1), 6, 1, "#ffffff" if k == q else "#4a4d5c")
    r.append((t, 4, 14000))
    # Office: a lista de agentes e o terminal digitando
    t, d = nova(w * 8, h)
    linhas = [(0, 9, "#e6e8f0"), (1, 13, "#7d8296"), (2, 7, "#a68cf0"), (2, 15, "#62d196"), (0, 11, "#e6e8f0"), (0, 4, "#62d196")]
    for q in range(8):
        x = q * w
        ret(d, x, 0, w, h, "#10131f"); ret(d, x, 0, 8, h, "#1b1f30")
        for k, (pele, cab) in enumerate((("#eab894", "#2b2530"), ("#9a6444", "#efb54a"), ("#ffe2cc", "#8e3b2b"))):
            pulo = 1 if (q + k) % 4 == 0 else 0
            ret(d, x + 2, 2 + k * 4 - pulo, 4, 3, pele); ret(d, x + 2, 1 + k * 4 - pulo, 4, 1, cab)
        for k, (rec, l, cor) in enumerate(linhas):
            if k < q: ret(d, x + 10 + rec * 2, 2 + k * 2, l, 1, cor)
        if q < 6: ret(d, x + 10, 2 + q * 2, 1, 1, "#62d196"); ret(d, x + 12, 2 + q * 2, 2, 1, "#ffffff")
    r.append((t, 8, 7200))
    # Resenha: duas pessoas na call e a onda da voz
    t, d = nova(w * 6, h)
    rnd = random.Random(8)
    for q in range(6):
        x = q * w
        ret(d, x, 0, w, h, "#101116")
        for k, cor in ((0, "#2f74ff"), (1, "#8cbcff")):
            fala = (q // 3) == k
            if fala: d.ellipse([x + 4 + k * 17, 0, x + 11 + k * 17, 7], fill=c("#57d98a"))
            d.ellipse([x + 5 + k * 17, 1, x + 10 + k * 17, 6], fill=c(cor))
            ret(d, x + 6 + k * 17, 3, 1, 1, "#0b0c10"); ret(d, x + 9 + k * 17, 3, 1, 1, "#0b0c10")
        for k in range(13):
            a = rnd.randrange(1, 6)
            ret(d, x + 3 + k * 2, 14 - a, 1, a, "#2f74ff" if a < 4 else "#8cbcff")
    r.append((t, 6, 1080))
    # Fio: a conversa andando
    t, d = nova(w * 6, h)
    for q in range(6):
        x = q * w
        ret(d, x, 0, w, h, "#0d2f2b"); ret(d, x, 0, 6, h, "#06675b")
        for k in range(3): ret(d, x + 2, 2 + k * 4, 2, 2, "#fcfdfa" if k == q // 2 else "#3c9184")
        for k, (dirt, l) in enumerate(((0, 12), (1, 9), (0, 15), (1, 13))):
            if k <= q - 1:
                bx = x + (8 if not dirt else 30 - l)
                ret(d, bx, 1 + k * 3 + (k > 0), l, 2, "#e4efe9" if not dirt else "#2fb39e")
        if q in (0, 2): ret(d, x + 8, 12, 1, 1, "#e4efe9"); ret(d, x + 10, 12, 1, 1, "#e4efe9"); ret(d, x + 12, 12, 1, 1, "#e4efe9")
    r.append((t, 6, 8400))
    return r


def tira(im, w, n, ms, x, y, extra=""):
    """Uma tira de quadros lado a lado, trocando a cada ms."""
    CSS.add(f"@keyframes t{w*n}{{to{{transform:translateX(-{w*n}px)}}}}")
    return (f'<svg x="{x}" y="{y}" width="{w}" height="{im.height}" viewBox="0 0 {w} {im.height}"{extra}>'
            f'<image width="{im.width}" height="{im.height}" style="animation:t{w*n} {ms*n/1000:g}s steps({n}) infinite" href="{uri(im)}"/></svg>')


CSS = set()


# ------------------------------------------------------------------ gente e bicho
def tira_de(folha, linha, n):
    return folha.crop((0, linha * 34, n * 24, (linha + 1) * 34))


def poses_do_lucas():
    folha = Image.open(AQUI / "sprites/lucas.png").convert("RGBA")
    return {k: (tira_de(folha, v["linha"], v["quadros"]), v["quadros"], v["ms"], 12, 31)
            for k, v in json.loads((AQUI / "sprites/lucas.json").read_text()).items()}


def poses_da_visita(n):
    folha = Image.open(AQUI / f"sprites/visita-{n:02d}.png").convert("RGBA")
    return {k: (tira_de(folha, v["linha"], v["quadros"]), v["quadros"], v["ms"], 12, 31)
            for k, v in json.loads((AQUI / "sprites/sprites.json").read_text())["visita"].items()}


def poses_do_gato():
    return {k: (t, n, ms, ax, t.height - 1) for k, (t, n, ms, ax) in D.gato().items()}


class Ator:
    """Alguém com um roteiro que se repete: uma lista de cenas (de, até, pose, saída, chegada, passos)."""

    def __init__(self, id_, poses, anda="anda_", vel=25):
        self.id, self.poses, self.anda, self.vel = id_, poses, anda, vel
        self.cenas, self.t, self.pos, self.marca = [], 0.0, None, {}

    def em(self, *p):
        self.pos = p
        return self

    def marcar(self, nome):
        self.marca[nome] = self.t
        return self

    def faz(self, pose, seg):
        self.cenas.append((self.t, self.t + seg, pose, self.pos, self.pos, 0)); self.t += seg
        return self

    def move(self, x, y, pose, seg):
        n = max(1, abs(x - self.pos[0]), abs(y - self.pos[1]))
        self.cenas.append((self.t, self.t + seg, pose, self.pos, (x, y), n)); self.t += seg; self.pos = (x, y)
        return self

    def vai(self, *pontos, com=None):
        for x, y in pontos:
            dx, dy = x - self.pos[0], y - self.pos[1]
            if dx or dy:
                lado = ("dir" if dx > 0 else "esq") if dx else ("baixo" if dy > 0 else "cima")
                self.move(x, y, (com or self.anda) + lado, math.hypot(dx, dy) / self.vel)
        return self

    def quando(self, cond):
        """Intervalos das cenas em que cond(pose, y mais fundo) vale."""
        return [(t0, t1) for t0, t1, p, a, b, _ in self.cenas if cond(p, max(a[1], b[1]))]

    def trilho(self, conteudo, atraso=0.0):
        """Põe o conteúdo pra andar junto com o ator."""
        T, passos = self.t, []
        for t0, _, _, a, _, n in self.cenas:
            passos.append(f"{t0/T*100:.3f}%{{transform:translate({a[0]}px,{a[1]}px);animation-timing-function:{f'steps({n})' if n else 'step-end'}}}")
        f = self.cenas[-1][4]
        CSS.add(f"@keyframes p{self.id}{{{''.join(passos)}100%{{transform:translate({f[0]}px,{f[1]}px)}}}}")
        a = self.cenas[0][3]
        return f'<g transform="translate({a[0]} {a[1]})" style="animation:p{self.id} {T:.2f}s {atraso:.2f}s infinite">{conteudo}</g>'

    def svg(self, atraso=0.0, cond=lambda p, y: True, junto=""):
        sai = []
        for pose in dict.fromkeys(c_[2] for c_ in self.cenas):
            vezes = self.quando(lambda p, y: p == pose and cond(p, y))
            if vezes:
                t, n, ms, ax, ay = self.poses[pose]
                sai.append(visivel(self.t, vezes, tira(t, t.width // n, n, ms, -ax, -ay), atraso))
        return self.trilho("".join(sai) + junto, atraso)


def visivel(T, vezes, conteudo, atraso=0.0):
    """Mostra o conteúdo só nesses intervalos de um ciclo de T segundos."""
    juntos = []
    for a, b in sorted(vezes):
        if juntos and a - juntos[-1][1] < 1e-6: juntos[-1][1] = b
        else: juntos.append([a, b])
    if juntos == [[0.0, T]] or (len(juntos) == 1 and juntos[0][0] == 0 and T - juntos[0][1] < 1e-6): return f"<g>{conteudo}</g>"
    ks = {0.0: 0}
    for a, b in juntos: ks[b] = 0
    for a, b in juntos: ks[a] = 1
    regra = "".join(f"{t/T*100:.3f}%{{opacity:{v}}}" for t, v in sorted(ks.items()) if t < T - 1e-6)
    nome = f"v{zlib.crc32(regra.encode()):x}"
    CSS.add(f"@keyframes {nome}{{{regra}}}")
    return f'<g opacity="{ks[0.0]}" style="animation:{nome} {T:.2f}s step-end {atraso:.2f}s infinite">{conteudo}</g>'


def roteiro(est):
    """O dia do Lucas. A caneca sai da mesa com ele, enche na máquina e volta pra mesa."""
    b, mx, chao = Ator("l", poses_do_lucas()), MESAS[est["mesa"]], 163
    sentar = lambda seg: b.vai((b.pos[0], chao), (mx, chao), (mx, 134)).em(mx, 130).faz("senta", 1).faz("digita", seg)

    def carinho():
        x, y = GATO[0] + 15, GATO[1] + 1
        b.vai((b.pos[0], chao), (x, chao), (x, y)).marcar("carinho").faz("carinho", 4.4)

    def cafe():
        b.em(mx, 134).marcar("pega").vai((mx, chao), (CAFE[0], chao), CAFE, com="caneca_")
        b.marcar("enche").faz("usa", 4).marcar("cheia")
        for pose, seg in (("segura", 1.6), ("gole", .9), ("segura", 2.2), ("gole", 1.1), ("segura", 1)): b.faz(pose, seg)
        b.vai((CAFE[0], chao), (mx, chao), (mx, 134), com="caneca_").marcar("larga")

    if est["modo"] == "dormindo":
        return b.em(mx, 134).faz("acena", 4.4).faz("alonga", 1.8).em(mx, 130).faz("senta", 1).faz("dorme", 42)
    b.em(*CENTRO).faz("acena", 4.6).faz("feliz", .8)
    if est["modo"] == "pausa":
        b.vai((PUFE[0], chao)).faz("para", .3).em(PUFE[0], PUFE[1] - 1).faz("joga", 13).em(PUFE[0], chao).faz("para", .3)
    carinho()
    sentar(9)
    cafe()
    b.em(mx, 130).faz("senta", 1).faz("digita", 15).em(mx, 134).faz("alonga", 1.6)
    return b.vai((mx, chao), CENTRO)


def roteiro_do_gato(b, est):
    """Mesma duração do roteiro do Lucas, adiantado pra ele estar no tapete na hora do carinho."""
    g = Ator("g", poses_do_gato(), vel=30)
    if est["modo"] == "dormindo":
        return g.em(*GABINETE).faz("dorme", 9), 0.0
    g.em(*GABINETE).faz("deitado", 17).move(48, 140, "anda_dir", .5).vai((GATO[0] - 14, 140), GATO)
    g.marcar("chega").faz("senta", 11)
    volta = 1.2 + math.hypot(GATO[0] - 48, GATO[1] - 140) / g.vel + .5
    g.faz("dorme", b.t - g.t - volta).faz("senta", 1.2).vai((48, 140)).move(*GABINETE, "anda_esq", .5)
    return g, (b.marca["carinho"] - g.marca["chega"] - 3) % b.t - b.t


def balao(frase, x, y):
    """Balão de fala ao lado da cabeça de quem está em (x, y)."""
    l = largura(frase) + 10
    im, d = nova(l, 17)
    ret(d, 1, 0, l - 2, 13, "#1c1a28"); ret(d, 0, 1, l, 11, "#1c1a28"); ret(d, 1, 1, l - 2, 11, "#ffffff")
    texto(d, 5, 4, frase, c("#1c1a28"))
    esq = x - 13 - l >= 2
    for k in range(4):
        px = l - 9 + k if esq else 8 - k
        ret(d, px - 1, 12 + k, 6 - k, 1, "#1c1a28"); ret(d, px, 11 + k, max(0, 4 - k), 1, "#ffffff")
    return img(im, x - 11 - l if esq else x + 12, y - 39 if esq else y - 49)


def placa(nome):
    """O nome em cima da cabeça, com contorno."""
    l = largura(nome)
    im, d = nova(l + 2, 7)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1): texto(d, 1 + a, 1 + b, nome, c("#1c1a28"))
    texto(d, 1, 1, nome, c("#ffffff"))
    return im


def visitas(est):
    sai = []
    for k, nome in enumerate(est["visitas"][-len(LUGARES):]):
        x, y = LUGARES[k]
        v = Ator(f"v{k}", poses_da_visita(zlib.crc32(nome.encode()) % 24), vel=22)
        v.em(x, y).faz("acena", 2.6).faz("para", 3 + k)
        if k % 2: v.faz("cafe", 5)
        else: v.vai((x + 14, y)).faz("conversa", 3.4).vai((x, y))
        v.faz("para", 2)
        p = placa(nome[:12])
        sai.append((y, v.svg(-1.7 * k, junto=img(p, max(2 - x, min(W - 2 - p.width - x, -p.width // 2)), -37))))
    return sai


# ------------------------------------------------------------------ luz
def penumbra(est):
    """Sombra da sala à noite, com clarões do lampião, das telas e da máquina de café."""
    dorme = est["modo"] == "dormindo"
    base = max(0, min(1, (6 - est["sol"]) / 16)) * (.66 if dorme else .5)
    if est["chuva"]: base = max(base, .2)
    if base < .03: return "", False
    acesa = not dorme and base > .15
    im, _ = nova()
    px = im.load()
    luzes = [(cx, 96, 30, 26, .3) for cx in MESAS] + [(MESAS[est["mesa"]], 112, 40, 36, .45), (27, 112, 24, 20, .35)]
    if acesa: luzes += [(231, 96, 92, 78, .9), (264, 96, 26, 30, .3), (TAPETE[0], TAPETE[1] - 4, 96, 44, .62)]
    jx, jy, w, h = JAN
    for y in range(H):
        for x in range(W):
            if jx <= x < jx + w and jy <= y < jy + h: continue
            s = 1.0
            for lx, ly, rx, ry, f in luzes:
                q = math.hypot((x - lx) / rx, (y - ly) / ry)
                if q < 1: s *= 1 - f * (1 - q) ** .8
            a = round(base * s * 24) / 24
            if a > 0: px[x, y] = (15, 14, 44, round(a * 255))
    return img(im), acesa


def painel(est):
    """O gráfico de contribuições das últimas sete semanas, num painelzinho aceso na parede."""
    im, d = nova(23, 21)
    cores = ["#20242f", "#0e6b33", "#1a9a45", "#35c95e", "#7bf59a"]
    ret(d, 0, 0, 23, 21, "#14161f")
    for i, n in enumerate(est["contribs"][-49:]):
        ret(d, 1 + i // 7 * 3, i % 7 * 3, 2, 2, cores[n])
    return img(im, 6, 7)


# ------------------------------------------------------------------ montagem
def cena(est):
    CSS.clear()
    CSS.update({
        "@keyframes pisca{0%,100%{opacity:1}50%{opacity:.15}}", "@keyframes apaga{0%,100%{opacity:1}45%{opacity:0}}",
        "@keyframes onda{0%,100%{opacity:.1;transform:translateX(0)}50%{opacity:.75;transform:translateX(2px)}}",
        "@keyframes nuvem{to{transform:translateX(224px)}}", f"@keyframes chuva{{to{{transform:translateY({JAN[3]}px)}}}}",
        "@keyframes bonde{0%,8%{transform:translate(0,0)}25%{transform:translate(8px,-3.5px)}42%{transform:translate(17px,-9px)}50%,58%{transform:translate(27px,-18.5px)}75%{transform:translate(17px,-9px)}92%{transform:translate(8px,-3.5px)}100%{transform:translate(0,0)}}",
        "@keyframes barco{0%{transform:translateX(196px)}100%{transform:translateX(-12px)}}",
        "@keyframes sobe{0%{opacity:0;transform:translateY(0)}20%{opacity:.9}70%{opacity:.7}100%{opacity:0;transform:translateY(-10px)}}",
        "@keyframes boia{0%,100%{transform:translateY(0)}50%{transform:translateY(-2px)}}",
        "@keyframes vaga{0%,100%{transform:translate(0,0)}20%{transform:translate(2px,-1px)}45%{transform:translate(3px,2px)}70%{transform:translate(-1px,3px)}85%{transform:translate(-1px,1px)}}",
        "@keyframes pinga{0%{transform:translateY(0)}100%{transform:translateY(2px)}}",
    })
    fora, vivo = paisagem(est)
    jx, jy, w, h = JAN
    b, mx = roteiro(est), MESAS[est["mesa"]]
    g, adianta = roteiro_do_gato(b, est)
    sombra, acesa = penumbra(est)
    T, longe = b.t, lambda p, y: y <= 131
    p = [f'<clipPath id="j"><rect x="{jx}" y="{jy}" width="{w}" height="{h}"/></clipPath>',
         f'<g clip-path="url(#j)">{img(fora, jx, jy)}{vivo}</g>', img(sala(est)), tira(D.larva(), 12, 12, 260, 251, 37), lampiao(acesa)]
    # a caneca: na mesa, menos entre pegar e largar; na máquina, enquanto enche
    can = carimbo_caneca()
    fora_da_mesa = [(b.marca["pega"], b.marca["larga"])] if "pega" in b.marca else []
    if fora_da_mesa:
        a, z = fora_da_mesa[0]
        p.append(visivel(T, [(0, a), (z, T)], img(can, mx - 21, 102)))
        cx, cy = 262, 97
        jorro = f'<rect class="pinga" x="{cx+2}" y="{cy-1}" width="2" height="3" fill="#5a3420"/>'
        p.append(visivel(T, [(b.marca["enche"], b.marca["cheia"])], jorro + img(can, cx, cy)))
    else:
        p.append(img(can, mx - 21, 102))
    fone, df = nova(9, 7)
    ret(df, 2, 0, 5, 1, "#f1efe9"); ret(df, 1, 1, 1, 3, "#f1efe9"); ret(df, 7, 1, 1, 3, "#f1efe9"); ret(df, 0, 3, 2, 4, "#2b2b33"); ret(df, 7, 3, 2, 4, "#2b2b33")
    p.append(visivel(T, b.quando(lambda q, y: q not in ("digita", "senta")), img(fone, mx + 12, 102)))
    # de trás pra frente: quem está na mesa, as cadeiras, o gabinete, o gato, o pufe, as visitas e quem anda na frente
    p.append(b.svg(cond=longe))
    p += [img(cadeira(), cx - 10, 117) for cx in MESAS]
    p += [img(gabinete(), GABINETE[0] - 11, GABINETE[1] - 1), g.svg(adianta), pufe()]
    ctl, dc = nova(9, 5)
    ret(dc, 0, 1, 9, 3, "#23212e"); ret(dc, 1, 0, 7, 2, "#23212e"); ret(dc, 1, 1, 7, 2, "#e8e6ee"); ret(dc, 6, 1, 1, 1, "#e2604f"); ret(dc, 2, 1, 1, 1, "#4a86d8"); ret(dc, 0, 4, 2, 1, "#23212e"); ret(dc, 7, 4, 2, 1, "#23212e")
    p.append(visivel(T, b.quando(lambda q, y: q != "joga"), img(ctl, PUFE[0] + 21, PUFE[1] + 1)))
    p += [v for _, v in sorted(visitas(est), key=lambda v: v[0])]
    p.append(b.svg(cond=lambda q, y: not longe(q, y)))
    p.append(sombra)
    # o que tem luz própria vem por cima da sombra
    if acesa: p.append(lampiao(True))
    p.append(painel(est))
    for i, (t, n, ms) in enumerate(telas()):
        apaga = est["modo"] == "dormindo" and i != est["mesa"]
        p.append(tira(t, 32, n, ms / n, MESAS[i] - 16, 84, ' opacity=".35"' if apaga else ""))
    nome = PROJETOS[est["mesa"]][1]
    p.append(f'<rect x="{mx - largura(nome)//2}" y="{jy+h+9}" width="{largura(nome)}" height="1" fill="#ffb84a"/><rect x="271" y="91" width="2" height="1" fill="#7cf0a0"/>')
    if "enche" in b.marca:
        vapor = "".join(f'<rect class="sobe" style="animation-delay:-{k*.7:.1f}s" x="{263+k*2}" y="{94-k%2}" width="1" height="2" fill="#fff"/>' for k in range(3))
        p.append(visivel(T, [(b.marca["enche"], b.marca["cheia"])], vapor))
        vapor = "".join(f'<rect class="sobe" style="animation-delay:-{k*.7:.1f}s" x="{CAFE[0]+2+k*2}" y="{CAFE[1]-15-k%2}" width="1" height="2" fill="#fff"/>' for k in range(3))
        p.append(visivel(T, b.quando(lambda q, y: q == "segura"), vapor))
    if "carinho" in b.marca:
        co, d2 = nova(5, 5)
        for y, l in enumerate((".r.r.", "rrrrr", "rrrrr", ".rrr.", "..r..")):
            for x, ch in enumerate(l):
                if ch == "r": d2.point((x, y), fill=c("#ff6b81" if (x, y) != (1, 1) else "#ffd0d6"))
        cs = "".join(f'<g class="sobe2" style="animation-delay:-{k*.8:.1f}s">{img(co, GATO[0] - 6 + k * 5, GATO[1] - 23 - k % 2 * 3)}</g>' for k in range(3))
        p.append(visivel(T, b.quando(lambda q, y: q == "carinho"), cs))
    # o losango e o nome, que andam com ele; sentado na mesa, só o losango, pra não tapar a tela
    lo, sentado = D.losango(), ("digita", "senta", "dorme")
    l, pl = tira(lo, 9, 4, 230, -4, -50), placa("LUCAS")
    baixo = tira(lo, 9, 4, 230, -4, -38)
    p.append(b.trilho(visivel(T, b.quando(lambda q, y: q not in sentado), f'<g class="boia">{l}</g>{img(pl, -pl.width // 2, -37)}')
                      + visivel(T, b.quando(lambda q, y: q in sentado), f'<g class="boia">{baixo}</g>')))
    if est["modo"] == "dormindo":
        for k in range(3):
            z, dz = nova(4 + k, 5)
            ret(dz, 0, 0, 3 + k, 1, "#fff"); ret(dz, 0, 4, 3 + k, 1, "#fff"); ret(dz, 2 + k // 2, 1, 1, 1, "#fff"); ret(dz, 1 + k // 2, 2, 1, 1, "#fff"); ret(dz, 0, 3, 1, 1, "#fff")
            p.append(visivel(T, b.quando(lambda q, y: q == "dorme"), f'<g class="zz" style="animation-delay:-{3-k}s">{img(z, mx + 11 + k * 4, 104 - k * 5)}</g>'))
    else:
        nota, dn = nova(5, 6)
        ret(dn, 2, 0, 1, 5, "#fff"); ret(dn, 3, 0, 2, 1, "#fff"); ret(dn, 4, 1, 1, 1, "#fff"); ret(dn, 0, 4, 2, 2, "#fff")
        p.append(visivel(T, b.quando(lambda q, y: q == "digita"), "".join(
            f'<g class="nota" style="animation-delay:-{k*1.6:.1f}s">{img(nota, mx + (13 if k else -17), 108 - k * 3)}</g>' for k in range(2))))
    x, y = b.cenas[0][3]
    p.append(visivel(T, b.quando(lambda q, y: q in ("acena", "feliz")), balao("OPA, SOU O LUCAS!", x, y)))
    css = ("image{image-rendering:pixelated}rect,path{shape-rendering:crispEdges}"
           ".pisca{animation:pisca 5s steps(4) infinite}.apaga{animation:apaga 24s step-end infinite}.onda{animation:onda 4s steps(4) infinite}"
           ".nuvem{animation:nuvem 160s linear infinite}.chuva{animation:chuva .55s linear infinite}.bonde{animation:bonde 44s linear infinite}"
           ".barco{animation:barco 170s linear -70s infinite}.sobe{animation:sobe 2.1s steps(8) infinite}.sobe2{animation:sobe 2.4s steps(9) infinite}.zz,.nota{animation:sobe 3s steps(9) infinite}"
           ".boia{animation:boia 2.4s steps(3) infinite}.vaga0{animation:vaga 5s linear infinite}.vaga1{animation:vaga 7s linear -3s infinite reverse}.pinga{animation:pinga .3s steps(2) infinite}"
           + "".join(sorted(CSS)) + "@media(prefers-reduced-motion:reduce){*{animation-play-state:paused!important}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W*3}" height="{H*3}" role="img" aria-label="{est["alt"]}">'
            f'<title>{est["alt"]}</title><style>{css}</style>{"".join(p)}</svg>')


def carimbo_caneca():
    return D.carimbo(["wcccw..", "wwwwhoo", "wwwwh.o", "wwwwhoo", ".wwwh.."], {"w": "#f4f2ee", "c": "#6b4226", "h": "#cfcac0", "o": "#f4f2ee"}, "#2a2433")


# ------------------------------------------------------------------ dados reais
def baixa(url, cru=False):
    r = urllib.request.Request(url, headers={"User-Agent": "readme-vivo", "Accept": "*/*"})
    with urllib.request.urlopen(r, timeout=20) as f:
        s = f.read().decode()
    return s if cru else json.loads(s)


def dados():
    agora = datetime.now(timezone.utc)
    pushes = {}
    for rep, _ in PROJETOS:
        pushes[rep] = baixa(f"https://api.github.com/repos/{USUARIO}/{rep}")["pushed_at"]
    tempo = baixa(f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}&current=temperature_2m,weather_code,cloud_cover")["current"]
    pag = baixa(f"https://github.com/users/{USUARIO}/contributions", cru=True)
    dias = sorted(re.findall(r'data-date="([\d-]+)"[^>]*data-level="(\d)"', pag))
    return {"agora": agora.isoformat(), "pushes": pushes, "temperatura": tempo["temperature_2m"], "codigo": tempo["weather_code"],
            "nuvens": tempo["cloud_cover"], "contribs": [int(n) for _, n in dias], "visitas": []}


def semanas(dias, l):
    """Completa a semana corrente com dias vazios, pra cada coluna do painel ir de domingo a sábado."""
    return dias + [0] * (6 - (l.weekday() + 1) % 7)


def estado(dd):
    t = datetime.fromisoformat(dd["agora"])
    l = t.astimezone(RIO)
    ult = max(dd["pushes"], key=lambda k: dd["pushes"][k])
    horas = (t - datetime.fromisoformat(dd["pushes"][ult].replace("Z", "+00:00"))).total_seconds() / 3600
    modo = "trabalhando" if horas < 6 else "dormindo" if 2 <= l.hour < 8 else "pausa"
    sol, ha = solar(t)
    mesa = [k for k, _ in PROJETOS].index(ult)
    cod = dd["codigo"]
    est = {"sol": sol, "ha": ha, "lua": fase_da_lua(t), "hora": l.hour, "minuto": l.minute, "nuvens": dd["nuvens"],
           "chuva": cod in range(51, 100) and cod not in range(70, 80), "modo": modo, "mesa": mesa, "horas": horas,
           "contribs": semanas(dd["contribs"], l), "visitas": dd["visitas"], "temperatura": dd["temperatura"], "nome": PROJETOS[mesa][1].title()}
    fazendo = {"trabalhando": f"trabalhando no {est['nome']}", "dormindo": f"dormindo na mesa do {est['nome']}",
               "pausa": f"numa pausa; o último projeto mexido foi o {est['nome']}"}[modo]
    est["alt"] = f"Escritório em pixel art com vista para o Pão de Açúcar, às {l:%H:%M} no Rio. O gato siamês do Lucas está por perto, e o Lucas está {fazendo}. Balão: opa, sou o Lucas!"
    return est


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--simular"); a.add_argument("-o", default=str(AQUI / "escritorio.svg")); a.add_argument("--dados", action="store_true")
    a = a.parse_args()
    dd = json.loads(Path(a.simular).read_text()) if a.simular else dados()
    if a.dados: print(json.dumps(dd)); sys.exit()
    est = estado(dd)
    s = cena(est)
    Path(a.o).write_text(s)
    leia = AQUI.parent / "README.md"
    if not a.simular and leia.exists():
        leia.write_text(re.sub(r'(<img src="cena/escritorio.svg"[^>]*alt=")[^"]*', lambda m: m[1] + est["alt"], leia.read_text()))
    print(f"{a.o}: {len(s)//1024} KB, {est['modo']}, mesa {est['nome']}, sol {est['sol']:.0f}°, há {est['horas']:.0f} h do último push")
