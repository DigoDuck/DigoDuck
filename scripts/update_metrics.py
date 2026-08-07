#!/usr/bin/env python3
import base64
import io
import json
import os
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

USERNAME = os.environ.get("PROFILE_USERNAME", "DigoDuck")
TOKEN = os.environ["GITHUB_TOKEN"]

OUT = Path("assets/metrics.svg")
TEMPLATE = Path("assets/metrics-template.png")

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "profile-readme-metrics",
}

LANG_COLORS = {
    "Python": "#2F81F7",
    "TypeScript": "#238BEB",
    "JavaScript": "#FFD036",
    "Java": "#FF4038",
    "HTML": "#E34C26",
    "CSS": "#663399",
    "C": "#7D8590",
    "C++": "#F34B7D",
    "C#": "#178600",
    "Go": "#00ADD8",
    "Ruby": "#701516",
    "Shell": "#89E051",
    "PHP": "#4F5D95",
    "Rust": "#DEA584",
}
FALLBACK_COLORS = ["#2F81F7", "#238BEB", "#FFD036", "#FF4038"]

MONTHS = ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"]

def request_json(url, *, method="GET", payload=None, extra_headers=None):
    headers = dict(HEADERS)
    if extra_headers:
        headers.update(extra_headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, headers=headers, data=data, method=method)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)

def list_owned_repositories():
    repos = []
    page = 1
    while True:
        url = (
            f"https://api.github.com/users/{urllib.parse.quote(USERNAME)}/repos"
            f"?type=owner&sort=updated&per_page=100&page={page}"
        )
        batch = request_json(url)
        repos.extend(r for r in batch if not r.get("fork", False))
        if len(batch) < 100:
            return repos
        page += 1

def aggregate_languages(repos):
    totals = defaultdict(int)
    for repo in repos:
        url = repo.get("languages_url")
        if not url:
            continue
        try:
            values = request_json(url)
        except Exception as exc:
            print(f"[warn] languages {repo.get('full_name')}: {exc}")
            continue
        for language, size in values.items():
            totals[language] += int(size)
    return totals

def language_rows(totals):
    total = sum(totals.values())
    if total <= 0:
        return [("Sem dados", 100.0, "#7D8590")]

    ordered = sorted(totals.items(), key=lambda item: item[1], reverse=True)
    primary = ordered[:4]
    remaining = sum(value for _, value in ordered[4:])

    rows = []
    for index, (name, value) in enumerate(primary):
        pct = value / total * 100
        rows.append((
            name,
            pct,
            LANG_COLORS.get(name, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])
        ))

    if remaining:
        rows.append(("Outros", remaining / total * 100, "#79C842"))

    return rows[:5]

def contribution_weeks():
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=285)

    query = """
    query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login) {
        contributionsCollection(from:$from, to:$to) {
          contributionCalendar {
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """

    result = request_json(
        "https://api.github.com/graphql",
        method="POST",
        payload={
            "query": query,
            "variables": {
                "login": USERNAME,
                "from": start.isoformat(),
                "to": now.isoformat(),
            },
        },
    )

    if result.get("errors"):
        raise RuntimeError(result["errors"])

    weeks = (
        result["data"]["user"]["contributionsCollection"]
        ["contributionCalendar"]["weeks"]
    )
    return weeks[-40:]

def heat_color(count):
    if count <= 0:
        return "#14261D"
    if count == 1:
        return "#204B28"
    if count <= 3:
        return "#347831"
    if count <= 6:
        return "#58AC39"
    return "#83D64A"

def embedded_template():
    image = Image.open(TEMPLATE).convert("RGB")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return base64.b64encode(buffer.getvalue()).decode("ascii")

repos = list_owned_repositories()
rows = language_rows(aggregate_languages(repos))
weeks = contribution_weeks()
template_b64 = embedded_template()

