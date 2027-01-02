#!/usr/bin/env python3
"""Auto-generate profile cards from public GitHub repos.

New/updated public repo -> new card in README + assets/<repo>.svg +
card-fan.svg + projects.generated.json. Curated titles/descriptions/colors
live in projects.json; unknown public repos get auto title/description/color.
Run by .github/workflows/update-cards.yml daily, or manually:
    python3 scripts/generate_cards.py [--offline]
Pages ring (sumchenn-dev.github.io) also fetches the GitHub API live, so a
new public repo appears there immediately; README catches up on next run.
"""
import hashlib, html, json, os, re, sys, textwrap, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PALETTE = ["#0e7c66", "#2563eb", "#7c3aed", "#ea580c", "#f59e0b",
           "#db2777", "#0891b2", "#65a30d", "#9333ea", "#dc2626"]

def fetch_repos(owner):
    url = f"https://api.github.com/users/{owner}/repos?per_page=100&type=owner&sort=updated"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                "User-Agent": "profile-card-generator"})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def title_of(name):
    return re.sub(r"[-_]+", " ", re.sub(r"-public$", "", name)).strip().title()

def wrap(s, width, lines=2):
    out = textwrap.wrap(s or "", width)[:lines]
    if out and len(" ".join(out)) < len(s or ""):
        out[-1] = out[-1].rstrip(".") + "…"
    return out or [""]

def card_svg(p):
    lines = wrap(p["short"], 26)
    tspans = "".join(f'<text x="24" y="{92+i*24}" font-family="Segoe UI,Arial" font-size="17" fill="#dbeafe">{html.escape(t)}</text>' for i, t in enumerate(lines))
    title = p["title"] if len(p["title"]) <= 24 else p["title"][:23] + "…"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="300" height="190" viewBox="0 0 300 190">'
            f'<rect width="300" height="190" rx="18" fill="#0f172a"/>'
            f'<rect width="300" height="10" rx="5" fill="{p["color"]}"/>'
            f'<circle cx="258" cy="42" r="18" fill="{p["color"]}" opacity=".85"/>'
            f'<text x="24" y="52" font-family="Segoe UI,Arial" font-size="23" font-weight="700" fill="#f8fafc">{html.escape(title)}</text>'
            f'{tspans}<text x="24" y="168" font-family="Segoe UI,Arial" font-size="14" fill="#93c5fd">View project →</text></svg>\n')

def fan_svg(projects):
    n = len(projects)
    spread = min(16, 120 // max(n, 1))
    cards = []
    for i, p in enumerate(projects):
        angle = (i - (n - 1) / 2) * spread
        lines = wrap(p["short"], 22)
        tspans = "".join(f'<text x="110" y="{182+j*22}" text-anchor="middle" font-family="Segoe UI,Arial" font-size="14" fill="#cbd5e1">{html.escape(t)}</text>' for j, t in enumerate(lines))
        title = p["title"] if len(p["title"]) <= 20 else p["title"][:19] + "…"
        cards.append(f'<g transform="translate(600 520) rotate({angle:.1f}) translate(-110 -430)">'
                     f'<rect width="220" height="300" rx="18" fill="#0f172a" stroke="{p["color"]}" stroke-width="3"/>'
                     f'<rect width="220" height="12" rx="6" fill="{p["color"]}"/>'
                     f'<circle cx="110" cy="78" r="30" fill="{p["color"]}"/>'
                     f'<text x="110" y="150" text-anchor="middle" font-family="Segoe UI,Arial" font-size="19" font-weight="700" fill="#f8fafc">{html.escape(title)}</text>{tspans}</g>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="420" viewBox="0 0 1200 420">'
            '<rect width="1200" height="420" rx="24" fill="#020617"/>'
            '<text x="600" y="58" text-anchor="middle" font-family="Segoe UI,Arial" font-size="34" font-weight="800" fill="#f8fafc">Sumant Chennupati</text>'
            '<text x="600" y="90" text-anchor="middle" font-family="Segoe UI,Arial" font-size="17" fill="#94a3b8">Electrical engineering · hardware · local-first tools · pick a card</text>'
            + "".join(cards) + "</svg>\n")

def main():
    cfg = json.loads((ROOT / "projects.json").read_text())
    owner, curated, exclude = cfg["owner"], cfg.get("curated", {}), set(cfg.get("exclude", []))
    if "--offline" in sys.argv:
        repos = [{"name": k, "description": v["description"], "html_url": f"https://github.com/{owner}/{k}",
                  "private": False, "fork": False, "archived": False} for k, v in curated.items()]
    else:
        repos = fetch_repos(owner)
    projects = []
    for r in repos:
        name = r["name"]
        if name in exclude or r.get("private") or r.get("fork") or r.get("archived"):
            continue
        c = curated.get(name, {})
        desc = c.get("description") or r.get("description") or "Public project by Sumant Chennupati."
        projects.append({
            "repo": name, "title": c.get("title") or title_of(name),
            "color": c.get("color") or PALETTE[int(hashlib.md5(name.encode()).hexdigest(), 16) % len(PALETTE)],
            "short": c.get("short") or desc, "description": desc,
            "url": r.get("html_url") or f"https://github.com/{owner}/{name}",
            "order": c.get("order", 100), "updated_at": r.get("updated_at", "")})
    projects.sort(key=lambda p: (p["order"], p["repo"]))
    assets = ROOT / "assets"; assets.mkdir(exist_ok=True)
    for p in projects:
        (assets / f'{p["repo"]}.svg').write_text(card_svg(p))
    (assets / "card-fan.svg").write_text(fan_svg(projects))
    (ROOT / "projects.generated.json").write_text(json.dumps(projects, indent=2) + "\n")

    width = max(12, int(96 / max(len(projects), 1)))
    cards = "\n".join(f'<a href="{p["url"]}"><img src="assets/{p["repo"]}.svg" alt="{html.escape(p["title"])}" width="{width}%"></a>' for p in projects)
    listing = "\n".join(f'- **[{p["title"]}]({p["url"]})** — {p["description"]}' for p in projects)
    block = (f'<!-- AUTO-CARDS:START -->\n<p align="center"><img src="assets/card-fan.svg" alt="Fanned project cards" width="100%"></p>\n\n'
             f'<p align="center">\n{cards}\n</p>\n\n## Projects\n{listing}\n<!-- AUTO-CARDS:END -->')
    readme = ROOT / "README.md"; text = readme.read_text()
    if "<!-- AUTO-CARDS:START -->" in text:
        text = re.sub(r"<!-- AUTO-CARDS:START -->.*?<!-- AUTO-CARDS:END -->", block, text, flags=re.S)
    else:
        text = text.replace("## Interests", block + "\n\n## Interests")
    readme.write_text(text)
    print(f"{len(projects)} cards: " + ", ".join(p['repo'] for p in projects))

if __name__ == "__main__":
    main()
