#!/usr/bin/env python3
"""Desenha o desktop do README: um Hyprland com as medidas, a fonte e as curvas do meu, abrindo os meus programas.

    python3 desktop/gerar.py            grava desktop/desktop.svg

Tudo é um SVG só, animado com SMIL (o GitHub não roda JavaScript), com as imagens e a fonte embutidas.
Precisa de fonttools e brotli, e da JetBrainsMono Nerd Font instalada."""
import base64, io, os, re, urllib.request
from fontTools import subset
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

AQUI = os.path.dirname(os.path.abspath(__file__))
W, H, T = 1000, 660, 33.0                 # a tela e a duração do ciclo, em segundos
BARRA, VAO, RAIO = 28, 8, 10              # altura da barra, gaps e rounding do meu looknfeel.lua
LETRA, AV, LINHA = 12.5, 7.5, 17          # corpo, avanço e entrelinha do terminal
FONTES = "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-%s.ttf"
QUINT, GLIDE, LINEAR = ".23 1 .32 1", ".16 1 .3 1", "0 0 1 1"      # easeOutQuint, wsGlide e linear
usados = set()


# ------------------------------------------------------------------ peças
def b64(arq, tipo="image/webp"):
    return f"data:{tipo};base64," + base64.b64encode(open(os.path.join(AQUI, "telas", arq), "rb").read()).decode()


def smil(attr, ini, passos, transf=None, passo_a_passo=False):
    """Animação que parte de `ini` e segue os `passos` (quando, duração, valor, curva); entre eles fica parada."""
    vs, ts, cs = [ini], [0.0], []
    for q, dur, v, curva in passos:
        if q > ts[-1]: vs.append(vs[-1]); ts.append(q); cs.append(LINEAR)
        vs.append(v); ts.append(q + max(dur, .001)); cs.append(curva)
    if passo_a_passo:
        vs, ts = [ini] + [p[2] for p in passos], [0.0] + [p[0] for p in passos]
    elif ts[-1] < T: vs.append(vs[-1]); ts.append(T); cs.append(LINEAR)
    k = ";".join(f"{min(t / T, 1):.5f}".rstrip("0").rstrip(".") for t in ts)
    modo = 'calcMode="discrete"' if passo_a_passo else f'calcMode="spline" keySplines="{";".join(cs)}"'
    tag = f'animateTransform attributeName="transform" type="{transf}"' if transf else f'animate attributeName="{attr}"'
    return f'<{tag} dur="{T:g}s" repeatCount="indefinite" {modo} keyTimes="{k}" values="{";".join(str(v) for v in vs)}"/>'


def aparece(q, some=None, dur=.14):
    return smil("opacity", 0, [(q, dur, 1, LINEAR)] + ([(some, .12, 0, LINEAR)] if some else []))


def txt(x, y, partes, corpo=LETRA, extra=""):
    """Uma linha de texto. `partes`: texto, ou lista de (texto, cor[, negrito])."""
    if isinstance(partes, str): partes = [(partes, "#fff")]
    o = ""
    for p in partes:
        usados.update(p[0])
        t = p[0].replace("&", "&amp;").replace("<", "&lt;")
        o += f'<tspan fill="{p[1]}"{" font-weight=\"700\"" if len(p) > 2 and p[2] else ""}>{t}</tspan>'
    return f'<text x="{x:g}" y="{y:g}" font-size="{corpo:g}" xml:space="preserve" {extra}>{o}</text>'


n_id = 0
def novo():
    global n_id; n_id += 1
    return f"k{n_id}"


def digita(x, y, s, q, cor="#fff", ritmo=.075, corpo=LETRA, fica_ate=None):
    """Texto aparecendo letra por letra. Devolve o desenho e a hora em que termina."""
    i, av = novo(), corpo * .6
    ps = [(q + k * ritmo, 0, f"{(k + 1) * av:g}", LINEAR) for k in range(len(s))]
    d = f'<clipPath id="{i}"><rect x="{x}" y="{y-corpo}" height="{corpo*1.4:g}" width="0">{smil("width", 0, ps, passo_a_passo=True)}</rect></clipPath>'
    return d + f'<g clip-path="url(#{i})">{txt(x, y, [(s, cor)], corpo)}</g>', ps[-1][0]


