"""Refreshes the "Recently shipped" list in README.md from my latest public commits.

Also keeps a copy in data/recent.json.

Run by .github/workflows/refresh-profile.yml. Locally: GITHUB_TOKEN=... python scripts/update_readme.py
"""
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

USER = "ahmedrezaDe"
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
RECENT = ROOT / "data" / "recent.json"
START, END = "<!-- recently-shipped:start -->", "<!-- recently-shipped:end -->"
MAX_ITEMS = 5
SKIP_REPOS = {USER}  # the profile repo itself
SKIP_MESSAGES = re.compile(r"^(merge|wip|bump|chore|snapshot|refresh profile|update readme\.md$|initial commit$)", re.I)
BOT = re.compile(r"bot\b|\[bot\]|github-actions", re.I)


def api(path):
    req = urllib.request.Request(f"https://api.github.com{path}", headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USER}-profile-readme",
        **({"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"} if os.environ.get("GITHUB_TOKEN") else {}),
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def latest_commits():
    repos = api(f"/users/{USER}/repos?type=owner&sort=pushed&per_page=30")
    items = []
    for repo in repos:
        if repo["private"] or repo["fork"] or repo["archived"] or repo["name"] in SKIP_REPOS:
            continue
        try:
            commits = api(f"/repos/{USER}/{repo['name']}/commits?per_page=50")
        except urllib.error.HTTPError as e:
            # 409 = the repo has no commits yet; skip it (and any other repo GitHub refuses) instead of failing
            print(f"skipping {repo['name']}: HTTP {e.code}")
            continue
        for c in commits:
            title = c["commit"]["message"].splitlines()[0].strip()
            who = f'{c["commit"]["author"]["name"]} {(c.get("author") or {}).get("login", "")}'
            if BOT.search(who) or SKIP_MESSAGES.match(title) or "[skip ci]" in title:
                continue
            items.append({
                "repo": repo["name"],
                "title": title,
                "url": c["html_url"],
                "date": c["commit"]["committer"]["date"],
            })
            break  # one entry per repo keeps the list varied
    items.sort(key=lambda i: i["date"], reverse=True)
    return items[:MAX_ITEMS]


def render(items):
    """One line per item: the commit title as a link, with repo and date as fine print."""
    lines = []
    for i in items:
        day = datetime.fromisoformat(i["date"].replace("Z", "+00:00")).strftime("%d %b %Y")
        title = i["title"].replace("|", "/").replace("[", "(").replace("]", ")").replace("<", "(").replace(">", ")")
        if len(title) > 70:
            title = title[:67].rstrip() + "..."
        lines.append(f"- [{title}]({i['url']})<br><sub>{i['repo']} · {day}</sub>")
    return "\n".join(lines)


def main():
    items = latest_commits()
    RECENT.write_text(json.dumps(items, indent=1, ensure_ascii=False) + "\n")
    text = README.read_text()
    block = f"{START}\n{render(items)}\n{END}"
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
    if new != text:
        README.write_text(new)
        print("README updated")
    else:
        print("no change")


if __name__ == "__main__":
    main()
