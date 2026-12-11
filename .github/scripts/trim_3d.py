"""Keep only the 3D city from github-profile-3d-contrib's image and add the
languages I code in: a stacked bar (top right) and a list (bottom left).

Languages = every repo I pushed to in the last 12 months, each repo counted
once and split by its GitHub language sizes. Markup, build files and code
that tools generate (Flutter's iOS/Android/desktop runners) are left out,
and Blade templates count as PHP.

Usage: GITHUB_TOKEN=... python3 trim_3d.py <username> <svg path>
With a token that can read private repos, they are counted too.
"""
import collections
import datetime as dt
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
    "HTML", "CSS", "SCSS", "Sass", "Less", "Makefile", "Dockerfile", "Procfile", "Batchfile",
    "Shell", "PowerShell", "Jupyter Notebook", "Cython", "C", "C++", "CMake", "Swift", "Kotlin",
    "Objective-C", "Mako", "Jinja", "Smarty", "Twig", "Handlebars", "EJS", "Vim Script",
    "Vim Snippet", "Lua", "Nix", "HCL", "Roff", "TeX",
}
MERGE = {"Blade": "PHP"}
TOP = 6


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
    top = [(n, 100 * v / whole, colour[n]) for n, v in share.most_common(TOP)]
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

    # bottom left: the list
    low = el(root, "g")
    y = 600
    for name, pct, colour in langs:
        el(low, "circle", cx=72, cy=y - 10, r=11, fill=colour)
        text(low, 96, y, name, "fill-fg", 28, "600")
        text(low, 380, y, f"{pct:.0f}%", "fill-strong", 28, "700", "end")
        y += 46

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