def cursor(x, y, pos, some=None):
    """O bloco do terminal: `pos` é uma lista de (quando, x, y)."""
    r = f'<rect x="{x}" y="{y-10.5}" width="{AV-.5}" height="14" fill="#e6e6e6">'
    r += smil("x", x, [(q, 0, a, LINEAR) for q, a, _ in pos], passo_a_passo=True) + smil("y", y - 10.5, [(q, 0, b - 10.5, LINEAR) for q, _, b in pos], passo_a_passo=True)
    return r + '</rect>'


# ------------------------------------------------------------------ janelas
ALTO, BAIXO = BARRA + VAO, H - VAO
MEIA = (W - 3 * VAO) / 2
CHEIA = (VAO, ALTO, W - 2 * VAO, BAIXO - ALTO)
ESQ, DIR = (VAO, ALTO, MEIA, BAIXO - ALTO), (2 * VAO + MEIA, ALTO, MEIA, BAIXO - ALTO)
QUARTO = (BAIXO - ALTO - VAO) / 2
ESQ_ALTO, ESQ_BAIXO = (VAO, ALTO, MEIA, QUARTO), (VAO, ALTO + QUARTO + VAO, MEIA, QUARTO)


def janela(abre, em, conteudo, muda=(), foco=(), vidro=None, opaca=1, dur=.45):
    """Uma janela: abre com popin 87%, muda de lugar quando outra entra e acende a borda quando está em foco."""
    i = novo()
    def geo(k, f=0): return smil("xywh"[k] if k < 2 else ("width", "height")[k - 2], f"{em[k]+f:g}", [(q, dur, f"{r[k]+f:g}", QUINT) for q, r in muda]) if any(r[k] != em[k] for _, r in muda) else ""
    def ret(extra, f=0, g=0): return f'<rect x="{em[0]+f:g}" y="{em[1]+f:g}" width="{em[2]+g:g}" height="{em[3]+g:g}" {extra}>' + "".join(geo(k, f if k < 2 else g) for k in range(4)) + "</rect>"
    cx, cy = em[0] + em[2] / 2, em[1] + em[3] / 2
    anda = smil("", f"{em[0]:g} {em[1]:g}", [(q, dur, f"{r[0]:g} {r[1]:g}", QUINT) for q, r in muda], "translate") if any(r[:2] != em[:2] for _, r in muda) else ""
    fundo = '<use href="#vidro"/>' + (ret(f'fill="#000" fill-opacity="{vidro}"') if vidro else "") if vidro is not None else ""
    borda = smil("stroke-opacity", 1, [(q, .3, 1 if f else .42, QUINT) for q, f in foco]) if foco else ""
    return (f'<g opacity="0">{aparece(abre)}<g transform="translate({cx:g} {cy:g})"><g>{smil("", ".87", [(abre, dur, "1", QUINT)], "scale")}<g transform="translate({-cx:g} {-cy:g})">'
            f'{ret(f"rx=\"{RAIO+4}\" fill=\"#000\" fill-opacity=\".28\"", -4, 8)}'
            f'<clipPath id="{i}">{ret(f"rx=\"{RAIO}\"")}</clipPath><g clip-path="url(#{i})">{fundo}<g transform="translate({em[0]:g} {em[1]:g})">{anda}<g opacity="{opaca}">{conteudo}</g></g></g>'
            + ret(f'rx="{RAIO-.5}" fill="none" stroke="url(#luz)"', .5, -1)[:-7] + borda + "</rect></g></g></g></g>")


def foto(arq, w, h, extra=""):
    return f'<image href="{b64(arq)}" width="{w:g}" height="{h:g}" preserveAspectRatio="xMinYMin slice" {extra}/>'


# ------------------------------------------------------------------ o que roda nos terminais
NOME = ["""
 ▄█       
███       
███       
███       
███       
███       
███▌    ▄ 
█████▄▄██ """, """
███    █▄  
███    ███ 
███    ███ 
███    ███ 
███    ███ 
███    ███ 
███    ███ 
████████▀  """, """
 ▄████████ 
███    ███ 
███    █▀  
███        
███        
███    █▄  
███    ███ 
████████▀  """, """
   ▄████████ 
  ███    ███ 
  ███    ███ 
  ███    ███ 
▀███████████ 
  ███    ███ 
  ███    ███ 
  ███    █▀  """, """
   ▄████████ 
  ███    ███ 
  ███    █▀  
  ███        
▀███████████ 
         ███ 
   ▄█    ███ 
 ▄████████▀  """]


