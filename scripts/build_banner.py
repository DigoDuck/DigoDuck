#!/usr/bin/env python3
"""Gera assets/banner.svg: fundo e vidro do Personal Hub, números da API GraphQL do GitHub.

O SVG é autossuficiente (fundo, fontes e grão embutidos) porque o GitHub não carrega
recurso externo dentro de imagem. Só stdlib.

Commits e PRs contam só repositórios públicos: o GitHub não soma os privados nem com token do dono.
"""
import base64
import json
import os
import textwrap
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = ASSETS / "banner.svg"
USERNAME = os.environ.get("PROFILE_USERNAME", "DigoDuck")

# Tokens do DESIGN.md do Personal Hub.
INK, INK2, CREAM, RAIL = "#0D1114", "#46515A", "#F4F1EA", "#0A0A0B"
PANEL = "rgba(250,251,252,0.80)"
SPECTRUM = ["#3B6CF6", "#8B5CF6", "#EC4899", "#F97316", "#EAB308", "#22C55E", "#06B6D4"]
MONTHS = "jan fev mar abr mai jun jul ago set out nov dez".split()

W, M, G = 1000, 36, 16  # largura, margem externa, respiro entre painéis
CW = W - 2 * M  # largura útil

NAME = "Diogo Motta"
ROLE = "desenvolvedor full stack · salvador, ba"
BIO = [
    "Sistemas web de ponta a ponta, do banco à interface.",
    "Nos projetos próprios, ferramentas para agentes de IA.",
]
STACK = ["Python", "Django", "FastAPI", "React", "PostgreSQL", "Docker"]
LINKS = ["github.com/DigoDuck", "linkedin.com/in/diogo-motta"]

