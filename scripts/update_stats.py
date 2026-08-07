#!/usr/bin/env python3
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

USERNAME = os.environ.get("PROFILE_USERNAME", "DigoDuck")
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = Path("assets/stats.svg")

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "profile-readme-stats"
}

def api(url, extra_headers=None):
    headers = dict(HEADERS)
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)

def list_owned_public_repos():
    repos = []
    page = 1
    while True:
        url = (
            f"https://api.github.com/users/{urllib.parse.quote(USERNAME)}/repos"
            f"?type=owner&sort=updated&per_page=100&page={page}"
        )
        batch = api(url)
        repos.extend([r for r in batch if not r.get("fork", False)])
        if len(batch) < 100:
            break
        page += 1
    return repos

profile = api(f"https://api.github.com/users/{urllib.parse.quote(USERNAME)}")
repos = list_owned_public_repos()

public_repos = profile.get("public_repos", len(repos))
stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
forks = sum(int(r.get("forks_count", 0)) for r in repos)

created_at = datetime.fromisoformat(profile["created_at"].replace("Z", "+00:00"))
days = (datetime.now(timezone.utc) - created_at).days

# Search API returns total_count without needing to download all commits.
# This is the number of public/searchable commits attributed to the username.
q = urllib.parse.quote(f"author:{USERNAME}")
commit_data = api(
    f"https://api.github.com/search/commits?q={q}&per_page=1",
    {"Accept": "application/vnd.github+json"}
)
commits = int(commit_data.get("total_count", 0))

values = {
    "commits": f"{commits:,}".replace(",", "."),
    "repos": str(public_repos),
    "stars": f"{stars:,}".replace(",", "."),
    "forks": f"{forks:,}".replace(",", "."),
    "days": f"{days:,}".replace(",", "."),
}

svg = OUT.read_text(encoding="utf-8")
for key, value in values.items():
    svg = re.sub(
        rf'(<text id="{key}"[^>]*>).*?(</text>)',
        rf'\g<1>{value}\g<2>',
        svg,
        count=1,
    )
OUT.write_text(svg, encoding="utf-8")
print(json.dumps(values, ensure_ascii=False))
