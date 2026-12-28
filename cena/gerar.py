#!/usr/bin/env python3
"""Desenha o escritório vivo do README: uma cena em pixel art num SVG só, sem JavaScript.

    python3 cena/gerar.py                      lê os dados reais e grava cena/escritorio.svg
    python3 cena/gerar.py --simular x.json -o y.svg   usa os dados do arquivo no lugar dos reais

A cena tem 280x160 pixels lógicos. O que não se mexe vira PNG embutido; o que se mexe é CSS.
"""
import argparse, base64, io, json, math, random, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from PIL import Image, ImageDraw

AQUI = Path(__file__).parent
W, H = 280, 160
RIO = timezone(timedelta(hours=-3))
LAT, LON = -22.95, -43.17
JAN = (40, 8, 188, 57)            # a janela: x, y, largura, altura
MESAS = [62, 110, 158, 206]       # centro de cada mesa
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
    "9": "111101111001110", "-": "000000111000000", "_": "000000000000111", " ": "0" * 15,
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
    parede, parede2, rodape = "#575074", "#4d4668", "#3a3450"
    ret(d, 0, 0, W, 108, parede)
    for x in range(0, W, 14):
        ret(d, x, 0, 1, 104, "#534c70")
    ret(d, 0, 0, W, 2, "#3f3957"); ret(d, 0, 2, W, 1, "#665e86")
    ret(d, 0, 101, W, 7, parede2); ret(d, 0, 101, W, 1, "#6a628a"); ret(d, 0, 106, W, 2, rodape)
    # piso de tábua
    tab = ["#a06c47", "#98653f", "#a87350", "#93603c"]
    y, k = 108, 0
    rnd = random.Random(3)
    for alt in (7, 8, 9, 9, 10, 10):
        x = -rnd.randrange(40)
        while x < W:
            lw = rnd.randrange(38, 62)
            cor = tab[rnd.randrange(4)]
            ret(d, x, y, lw, alt, cor)
            ret(d, x, y, lw, 1, mistura(c(cor), c("#ffffff"), .1)); ret(d, x + lw - 1, y, 1, alt, "#7a4c2f")
            for _ in range(3):
                ret(d, x + rnd.randrange(2, lw), y + rnd.randrange(2, alt - 1), rnd.randrange(3, 9), 1, mistura(c(cor), c("#6b4028"), .28))
            x += lw
        ret(d, 0, y + alt - 1, W, 1, "#7a4c2f")
        y += alt
    ret(d, 0, 108, W, 2, "#7a4c2f")
    # janela: moldura, vidro vazado e parapeito
    jx, jy, w, h = JAN
    ret(d, jx - 4, jy - 4, w + 8, h + 8, "#2e2942"); ret(d, jx - 3, jy - 3, w + 6, h + 6, "#e8dcc8")
    ret(d, jx - 1, jy - 1, w + 2, h + 2, "#a99a88")
    im.paste((0, 0, 0, 0), (jx, jy, jx + w, jy + h))
    for x in (jx + 74, jx + 166):
        ret(d, x - 1, jy, 3, h, "#e8dcc8"); ret(d, x + 1, jy, 1, h, "#a99a88")
    ret(d, jx - 7, jy + h + 1, w + 14, 9, "#2e2942"); ret(d, jx - 6, jy + h + 1, w + 12, 8, "#d8c6aa")
    ret(d, jx - 6, jy + h + 1, w + 12, 1, "#f4ead6"); ret(d, jx - 6, jy + h + 8, w + 12, 1, "#a99a88")
    for i, (cx, (_, nome)) in enumerate(zip(MESAS, PROJETOS)):
        texto(d, cx - largura(nome) // 2, jy + h + 3, nome, c("#4a4160"))
    # quadro com o gráfico de contribuições
    qx, qy = 6, 12
    ret(d, qx - 1, qy - 1, 27, 25, "#2e2942"); ret(d, qx, qy, 25, 23, "#caa06a"); ret(d, qx + 1, qy + 1, 23, 21, "#14161f")
    cores = ["#232733", "#0e4429", "#0a7a37", "#26a641", "#4be36b"]
    # porta
    px, py = 7, 56
    ret(d, px - 2, py - 2, 26, 52, "#2e2942"); ret(d, px - 1, py - 1, 24, 51, "#8b5a3a"); ret(d, px + 1, py + 1, 20, 49, "#b9774a")
    for yy, hh in ((4, 16), (24, 22)):
        ret(d, px + 4, py + yy, 14, hh, "#a26540"); ret(d, px + 4, py + yy, 14, 1, "#7d4b2f"); ret(d, px + 4, py + yy, 1, hh, "#7d4b2f")
        ret(d, px + 17, py + yy, 1, hh, "#cc8b5c"); ret(d, px + 4, py + yy + hh - 1, 14, 1, "#cc8b5c")
    ret(d, px + 18, py + 27, 2, 3, "#f2c14e")
    ret(d, px - 3, 108, 28, 5, "#5d4a6b"); ret(d, px - 3, 108, 28, 1, "#7a6489"); ret(d, px - 3, 112, 28, 1, "#43344f")
    # relógio na hora em que a cena foi desenhada
    rx, ry = 256, 14
    for r, cor in ((8, "#2e2942"), (7, "#e8dcc8"), (6, "#fbf7ee")):
        d.ellipse([rx - r, ry - r, rx + r, ry + r], fill=c(cor))
    for a in range(0, 360, 90):
        d.point((round(rx + 5 * math.sin(math.radians(a))), round(ry - 5 * math.cos(math.radians(a)))), fill=c("#8a8198"))
    m, hh = est["minuto"], est["hora"] % 12
    for ang, l, cor in ((hh * 30 + m / 2, 3, "#2e2942"), (m * 6, 5, "#574f72")):
        d.line([rx, ry, round(rx + l * math.sin(math.radians(ang))), round(ry - l * math.cos(math.radians(ang)))], fill=c(cor))
    d.point((rx, ry), fill=c("#e2604f"))
    # estante com livros, planta e o urso
    for y0 in (46, 66):
        ret(d, 238, y0, 37, 3, "#2e2942"); ret(d, 239, y0, 35, 2, "#c98f5a"); ret(d, 239, y0, 35, 1, "#e0ab74")
    for x, al, lw, cor in ((240, 11, 3, "#4a86d8"), (243, 13, 3, "#e2604f"), (246, 10, 2, "#efb54a"), (248, 12, 4, "#4bab72"), (252, 9, 3, "#8d66cf")):
        ret(d, x, 46 - al, lw, al, cor); ret(d, x, 46 - al, 1, al, mistura(c(cor), c("#ffffff"), .3)); ret(d, x, 48 - al, lw, 1, "#f1efe9")
    urso(d, 260, 34)
    ret(d, 266, 60, 6, 6, "#f1efe9"); ret(d, 271, 60, 1, 6, "#c9c3d2"); ret(d, 265, 59, 8, 1, "#d9d3e0")
    for x, y in ((268, 52), (266, 54), (270, 53), (264, 56), (272, 56), (267, 57), (270, 57), (269, 55), (263, 58), (274, 59), (275, 62), (275, 64)):
        ret(d, x, y, 2, 2, "#4bab72"); d.point((x, y), fill=c("#7cd08f"))
    for x, cor in ((241, "#f1efe9"), (247, "#e2604f"), (253, "#4a86d8")):
        ret(d, x, 61, 4, 5, cor); ret(d, x + 4, 62, 1, 2, cor); ret(d, x + 3, 61, 1, 5, mistura(c(cor), c("#2e2942"), .25))
    # balcão do café
    ret(d, 235, 87, 43, 35, "#2e2942"); ret(d, 236, 91, 41, 30, "#7c6a94"); ret(d, 236, 88, 41, 3, "#e8dcc8"); ret(d, 236, 90, 41, 1, "#b9aa98")
    for x in (237, 257):
        ret(d, x, 93, 19, 25, "#8a77a4"); ret(d, x, 93, 19, 1, "#a08cba"); ret(d, x, 117, 19, 1, "#675780")
    ret(d, 253, 103, 1, 5, "#efe4d2"); ret(d, 259, 103, 1, 5, "#efe4d2"); ret(d, 236, 119, 41, 2, "#3a3450")
    ret(d, 240, 71, 17, 17, "#23212e"); ret(d, 241, 72, 15, 15, "#d8584c"); ret(d, 241, 72, 15, 2, "#ef7e70")
    ret(d, 243, 77, 11, 8, "#23212e"); ret(d, 247, 77, 3, 2, "#a9a6b6"); ret(d, 242, 85, 13, 2, "#a9a6b6")
    ret(d, 246, 81, 4, 4, "#f1efe9"); ret(d, 250, 82, 1, 2, "#f1efe9")
    ret(d, 262, 78, 9, 10, "#2e2942"); ret(d, 263, 79, 7, 8, "#bfe0ea"); ret(d, 263, 82, 7, 5, "#c98f5a"); ret(d, 262, 77, 9, 2, "#c98f5a")
    # tapete
    for y in range(133, 158):
        k = (y - 145) / 12.5
        l = int(70 * math.sqrt(max(0, 1 - k * k)))
        r = max(abs(k), 0)
        for x in range(150 - l, 150 + l):
            q = math.hypot((x - 150) / 70, k)
            cor = "#3a4f86" if q > .93 else "#e8dcc8" if q > .84 else "#4a68a8" if q > .5 else "#5a7cc0" if q > .44 else "#4a68a8"
            if (x + y) % 2 and .5 < q < .84: cor = "#4562a0"
            d.point((x, y), fill=c(cor))
    # mesas, monitores (a tela vem depois, acesa) e o que cada uma tem em cima
    for i, cx in enumerate(MESAS):
        x = cx - 22
        ret(d, x + 2, 122, 42, 2, "#7d5136")
        ret(d, x + 1, 103, 4, 20, "#7d4b2f"); ret(d, x + 39, 103, 4, 20, "#7d4b2f"); ret(d, x + 1, 103, 1, 20, "#9a623f")
        ret(d, x + 5, 103, 34, 9, "#8b5a3a"); ret(d, x + 5, 111, 34, 1, "#6b4028")
        ret(d, x - 1, 96, 46, 8, "#5a3822"); ret(d, x, 96, 44, 5, "#d69a62"); ret(d, x, 96, 44, 1, "#ecb981"); ret(d, x, 101, 44, 2, "#b97d4b")
        ret(d, cx - 5, 94, 10, 3, "#23212e"); ret(d, cx - 2, 92, 4, 3, "#23212e"); ret(d, cx - 5, 94, 10, 1, "#3c394b")
        ret(d, cx - 17, 75, 34, 18, "#23212e"); ret(d, cx - 16, 75, 32, 1, "#45415a")
    x = MESAS[0]; ret(d, x - 21, 90, 4, 7, "#f1efe9"); ret(d, x - 21, 90, 1, 7, "#ffffff"); ret(d, x - 21, 92, 4, 1, "#4a86d8")
    x = MESAS[1]; ret(d, x + 18, 91, 3, 6, "#c9713f"); ret(d, x + 17, 87, 2, 4, "#4bab72"); ret(d, x + 20, 86, 2, 5, "#4bab72"); ret(d, x + 18, 85, 2, 6, "#6cc78a")
    x = MESAS[2]; ret(d, x - 21, 89, 1, 8, "#2b2b33"); ret(d, x - 22, 87, 3, 4, "#3d4352"); ret(d, x - 22, 87, 3, 1, "#8a96a3")
    x = MESAS[3]; ret(d, x + 17, 94, 6, 3, "#f1efe9"); ret(d, x + 17, 95, 6, 1, "#c9c3d2"); ret(d, x + 18, 92, 5, 2, "#efb54a")
    # vaso grande no canto
    ret(d, 1, 145, 15, 13, "#2e2942"); ret(d, 2, 146, 13, 11, "#d98d5f"); ret(d, 2, 146, 13, 2, "#efae82"); ret(d, 12, 148, 3, 9, "#b86f45")
    for x0, y0, dx, dy, n in ((8, 145, -.35, -1, 26), (8, 145, .3, -1, 24), (8, 145, .85, -.9, 17), (8, 145, -.8, -.8, 11), (8, 145, 0, -1, 31)):
        for k in range(n):
            x, y = x0 + dx * k + (k / n) ** 2 * dx * 5, y0 + dy * k * (1 - .25 * k / n)
            l = 1 + int(3.2 * math.sin(k / n * math.pi))
            ret(d, round(x) - l // 2, round(y), l + 1, 1, "#3c8f5c" if k % 3 else "#2f7a4d"); d.point((round(x), round(y)), fill=c("#7cd08f"))
    return im


def urso(d, x, y):
    m, s, f = "#a23b34", "#7f2a2a", "#d3685a"
    for ox in (0, 6): ret(d, x + ox, y, 3, 3, m); d.point((x + ox + 1, y + 1), fill=c(f))
    ret(d, x, y + 2, 9, 6, m); ret(d, x + 8, y + 3, 1, 4, s); ret(d, x + 3, y + 5, 3, 2, f)
    d.point((x + 2, y + 4), fill=c("#1c1420")); d.point((x + 6, y + 4), fill=c("#1c1420")); d.point((x + 4, y + 5), fill=c("#3a2c55"))
    ret(d, x + 1, y + 8, 7, 4, m); ret(d, x + 3, y + 8, 3, 3, f); ret(d, x + 7, y + 8, 1, 4, s)


def banco(cx, y=122):
    im, d = nova(22, 13)
    ret(d, 3, 0, 16, 4, "#23212e"); ret(d, 4, 0, 14, 3, "#5b5675"); ret(d, 4, 0, 14, 1, "#7a7498")
    ret(d, 10, 4, 2, 5, "#a9a6b6"); ret(d, 5, 9, 12, 2, "#3c394b"); ret(d, 4, 10, 3, 2, "#23212e"); ret(d, 15, 10, 3, 2, "#23212e")
    return img(im, cx - 11, y - 4)


def pufe(cx, y):
    im, d = nova(36, 22)
    d.ellipse([0, 3, 35, 21], fill=c("#7a2f3a")); d.ellipse([1, 2, 34, 19], fill=c("#d8584c")); d.ellipse([4, 1, 30, 13], fill=c("#e8705f"))
    d.ellipse([9, 3, 26, 11], fill=c("#c94b43"))
    return img(im, cx - 18, y - 17)


def gato(x, y):
    t, dd = nova(36, 11)
    for q in (0, 1):
        ox, b = q * 18, q
        o, s, l = "#e8994e", "#c4722f", "#f6c48a"
        ret(dd, ox + 2, 4 + b, 12, 6 - b, o); ret(dd, ox + 3, 3 + b, 9, 1, o); ret(dd, ox + 1, 6, 1, 4, o)
        for k in (5, 8, 11): ret(dd, ox + k, 3 + b, 1, 3, s)
        ret(dd, ox + 11, 3, 6, 6, o); ret(dd, ox + 11, 2, 1, 1, o); ret(dd, ox + 16, 2, 1, 1, o); ret(dd, ox + 11, 1, 1, 1, s); ret(dd, ox + 16, 1, 1, 1, s)
        ret(dd, ox + 12, 6, 1, 1, "#5a3420"); ret(dd, ox + 15, 6, 1, 1, "#5a3420"); ret(dd, ox + 13, 7, 2, 1, l)
        ret(dd, ox + 3, 9, 10, 1, l); ret(dd, ox + 4, 10, 11, 1, s if q else o)
    return tira(t, 18, 2, 2200, x, y)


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


# ------------------------------------------------------------------ gente
class Boneco:
    """Um personagem com roteiro: lista de cenas que se repete. A posição é a dos pés."""
    META = json.loads((AQUI / "sprites/sprites.json").read_text())

    def __init__(self, id_, folha, tipo):
        self.id, self.tipo = id_, tipo
        self.folha = Image.open(AQUI / f"sprites/{folha}.png").convert("RGBA")
        self.cenas, self.t, self.pos = [], 0.0, None

    def em(self, x, y):
        self.pos = (x, y)
        return self

    def faz(self, pose, seg):
        self.cenas.append((self.t, self.t + seg, pose, self.pos, self.pos, 0)); self.t += seg
        return self

    def vai(self, x, y, cafe=False, vel=27):
        x0, y0 = self.pos
        for alvo in ((x, y0), (x, y)) if y > y0 or y == y0 else ((x, y0), (x, y)):
            dx, dy = alvo[0] - self.pos[0], alvo[1] - self.pos[1]
            dist = abs(dx) + abs(dy)
            if not dist: continue
            pose = ("cafe_" if cafe else "anda_") + ("dir" if dx > 0 else "esq" if dx < 0 else "baixo" if dy > 0 else "cima")
            self.cenas.append((self.t, self.t + dist / vel, pose, self.pos, alvo, dist)); self.t += dist / vel; self.pos = alvo
        return self

    def descer_e_ir(self, x, y_corredor, y, cafe=False):
        self.vai(self.pos[0], y_corredor, cafe); self.vai(x, y_corredor, cafe); self.vai(x, y, cafe)
        return self

    def svg(self, atraso=0.0, junto=""):
        m, T = self.META, self.t
        pct = lambda t: f"{t / T * 100:.3f}".rstrip("0").rstrip(".") + "%"
        passos = []
        for t0, t1, _, a, b, dist in self.cenas:
            tempo = f"steps({dist})" if dist else "step-end"
            passos.append(f"{pct(t0)}{{transform:translate({a[0]}px,{a[1]}px);animation-timing-function:{tempo}}}")
        fim = self.cenas[-1][4]
        CSS.add(f"@keyframes p{self.id}{{{''.join(passos)}100%{{transform:translate({fim[0]}px,{fim[1]}px)}}}}")
        poses = {}
        for t0, t1, pose, *_ in self.cenas:
            poses.setdefault(pose, []).append((t0, t1))
        sai = []
        for n, (pose, vezes) in enumerate(poses.items()):
            q = m[self.tipo][pose]
            faixa = self.folha.crop((0, q["linha"] * m["h"], q["quadros"] * m["w"], (q["linha"] + 1) * m["h"]))
            corpo = tira(faixa, m["w"], q["quadros"], q["ms"], -m["ax"], -m["ay"])
            if len(poses) > 1:
                liga = {0.0: 0}
                for t0, t1 in vezes: liga[t1] = 0
                for t0, t1 in vezes: liga[t0] = 1
                k = "".join(f"{pct(t)}{{opacity:{v}}}" for t, v in sorted(liga.items()) if t < T - 1e-6)
                CSS.add(f"@keyframes o{self.id}{n}{{{k}}}")
                corpo = f'<g opacity="{liga[0.0]}" style="animation:o{self.id}{n} {T:.2f}s step-end {atraso:.2f}s infinite">{corpo}</g>'
            sai.append(corpo)
        a = self.cenas[0][3]
        return f'<g transform="translate({a[0]} {a[1]})" style="animation:p{self.id} {T:.2f}s {atraso:.2f}s infinite">{"".join(sai)}{junto}</g>'


def durante(b, cond, nome, conteudo):
    """Mostra algo só nas cenas do roteiro em que cond é verdadeira."""
    T = b.t
    ks, ant = [], None
    for t0, _, pose, a, _, _ in b.cenas:
        v = 1 if cond(pose, a) else 0
        if v != ant: ks.append((t0, v)); ant = v
    CSS.add(f"@keyframes {nome}{{{''.join(f'{t/T*100:.3f}%{{opacity:{v}}}' for t, v in ks)}}}")
    return f'<g opacity="{ks[0][1]}" style="animation:{nome} {T:.2f}s step-end infinite">{conteudo}</g>'


def roteiro(est):
    b = Boneco("l", "lucas", "lucas")
    mx = MESAS[est["mesa"]]
    if est["modo"] == "dormindo":
        return b.em(mx, 122).faz("dorme", 10)
    if est["modo"] == "trabalhando":
        b.em(mx, 122).faz("digita", 24).faz("senta", 2.4).faz("digita", 13).em(mx, 126).faz("alonga", 1.6)
        b.descer_e_ir(250, 157, 130).faz("usa", 3).faz("cafe", 5.6)
        b.descer_e_ir(mx, 157, 126, cafe=True).em(mx, 122).faz("senta", 1.6)
        return b
    b.em(150, 150).faz("joga", 17).em(150, 153).faz("para", 1)
    b.descer_e_ir(250, 157, 130).faz("usa", 3).faz("cafe", 7)
    b.descer_e_ir(mx, 157, 126, cafe=True).em(mx, 122).faz("senta", 1.6).faz("digita", 15).em(mx, 126).faz("alonga", 1.6)
    b.descer_e_ir(150, 157, 153)
    return b


LUGARES = [(33, 134), (86, 139), (184, 137), (60, 153), (226, 152)]


def visitas(est):
    import zlib
    sai = []
    for k, nome in enumerate(est["visitas"][-len(LUGARES):]):
        x, y = LUGARES[k]
        v = Boneco(f"v{k}", f"visita-{zlib.crc32(nome.encode()) % 24:02d}", "visita")
        v.em(x, y).faz("acena", 2.6).faz("para", 3 + k)
        if k % 2: v.faz("cafe", 5)
        else: v.vai(x + 14, y).faz("conversa", 3.4).vai(x, y)
        v.faz("para", 2)
        rot = nome[:12]
        l = largura(rot)
        im, d = nova(l + 4, 9)
        ret(d, 1, 0, l + 2, 9, "#1c1a28"); ret(d, 0, 1, l + 4, 7, "#1c1a28"); texto(d, 2, 2, rot, c("#ffffff"))
        etq = img(im, max(2, min(W - l - 6, x - l // 2 - 2)) - x, -39)
        sai.append((y, v.svg(-1.7 * k, etq)))
    return sai


# ------------------------------------------------------------------ luz
def penumbra(est):
    """Sombra da sala à noite, com clarões da luminária, das telas e da máquina de café."""
    e = est["sol"]
    base = max(0, min(1, (6 - e) / 16)) * (.6 if est["modo"] != "dormindo" else .7)
    if est["chuva"]: base = max(base, .22)
    if base < .03: return "", False
    acesa = est["modo"] != "dormindo" and base > .15
    im, _ = nova()
    px = im.load()
    luzes = [(cx, 90, 30, 25, .30) for cx in MESAS]
    if est["modo"] != "dormindo" or True: luzes.append((MESAS[est["mesa"]], 100, 38, 34, .38))
    if acesa: luzes += [(231, 106, 84, 66, .9), (256, 78, 30, 34, .4), (150, 146, 62, 34, .42)]
    jx, jy, w, h = JAN
    for y in range(H):
        for x in range(W):
            if jx <= x < jx + w and jy <= y < jy + h: continue
            s = 1.0
            for lx, ly, rx, ry, f in luzes:
                q = math.hypot((x - lx) / rx, (y - ly) / ry)
                if q < 1: s *= 1 - f * (1 - q) ** .8
            a = base * s
            a = round(a * 22) / 22
            if a > 0: px[x, y] = (15, 14, 44, round(a * 255))
    return img(im), acesa


def painel(est):
    """O gráfico de contribuições das últimas sete semanas, num painelzinho aceso na parede."""
    im, d = nova(23, 21)
    cores = ["#20242f", "#0e6b33", "#1a9a45", "#35c95e", "#7bf59a"]
    ret(d, 0, 0, 23, 21, "#14161f")
    for i, n in enumerate(est["contribs"][-49:]):
        ret(d, 1 + i // 7 * 3, i % 7 * 3, 2, 2, cores[n])
    return img(im, 7, 13)


def luminaria(acesa):
    im, d = nova(16, 50)
    ret(d, 7, 10, 2, 37, "#2e2942"); ret(d, 7, 10, 1, 37, "#5b5675"); ret(d, 3, 46, 10, 3, "#2e2942"); ret(d, 4, 46, 8, 1, "#5b5675")
    a, b = ("#ffe9b0", "#ffcf73") if acesa else ("#d8c6aa", "#b9a588")
    for k in range(10): ret(d, 4 - k // 3, 1 + k, 8 + (k // 3) * 2, 1, a if k < 7 else b)
    ret(d, 4, 0, 8, 1, "#2e2942")
    return img(im, 224, 78)


# ------------------------------------------------------------------ montagem
def cena(est):
    CSS.clear()
    CSS.update({
        "@keyframes pisca{0%,100%{opacity:1}50%{opacity:.15}}", "@keyframes apaga{0%,100%{opacity:1}45%{opacity:0}}",
        "@keyframes onda{0%,100%{opacity:.1;transform:translateX(0)}50%{opacity:.75;transform:translateX(2px)}}",
        "@keyframes nuvem{to{transform:translateX(224px)}}", f"@keyframes chuva{{to{{transform:translateY({JAN[3]}px)}}}}",
        "@keyframes bonde{0%,8%{transform:translate(0,0)}25%{transform:translate(8px,-3.5px)}42%{transform:translate(17px,-9px)}50%,58%{transform:translate(27px,-18.5px)}75%{transform:translate(17px,-9px)}92%{transform:translate(8px,-3.5px)}100%{transform:translate(0,0)}}",
        "@keyframes barco{0%{transform:translateX(196px)}100%{transform:translateX(-12px)}}",
        "@keyframes sobe{0%{opacity:0;transform:translateY(0)}20%{opacity:.8}100%{opacity:0;transform:translateY(-9px)}}",
    })
    fora, vivo = paisagem(est)
    jx, jy, w, h = JAN
    b = roteiro(est)
    mx = MESAS[est["mesa"]]
    sombra, acesa = penumbra(est)
    p = [f'<clipPath id="j"><rect x="{jx}" y="{jy}" width="{w}" height="{h}"/></clipPath>',
         f'<g clip-path="url(#j)">{img(fora, jx, jy)}{vivo}</g>', img(sala(est)), luminaria(acesa)]
    gente = [(121, banco(cx)) for cx in MESAS] + [(132, pufe(150, 150)), (140, gato(196, 141))]
    gente.append((149, b.svg()))
    gente += visitas(est)
    # de trás pra frente; quem anda passa na frente dos móveis
    p += [g for _, g in sorted(gente, key=lambda g: g[0])]
    p.append(sombra)
    if acesa: p.append(luminaria(True))
    p.append(painel(est))
    for i, (t, n, ms) in enumerate(telas()):
        apaga = est["modo"] == "dormindo" and i != est["mesa"]
        p.append(tira(t, 32, n, ms / n, MESAS[i] - 16, 76, ' opacity=".35"' if apaga else ""))
    p.append(f'<g transform="translate({mx} 0)">' + "".join(
        f'<rect x="{x}" y="{y}" width="{l}" height="1" fill="#ffcf73"/>' for x, y, l in ((-largura(PROJETOS[est["mesa"]][1]) // 2 - 0, JAN[1] + JAN[3] + 9, largura(PROJETOS[est["mesa"]][1])),)) + "</g>")
    vapor = "".join(f'<rect class="sobe" style="animation-delay:-{k*.7:.1f}s" x="{246+k*2}" y="{79-k%2}" width="1" height="2" fill="#fff"/>' for k in range(3))
    p.append(durante(b, lambda pose, _: pose == "usa", "vap", vapor))
    p.append('<rect x="252" y="74" width="2" height="1" fill="#7cf0a0"/>')
    if est["modo"] == "dormindo":
        for k in range(3):
            z, dz = nova(4 + k, 5)
            ret(dz, 0, 0, 3 + k, 1, "#fff"); ret(dz, 0, 4, 3 + k, 1, "#fff"); ret(dz, 2 + k // 2, 1, 1, 1, "#fff"); ret(dz, 1 + k // 2, 2, 1, 1, "#fff"); ret(dz, 0, 3, 1, 1, "#fff")
            p.append(f'<g class="zz" style="animation-delay:-{3-k}s">{img(z, mx + 9 + k * 4, 96 - k * 5)}</g>')
    else:
        nota, dn = nova(5, 6)
        ret(dn, 2, 0, 1, 5, "#d9c6ff"); ret(dn, 3, 0, 2, 1, "#d9c6ff"); ret(dn, 4, 1, 1, 1, "#d9c6ff"); ret(dn, 0, 4, 2, 2, "#d9c6ff")
        p.append(durante(b, lambda pose, _: pose == "digita", "not", "".join(
            f'<g class="nota" style="animation-delay:-{k*1.6:.1f}s">{img(nota, mx + (13 if k else -18), 99 - k * 3)}</g>' for k in range(2))))
    css = ("image{image-rendering:pixelated}rect,path{shape-rendering:crispEdges}"
           ".pisca{animation:pisca 5s steps(4) infinite}.apaga{animation:apaga 24s step-end infinite}.onda{animation:onda 4s steps(4) infinite}"
           ".nuvem{animation:nuvem 160s linear infinite}.chuva{animation:chuva .55s linear infinite}.bonde{animation:bonde 44s linear infinite}"
           ".barco{animation:barco 170s linear -70s infinite}.sobe{animation:sobe 2.1s steps(6) infinite}.zz,.nota{animation:sobe 3s steps(9) infinite}"
           + "".join(sorted(CSS)) + "@media(prefers-reduced-motion:reduce){*{animation-play-state:paused!important}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W*3}" height="{H*3}" role="img" aria-label="{est["alt"]}">'
            f'<title>{est["alt"]}</title><style>{css}</style>{"".join(p)}</svg>')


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
    est["agora"] = (f"Desenhado às {l:%H:%M} de {l:%d/%m}, com {round(dd['temperatura'])} °C no Rio. "
                    f"Último projeto em que mexi: {est['nome']}.")
    est["alt"] = f"Escritório em pixel art com vista para o Pão de Açúcar, às {l:%H:%M} no Rio. Lucas está {fazendo}."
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
        novo = re.sub(r"(<!-- agora -->).*?(<!-- /agora -->)", lambda m: m[1] + est["agora"] + m[2], leia.read_text(), flags=re.S)
        leia.write_text(re.sub(r'(<img src="cena/escritorio.svg"[^>]*alt=")[^"]*', lambda m: m[1] + est["alt"], novo))
    print(f"{a.o}: {len(s)//1024} KB, {est['modo']}, mesa {est['nome']}, sol {est['sol']:.0f}°, há {est['horas']:.0f} h do último push")
