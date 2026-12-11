"""Keep only the 3D city from github-profile-3d-contrib's image and replace
the radar chart, language pie and stars/forks line with numbers that matter
to a client or collaborator: consistency, streaks, busiest day, time zone.

Usage: GITHUB_TOKEN=... python3 trim_3d.py <username> <svg path>
"""
import datetime as dt
import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
} } }"""


def fetch_days(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [(dt.date.fromisoformat(d["date"]), d["contributionCount"])
            for w in cal["weeks"] for d in w["contributionDays"]]
    return cal["totalContributions"], days


def summarise(total, days):
    active = sum(1 for _, c in days if c > 0)
    longest = run = 0
    for _, c in days:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    current = 0
    tail = days[:-1] if days and days[-1][1] == 0 else days  # today may not have started
    for _, c in reversed(tail):
        if c == 0:
            break
        current += 1
    busiest_day, busiest = max(days, key=lambda d: d[1])
    by_weekday = [0] * 7
    for d, c in days:
        by_weekday[d.weekday()] += c
    weekday = dt.date(2024, 1, 1 + by_weekday.index(max(by_weekday))).strftime("%A")  # 2024-01-01 is a Monday
    return {
        "total": total, "active": active, "span": len(days), "longest": longest,
        "current": current, "busiest_day": busiest_day, "busiest": busiest,
        "weekday": weekday, "first": days[0][0], "last": days[-1][0],
    }


def text(parent, x, y, s, cls, size, weight="400", anchor="start"):
    t = ET.SubElement(parent, f"{{{SVG_NS}}}text", {
        "x": str(x), "y": str(y), "class": cls, "font-size": f"{size}px",
        "font-weight": weight, "text-anchor": anchor})
    t.text = s
    return t


def rewrite(svg_path, s):
    tree = ET.parse(svg_path)
    root = tree.getroot()
    groups = [c for c in root if c.tag == f"{{{SVG_NS}}}g"]
    for g in groups[1:]:  # first <g> is the city; the rest are radar, pie and footer
        root.remove(g)

    fmt = lambda d: d.strftime("%b %-d, %Y")
    # top right: the headline
    top = ET.SubElement(root, f"{{{SVG_NS}}}g")
    text(top, 1240, 120, f"{s['total']:,}", "fill-strong", 88, "700", "end")
    text(top, 1240, 162, "contributions in the last 12 months", "fill-fg", 26, "500", "end")
    text(top, 1240, 196, f"{fmt(s['first'])} – {fmt(s['last'])}", "fill-weak", 18, "400", "end")
    text(top, 1240, 250, "Sri Lanka · UTC+5:30 · open to collaborate", "fill-fg", 20, "500", "end")

    # bottom left: consistency
    low = ET.SubElement(root, f"{{{SVG_NS}}}g")
    rows = [
        (f"{s['active']} of {s['span']} days", "active days"),
        (f"{s['longest']} days", "longest streak"),
        (f"{s['current']} days", "current streak"),
        (f"{s['busiest']} on {s['busiest_day'].strftime('%b %-d')}", "busiest day"),
        (f"{s['weekday']}s", "most active weekday"),
    ]
    y = 610
    for value, label in rows:
        text(low, 60, y, value, "fill-strong", 30, "700")
        text(low, 60, y + 26, label, "fill-weak", 20)
        y += 64 if label != "most active weekday" else 0

    # crop the empty strip under the last row
    root.set("height", "940")
    root.set("viewBox", "0 0 1280 940")
    for r in root:
        if r.tag == f"{{{SVG_NS}}}rect" and r.get("class") == "fill-bg":
            r.set("height", "940")
    tree.write(svg_path, encoding="utf-8", xml_declaration=False)


if __name__ == "__main__":
    login, path = sys.argv[1], sys.argv[2]
    total, days = fetch_days(login, os.environ["GITHUB_TOKEN"])
    s = summarise(total, days)
    print(json.dumps({k: str(v) for k, v in s.items()}))
    rewrite(path, s)