def letreiro(x, y, cw=7.5, ch=13):
    """O nome na mesma letra do logo do Omarchy, num traço só para não abrir frestas entre os blocos."""
    d, linhas = "", ["".join(l.strip("\n").split("\n")[k].ljust(max(map(len, l.strip("\n").split("\n")))) for l in NOME) for k in range(8)]
    for k, l in enumerate(linhas):
        for m in re.finditer(r"█+|▄+|▀+|▌+", l):
            a, n, t = m.start(), len(m[0]), m[0][0]
            yy, hh, ww = y + k * ch + (ch / 2 if t == "▄" else 0), ch / 2 if t in "▄▀" else ch, n * cw * (.5 if t == "▌" else 1)
            d += f"M{x+a*cw:g} {yy:g}h{ww:g}v{hh+.4:g}h{-ww:g}z"
    return d, len(linhas[0]) * cw, 8 * ch


def prompt(x, y): return txt(x, y, [("~ ", "#b0b0b0", True), ("❯ ", "#b0b0b0", True)])


def fastfetch(q):
    x, y = 14, 24
    s, fim = digita(x + 4 * AV, y, "fastfetch", q)
    o, sai = prompt(x, y) + s, fim + .3
    d, w, h = letreiro(x + 6, y + 20)
    i = novo()
    o += f'<clipPath id="{i}"><rect x="0" y="{y+18}" width="480" height="0">{smil("height", 0, [(sai, .55, h + 6, QUINT)])}</rect></clipPath><path d="{d}" fill="url(#tinta)" clip-path="url(#{i})"/>'
    y0 = y + 20 + h + 30
    for k, (a, b) in enumerate((("sistema", "omarchy · arch linux"), ("janelas", "hyprland"), ("escrevo", "c++ · rust · typescript · python"), ("projetos", "norte · office · resenha · fio"))):
        o += f'<g opacity="0">{aparece(sai + .35 + k * .09)}{txt(x + 6, y0 + k * LINHA, [(a.ljust(11), "#8d8d8d"), (b, "#ececec")])}</g>'
    yf = y0 + 4 * LINHA + 8
    o += f'<g opacity="0">{aparece(sai + .8)}{prompt(x, yf)}</g>'
    pos = [(q + k * .075, x + (4 + k + 1) * AV, y) for k in range(9)] + [(fim + .12, x, y + 20), (sai + .8, x + 4 * AV, yf)]
    return o + cursor(x + 4 * AV, y, pos)


def contribuicoes():
    r = urllib.request.Request("https://github.com/users/LucasLomiento/contributions", headers={"User-Agent": "desktop-readme"})
    h = urllib.request.urlopen(r, timeout=30).read().decode()
    dias = sorted((m[1], int(m[2])) for m in re.finditer(r'data-date="([\d-]+)"[^>]*?data-level="(\d)"', h))
    total = re.search(r"([\d,.]+)\s+contributions", h)
    return dias, (total[1].replace(",", ".") if total else "")


