import json
import os
import sys
import urllib.request
from pathlib import Path

BG, FG, MUTED, BLUE = "#0d0e10", "#f4f3f0", "#a1a1a6", "#0b63f6"
X0, Y0, STEP, CELL = 48, 92, 17, 13
GLYPHS = json.loads(Path(__file__).with_name("glyphs.json").read_text(encoding="utf-8"))

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays { weekday contributionCount } } }
} } }"""


def fetch(login, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(f"GitHub respondió con error: {body['errors']}")
    calendar = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [
        [(day["weekday"], day["contributionCount"]) for day in week["contributionDays"]]
        for week in calendar["weeks"]
    ]
    return calendar["totalContributions"], weeks


def text(value, x, y, size, weight, fill, spacing=0.0, anchor="start"):
    font, scale = GLYPHS[weight], size / 1000
    width = sum(font[c][0] * scale + spacing for c in value) - spacing
    cursor = x - (width if anchor == "end" else 0)
    out = []
    for char in value:
        advance, path = font[char]
        if path:
            out.append(f'<path transform="translate({cursor:.2f} {y}) scale({scale} -{scale})" d="{path}"/>')
        cursor += advance * scale + spacing
    return f'<g fill="{fill}">{"".join(out)}</g>'


def route(weeks):
    centers, last = [], 3.0
    for week in weeks:
        weight = sum(min(count, 12) for _, count in week)
        if weight:
            last = sum(day * min(count, 12) for day, count in week) / weight
        centers.append(last)
    points = []
    for i in range(len(centers)):
        near = centers[max(0, i - 1) : i + 2]
        day = max(0.3, min(5.7, 3 + (sum(near) / len(near) - 3) * 1.9))
        points.append((X0 + i * STEP + CELL / 2, Y0 + day * STEP + CELL / 2))
    return points


def curve(points):
    d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for i in range(len(points) - 1):
        a, b = points[max(i - 1, 0)], points[i]
        c, e = points[i + 1], points[min(i + 2, len(points) - 1)]
        d += (
            f"C{b[0] + (c[0] - a[0]) / 6:.1f} {b[1] + (c[1] - a[1]) / 6:.1f}"
            f" {c[0] - (e[0] - b[0]) / 6:.1f} {c[1] - (e[1] - b[1]) / 6:.1f}"
            f" {c[0]:.1f} {c[1]:.1f}"
        )
    return d


def opacity(count):
    return 0.09 if count == 0 else 0.24 if count < 4 else 0.38 if count < 9 else 0.55 if count < 16 else 0.75


def render(total, weeks):
    points = route(weeks)
    d, (end_x, end_y) = curve(points), points[-1]
    right = X0 + (len(weeks) - 1) * STEP + CELL
    cells = "".join(
        f'<rect x="{X0 + i * STEP}" y="{Y0 + day * STEP}" width="{CELL}" height="{CELL}" rx="3" opacity="{opacity(count)}"/>'
        for i, week in enumerate(weeks)
        for day, count in week
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 268" role="img">'
        f"<title>{total:,} contributions in the last year, drawn as a race track</title>"
        f'<rect width="1000" height="268" rx="20" fill="{BG}"/>'
        + text("A year of commits, as a track.", X0, 54, 26, "600", FG, -0.8)
        + text(f"{total:,} contributions", right, 54, 16, "400", MUTED, anchor="end")
        + f'<g fill="{FG}">{cells}</g>'
        f'<path d="{d}" fill="none" stroke="{BG}" stroke-width="10"/>'
        f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="8" fill="{BLUE}" stroke="{BG}" stroke-width="3"/>'
        + text("Race my commits on git.gp", X0, 244, 16, "500", FG)
        + "</svg>"
    )


if __name__ == "__main__":
    total, weeks = fetch(sys.argv[1], os.environ["GITHUB_TOKEN"])
    Path("dist").mkdir(exist_ok=True)
    Path("dist/track.svg").write_text(render(total, weeks), encoding="utf-8")
    print(f"dist/track.svg: {total} contribuciones, {len(weeks)} semanas")
