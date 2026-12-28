#!/usr/bin/env python3
"""Desenha o quarto vivo do README: uma cena em pixel art num SVG só, sem JavaScript.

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
JAN = (44, 11, 182, 54)           # a janela: x, y, largura, altura
MESA, CAMA = (74, 211), (46, 97)   # as pontas da mesa; o meio da cabeceira da cama
TELA1, TELA2 = (118, 74, 44, 24), (84, 73, 28, 17)       # monitor principal e o do lado
LUGAR = 140                       # onde ele senta na mesa
TAPETE, PUFE, CAFE = (146, 151), (184, 154), (248, 130)
GATO, GABINETE, COBERTA = (100, 153), (187, 87), (48, 131)     # onde o gato fica: tapete, gabinete e cama
LUGARES = [(214, 145), (76, 160), (240, 159), (82, 143), (164, 162)]     # onde as visitas ficam
APELIDOS = {"escritorio": "OFFICE"}        # quando o nome do repositório não é o do projeto
JUNTA = {"norte-releases": "norte"}        # repositórios de apoio contam como o projeto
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


# ------------------------------------------------------------------ o quarto
def sala(est):
    im, d = nova()
    # parede de tábua branca, com as colunas, e o teto de madeira escura
    ret(d, 0, 0, W, 108, "#e6dfd3")
    for y in range(6, 108, 9):
        ret(d, 0, y, W, 1, "#f3eee5"); ret(d, 0, y + 8, W, 1, "#c4baab"); ret(d, 0, y + 7, W, 1, "#d8cfc1")
    for x in (33, 232):
        ret(d, x, 6, 4, 102, "#ece6db"); ret(d, x, 6, 1, 102, "#f7f3ec"); ret(d, x + 3, 6, 1, 102, "#c4baab")
    ret(d, 0, 0, W, 6, "#4a2a1d"); ret(d, 0, 5, W, 1, "#2c1811")
    for x in range(-4, W, 11): ret(d, x, 0, 1, 5, "#341c13"); ret(d, x + 1, 0, 1, 5, "#5d3726")
    ret(d, 0, 104, W, 4, "#f3eee5"); ret(d, 0, 104, W, 1, "#c4baab"); ret(d, 0, 107, W, 1, "#b3a898")
    # piso claro, de cerâmica
    ret(d, 0, 108, W, H - 108, "#cbb594")
    rnd, linhas = random.Random(3), (108, 118, 130, 144, 160, 178)
    for a, b in zip(linhas, linhas[1:]):
        for k in range(-7, 8):
            e, f = [round(W / 2 + k * (28 + (y - 108) * .22)) for y in (a, b)]
            cor = mistura(c("#d9c5a5"), c("#cdb692"), rnd.random())
            d.polygon([(e, a), (e + 28 + (a - 108) * .22, a), (f + 28 + (b - 108) * .22, b), (f, b)], fill=cor)
            d.line([(e, a), (f, b)], fill=c("#b49c79"))
        ret(d, 0, a, W, 1, "#b49c79")
    ret(d, 0, 108, W, 2, "#a08a6a")
    # janela de madeira escura, vidro vazado
    jx, jy, w, h = JAN
    ret(d, jx - 5, jy - 5, w + 10, h + 10, "#2c1510"); ret(d, jx - 4, jy - 4, w + 8, h + 8, "#7a3a26"); ret(d, jx - 4, jy - 4, w + 8, 1, "#a2553a"); ret(d, jx - 1, jy - 1, w + 2, h + 2, "#4a2017")
    im.paste((0, 0, 0, 0), (jx, jy, jx + w, jy + h))
    for x in (jx + 74, jx + 166):
        ret(d, x - 1, jy, 4, h, "#7a3a26"); ret(d, x - 1, jy, 1, h, "#a2553a"); ret(d, x + 2, jy, 1, h, "#4a2017")
    ret(d, jx - 8, jy + h + 1, w + 16, 6, "#2c1510"); ret(d, jx - 7, jy + h + 1, w + 14, 5, "#8a4630"); ret(d, jx - 7, jy + h + 1, w + 14, 1, "#b5664a")
    # parede da esquerda: painel de contribuições, pôster do oeste e porta
    ret(d, 3, 8, 27, 25, "#2c1510"); ret(d, 4, 9, 25, 23, "#7a3a26")
    im.alpha_composite(D.poster_oeste(), (5, 36))
    px, py = 2, 69
    ret(d, px - 1, py - 1, 21, 40, "#2c1510"); ret(d, px, py, 19, 39, "#5f2c1e"); ret(d, px + 1, py + 1, 17, 38, "#8a4630")
    for yy, hh in ((4, 12), (20, 16)):
        ret(d, px + 4, py + yy, 11, hh, "#743726"); ret(d, px + 4, py + yy, 11, 1, "#4a2017"); ret(d, px + 4, py + yy, 1, hh, "#4a2017")
        ret(d, px + 14, py + yy, 1, hh, "#a85a3f"); ret(d, px + 4, py + yy + hh - 1, 11, 1, "#a85a3f")
    ret(d, px + 15, py + 20, 2, 2, "#e8c15a")
    # parede da direita: mariposa, relógio, estante e o chapéu no gancho
    im.alpha_composite(D.mariposa(), (238, 8))
    rx, ry = 269, 18
    for r, cor in ((8, "#2c1510"), (7, "#8a4630"), (6, "#fbf7ee")):
        d.ellipse([rx - r, ry - r, rx + r, ry + r], fill=c(cor))
    for a in range(0, 360, 90):
        d.point((round(rx + 5 * math.sin(math.radians(a))), round(ry - 5 * math.cos(math.radians(a)))), fill=c("#8a8198"))
    m, hh = est["minuto"], est["hora"] % 12
    for ang, l, cor in ((m * 6, 5, "#8a8198"), (hh * 30 + m / 2, 3, "#2e2942")):
        d.line([rx, ry, round(rx + l * math.sin(math.radians(ang))), round(ry - l * math.cos(math.radians(ang)))], fill=c(cor))
    d.point((rx, ry), fill=c("#e2604f"))
    for y0 in (53, 76):
        ret(d, 237, y0, 41, 4, "#2c1510"); ret(d, 238, y0, 39, 3, "#6b3f2a"); ret(d, 238, y0, 39, 1, "#93603f")
    im.alpha_composite(D.cavaleiro(), (239, 36)); im.alpha_composite(D.girafa(), (265, 36)); im.alpha_composite(D.urso(), (238, 60))
    for x, al, lw, cor in ((252, 12, 3, "#4a86d8"), (255, 14, 3, "#c94b43"), (258, 11, 3, "#efb54a"), (261, 13, 3, "#3a8263")):
        ret(d, x, 76 - al, lw, al, cor); ret(d, x, 76 - al, 1, al, mistura(c(cor), c("#ffffff"), .3)); ret(d, x, 78 - al, lw, 1, "#f1efe9")
    ret(d, 267, 70, 7, 6, "#c9713f"); ret(d, 273, 70, 1, 6, "#9d5530")
    for x, y in ((270, 62), (268, 64), (272, 63), (266, 66), (274, 66), (269, 67), (272, 67), (275, 69), (276, 72)):
        ret(d, x, y, 2, 3, "#3c8f5c"); d.point((x, y), fill=c("#7cd08f"))
    ret(d, 215, 82, 2, 2, "#2c1510"); im.alpha_composite(D.chapeu(), (208, 83))
    # balcão do café, na altura da cintura
    ret(d, 235, 103, 45, 23, "#2c1510"); ret(d, 236, 104, 44, 6, "#6b3f2a"); ret(d, 236, 104, 44, 1, "#93603f"); ret(d, 236, 109, 44, 1, "#4a2a1d")
    ret(d, 236, 110, 44, 14, "#d9d2c6")
    for x in (238, 259):
        ret(d, x, 112, 19, 10, "#efe9df"); ret(d, x, 112, 19, 1, "#faf7f1"); ret(d, x, 121, 19, 1, "#b8ae9f"); ret(d, x + 7, 114, 5, 1, "#2c1510")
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
    cama(d)
    mesa(d)
    # planta grande no canto
    ret(d, 1, 152, 15, 14, "#2c1510"); ret(d, 2, 153, 13, 12, "#d98d5f"); ret(d, 2, 153, 13, 2, "#efae82"); ret(d, 12, 155, 3, 10, "#b86f45")
    for x0, dx, dy, n in ((8, -.35, -1, 22), (8, .3, -1, 20), (8, .8, -.9, 14), (8, -.8, -.8, 10), (8, 0, -1, 26)):
        for k in range(n):
            x, y = x0 + dx * k + (k / n) ** 2 * dx * 5, 152 + dy * k * (1 - .25 * k / n)
            l = 1 + int(3.2 * math.sin(k / n * math.pi))
            ret(d, round(x) - l // 2, round(y), l + 1, 1, "#3c8f5c" if k % 3 else "#2f7a4d"); d.point((round(x), round(y)), fill=c("#7cd08f"))
    return im


def cama(d):
    """Cama de solteiro vista de cima, arrumada, com a coberta felpuda."""
    x, y = CAMA[0] - 16, CAMA[1]
    ret(d, x + 2, y + 47, 32, 2, "#a08a6a")
    ret(d, x - 1, y - 9, 34, 16, "#2c1510"); ret(d, x, y - 8, 32, 14, "#7a3a26"); ret(d, x, y - 8, 32, 1, "#a2553a"); ret(d, x + 3, y - 5, 26, 8, "#6a3121")
    ret(d, x, y, 32, 44, "#2c1510"); ret(d, x + 1, y, 30, 43, "#f4f0e8"); ret(d, x + 1, y, 30, 1, "#cfc7ba")
    ret(d, x + 5, y + 2, 22, 10, "#c9c3b8"); ret(d, x + 6, y + 2, 20, 9, "#ffffff"); ret(d, x + 6, y + 9, 20, 2, "#e3ddd2")
    coberta(d, x + 1, y + 14, 30, 29)
    ret(d, x - 1, y + 43, 34, 6, "#2c1510"); ret(d, x, y + 44, 32, 4, "#7a3a26"); ret(d, x, y + 44, 32, 1, "#a2553a")


def coberta(d, x, y, w, h):
    rnd = random.Random(4)
    ret(d, x, y, w, h, "#e3cda9"); ret(d, x, y, w, 3, "#f3e6cd"); ret(d, x, y + 3, w, 1, "#c4a77d")
    for _ in range(w * h // 9):
        a, b = x + rnd.randrange(w - 3), y + 4 + rnd.randrange(max(1, h - 4))
        ret(d, a, b, rnd.randrange(2, 4), 1, rnd.choice(("#d4ba91", "#eedcbd", "#cdb185")))


def mesa(d):
    """A mesa dele: tampo de nogueira, pés pretos, dois monitores, gabinete em cima, microfone no braço."""
    a, b = MESA[0], MESA[1]
    w = b - a
    ret(d, a + 6, 125, w - 12, 2, "#a08a6a")
    for x in (a + 10, b - 16):
        ret(d, x, 113, 6, 11, "#15141c"); ret(d, x + 1, 113, 1, 11, "#3c394b"); ret(d, x - 3, 123, 12, 3, "#15141c"); ret(d, x - 2, 123, 10, 1, "#3c394b")
    ret(d, a - 1, 102, w + 2, 12, "#2c1510"); ret(d, a, 103, w, 8, "#7c4a30"); ret(d, a, 111, w, 2, "#583220"); ret(d, a, 103, w, 1, "#9c6543")
    rnd = random.Random(9)
    for _ in range(26):
        ret(d, a + rnd.randrange(w - 14), 104 + rnd.randrange(6), rnd.randrange(5, 14), 1, rnd.choice(("#6d3f28", "#8a5538")))
    # caixa de som e garrafa
    x = a + 4
    ret(d, x, 94, 13, 14, "#15141c"); ret(d, x + 1, 93, 11, 1, "#15141c"); ret(d, x + 1, 95, 11, 12, "#33323d"); ret(d, x + 1, 94, 11, 2, "#4a4857"); ret(d, x + 2, 96, 2, 10, "#454350"); ret(d, x + 4, 104, 6, 1, "#15141c")
    # monitor de lado, no braço articulado
    m2, m1 = TELA2, TELA1
    ret(d, m2[0] + 10, 92, 3, 14, "#15141c"); ret(d, m2[0] + 6, 105, 12, 2, "#15141c"); ret(d, m2[0] + 11, 93, 1, 12, "#3c394b")
    ret(d, m2[0] - 2, m2[1] - 2, m2[2] + 4, m2[3] + 4, "#15141c"); ret(d, m2[0] - 1, m2[1] - 2, m2[2] + 2, 1, "#3c394b")
    x = a + 28
    ret(d, x, 97, 5, 12, "#0d0c12"); ret(d, x + 1, 94, 3, 3, "#0d0c12"); ret(d, x + 1, 98, 1, 9, "#3c394b"); d.point((x + 2, 93), fill=c("#c9c6d4")); d.point((x + 4, 94), fill=c("#c9c6d4")); d.point((x + 4, 95), fill=c("#c9c6d4"))
    # monitor principal, com a webcam
    cx = m1[0] + m1[2] // 2
    ret(d, cx - 2, m1[1] + m1[3], 4, 6, "#15141c"); ret(d, cx - 8, 103, 16, 2, "#15141c"); ret(d, cx - 7, 103, 14, 1, "#3c394b")
    ret(d, m1[0] - 2, m1[1] - 2, m1[2] + 4, m1[3] + 5, "#15141c"); ret(d, m1[0] - 1, m1[1] - 2, m1[2] + 2, 1, "#3c394b")
    ret(d, cx - 4, m1[1] - 5, 8, 3, "#15141c"); d.point((cx, m1[1] - 4), fill=c("#5b8fe0"))
    # tapete da mesa, teclado e mouse
    ret(d, cx - 18, 106, 44, 5, "#1c1b24")
    for x, y, l in ((cx + 12, 106, 5), (cx + 9, 107, 7), (cx + 11, 108, 9), (cx + 15, 109, 6), (cx - 16, 109, 5)): ret(d, x, y, l, 1, "#a79f8c")
    ret(d, cx - 13, 107, 19, 3, "#0d0c12"); ret(d, cx - 12, 107, 17, 1, "#4a4857"); ret(d, cx - 12, 108, 17, 1, "#33323d"); ret(d, cx + 8, 107, 3, 3, "#0d0c12"); d.point((cx + 8, 107), fill=c("#6a6680"))
    # gabinete branco com moldura de madeira, em cima da mesa
    x, y = GABINETE[0] - 13, GABINETE[1] - 1
    ret(d, x, y, 27, 23, "#5a5048"); ret(d, x + 1, y + 1, 25, 2, "#d9a669"); ret(d, x + 1, y + 1, 25, 1, "#f0c58e")
    ret(d, x + 1, y + 3, 14, 19, "#f2f4f8"); ret(d, x + 2, y + 4, 12, 13, "#22242f"); ret(d, x + 2, y + 18, 12, 3, "#dfe3ea")
    ret(d, x + 3, y + 5, 4, 4, "#e6e9f0"); ret(d, x + 4, y + 6, 2, 2, "#8d95a8"); ret(d, x + 8, y + 5, 4, 4, "#0d0e14"); ret(d, x + 9, y + 6, 2, 2, "#dfe3ea")
    ret(d, x + 3, y + 11, 11, 3, "#3a3d4c"); ret(d, x + 4, y + 12, 5, 1, "#9aa3b8"); ret(d, x + 10, y + 9, 1, 6, "#eef1f6"); ret(d, x + 12, y + 8, 1, 7, "#eef1f6")
    ret(d, x + 15, y + 3, 1, 19, "#c18a50"); ret(d, x + 16, y + 3, 9, 19, "#fafbfd"); ret(d, x + 25, y + 3, 1, 19, "#d9a669")
    for k in range(17, 25, 2): ret(d, x + k, y + 4, 1, 17, "#c5ccd8")
    # microfone no braço
    p = "#15141c"
    d.line([(b - 4, 104), (b - 7, 84)], fill=c(p), width=2); d.line([(b - 7, 84), (GABINETE[0] - 15, 94)], fill=c(p), width=2)
    ret(d, b - 9, 82, 4, 4, p); ret(d, b - 7, 103, 7, 3, p); d.line([(b - 4, 102), (b - 6, 87)], fill=c("#4a4857"))
    x = GABINETE[0] - 19
    ret(d, x - 1, 94, 6, 9, p); ret(d, x, 95, 4, 5, "#8d8a9b"); ret(d, x, 95, 1, 5, "#b5b2c2"); ret(d, x, 100, 4, 2, "#33323d")


def cafeteira(d, x, y):
    """Máquina de expresso: corpo, bico, bandeja e o porta-filtro."""
    ret(d, x, y, 19, 18, "#23212e"); ret(d, x + 1, y + 1, 17, 15, "#d8584c"); ret(d, x + 1, y + 1, 17, 2, "#ef7e70"); ret(d, x + 16, y + 3, 2, 13, "#b5423a")
    ret(d, x + 3, y + 7, 12, 9, "#23212e"); ret(d, x + 6, y + 7, 6, 2, "#c9c6d4"); ret(d, x + 8, y + 9, 2, 1, "#8d8a9b")
    ret(d, x + 2, y + 16, 14, 1, "#c9c6d4"); ret(d, x + 3, y + 4, 2, 2, "#f1efe9"); ret(d, x + 6, y + 4, 1, 1, "#f1efe9")


def cadeira():
    """A cadeira dele, de costas: tela preta, apoio de cabeça baixo, faixas claras e pé cromado."""
    im, d = nova(22, 24)
    ret(d, 7, 0, 8, 3, "#15141c"); ret(d, 8, 0, 6, 1, "#45425a"); ret(d, 10, 3, 2, 1, "#15141c")
    ret(d, 6, 4, 10, 10, "#15141c"); ret(d, 5, 5, 12, 8, "#15141c"); ret(d, 6, 5, 10, 8, "#2c2a38")
    for y in range(6, 12):
        for x in range(6, 16):
            if (x + y) % 2: d.point((x, y), fill=c("#454256"))
    ret(d, 6, 5, 10, 1, "#575369"); ret(d, 10, 5, 2, 9, "#1c1a26"); ret(d, 5, 7, 1, 5, "#a9a6b6"); ret(d, 16, 7, 1, 5, "#a9a6b6")
    ret(d, 4, 14, 14, 3, "#15141c"); ret(d, 5, 14, 12, 1, "#3a3748")
    ret(d, 10, 17, 2, 3, "#d9dce4"); ret(d, 5, 20, 12, 1, "#d9dce4"); ret(d, 3, 21, 4, 1, "#b3b7c4"); ret(d, 15, 21, 4, 1, "#b3b7c4"); ret(d, 10, 21, 2, 1, "#b3b7c4")
    ret(d, 2, 22, 3, 2, "#15141c"); ret(d, 17, 22, 3, 2, "#15141c"); ret(d, 10, 22, 2, 2, "#15141c")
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
    luzes = "".join(f'<rect class="vaga{k}" x="{x}" y="{y}" width="1" height="1" fill="{"#f0a83a" if acesa else "#7fae9a"}"/>' for k, (x, y) in enumerate(((225, 97), (228, 94))))
    return img(im, 221, 87) + luzes


# ------------------------------------------------------------------ as telas
def tela_principal(proj):
    """O último projeto mexido, com o nome na barra. Os conhecidos têm desenho próprio; os outros, um editor de código."""
    w, h = TELA1[2:]
    y0, rnd = 8, random.Random(zlib.crc32(proj["repo"].encode()))
    def barra(d, x, fundo, letra="#ffffff"):
        ret(d, x, 0, w, 7, fundo); texto(d, x + 2, 1, proj["nome"], c(letra))
        for k, cor in enumerate(("#62d196", "#efb54a", "#e2604f")): d.point((x + w - 3 - k * 2, 3), fill=c(cor))
    if proj["repo"] == "norte":
        n, ms = 4, 14000
        t, d = nova(w * n, h)
        for q, (ceu, mar) in enumerate((("#9fd0f5", "#2b6cf5"), ("#ffc89a", "#d8584c"), ("#c5b4f5", "#6a4fc4"), ("#a8e6c4", "#2f8f63"))):
            x = q * w
            ret(d, x, 0, w, h, "#16171d"); ret(d, x + 11, y0, w - 12, h - y0 - 1, ceu); ret(d, x + 11, h - 9, w - 12, 8, mar)
            ret(d, x + 11, h - 9, w - 12, 1, mistura(c(mar), c("#ffffff"), .35)); ret(d, x + w - 9, y0 + 2, 4, 4, "#fff6d6")
            for k in range(8): ret(d, x + 13 + k * 4 + q % 2, h - 7 + k % 3 * 2, 2, 1, mistura(c(mar), c("#ffffff"), .5))
            for k in range(6): ret(d, x + 2, y0 + 1 + k * 3, 7, 1, "#ffffff" if k == q else "#4a4d5c")
            barra(d, x, "#16171d")
    elif proj["repo"] == "resenha":
        n, ms = 6, 1080
        t, d = nova(w * n, h)
        for q in range(n):
            x = q * w
            ret(d, x, 0, w, h, "#101116"); barra(d, x, "#1b1c22")
            for k, cor in enumerate(("#2f74ff", "#8cbcff", "#efb54a")):
                cx = x + 5 + k * 13
                if (q // 2) == k: d.ellipse([cx - 1, y0, cx + 8, y0 + 9], fill=c("#57d98a"))
                d.ellipse([cx, y0 + 1, cx + 7, y0 + 8], fill=c(cor)); ret(d, cx + 2, y0 + 4, 1, 1, "#0b0c10"); ret(d, cx + 5, y0 + 4, 1, 1, "#0b0c10")
            for k in range(19):
                a = rnd.randrange(1, 7); ret(d, x + 3 + k * 2, h - 1 - a, 1, a, "#2f74ff" if a < 4 else "#8cbcff")
    elif proj["repo"] == "fio":
        n, ms = 6, 8400
        t, d = nova(w * n, h)
        for q in range(n):
            x = q * w
            ret(d, x, 0, w, h, "#0d2f2b"); ret(d, x, 0, 8, h, "#0a4a41"); barra(d, x, "#06675b")
            for k in range(4): ret(d, x + 2, y0 + 2 + k * 4, 4, 2, "#fcfdfa" if k == q // 2 else "#3c9184")
            for k, (dirt, l) in enumerate(((0, 18), (1, 14), (0, 22), (1, 17))):
                if k < q: ret(d, x + (10 if not dirt else w - 2 - l), y0 + 1 + k * 4, l, 3, "#e4efe9" if not dirt else "#2fb39e")
            if q % 2 == 0 and q < 5: [ret(d, x + 10 + k * 2, y0 + 2 + q * 4 if q < 4 else h - 2, 1, 1, "#e4efe9") for k in range(3)]
    else:
        n, ms = 9, 8100
        t, d = nova(w * n, h)
        cores = ["#e6e8f0", "#7d8296", "#a68cf0", "#62d196", "#efb54a", "#8cbcff"]
        linhas = [[(rnd.randrange(3, 9), rnd.choice(cores)) for _ in range(rnd.randrange(1, 4))] for _ in range(8)]
        recuo = [0, 1, 1, 2, 2, 1, 0, 1]
        for q in range(n):
            x = q * w
            ret(d, x, 0, w, h, "#10131f"); ret(d, x, 0, 8 if proj["repo"] == "escritorio" else 4, h, "#1b1f30"); barra(d, x, "#232840")
            e = 10 if proj["repo"] == "escritorio" else 6
            if proj["repo"] == "escritorio":
                for k, (pele, cab) in enumerate((("#eab894", "#2b2530"), ("#9a6444", "#efb54a"), ("#ffe2cc", "#8e3b2b"))):
                    p = 1 if (q + k) % 4 == 0 else 0
                    ret(d, x + 2, y0 + 2 + k * 5 - p, 4, 3, pele); ret(d, x + 2, y0 + 1 + k * 5 - p, 4, 1, cab)
            for k in range(8):
                if k < q:
                    cx = x + e + recuo[k] * 2
                    for l, cor in linhas[k]:
                        l = min(l, x + w - 1 - cx)
                        if l > 0: ret(d, cx, y0 + 1 + k * 2, l, 1, cor)
                        cx += l + 1
            if q < 8: ret(d, x + e + recuo[q] * 2, y0 + 1 + q * 2, 2, 1, "#ffffff")
    return t, n, ms


def tela_do_terminal():
    """O segundo monitor: um terminal rolando."""
    w, h = TELA2[2:]
    rnd, n = random.Random(21), 12
    linhas = [(rnd.choice((2, 2, 4, 6)), rnd.randrange(5, w - 9), rnd.choice(("#d6dae6", "#d6dae6", "#9aa0b4", "#62d196", "#a68cf0"))) for _ in range(n)]
    t, d = nova(w * n, h)
    for q in range(n):
        ret(d, q * w, 0, w, h, "#0b0c12"); ret(d, q * w, 0, w, 2, "#62d196" if q % 6 else "#a6f0c4")
        for k in range((h - 3) // 2):
            r, l, cor = linhas[(q + k) % n]
            ret(d, q * w + r, 3 + k * 2, l, 1, cor)
    return t, n, 9000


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
    b, mx, chao = Ator("l", poses_do_lucas()), LUGAR, 163
    levantar = lambda: b.em(mx, 134)

    def digitar(seg):
        if b.pos and b.pos != (mx, 134): b.vai((b.pos[0], chao), (mx, chao), (mx, 134))
        b.em(mx, 130).faz("senta", 1).faz("digita", seg)

    def carinho():
        x, y = GATO[0] + 15, GATO[1] + 1
        b.vai((b.pos[0], chao), (x, chao), (x, y)).marcar("carinho").faz("carinho", 4.4)

    def cafe():
        levantar().marcar("pega").vai((mx, chao), (CAFE[0], chao), CAFE, com="caneca_")
        b.marcar("enche").faz("usa", 4).marcar("cheia")
        gole = lambda seg: b.faz("sobe", .16).faz("gole", seg).faz("sobe", .16)
        b.faz("segura", 1.6); gole(1.3); b.faz("segura", 2.6); gole(1.6); b.faz("segura", 1.2)
        b.vai((CAFE[0], chao), (mx, chao), (mx, 134), com="caneca_").marcar("larga")

    if est["modo"] == "pausa":
        b.em(PUFE[0], PUFE[1] - 1).faz("joga", 15).em(PUFE[0], chao).faz("para", .3)
        carinho(); digitar(9); cafe(); digitar(15)
        return levantar().faz("alonga", 1.6).vai((mx, chao), (PUFE[0], chao))
    b.em(mx, 130).faz("digita", 16)
    cafe(); digitar(14)
    levantar().faz("alonga", 1.6)
    carinho(); digitar(9)
    return b


def roteiro_do_gato(b, est):
    """Mesma duração do roteiro do Lucas, adiantado pra ele estar no tapete na hora do carinho.
    Gabinete, tapete, um cochilo na cama e de volta pro gabinete."""
    g, y = Ator("g", poses_do_gato(), vel=30), 140
    g.em(*GABINETE).faz("deitado", 15).move(208, y, "anda_dir", .55).vai((GATO[0] + 12, y), GATO)
    g.marcar("chega").faz("senta", 11).vai((70, y)).move(*COBERTA, "anda_esq", .45)
    volta = 1.2 + .45 + (208 - 70) / g.vel + .55
    g.faz("dorme", b.t - g.t - volta).faz("senta", 1.2).move(70, y, "anda_dir", .45).vai((208, y)).move(*GABINETE, "anda_esq", .55)
    return g, (b.marca["carinho"] - g.marca["chega"] - 3) % b.t - b.t


def dormindo():
    """Os dois na cama: só a respiração, os zês e o nome."""
    t, n, ms, ax, ay = poses_do_lucas()["cama"]
    x, y = CAMA
    cabeca = t.crop((0, 2, 24, 20))
    cob, d = nova(60, 32)
    for q in (0, 1):
        coberta(d, q * 30, 2 - q, 30, 29 + q)
        for k in range(5, 25):                       # o volume do corpo embaixo da coberta
            for lado, cor in ((5, "#c4a77d"), (24, "#b8996d")): d.point((q * 30 + lado + (1 if k > 18 else 0) * (1 if lado == 5 else -1), 2 - q + k), fill=c(cor))
    zs = ""
    for k in range(3):
        z, dz = nova(4 + k, 5)
        ret(dz, 0, 0, 3 + k, 1, "#fff"); ret(dz, 0, 4, 3 + k, 1, "#fff"); ret(dz, 2 + k // 2, 1, 1, 1, "#fff"); ret(dz, 1 + k // 2, 2, 1, 1, "#fff"); ret(dz, 0, 3, 1, 1, "#fff")
        zs += f'<g class="zz" style="animation-delay:-{3-k}s">{img(z, x + 13 + k * 4, y - 2 - k * 5)}</g>'
    corpo = img(cabeca, x - 12, y - 3) + tira(cob, 30, 2, 1500, x - 15, y + 12)
    g = Ator("g", poses_do_gato()).em(COBERTA[0] - 1, COBERTA[1] + 4).faz("dorme", 9)
    return corpo + g.svg(), zs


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
    base = max(0, min(1, (6 - est["sol"]) / 16)) * (.7 if dorme else .56)
    if est["chuva"]: base = max(base, .2)
    if base < .03: return "", False
    acesa = not dorme and base > .15
    im, _ = nova()
    px = im.load()
    luzes = [(CAMA[0], 114, 44, 42, .3)]
    if not dorme: luzes += [(LUGAR, 100, 62, 46, .5), (98, 90, 34, 28, .3), (GABINETE[0], 98, 30, 26, .25)]
    if acesa: luzes += [(228, 96, 96, 80, .9), (264, 96, 26, 30, .3), (TAPETE[0], TAPETE[1] - 4, 96, 44, .6)]
    jx, jy, w, h = JAN
    for y in range(H):
        for x in range(W):
            if jx <= x < jx + w and jy <= y < jy + h and not any(m - 1 <= x < m + 3 for m in (jx + 74, jx + 166)): continue
            s = 1.0
            for lx, ly, rx, ry, f in luzes:
                q = math.hypot((x - lx) / rx, (y - ly) / ry)
                if q < 1: s *= 1 - f * (1 - q * q) ** 1.7
            a = round(base * s * 48) / 48
            if a > 0: px[x, y] = (18, 19, 62, round(a * 255))
    return img(im), acesa


def painel(est):
    """O gráfico de contribuições das últimas sete semanas, num painelzinho aceso na parede."""
    im, d = nova(23, 21)
    cores = ["#20242f", "#0e6b33", "#1a9a45", "#35c95e", "#7bf59a"]
    ret(d, 0, 0, 23, 21, "#14161f")
    for i, n in enumerate(est["contribs"][-49:]):
        ret(d, 1 + i // 7 * 3, i % 7 * 3, 2, 2, cores[n])
    return img(im, 5, 10)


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
    dorme = est["modo"] == "dormindo"
    sombra, acesa = penumbra(est)
    nome = placa("LUCAS")
    can, naMesa = carimbo_caneca(), (108, 102)
    p = [f'<clipPath id="j"><rect x="{jx}" y="{jy}" width="{w}" height="{h}"/></clipPath>',
         f'<g clip-path="url(#j)">{img(fora, jx, jy)}{vivo}</g>', img(sala(est)), tira(D.larva(), 12, 12, 260, 252, 39), lampiao(acesa)]
    fone, df = nova(9, 7)
    ret(df, 2, 0, 5, 1, "#f1efe9"); ret(df, 1, 1, 1, 3, "#f1efe9"); ret(df, 7, 1, 1, 3, "#f1efe9"); ret(df, 0, 3, 2, 4, "#2b2b33"); ret(df, 7, 3, 2, 4, "#2b2b33")
    ctl, dc = nova(9, 5)
    ret(dc, 0, 1, 9, 3, "#23212e"); ret(dc, 1, 0, 7, 2, "#23212e"); ret(dc, 1, 1, 7, 2, "#e8e6ee"); ret(dc, 6, 1, 1, 1, "#e2604f"); ret(dc, 2, 1, 1, 1, "#4a86d8"); ret(dc, 0, 4, 2, 1, "#23212e"); ret(dc, 7, 4, 2, 1, "#23212e")
    fone, ctl = img(fone, LUGAR + 14, 102), img(ctl, PUFE[0] + 21, PUFE[1] + 1)
    cad = img(cadeira(), LUGAR - 11, 116)
    if dorme:
        corpo, zs = dormindo()
        p += [img(can, *naMesa), fone, cad, corpo, pufe(), ctl] + [v for _, v in sorted(visitas(est), key=lambda v: v[0])] + [sombra, painel(est)]
        for tx, ty, tw, th in (TELA1, TELA2):
            p.append(f'<rect x="{tx}" y="{ty}" width="{tw}" height="{th}" fill="#0b0c12"/><rect class="pisca" x="{tx+tw-2}" y="{ty+th+(1 if tw > 30 else 0)}" width="1" height="1" fill="#efb54a"/>')
        p += [zs, img(nome, CAMA[0] - nome.width // 2, CAMA[1] - 17)]
    else:
        b = roteiro(est)
        g, adianta = roteiro_do_gato(b, est)
        T, longe = b.t, lambda q, y: y <= 131
        # a caneca: na mesa, menos entre pegar e largar; na máquina, enquanto enche
        cx, cy = 262, 98
        jorro = f'<rect class="pinga" x="{cx+2}" y="{cy-2}" width="2" height="3" fill="#5a3420"/>'
        p += [visivel(T, [(0, b.marca["pega"]), (b.marca["larga"], T)], img(can, *naMesa)),
              visivel(T, [(b.marca["enche"], b.marca["cheia"])], jorro + img(can, cx, cy)),
              visivel(T, b.quando(lambda q, y: q not in ("digita", "senta")), fone)]
        # de trás pra frente: quem está na mesa, a cadeira, o gato, o pufe, as visitas e quem anda na frente
        p += [b.svg(cond=longe), cad, g.svg(adianta), pufe(), visivel(T, b.quando(lambda q, y: q != "joga"), ctl)]
        p += [v for _, v in sorted(visitas(est), key=lambda v: v[0])]
        p += [b.svg(cond=lambda q, y: not longe(q, y)), sombra]
        # o que tem luz própria vem por cima da sombra
        if acesa: p.append(lampiao(True))
        t, n, ms = tela_principal(est["projeto"])
        p += [painel(est), tira(t, TELA1[2], n, ms / n, *TELA1[:2])]
        t, n, ms = tela_do_terminal()
        p += [tira(t, TELA2[2], n, ms / n, *TELA2[:2]), '<rect x="271" y="91" width="2" height="1" fill="#7cf0a0"/>']
        vapor = lambda x, y: "".join(f'<rect class="sobe" style="animation-delay:-{k*.7:.1f}s" x="{x+k*2}" y="{y-k%2}" width="1" height="2" fill="#fff"/>' for k in range(3))
        p.append(visivel(T, [(b.marca["enche"], b.marca["cheia"])], vapor(263, 95)))
        p.append(visivel(T, b.quando(lambda q, y: q == "segura"), vapor(CAFE[0] + 2, CAFE[1] - 15)))
        co, d2 = nova(5, 5)
        for y, l in enumerate((".r.r.", "rrrrr", "rrrrr", ".rrr.", "..r..")):
            for x, ch in enumerate(l):
                if ch == "r": d2.point((x, y), fill=c("#ff6b81" if (x, y) != (1, 1) else "#ffd0d6"))
        cs = "".join(f'<g class="sobe2" style="animation-delay:-{k*.8:.1f}s">{img(co, GATO[0] - 6 + k * 5, GATO[1] - 23 - k % 2 * 3)}</g>' for k in range(3))
        p.append(visivel(T, b.quando(lambda q, y: q == "carinho"), cs))
        nota, dn = nova(5, 6)
        cor = "#fff" if acesa else "#5a4a8a"
        ret(dn, 2, 0, 1, 5, cor); ret(dn, 3, 0, 2, 1, cor); ret(dn, 4, 1, 1, 1, cor); ret(dn, 0, 4, 2, 2, cor)
        p.append(visivel(T, b.quando(lambda q, y: q == "digita"), "".join(
            f'<g class="nota" style="animation-delay:-{k*1.6:.1f}s">{img(nota, LUGAR + (14 if k else -19), 116 - k * 3)}</g>' for k in range(2))))
        # o nome anda com ele; sentado, fica logo acima da cabeça
        sentado = ("digita", "senta", "joga")
        p.append(b.trilho(visivel(T, b.quando(lambda q, y: q not in sentado), img(nome, -nome.width // 2, -37))
                          + visivel(T, b.quando(lambda q, y: q in sentado), img(nome, -nome.width // 2, -33))))
    css = ("image{image-rendering:pixelated}rect,path{shape-rendering:crispEdges}"
           ".pisca{animation:pisca 5s steps(4) infinite}.apaga{animation:apaga 24s step-end infinite}.onda{animation:onda 4s steps(4) infinite}"
           ".nuvem{animation:nuvem 160s linear infinite}.chuva{animation:chuva .55s linear infinite}.bonde{animation:bonde 44s linear infinite}"
           ".barco{animation:barco 170s linear -70s infinite}.sobe{animation:sobe 2.1s steps(8) infinite}.sobe2{animation:sobe 2.4s steps(9) infinite}.zz,.nota{animation:sobe 3s steps(9) infinite}"
           ".boia{animation:boia 2.4s steps(3) infinite}.vaga0{animation:vaga 5s linear infinite}.vaga1{animation:vaga 7s linear -3s infinite reverse}.pinga{animation:pinga .3s steps(2) infinite}"
           + "".join(sorted(CSS)) + "@media(prefers-reduced-motion:reduce){*{animation-play-state:paused!important}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W*3}" height="{H*3}" role="img" aria-label="{est["alt"]}">'
            f'<title>{est["alt"]}</title><style>{css}</style>{"".join(p)}</svg>')


def carimbo_caneca():
    return D.carimbo(["rccr..", "wwwho.", "wwwh.o", "wwwho."], {"w": "#3a8263", "c": "#4a2c1c", "r": "#e9dfc8", "h": "#2a644b", "o": "#3a8263"}, "#1c1a28")


# ------------------------------------------------------------------ dados reais
def baixa(url, cru=False):
    r = urllib.request.Request(url, headers={"User-Agent": "readme-vivo", "Accept": "*/*"})
    with urllib.request.urlopen(r, timeout=20) as f:
        s = f.read().decode()
    return s if cru else json.loads(s)


def dados():
    agora = datetime.now(timezone.utc)
    repos = baixa(f"https://api.github.com/users/{USUARIO}/repos?sort=pushed&direction=desc&per_page=50")
    vale = [r for r in repos if not r["private"] and not r["fork"] and r["name"] != USUARIO]
    ult = max(vale, key=lambda r: r["pushed_at"])
    tempo = baixa(f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}&current=temperature_2m,weather_code,cloud_cover")["current"]
    pag = baixa(f"https://github.com/users/{USUARIO}/contributions", cru=True)
    dias = sorted(re.findall(r'data-date="([\d-]+)"[^>]*data-level="(\d)"', pag))
    return {"agora": agora.isoformat(), "projeto": JUNTA.get(ult["name"], ult["name"]), "push": ult["pushed_at"], "temperatura": tempo["temperature_2m"], "codigo": tempo["weather_code"],
            "nuvens": tempo["cloud_cover"], "contribs": [int(n) for _, n in dias], "visitas": []}


def semanas(dias, l):
    """Completa a semana corrente com dias vazios, pra cada coluna do painel ir de domingo a sábado."""
    return dias + [0] * (6 - (l.weekday() + 1) % 7)


def estado(dd):
    t = datetime.fromisoformat(dd["agora"])
    l = t.astimezone(RIO)
    horas = (t - datetime.fromisoformat(dd["push"].replace("Z", "+00:00"))).total_seconds() / 3600
    nome = APELIDOS.get(dd["projeto"], dd["projeto"].upper())
    while largura(nome) > TELA1[2] - 10: nome = nome[:-1].rstrip("-_ ")
    modo = "trabalhando" if horas < 6 else "dormindo" if 2 <= l.hour < 8 else "pausa"
    sol, ha = solar(t)
    cod = dd["codigo"]
    est = {"sol": sol, "ha": ha, "lua": fase_da_lua(t), "hora": l.hour, "minuto": l.minute, "nuvens": dd["nuvens"],
           "chuva": cod in range(51, 100) and cod not in range(70, 80), "modo": modo, "horas": horas, "projeto": {"repo": dd["projeto"], "nome": nome},
           "contribs": semanas(dd["contribs"], l), "visitas": dd["visitas"], "temperatura": dd["temperatura"], "nome": APELIDOS.get(dd["projeto"], dd["projeto"]).title()}
    fazendo = {"trabalhando": f"trabalhando no {est['nome']}", "dormindo": "dormindo, com o gato em cima da coberta",
               "pausa": f"numa pausa; o último projeto em que mexeu foi o {est['nome']}"}[modo]
    est["alt"] = f"Quarto em pixel art com vista para o Pão de Açúcar, às {l:%H:%M} no Rio. Lucas está {fazendo}."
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
    print(f"{a.o}: {len(s)//1024} KB, {est['modo']}, {est['nome']}, sol {est['sol']:.0f}°, há {est['horas']:.0f} h do último push")
