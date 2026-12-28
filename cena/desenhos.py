"""Desenhos à mão, em letras: o gato e os objetos com referência. Cada letra é uma cor da paleta; ponto é vazio."""
from PIL import Image


def cor(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


def carimbo(linhas, pal, contorno=None):
    w = max(map(len, linhas))
    m = 1 if contorno else 0
    im = Image.new("RGBA", (w + 2 * m, len(linhas) + 2 * m), (0, 0, 0, 0))
    px = im.load()
    for y, l in enumerate(linhas):
        for x, ch in enumerate(l):
            if ch != ".":
                px[x + m, y + m] = cor(pal[ch])
    if contorno:
        cheio = {(x, y) for x in range(im.width) for y in range(im.height) if px[x, y][3]}
        for x in range(im.width):
            for y in range(im.height):
                if (x, y) not in cheio and cheio & {(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)}:
                    px[x, y] = cor(contorno)
    return im


def lado_a_lado(quadros, w=None, h=None):
    """Junta quadros numa tira, alinhados pelo pé e pela esquerda."""
    w, h = w or max(q.width for q in quadros), h or max(q.height for q in quadros)
    t = Image.new("RGBA", (w * len(quadros), h), (0, 0, 0, 0))
    for i, q in enumerate(quadros):
        t.paste(q, (i * w, h - q.height))
    return t


# ------------------------------------------------------------------ o gato: siamês, de máscara escura e olho azul
GATO = {"C": "#efe0c2", "c": "#d3ba90", "t": "#a07a58", "D": "#4a342d", "K": "#2c1f1e", "B": "#79c8f2", "w": "#ffffff", "p": "#6b4a42"}
BORDA = "#241a24"

_deitado = [
    "...........K.......K",
    "...........KD.....DK",
    "...........KpD...DpK",
    "...........KDDDDDDDK",
    "....ccccc..DtDDKDDtD",
    "..ccCCCCCccDBBDKDBBD",
    ".cCCCCCCCCcDBwDKDBwD",
    ".cCCCCCCCCCtDDDKDDDt",
    "KcCCCCCCCCCCtDDKDDt.",
    "KtcCCCCCCCCCCttttCC.",
    "KKtcCCCCCtDDDDCtDDDD",
]


def _troca(base, **linhas):
    return [linhas.get(f"l{i}", l) for i, l in enumerate(base)]


_piscando = _troca(_deitado, l5="..ccCCCCCccDDDDKDDDD", l6=".cCCCCCCCCcDKKDKDKKD")
_rabo = _troca(_deitado, l8=".cCCCCCCCCCCtDDKDDt.", l9="KKcCCCCCCCCCCttttCC.", l10=".KKKCCCCCtDDDDCtDDDD")
_olhando = _troca(_deitado, l5="..ccCCCCCccDBBDKDBBD", l6=".cCCCCCCCCcDwBDKDwBD")
_dorme = [
    "...........K......K.",
    ".....cccc..KD....DK.",
    "...ccCCCCccKpDDDDpK.",
    "..cCCCCCCCCDtDDDDDtD",
    ".cCCCCCCCCCDDDDKDDDD",
    ".cCCCCCCCCCDKKDKDKKD",
    "KcCCCCCCCCCtDDDKDDDt",
    "KKtcCCCCtDDDDDDDDDDD",
]
_dorme2 = ["...........K......K.", "...........KD....DK.", "....ccccc..KpDDDDpK.", "...cCCCCCccDtDDDDDtD"] + _dorme[4:]
_senta = [
    "..K.....K..",
    "..KD...DK..",
    "..KpDDDpK..",
    "..tDDKDDt..",
    "..DBBKBBD..",
    "..DBwKBwD..",
    "..tDDKDDt..",
    "...tDDDt...",
    "...cCCCc...",
    "..cCCCCCc..",
    "..CCCCCCC..",
    ".cCCCCCCCc.",
    ".cCtCCCtCcK",
    ".tCDDCDDCtK",
    "..KDDKDDKK.",
]
_senta2 = _troca(_senta, l4="..DDDKDDD..", l5="..DKKKKKD..", l12=".cCtCCCtCc.", l13=".tCDDCDDCtK", l14="..KDDKDDKKK")
_corpo = [
    "K................K..K.",
    "KK...............KD.DK",
    ".K...............DDDDD",
    ".KK..............DDBDB",
    "..KK.cccccccccccctDDDK",
    "...KtcCCCCCCCCCCCtDDD.",
    "....cCCCCCCCCCCCCCt...",
    "....tCCCCCCCCCCCCC....",
    "....tCCCcccccCCCC.....",
]
_pernas = [
    ["....DD.DD....DD.DD....", "...DD...DD..DD...DD...", "...K.....K..K.....K..."],
    ["....DDDD.....DDDD.....", "....D.DD.....D.DD.....", "....K..K.....K..K....."],
    [".....DD.......DD......", ".....DDD......DDD.....", ".....K.K......K.K....."],
    ["....DDDD.....DDDD.....", "....DD.D.....DD.D.....", "....K..K.....K..K....."],
]


def gato():
    """Poses do gato: nome -> (tira, quadros, ms por quadro, âncora x)."""
    f = lambda l: carimbo(l, GATO, BORDA)
    d, p, r, o, z, zz, s, s2 = map(f, (_deitado, _piscando, _rabo, _olhando, _dorme, _dorme2, _senta, _senta2))
    anda = lado_a_lado([f(_corpo + q) for q in _pernas])
    volta = lado_a_lado([f(_corpo + q).transpose(Image.Transpose.FLIP_LEFT_RIGHT) for q in _pernas])
    return {
        "deitado": (lado_a_lado([d, r, d, o, o, r, p, d]), 8, 620, 10),
        "dorme": (lado_a_lado([z, zz]), 2, 1500, 10),
        "senta": (lado_a_lado([s, s, s2, s]), 4, 700, 6),
        "anda_dir": (anda, 4, 130, 12),
        "anda_esq": (volta, 4, 130, 12),
    }


# ------------------------------------------------------------------ Hollow Knight
def cavaleiro():
    return carimbo([
        "W.......W",
        "WW.....WW",
        "sW.....Ws",
        ".WW...WW.",
        ".sWWWWWs.",
        ".WWWWWWW.",
        ".WKKWKKW.",
        ".WKKWKKW.",
        ".sWKWKWs.",
        "..sWWWs..",
        "...cac...",
        "..ccacc..",
        "..cacac..",
        ".ccacacc.",
        "..KK.KK..",
    ], {"W": "#f4f5fa", "s": "#c3c8d8", "K": "#0e1018", "c": "#46587f", "a": "#6b80ad"}, "#171826")


def larva():
    """A larva no pote de vidro: fica quieta e dá uns pulinhos."""
    corpo = [".gggg.", "gLgggg", "gKggKg", "gKggKg", "gggggd", ".gddg."]
    pal = {"g": "#b9e48b", "L": "#e3f7c4", "K": "#1b2417", "d": "#86b862"}
    qs = []
    for alto in (0, 0, 0, 0, 0, 1, 2, 1, 0, 1, 2, 1):
        im = Image.new("RGBA", (12, 14), (0, 0, 0, 0))
        px = im.load()
        for x in range(12):
            for y in range(14):
                borda = x in (0, 11) or y in (2, 13)
                if y >= 2 and not (x in (0, 11) and y in (2, 13)):
                    px[x, y] = cor("#a9d3e0") if borda else (176, 220, 235, 70)
        for x in range(2, 10):
            px[x, 0], px[x, 1] = cor("#8a6a4a"), cor("#5f4632")
        b = carimbo(corpo, pal)
        im.alpha_composite(b, (3, 7 - alto))
        for y in range(4, 9):
            px[2, y] = cor("#e9f8ff")
        qs.append(im)
    return lado_a_lado(qs)


# ------------------------------------------------------------------ The Last of Us
def violao():
    """O violão da Ellie, com a mariposa no braço, encostado num suporte."""
    return carimbo([
        "....hhhh....",
        "...yhhhhy...",
        "....hhhh....",
        "...yhhhhy...",
        "....hhhh....",
        ".....nn.....",
        ".....nn.....",
        ".....mm.....",
        "....mnnm....",
        ".....mm.....",
        ".....nn.....",
        ".....ff.....",
        ".....nn.....",
        ".....nn.....",
        ".....ff.....",
        "..eebnnbee..",
        ".eobbnnbboe.",
        ".eoobnnbooe.",
        ".eooonnoooe.",
        ".eeookkooee.",
        "..eokkkkoe..",
        "..eokkkkoe..",
        ".eeookkpoee.",
        "eeooooooppee",
        "eoooooooppoe",
        "eooowwwwoooe",
        "eoooooooooee",
        "eeoooooooeee",
        ".eeeooooeee.",
        "..eeeeeeee..",
        ".g........g.",
        "g..........g",
    ], {"h": "#2f211c", "y": "#d8c9a0", "n": "#4a3226", "f": "#8a6a4a", "m": "#e9dfc4", "e": "#5b2f1e", "b": "#8a4a28",
        "o": "#c27a3e", "k": "#1d1513", "p": "#3a241b", "w": "#2a1b16", "g": "#3c394b"}, "#1f1518")


def mariposa():
    """Pôster da mariposa com a folhagem."""
    im = carimbo([
        "................",
        "......b..b......",
        ".......bb.......",
        "WW.....bb.....WW",
        "WWWWw..bb..wWWWW",
        "sWWWWWwbbwWWWWWs",
        ".sWEEWWbbWWEEWs.",
        "..sWWWWbbWWWWs..",
        "...swWWbbWWws...",
        "...wWWWbbWWWw...",
        "...wWEWbbWEWw...",
        "....sWWbbWWs....",
        "......sbbs......",
        ".......bb.......",
        "...f...ff...f...",
        "..ff.f.ff.f.ff..",
        "...fff.ff.fff...",
        ".f...ffffff...f.",
        "..fff..ff..fff..",
        "....ffffffff....",
        ".......ff.......",
    ], {"W": "#d9d2bb", "w": "#b9b095", "s": "#8f8870", "b": "#6e644e", "E": "#3b4a3a", "f": "#5d8a5a"})
    fundo = Image.new("RGBA", (20, 25), cor("#2e2942"))
    fundo.paste(cor("#1b2a26"), (1, 1, 19, 24))
    fundo.alpha_composite(im, (2, 2))
    return fundo


def girafa():
    return carimbo([
        ".o.o......",
        ".yyy......",
        "yKyyb.....",
        "yyyy......",
        "..yby.....",
        "..yyy.....",
        "..byy.....",
        "..yyb.....",
        "..yyyyyy..",
        "..ybyybyy.",
        "..yyybyyby",
        "..yyyyyy.b",
        "..y.y.y.y.",
        "..y.y.y.y.",
        "..b.b.b.b.",
    ], {"y": "#eebf6a", "b": "#a5652f", "o": "#6b4226", "K": "#241a18"}, "#2b1d1c")


# ------------------------------------------------------------------ Red Dead Redemption 2
def poster_oeste():
    """Sol vermelho, morro e um cavaleiro de chapéu."""
    w, h = 22, 28
    im = Image.new("RGBA", (w, h), cor("#2e2942"))
    px = im.load()
    faixas = ["#8f1414", "#a31818", "#b81d1a", "#cb2a1c", "#dc3f20", "#e85a28"]
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            px[x, y] = cor(faixas[min(5, (y - 1) * 6 // 20)])
            if (x - 11) ** 2 + (y - 13) ** 2 <= 46:
                px[x, y] = cor("#f6c65a") if (x - 11) ** 2 + (y - 13) ** 2 <= 34 else cor("#f09a3e")
            if y >= 21 + (x - 11) ** 2 // 60 + (1 if x % 7 == 3 else 0):
                px[x, y] = cor("#170d10")
    im.alpha_composite(carimbo([
        "......kkk....",
        ".....kkkkkk..",
        ".......kk....",
        "......kkkk...",
        ".kk..kkkkk...",
        "kkkk.kkkkk...",
        "kkkkkkkkkkkk.",
        "..kkkkkkkkkkk",
        "...kkkkkkkk.k",
        "...kk.k.kkk.k",
        "...k..k.k.k..",
        "..kk..k.k..k.",
    ], {"k": "#170d10"}), (4, 10))
    for x, y in ((3, 4), (4, 3), (5, 4), (16, 6), (17, 5), (18, 6)):   # pássaros
        px[x, y] = cor("#4a0c10")
    return im


def chapeu():
    return carimbo([
        "....bb.bbb...",
        "...bBBbBBBb..",
        "...bBBBBBBb..",
        "...bBBBBBBb..",
        "...rryrrrrr..",
        "BB.bbbbbbbb.B",
        "bBBBBBBBBBBBb",
        "..bbbbbbbbb..",
    ], {"b": "#4a3324", "B": "#6e4d34", "r": "#1f1614", "y": "#d9a94a"}, "#1f1518")


# ------------------------------------------------------------------ Irmão Urso
def urso():
    """O urso da foto de perfil: vermelho-escuro, focinho claro e sobrancelha triste."""
    return carimbo([
        ".mm.....mm.",
        "mfm.mmm.mfm",
        "mmmmmmmmmmm",
        ".mmKmmmKmm.",
        ".mKwmmmwKm.",
        ".mmKfffKmm.",
        ".mmfnnnfmm.",
        "..mffnffm..",
        "...mfffm...",
        "..mmmmmmm..",
        ".mmmfffmmm.",
        ".mmfffffmm.",
        ".smmfffmms.",
        ".ddsmmmsdd.",
    ], {"m": "#a5402f", "f": "#d98a64", "s": "#7f2c24", "d": "#6b231f", "K": "#1f1214", "w": "#ffffff", "n": "#3a2a55"}, "#2a1216")


# ------------------------------------------------------------------ The Sims
def losango():
    """O cristal verde girando."""
    qs = []
    for meia in (3, 2, 1, 2):
        im = Image.new("RGBA", (9, 13), (0, 0, 0, 0))
        px = im.load()
        for y in range(11):
            l = round(meia * (1 - abs(y - 5) / 5.6) + .2)
            for x in range(-l, l + 1):
                esq = x < (0 if len(qs) < 2 else 1)
                px[4 + x, 1 + y] = cor(("#b6ff8a" if esq else "#5fe04a") if y < 5 else ("#54d043" if esq else "#259c32"))
        base = im.copy().load()
        for x in range(9):
            for y in range(13):
                if not base[x, y][3] and any(0 <= x + a < 9 and 0 <= y + b < 13 and base[x + a, y + b][3] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    px[x, y] = cor("#0f4a1c")
        qs.append(im)
    return lado_a_lado(qs)


if __name__ == "__main__":      # folha de provas: python3 cena/desenhos.py provas.png
    import sys
    pecas = [t for t, *_ in gato().values()] + [cavaleiro(), larva(), violao(), mariposa(), girafa(), poster_oeste(), chapeu(), urso(), losango()]
    folha = Image.new("RGBA", (200, sum(p.height + 3 for p in pecas[:5]) + 80), cor("#6b6488"))
    y = 2
    for p in pecas[:5]:
        folha.alpha_composite(p, (2, y)); y += p.height + 3
    x = 2
    for p in pecas[5:]:
        if x + p.width > 198: x, y = 2, y + 36
        folha.alpha_composite(p, (x, y)); x += p.width + 4
    folha.resize((folha.width * 5, folha.height * 5), Image.Resampling.NEAREST).save(sys.argv[1])