svg = [f"""<svg width="1496" height="206" viewBox="0 0 1496 206"
xmlns="http://www.w3.org/2000/svg"
xmlns:xlink="http://www.w3.org/1999/xlink">
<style>
.body{{font-family:Arial,Helvetica,sans-serif;font-size:16px;fill:#F5F7FA}}
.percent{{font-family:Arial,Helvetica,sans-serif;font-size:16px;font-weight:700;fill:#F5F7FA}}
.month{{font-family:Arial,Helvetica,sans-serif;font-size:15px;fill:#F5F7FA}}
.muted{{font-family:Arial,Helvetica,sans-serif;font-size:13px;fill:#F5F7FA}}
.weekday{{font-family:Arial,Helvetica,sans-serif;font-size:14px;fill:#F5F7FA}}
</style>
<image width="1496" height="206"
 href="data:image/png;base64,{template_b64}"
 xlink:href="data:image/png;base64,{template_b64}" />
"""]

row_y = [65, 91, 117, 143, 169]
bar_x = 207
bar_w = 329

for index, (name, pct, color) in enumerate(rows):
    y = row_y[index]
    filled = max(6, round(bar_w * pct / 100))
    svg.extend([
        f'<circle cx="40" cy="{y-5}" r="7" fill="{color}"/>',
        f'<text x="57" y="{y}" class="body">{escape(name)}</text>',
        f'<rect x="{bar_x}" y="{y-12}" width="{bar_w}" height="13" rx="5" fill="#111E2D"/>',
        f'<rect x="{bar_x}" y="{y-12}" width="{filled}" height="13" rx="5" fill="{color}"/>',
        f'<text x="585" y="{y}" text-anchor="end" class="percent">{pct:.0f}%</text>',
    ])

# Weekday labels.
svg.extend([
    '<text x="666" y="91" class="weekday">Seg</text>',
    '<text x="666" y="123" class="weekday">Qua</text>',
    '<text x="666" y="155" class="weekday">Sex</text>',
])

# Heatmap.
start_x = 703
start_y = 69
cell = 14
gap_x = 4
gap_y = 4

last_month = None
for wi, week in enumerate(weeks):
    days = week.get("contributionDays", [])

    # Label month at the first week where it changes.
    if days:
        first = datetime.strptime(days[0]["date"], "%Y-%m-%d")
        if first.month != last_month:
            label_x = start_x + wi * (cell + gap_x)
            svg.append(
                f'<text x="{label_x}" y="56" text-anchor="middle" class="month">'
                f'{MONTHS[first.month - 1]}</text>'
            )
            last_month = first.month

    for day in days:
        dt = datetime.strptime(day["date"], "%Y-%m-%d")
        dow = dt.weekday()  # Seg=0 ... Dom=6
        x = start_x + wi * (cell + gap_x)
        y = start_y + dow * (cell + gap_y)
        color = heat_color(int(day.get("contributionCount", 0)))
        svg.append(
            f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" '
            f'rx="1.5" fill="{color}"/>'
        )

svg.extend([
    '<text x="997" y="191" class="muted">Menos</text>',
    '<rect x="1048" y="180" width="13" height="13" rx="1.5" fill="#14261D"/>',
    '<rect x="1066" y="180" width="13" height="13" rx="1.5" fill="#204B28"/>',
    '<rect x="1084" y="180" width="13" height="13" rx="1.5" fill="#347831"/>',
    '<rect x="1102" y="180" width="13" height="13" rx="1.5" fill="#58AC39"/>',
    '<rect x="1120" y="180" width="13" height="13" rx="1.5" fill="#83D64A"/>',
    '<text x="1151" y="191" class="muted">Mais</text>',
    '</svg>',
])

OUT.write_text("\\n".join(svg), encoding="utf-8")

print(json.dumps({
    "repositories_considered": len(repos),
    "languages": [
        {"name": name, "percent": round(pct, 1)}
        for name, pct, _ in rows
    ],
    "weeks": len(weeks),
}, ensure_ascii=False))