def contribs(q):
    import datetime as dt
    x, y = 14, 24
    s, fim = digita(x + 4 * AV, y, "contribs --ano", q, ritmo=.06)
    o, sai = prompt(x, y) + s, fim + .3
    dias, total = contribuicoes()
    p, y0, cor = 8.65, y + 42, ["#1d1d1f", "#48484b", "#7f7f84", "#bababf", "#ffffff"]
    d0 = dt.date.fromisoformat(dias[0][0]); d0 -= dt.timedelta(days=(d0.weekday() + 1) % 7)
    col, mes = {}, None
    for d, n in dias:
        a = dt.date.fromisoformat(d); k = (a - d0).days
        col.setdefault(k // 7, "")
        col[k // 7] += f'<rect x="{x+k//7*p:.2f}" y="{y0+k%7*p:.2f}" width="7.1" height="7.1" rx="1.6" fill="{cor[n]}"/>'
        if a.day <= 7 and a.month != mes and k // 7 < 51:
            mes = a.month
            col[k // 7] += txt(x + k // 7 * p, y0 - 9, [("jan fev mar abr mai jun jul ago set out nov dez".split()[mes - 1], "#8d8d8d")], 9.5)
    for k, g in sorted(col.items()): o += f'<g opacity="0">{aparece(sai + k * .024, dur=.3)}{g}</g>'
    fimw, y1 = sai + 53 * .024, y0 + 7 * p + 24
    o += f'<g opacity="0">{aparece(fimw)}{txt(x, y1, [(total, "#fff", True), (" contribuições no último ano", "#8d8d8d")])}</g>'
    o += f'<g opacity="0">{aparece(fimw + .2)}{prompt(x, y1 + 30)}</g>'
    pos = [(q + k * .06, x + (5 + k) * AV, y) for k in range(14)] + [(fim + .12, x, y1 - 12), (fimw + .2, x + 4 * AV, y1 + 30)]
    return o + cursor(x + 4 * AV, y, pos)


# ------------------------------------------------------------------ barra, menu e aviso
def barra(trocas):
    o = f'<g clip-path="url(#cb)"><use href="#vidro"/></g><rect width="{W}" height="{BARRA}" fill="#000" fill-opacity=".72"/><path d="{OMARCHY}" fill="#fff"/>'
    for n in range(1, 6):
        x = 46 + (n - 1) * 21
        ativo = [(0, 1)] if n == 1 else []
        for (q, m) in trocas: ativo.append((q, 1 if m == n else 0))
        liga = smil("opacity", 1 if n == 1 else 0, [(q, .18, v, QUINT) for q, v in ativo if q > 0])
        desl = smil("opacity", 0 if n == 1 else 1, [(q, .18, 1 - v, QUINT) for q, v in ativo if q > 0])
        o += f'<g opacity="{1 if n == 1 else 0}">{liga}<rect x="{x-5.5}" y="8.5" width="11" height="11" rx="3" fill="#fff"/></g><g opacity="{0 if n == 1 else 1}">{desl}{txt(x, 18.3, [(str(n), "#7a7a7a")], 12, "text-anchor=\"middle\"")}</g>'
    o += txt(W / 2, 18.3, [("Fri 25 Dec 23:50", "#fff")], 12, 'text-anchor="middle"') + txt(W / 2 - 78, 19, [("\U000f0176", "#fff")], 14, 'text-anchor="middle"') + txt(W / 2 + 78, 19, [("\U000f0163", "#fff")], 14, 'text-anchor="middle"')
    for k, g in enumerate(("\U000f01d8", "\U000f009c", "\U000f057e", "\U000f06a9", "\U000f0141")): o += txt(W - 20 - k * 26, 19.2, [(g, "#fff")], 14.5, 'text-anchor="middle"')
    return o


def painel(x, y, w, h, miolo, rx=RAIO):
    i = novo()
    return (f'<rect x="{x-5}" y="{y-3}" width="{w+10}" height="{h+12}" rx="{rx+5}" fill="#000" fill-opacity=".35"/><clipPath id="{i}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/></clipPath>'
            f'<g clip-path="url(#{i})"><use href="#vidro"/><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#050506" fill-opacity=".8"/></g>'
            f'<rect x="{x+.5}" y="{y+.5}" width="{w-1}" height="{h-1}" rx="{rx-.5}" fill="none" stroke="#fff" stroke-opacity=".2"/>{miolo}')


MENU = [("\U000f003b", "Apps"), ("\U000f03d8", "Appearance"), ("\U000f14de", "Trigger"), ("\U0000e615", "Setup"), ("\U000f0249", "Install"), ("\U000f0b4c", "Remove"), ("\U0000f021", "Update"), ("\U000f09d1", "Learn"), ("\U0000f011", "System")]


def menu(abre, tecla, some):
    """O menu do Super+Espaço, com "norte" sendo digitado."""
    w, passo, topo = 240, 30, 42
    alto = topo + passo * len(MENU) + 8
    x, y = (W - w) / 2, BARRA + (H - BARRA - alto) / 2
    s, _ = digita(x + 16, y + 26, "norte", tecla, ritmo=.13, corpo=12)
    linha = lambda k: f'<rect x="{x+7}" y="{y+topo+k*passo}" width="{w-14}" height="{passo-2}" rx="6" fill="#fff" fill-opacity=".1"/>'
    lista = linha(0) + "".join(txt(x + 24, y + topo + 18.5 + k * passo, [(g, "#fff")], 13, 'text-anchor="middle"') + txt(x + 42, y + topo + 18 + k * passo, [(nome, "#fff" if k == 0 else "#cfcfcf")], 11.5) for k, (g, nome) in enumerate(MENU))
    so = linha(0) + txt(x + 42, y + topo + 18, [("Norte", "#fff")], 11.5) + ICONES["Norte"](x + 15.5, y + topo + 5.5, 17)
    grande = painel(x, y, w, alto, txt(x + 16, y + 26, [("Go…", "#6d6d6d")], 12) + lista)
    return (f'<g opacity="0">{aparece(abre, some, .18)}<g>{smil("opacity", 1, [(tecla, .01, 0, LINEAR)])}{grande}</g>'
            f'<g opacity="0">{aparece(tecla, dur=.01)}{painel(x, y, w, topo + passo + 8, so)}</g>{s}</g>')


def icone(arq): return lambda x, y, t=24: f'<image href="{b64(arq)}" x="{x}" y="{y}" width="{t}" height="{t}"/>'
ICONES = {"Office": icone("icone-office.webp"), "Norte": icone("icone-norte.webp")}


def aviso(q, some):
    """A notificação na mesma proporção das janelas: 380 px de largura no meu monitor."""
    w, h = 226, 44; x, y = W - w - VAO * 2, ALTO + VAO
    m = ICONES["Office"](x + 10, y + 10, 24) + txt(x + 43, y + 19, [("Revisar o PR #42", "#fff", True)], 9.5) + txt(x + 43, y + 32, [("Terminou e espera você", "#a4a4a4")], 9) + txt(x + w - 10, y + 19, [("agora", "#6d6d6d")], 8.5, 'text-anchor="end"')
    return f'<g opacity="0">{aparece(q, some, .2)}<g>{smil("", "30 0", [(q, .4, "0 0", QUINT)], "translate")}{painel(x, y, w, h, m, 7)}</g></g>'


def norte(q, w, h):
    """O Norte com a lateral de vidro. Em `q` ele troca do espaço Pessoal para o Trabalho: a lateral desliza e a página muda."""
    e = w / 1428; l, i = 380 * e, novo()
    def lateral(nome, de, ate, ini, fim):
        return f'<g opacity="{ini}">{smil("opacity", ini, [(q, .3, fim, GLIDE)])}<g>{smil("", f"{de:g} 0", [(q, .5, f"{ate:g} 0", GLIDE)], "translate")}{foto(f"norte-{nome}-lateral.webp", l, h)}</g></g>'
    pagina = lambda nome: f'<image href="{b64(f"norte-{nome}.webp")}" x="{l:g}" width="{w-l:g}" height="{h:g}" preserveAspectRatio="none"/>'
    return (f'<clipPath id="{i}"><rect width="{l:g}" height="{h:g}"/></clipPath><g clip-path="url(#{i})">{lateral("pessoal", 0, -l * .35, 1, 0)}{lateral("trabalho", l * .35, 0, 0, 1)}</g>'
            f'{pagina("pessoal")}<g opacity="0">{smil("opacity", 0, [(q + .05, .04, 1, LINEAR)])}{pagina("trabalho")}</g>')


def office(q):
    """O Office na tela toda; em `q` o arquivo abre no editor, e o cursor da conversa pisca."""
    w, h = CHEIA[2:]; e = w / 1600
    antes = f'<g>{smil("opacity", 1, [(q, .08, 0, LINEAR)])}<image href="{b64("office-antes.webp")}" x="{305*e:g}" y="{78*e:g}" width="{1295*e:g}" height="{554*e:g}" preserveAspectRatio="none"/></g>'
    return foto("office.webp", w, h) + antes + pisca(330 * e, 894 * e, 11 * e, 24 * e, "#050505")


def resenha(w, h):
    """O Resenha numa call: o anel de quem está falando acende e apaga."""
    e = w / 900
    voz = f'<circle cx="{128.500*e:g}" cy="{412.500*e:g}" r="{13.700*e:g}" fill="none" stroke="#0b0b0e" stroke-width="{3.400*e:g}"><animate attributeName="opacity" values="0;0;1;0;1;1;0" keyTimes="0;.3;.4;.5;.7;.85;1" dur="2.6s" repeatCount="indefinite"/></circle>'
    return foto("resenha.webp", w, h) + voz


def pisca(x, y, w, h, cor):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{cor}"><animate attributeName="opacity" calcMode="discrete" values="0;1" keyTimes="0;.5" dur="1.1s" repeatCount="indefinite"/></rect>'


def area(n, trocas, miolo):
    """Um workspace: some e entra com o slidefade de 20% do meu Hyprland."""
    ini, desliza, some, atual = 1 if n == 1 else 0, [], [], 1
    x0 = 0 if n == 1 else W * .2
    for q, m in trocas:
        if m == n and atual != n: desliza.append((q, .45, "0 0", GLIDE)); some.append((q, .3, 1, GLIDE))
        elif atual == n and m != n: desliza.append((q, .45, f"{-W*.2:g} 0", GLIDE)); some.append((q, .22, 0, GLIDE))
        atual = m
    return f'<g opacity="{ini}">{smil("opacity", ini, some)}<g transform="translate({x0:g} 0)">{smil("", f"{x0:g} 0", desliza, "translate")}{miolo}</g></g>'


def fonte():
    estilos = ""
    for peso, nome in ((400, "Regular"), (700, "Bold")):
        op = subset.Options(); op.flavor = "woff2"; op.layout_features = []; op.name_IDs = [0, 13, 14]; op.hinting = False
        f = subset.load_font(FONTES % nome, op); s = subset.Subsetter(op); s.populate(unicodes=[ord(ch) for ch in usados]); s.subset(f)
        b = io.BytesIO(); f.flavor = "woff2"; f.save(b)
        estilos += f'@font-face{{font-family:"mono-desktop";font-weight:{peso};src:url(data:font/woff2;base64,{base64.b64encode(b.getvalue()).decode()}) format("woff2")}}'
    return estilos


def glifo_omarchy():
    f = TTFont("/usr/share/fonts/omarchy/omarchy.ttf"); gs, nome = f.getGlyphSet(), next(iter(v for k, v in f.getBestCmap().items() if k >= 0xE000))
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.boundsPen import BoundsPen
    b = BoundsPen(gs); gs[nome].draw(b); x0, y0, x1, y1 = b.bounds; e = 12 / max(x1 - x0, y1 - y0)
    p = SVGPathPen(gs, lambda v: f"{v:.2f}"); gs[nome].draw(TransformPen(p, (e, 0, 0, -e, 14 - x0 * e, 8 + y1 * e)))
    return p.getCommands()


OMARCHY = glifo_omarchy()


def desktop():
    trocas = [(16.8, 2), (23.6, 3), (31.0, 4), (32.55, 1)]
    # 1: terminal, Norte e o gráfico do ano
    t1 = janela(.8, CHEIA, fastfetch(1.6), [(6.9, ESQ), (11.4, ESQ_ALTO)], [(6.9, 0)], vidro=.7)
    mw, mh = DIR[2], DIR[3]
    t2 = janela(6.9, DIR, norte(9.3, mw, mh), foco=[(11.4, 0)], vidro=0)
    t3 = janela(11.4, ESQ_BAIXO, contribs(12.2), vidro=.7)
    # 2: o Office na tela toda
    t4 = janela(17.5, CHEIA, office(18.7), opaca=.9)
    # 3: o Fio abre sozinho e se rearranja quando o Resenha entra
    fio = foto("fio-largo.webp", CHEIA[2], CHEIA[3]) + f'<g opacity="0">{smil("opacity", 0, [(26.4, .03, 1, LINEAR)])}{foto("fio.webp", mw, mh)}</g>'
    t5 = janela(24.3, CHEIA, fio, [(26.4, ESQ)], [(26.4, 0)], opaca=.9)
    t6 = janela(26.4, DIR, resenha(mw, mh))
    corpo = (area(1, trocas[:1], t1 + t2 + t3) + area(2, trocas[:2], t4) + area(3, trocas[:3], t5 + t6)
             + menu(4.9, 5.5, 6.7) + aviso(20.2, 22.9) + barra(trocas))
    defs = (f'<clipPath id="tela"><rect width="{W}" height="{H}" rx="12"/></clipPath><clipPath id="cb"><rect width="{W}" height="{BARRA}"/></clipPath>'
            f'<image id="vidro" href="{b64("papel-vidro.webp")}" width="{W}" height="{H}" preserveAspectRatio="none"/>'
            '<linearGradient id="luz" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity=".12"/></linearGradient>'
            '<linearGradient id="tinta" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff"/><stop offset="1" stop-color="#8f8f8f"/></linearGradient>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><style>{fonte()}text{{font-family:"mono-desktop","JetBrains Mono",ui-monospace,monospace}}</style>'
            f'<defs>{defs}</defs><g clip-path="url(#tela)">{foto("papel.webp", W, H)}{corpo}</g></svg>')


if __name__ == "__main__":
    s = desktop()
    open(os.path.join(AQUI, "desktop.svg"), "w").write(s)
    print(f"desktop.svg: {len(s) // 1024} KB, {T:g} s")