# (nome, visibilidade, stack, descrição). O primeiro leva a borda de espectro (item em destaque).
PROJECTS = [
    ("ZEUZ", "privado", "Python · MCP",
     "Servidor MCP local-first que guarda o que foi pedido, feito e decidido em projetos tocados por agentes."),
    ("warden", "público", "Python",
     "Control plane para agentes de IA: identidade por run, policy determinística e auditoria."),
    ("Norby", "público", "FastAPI · React · Gemini",
     "Organizador financeiro com um analista de IA: score, leitura do mês e chat sobre o próprio dinheiro."),
    ("Pet-Dash", "público", "TypeScript",
     "App web full-stack de gestão operacional e financeira para spa e estética animal."),
    ("Athenas", "público", "Django · DRF · React",
     "Plataforma pessoal de estudos, sempre ligada em Docker, com modo de desenvolvimento e modo de uso."),
    ("Personal Hub", "privado", "Django · React",
     "Interface web sobre o vault Obsidian: lê as notas e junta o que hoje está espalhado em várias."),
]

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
  }
}
"""


def fetch(token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-banner"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]["user"]


def current_streak(counts):
    """Dias seguidos com contribuição até ontem, ou até hoje se hoje já tem."""
    if counts and counts[-1] == 0:
        counts = counts[:-1]  # o dia de hoje ainda não acabou
    n = 0
    for c in reversed(counts):
        if c == 0:
            break
        n += 1
    return n


def level_of(counts):
    """Nível 0 a 4 por quartis dos dias com contribuição, como o calendário do GitHub."""
    nz = sorted(c for c in counts if c > 0)
    if not nz:
        return lambda c: 0
    q = [nz[int(len(nz) * p)] for p in (0.25, 0.5, 0.75)]
    return lambda c: 0 if c <= 0 else 1 + sum(c > t for t in q)


def language_rows(repos, top=5):
    totals = defaultdict(int)
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            totals[edge["node"]["name"]] += edge["size"]
    total = sum(totals.values())
    if not total:
        return []
    ordered = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
    rows = ordered[:top]
    rest = sum(v for _, v in ordered[top:])
    if rest:
        rows.append(("Outras", rest))
    return [(name, size * 100 / total) for name, size in rows]


def num(n):
    return f"{n:,}".replace(",", ".")


def text(x, y, s, cls, anchor=None, extra=""):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:g}" y="{y:g}" class="{cls}"{a}{extra}>{escape(s)}</text>'


def b64(path):
    return base64.b64encode(path.read_bytes()).decode("ascii")


def build(user, today):
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    counts = [d["contributionCount"] for d in days]

    out = []
    ids = iter(range(100))

    def panel(x, y, w, h, delay):
        """Abre o grupo de um painel de vidro (entra com atraso em ms); a seção fecha com </g>."""
        i = next(ids)
        box = f'x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"'
        out.append(
            f'<g class="in" style="animation-delay:{delay}ms">'
            f'<clipPath id="p{i}"><rect {box} rx="22"/></clipPath>'
            f'<g clip-path="url(#p{i})"><use href="#frost" class="drift"/></g>'  # o recorte não acompanha a deriva
            f'<rect {box} rx="22" fill="{PANEL}"/>'
            f'<rect x="{x + .5:g}" y="{y + .5:g}" width="{w - 1:g}" height="{h - 1:g}" rx="21.5" fill="none" stroke="{INK}" stroke-opacity=".10"/>'
            f'<rect x="{x + 1.5:g}" y="{y + 1.5:g}" width="{w - 3:g}" height="{h - 3:g}" rx="20.5" fill="none" stroke="url(#rim)" stroke-width="1.5"/>'
        )

    # --- grade -------------------------------------------------------------
    rail_y, rail_h = M, 56
    hero_y, hero_h = rail_y + rail_h + G, 256
    hero_w = 552
    stats_x, stats_w = M + hero_w + G, CW - hero_w - G
    card_w, card_h = (CW - 2 * G) / 3, 164
    cards_y = hero_y + hero_h + G
    bottom_y, bottom_h = cards_y + 2 * card_h + 2 * G, 232
    lang_w = 360
    act_x, act_w = M + lang_w + G, CW - lang_w - G
    H = bottom_y + bottom_h + M

    # --- trilho --------------------------------------------------------------
    out.append('<g class="in">')
    out.append(f'<rect x="{M}" y="{rail_y}" width="{CW}" height="{rail_h}" rx="22" fill="{RAIL}"/>')
    out.append(text(M + 30, rail_y + 38, "D", "mark", "middle"))
    out.append(f'<rect x="{M + 21}" y="{rail_y + 43}" width="18" height="3" rx="1.5" fill="url(#spectrum)"/>')
    out.append(f'<line x1="{M + 60}" y1="{rail_y + 16}" x2="{M + 60}" y2="{rail_y + 40}" stroke="{CREAM}" stroke-opacity=".18"/>')
    out.append(text(M + 76, rail_y + 34, "DigoDuck", "railname"))
    out.append(text(M + CW - 28, rail_y + 33, "   ·   ".join(LINKS), "raillink", "end", ' xml:space="preserve"'))
    out.append("</g>")

    # --- apresentação -----------------------------------------------------------
    x, y = M, hero_y
    panel(x, y, hero_w, hero_h, 60)
    out.append(text(x + 32, y + 42, ROLE, "mono"))
    out.append(text(x + 30, y + 100, NAME, "name"))
    out.append(f'<rect x="{x + 32}" y="{y + 118}" width="132" height="4" rx="2" fill="url(#spectrum)" class="draw" style="animation-delay:320ms"/>')
    for i, line in enumerate(BIO):
        out.append(text(x + 32, y + 154 + i * 25, line, "bio"))
    cx = x + 32
    for tech in STACK:
        cw = len(tech) * 7.2 + 20  # JetBrains Mono: avanço de 0,6 em
        out.append(f'<rect x="{cx:g}" y="{y + 202}" width="{cw:g}" height="28" rx="14" fill="#FFFFFF" fill-opacity=".7" stroke="{INK}" stroke-opacity=".12"/>')
        out.append(text(cx + cw / 2, y + 221, tech, "chip", "middle"))
        cx += cw + 8
    out.append("</g>")

    # --- números -------------------------------------------------------------
    x, y, w = stats_x, hero_y, stats_w
    panel(x, y, w, hero_h, 120)
    out.append(text(x + 24, y + 40, "Últimos 12 meses", "h"))
    out.append(text(x + w - 24, y + 40, f"no GitHub desde {user['createdAt'][:4]}", "mono", "end"))
    cells = [
        (num(cc["totalCommitContributions"]), "commits públicos"),
        (num(cc["totalPullRequestContributions"]), "pull requests públicos"),
        (num(sum(c > 0 for c in counts)), "dias com contribuição"),
        (num(current_streak(counts)), "dias seguidos até hoje"),
    ]
    col = (w - 48) / 2
    for i, (value, label) in enumerate(cells):
        cx = x + 24 + (i % 2) * (col + 16)
        cy = y + 96 + (i // 2) * 82
        out.append(text(cx, cy, value, "value"))
        out.append(text(cx, cy + 22, label, "label"))
    out.append(f'<line x1="{x + 24}" y1="{y + 142}" x2="{x + w - 24}" y2="{y + 142}" stroke="{INK}" stroke-opacity=".10"/>')
    out.append(f'<line x1="{x + 24 + col + 8:g}" y1="{y + 64}" x2="{x + 24 + col + 8:g}" y2="{y + 222}" stroke="{INK}" stroke-opacity=".10"/>')
    out.append(text(x + 24, y + hero_h - 20, f"{num(user['repositories']['totalCount'])} repositórios públicos", "mono"))
    out.append("</g>")

    # --- projetos ------------------------------------------------------------
    for i, (name, vis, stack, desc) in enumerate(PROJECTS):
        x = M + (i % 3) * (card_w + G)
        y = cards_y + (i // 3) * (card_h + G)
        panel(x, y, card_w, card_h, 180 + 50 * i)
        if i == 0:
            out.append(f'<rect x="{x + 1:g}" y="{y + 1}" width="{card_w - 2:g}" height="{card_h - 2}" rx="21" fill="none" stroke="url(#spectrum)" stroke-width="2"/>')
        out.append(text(x + 22, y + 32, stack, "mono"))
        pw = len(vis) * 7.2 + 16
        out.append(f'<rect x="{x + card_w - 22 - pw:g}" y="{y + 17}" width="{pw:g}" height="22" rx="11" fill="none" stroke="{INK}" stroke-opacity=".18"/>')
        out.append(text(x + card_w - 22 - pw / 2, y + 32, vis, "mono", "middle"))
        out.append(text(x + 22, y + 66, name, "card"))
        lines = textwrap.wrap(desc, 36)  # 36 caracteres de Inter 14 cabem no card com folga
        if len(lines) > 3:
            raise ValueError(f"descrição de {name} passa de 3 linhas: encurte o texto")
        for j, line in enumerate(lines):
            out.append(text(x + 22, y + 94 + j * 20, line, "desc"))
        out.append("</g>")

    # --- linguagens ------------------------------------------------------------
    x, y = M, bottom_y
    panel(x, y, lang_w, bottom_h, 480)
    out.append(text(x + 24, y + 38, "Linguagens", "h"))
    out.append(text(x + lang_w - 24, y + 38, "repositórios públicos", "mono", "end"))
    rows = language_rows(user["repositories"]["nodes"])
    bar_w = lang_w - 48
    out.append(f'<clipPath id="bar"><rect x="{x + 24}" y="{y + 58}" width="{bar_w}" height="10" rx="5"/></clipPath>')
    out.append(f'<rect x="{x + 24}" y="{y + 58}" width="{bar_w}" height="10" rx="5" fill="{INK}" fill-opacity=".08"/>')
    bx = x + 24
    seg = []
    for i, (name, pct) in enumerate(rows):
        sw = bar_w * pct / 100
        seg.append(f'<rect x="{bx:g}" y="{y + 58}" width="{max(sw, 2):g}" height="10" fill="{SPECTRUM[i]}"/>')
        bx += sw
        cx = x + 24 + (i % 2) * (bar_w / 2 + 12)
        cy = y + 108 + (i // 2) * 34
        out.append(f'<circle cx="{cx + 5:g}" cy="{cy - 5}" r="5" fill="{SPECTRUM[i]}"/>')
        out.append(text(cx + 18, cy, name, "lang"))
        out.append(text(cx + bar_w / 2 - 12, cy, "<1%" if pct < 1 else f"{pct:.0f}%", "pct", "end"))
    out.append(f'<g clip-path="url(#bar)"><g class="draw" style="animation-delay:700ms">{"".join(seg)}</g></g>')
    out.append(text(x + 24, y + bottom_h - 20, "por bytes de código, sem forks", "mono"))
    out.append("</g>")

    # --- atividade ---------------------------------------------------------------
    x, y, w = act_x, bottom_y, act_w
    panel(x, y, w, bottom_h, 540)
    out.append(text(x + 24, y + 38, "Atividade", "h"))
    out.append(text(x + w - 24, y + 38, f"{num(cal['totalContributions'])} contribuições em 12 meses", "mono", "end"))
    gx, gy, step, cell = x + 58, y + 80, 16, 13
    weeks = cal["weeks"][-int((w - 58 - 24 + 3) / step):]
    level = level_of(counts)
    alpha = [0.07, 0.24, 0.44, 0.66, 0.9]
    for label, row in (("seg", 1), ("qua", 3), ("sex", 5)):
        out.append(text(x + 24, gy + row * step + 10.5, label, "tiny"))
    for wi, week in enumerate(weeks):
        for d in week["contributionDays"]:
            day = date.fromisoformat(d["date"])
            row = (day.weekday() + 1) % 7  # o calendário do GitHub começa no domingo
            if day.day == 1:
                out.append(text(gx + wi * step, y + 70, MONTHS[day.month - 1], "tiny"))
            a = alpha[level(d["contributionCount"])]
            out.append(f'<rect x="{gx + wi * step}" y="{gy + row * step}" width="{cell}" height="{cell}" rx="3" fill="{INK}" fill-opacity="{a}" class="cell" style="animation-delay:{640 + wi * 14}ms"/>')
    out.append(text(x + 24, y + bottom_h - 20, f"atualizado em {today.day} {MONTHS[today.month - 1]} {today.year}", "mono"))
    lx = x + w - 24 - 30
    for i in range(4, -1, -1):
        lx -= cell + 3
        out.append(f'<rect x="{lx}" y="{y + bottom_h - 31}" width="{cell}" height="{cell}" rx="3" fill="{INK}" fill-opacity="{alpha[i]}"/>')
    out.append(text(x + w - 24, y + bottom_h - 20, "mais", "tiny", "end"))
    out.append(text(lx - 8, y + bottom_h - 20, "menos", "tiny", "end"))
    out.append("</g>")

    return H, out


def render(H, body):
    fonts = "".join(
        f"@font-face{{font-family:'{fam}';src:url(data:font/woff2;base64,{b64(ASSETS / 'fonts' / f)}) format('woff2');font-weight:100 900}}"
        for fam, f in (("Space Grotesk", "SpaceGrotesk.woff2"), ("Inter", "Inter.woff2"),
                       ("JetBrains Mono", "JetBrainsMono.woff2"))
    )
    display = "font-family:'Space Grotesk',sans-serif;font-weight:600"
    sans = "font-family:Inter,sans-serif"
    mono = "font-family:'JetBrains Mono',monospace"
    css = (
        fonts
        + f".name{{{display};font-size:56px;letter-spacing:-1.2px;fill:{INK}}}"
        + f".h{{{display};font-size:17px;fill:{INK}}}"
        + f".card{{{display};font-size:22px;letter-spacing:-.3px;fill:{INK}}}"
        + f".value{{{display};font-size:32px;letter-spacing:-.5px;fill:{INK}}}"
        + f".mark{{{display};font-size:28px;fill:{CREAM}}}"
        + f".railname{{{display};font-size:18px;fill:{CREAM}}}"
        + f".bio{{{sans};font-size:17px;fill:{INK}}}"
        + f".desc{{{sans};font-size:14px;fill:{INK2}}}"
        + f".label{{{sans};font-size:13px;fill:{INK2}}}"
        + f".lang{{{sans};font-size:14px;font-weight:500;fill:{INK}}}"
        + f".mono{{{mono};font-size:12px;fill:{INK2}}}"
        + f".chip{{{mono};font-size:12px;font-weight:500;fill:{INK}}}"
        + f".pct{{{mono};font-size:12.5px;fill:{INK2}}}"
        + f".tiny{{{mono};font-size:11px;fill:{INK2}}}"
        + f".raillink{{{mono};font-size:12.5px;fill:{CREAM};fill-opacity:.78}}"
        # Movimento com os tokens do Hub: lenta 320 ms, expo para o que entra, suave para o que vai e volta.
        + "@keyframes rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}"
        + "@keyframes draw{from{transform:scaleX(0)}to{transform:none}}"
        + "@keyframes fade{from{opacity:0}to{opacity:1}}"
        + "@keyframes drift{0%{transform:none}50%{transform:translate(-30px,20px) scale(1.06) rotate(.8deg)}"
        + "100%{transform:translate(24px,-16px) scale(1.04) rotate(-.6deg)}}"
        + ".in{animation:rise 320ms cubic-bezier(.16,1,.3,1) both}"
        + ".draw{transform-box:fill-box;transform-origin:left center;animation:draw 600ms cubic-bezier(.16,1,.3,1) both}"
        + ".cell{animation:fade 200ms cubic-bezier(.65,0,.35,1) both}"
        + f".drift{{transform-origin:{W / 2:g}px {H / 2:g}px;animation:drift 24s cubic-bezier(.65,0,.35,1) infinite alternate}}"
        + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    )
    stops = "".join(f'<stop offset="{i / 6:.3f}" stop-color="{c}"/>' for i, c in enumerate(SPECTRUM))
    box = f'x="-60" y="-60" width="{W + 120}" height="{H + 120:g}" preserveAspectRatio="none"'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H:g}" viewBox="0 0 {W} {H:g}" role="img" aria-label="{escape(NAME)}, perfil no GitHub">
<defs>
<style>{css}</style>
<image id="bg" {box} href="data:image/webp;base64,{b64(ASSETS / 'hub-background.webp')}"/>
<image id="frost" {box} href="data:image/webp;base64,{b64(ASSETS / 'hub-frost.webp')}"/>
<pattern id="grain" width="256" height="256" patternUnits="userSpaceOnUse"><image width="256" height="256" href="data:image/png;base64,{b64(ASSETS / 'hub-grain.png')}"/></pattern>
<clipPath id="frame"><rect width="{W}" height="{H:g}" rx="28"/></clipPath>
<linearGradient id="spectrum">{stops}</linearGradient>
<linearGradient id="rim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".95"/><stop offset=".45" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity=".8"/></linearGradient>
</defs>
<g clip-path="url(#frame)">
<use href="#bg" class="drift"/>
<rect width="{W}" height="{H:g}" fill="url(#grain)" opacity=".5" style="mix-blend-mode:overlay"/>
{chr(10).join(body)}
</g>
</svg>
"""


def selfcheck():
    assert current_streak([0, 1, 2, 0]) == 2
    assert current_streak([1, 0, 3]) == 1
    assert current_streak([]) == 0
    lv = level_of([0, 1, 2, 3, 4, 10])
    assert lv(0) == 0 and lv(1) == 1 and lv(10) == 4
    assert num(1492) == "1.492"


if __name__ == "__main__":
    selfcheck()
    user = fetch(os.environ["GITHUB_TOKEN"])
    today = datetime.now(timezone(timedelta(hours=-3))).date()  # Salvador, sem horário de verão
    OUT.write_text(render(*build(user, today)), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size // 1024} KB")
