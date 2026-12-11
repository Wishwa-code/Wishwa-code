"""Keep only the 3D city from github-profile-3d-contrib's image and add the
languages I code in: a stacked bar (top right) and a list with each
language's logo (bottom left).

Languages = every repo I pushed to in the last 12 months, each repo counted
once and split by its GitHub language sizes. Build files and code that tools
generate (Flutter's iOS/Android/desktop runners) are left out, and Blade
templates count as PHP. Logos are the devicon files in the repo root,
embedded in the image because GitHub doesn't load files an SVG points to.

Usage: GITHUB_TOKEN=... python3 trim_3d.py <username> <svg path>
With a token that can read private repos, they are counted too.
"""
import collections
import datetime as dt
import base64
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

QUERY = """query($login: String!, $cursor: String) { user(login: $login) {
  repositories(first: 100, after: $cursor, isFork: false,
               ownerAffiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER],
               orderBy: {field: PUSHED_AT, direction: DESC}) {
    pageInfo { hasNextPage endCursor }
    nodes { pushedAt languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
      edges { size node { name color } } } }
  } } }"""

SKIP = {
    "SCSS", "Sass", "Less", "Makefile", "Dockerfile", "Procfile", "Batchfile",
    "Shell", "PowerShell", "Jupyter Notebook", "Cython", "C", "C++", "CMake", "Swift", "Kotlin",
    "Objective-C", "Mako", "Jinja", "Smarty", "Twig", "Handlebars", "EJS", "Vim Script",
    "Vim Snippet", "Lua", "Nix", "HCL", "Roff", "TeX",
}
MERGE = {"Blade": "PHP"}
TOP = 10
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
LOGOS = {
    "TypeScript": "typescript-original.svg", "JavaScript": "javascript-original.svg",
    "Dart": "dart-original.svg", "PHP": "php-original.svg", "Go": "go-original.svg",
    "Python": "python-original.svg", "Vue": "vuejs-original.svg", "HTML": "html5-original.svg",
    "CSS": "css3-original.svg", "Rust": "rust-original.svg", "Java": "java-original.svg",
    "Kotlin": "kotlin-original.svg", "C": "c-original.svg", "R": "r-original.svg",
}


def gql(token, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]["repositories"]


def languages(login, token):
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=365)).isoformat()
    share, colour, repos, cursor = collections.Counter(), {}, 0, None
    while True:
        page = gql(token, {"login": login, "cursor": cursor})
        for repo in page["nodes"]:
            if repo["pushedAt"] < since:
                page["pageInfo"]["hasNextPage"] = False
                break
            sizes = collections.Counter()
            for e in repo["languages"]["edges"]:
                name = MERGE.get(e["node"]["name"], e["node"]["name"])
                if name in SKIP:
                    continue
                sizes[name] += e["size"]
                colour.setdefault(name, e["node"]["color"] or "#8b949e")
            total = sum(sizes.values())
            if not total:
                continue
            repos += 1
            for name, size in sizes.items():
                share[name] += size / total
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    whole = sum(share.values()) or 1
    top = [(n, 100 * v / whole, colour[n]) for n, v in share.most_common(TOP) if 100 * v / whole >= 0.5]
    other = 100 - sum(p for _, p, _ in top)
    if other >= 0.5:
        top.append(("Other", other, "#8b949e"))
    return top, repos


def el(parent, tag, **attrs):
    return ET.SubElement(parent, f"{{{SVG_NS}}}{tag}", {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def text(parent, x, y, s, cls, size, weight="400", anchor="start"):
    t = el(parent, "text", x=x, y=y, font_size=f"{size}px", font_weight=weight, text_anchor=anchor)
    t.set("class", cls)
    t.text = s
    return t


def logo(parent, name, colour, x, y, size):
    path = os.path.join(ROOT, LOGOS.get(name, "-"))
    if os.path.exists(path):
        data = base64.b64encode(open(path, "rb").read()).decode()
        el(parent, "image", x=x, y=y, width=size, height=size, href=f"data:image/svg+xml;base64,{data}")
    elif name == "Liquid":  # no devicon logo: a drop in Liquid's colour
        s = size / 36
        el(parent, "path", fill=colour, transform=f"translate({x} {y}) scale({s:.3f})",
           d="M18 2C18 2 6 16 6 23a12 12 0 0 0 24 0C30 16 18 2 18 2z")
    else:
        el(parent, "circle", cx=x + size / 2, cy=y + size / 2, r=size / 3, fill=colour)


def rewrite(svg_path, langs):
    tree = ET.parse(svg_path)
    root = tree.getroot()
    groups = [c for c in root if c.tag == f"{{{SVG_NS}}}g"]
    for g in groups[1:]:  # first <g> is the city; the rest are radar, pie and footer
        root.remove(g)

    # top right: heading and one stacked bar
    top = el(root, "g")
    text(top, 1240, 110, "What I code in", "fill-fg", 44, "700", "end")
    text(top, 1240, 146, "last 12 months", "fill-weak", 20, "400", "end")
    x, width, y = 1240 - 520, 520, 176
    clip = el(top, "clipPath", id="lang-bar")
    el(clip, "rect", x=x, y=y, width=width, height=18, rx=9)
    bar = el(top, "g", clip_path="url(#lang-bar)")
    for _, pct, colour in langs:
        w = width * pct / 100
        el(bar, "rect", x=f"{x:.1f}", y=y, width=f"{w + 0.5:.1f}", height=18, fill=colour)
        x += w

    # bottom left: the list, two columns, logo + name + share
    low = el(root, "g")
    per_col = (len(langs) + 1) // 2
    for i, (name, pct, colour) in enumerate(langs):
        x, y = 60 + 320 * (i // per_col), 640 + 48 * (i % per_col)
        logo(low, name, colour, x, y - 29, 36)
        text(low, x + 50, y, name, "fill-fg", 26, "600")
        text(low, x + 280, y, f"{pct:.0f}%" if pct >= 1 else "<1%", "fill-strong", 26, "700", "end")

    root.set("height", "940")
    root.set("viewBox", "0 0 1280 940")
    for r in root:
        if r.tag == f"{{{SVG_NS}}}rect" and r.get("class") == "fill-bg":
            r.set("height", "940")
    tree.write(svg_path, encoding="utf-8", xml_declaration=False)


if __name__ == "__main__":
    login, path = sys.argv[1], sys.argv[2]
    langs, repos = languages(login, os.environ["GITHUB_TOKEN"])
    print(json.dumps({"repos": repos, "languages": [(n, round(p, 1)) for n, p, _ in langs]}))
    rewrite(path, langs)
