#!/usr/bin/env python3
"""Generate self-hosted GitHub profile stat SVGs (Python 3.11, standard library only).

Usage:
    GH_TOKEN=<token> GH_USER=agniv-dutta python tools/profile_stats.py

Optional: GH_API overrides https://api.github.com for local testing.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

GH_TOKEN = os.environ.get("GH_TOKEN", "")
GH_USER = os.environ.get("GH_USER", "agniv-dutta")
API = os.environ.get("GH_API", "https://api.github.com").rstrip("/")
ASSETS = Path(__file__).resolve().parent.parent / "assets"

# Markup, styling and config files are not programming languages and distort
# the distribution for an AI/ML profile; notebooks embed large outputs.
EXCLUDE_LANGUAGES = ["Jupyter Notebook", "HTML", "CSS", "SCSS", "Dockerfile", "Shell", "Makefile"]

MIN_LANGUAGE_PCT = 1.0  # hide sub-1% noise (e.g. HCL, PowerShell, PLpgSQL)
MAX_LANGUAGES = 6

SANS = "Segoe UI, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
PALETTE = ["#FF4470", "#F6F0DE", "#8FA24B", "#2E9BFF", "#C4501F", "#A48BFF"]
INDIGO = "#4B2FE0"
NAVY = "#14162B"
CREAM = "#F6F0DE"
CORAL = "#FF4470"

MAX_ATTEMPTS = 3  # initial request + 2 retries


class ApiError(Exception):
    pass


def request_json(url: str, payload: dict | None = None) -> dict | list:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "agniv-dutta-profile-stats/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if GH_TOKEN:
        headers["Authorization"] = f"Bearer {GH_TOKEN}"
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")

    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method="POST" if body else "GET")
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            last_error = exc
            remaining = exc.headers.get("X-RateLimit-Remaining")
            if exc.code in (403, 429) and (remaining == "0" or exc.headers.get("Retry-After")):
                print(f"warning: API rate limit on {url} (attempt {attempt}/{MAX_ATTEMPTS})", file=sys.stderr)
            elif exc.code in (401, 403, 404, 422):
                raise ApiError(f"{url} returned HTTP {exc.code}") from exc
            else:
                print(f"warning: {url} returned HTTP {exc.code} (attempt {attempt}/{MAX_ATTEMPTS})", file=sys.stderr)
            if attempt < MAX_ATTEMPTS:
                time.sleep(2 * attempt)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_error = exc
            print(f"warning: {url} failed: {exc} (attempt {attempt}/{MAX_ATTEMPTS})", file=sys.stderr)
            if attempt < MAX_ATTEMPTS:
                time.sleep(2 * attempt)
    raise ApiError(f"{url} failed after {MAX_ATTEMPTS} attempts: {last_error}")


def fetch_contributions() -> int | None:
    """Return last-12-months totalContributions, or None if GraphQL is unavailable."""
    now = dt.datetime.now(dt.timezone.utc)
    query = """
    query ($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar { totalContributions }
        }
      }
    }
    """
    variables = {
        "login": GH_USER,
        "from": (now - dt.timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    try:
        result = request_json(f"{API}/graphql", {"query": query, "variables": variables})
    except ApiError as exc:
        print(f"warning: GraphQL contributions unavailable ({exc}); showing '—'", file=sys.stderr)
        return None
    if not isinstance(result, dict) or result.get("errors"):
        print(f"warning: GraphQL contributions unavailable ({result.get('errors')}); showing '—'", file=sys.stderr)
        return None
    try:
        return int(result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"])
    except (KeyError, TypeError, ValueError):
        print("warning: could not read totalContributions from GraphQL response; showing '—'", file=sys.stderr)
        return None


def collect_data() -> tuple[int, int, int, int | None, list[tuple[str, int]], dt.date]:
    login = urllib.parse.quote(GH_USER, safe="")
    user = request_json(f"{API}/users/{login}")
    followers = int(user["followers"])

    owned = []
    page = 1
    while True:
        batch = request_json(f"{API}/users/{login}/repos?per_page=100&type=owner&page={page}")
        if not isinstance(batch, list):
            raise ApiError("unexpected /repos response")
        owned.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    # Keep PUBLIC, NON-FORK repos only.
    repos = [r for r in owned if not r.get("private") and not r.get("fork")]
    public_repos = len(repos)
    # LIVE DEMOS = public, non-fork repos with a non-empty GitHub "homepage"
    # (Website) field. Only repos whose About -> Website is filled in count.
    live_demos = sum(1 for r in repos if (r.get("homepage") or "").strip())

    totals: dict[str, int] = {}
    for repo in repos:
        name = urllib.parse.quote(repo["name"], safe="")
        languages = request_json(f"{API}/repos/{login}/{name}/languages")
        if not isinstance(languages, dict):
            continue
        for language, byte_count in languages.items():
            if language in EXCLUDE_LANGUAGES:
                continue
            totals[language] = totals.get(language, 0) + int(byte_count)

    top = displayed_languages(totals)
    contributions = fetch_contributions()
    return public_repos, live_demos, followers, contributions, top, dt.date.today()


def displayed_languages(totals: dict[str, int]) -> list[tuple[str, int]]:
    """Top 6 languages, dropping anything below 1.0% of the displayed set.

    Remaining byte counts are used directly by render_languages(), which
    normalises their percentages to sum to 100.
    """
    top = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:MAX_LANGUAGES]
    total = sum(byte_count for _, byte_count in top)
    if total <= 0:
        return []
    return [(name, b) for name, b in top if 100.0 * b / total >= MIN_LANGUAGE_PCT]


def render_stats(public_repos: int, live_demos: int, followers: int, contributions: int | None, updated: dt.date) -> str:
    # Cards are authored at their README display size (407x190 at width="49%").
    metrics = [
        (str(public_repos), "PUBLIC REPOS", ""),
        (str(live_demos), "LIVE DEMOS", ""),
        (str(followers), "FOLLOWERS", ""),
        ("—" if contributions is None else str(contributions), "CONTRIBUTIONS", "(LAST 12 MONTHS)"),
    ]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 407 190" width="407" height="190" role="img" aria-label="GitHub stats for {html.escape(GH_USER)}">',
        f'  <rect width="407" height="190" fill="{INDIGO}"/>',
    ]
    col_x = (16, 211)
    row_y = (12, 90)
    chip_w = 180
    for i, (value, label, sub) in enumerate(metrics):
        x = col_x[i % 2]
        y = row_y[i // 2]
        parts.append(
            f'  <text x="{x}" y="{y + 42}" fill="{CREAM}" font-family="{SANS}" font-size="40" font-weight="700">{html.escape(value)}</text>'
        )
        # Ink Navy chip boosts Coral label contrast from 2.27:1 to 5.35:1.
        chip_h = 22 if not sub else 34
        parts.append(
            f'  <rect x="{x - 4}" y="{y + 48}" width="{chip_w}" height="{chip_h}" rx="5" fill="{NAVY}"/>'
        )
        parts.append(
            f'  <text x="{x + 2}" y="{y + 63}" fill="{CORAL}" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="0.88">{html.escape(label)}</text>'
        )
        if sub:
            parts.append(
                f'  <text x="{x + 2}" y="{y + 76}" fill="{CORAL}" font-family="{MONO}" font-size="9.5" letter-spacing="0.6">{html.escape(sub)}</text>'
            )
    parts.append(
        f'  <text x="391" y="183" text-anchor="end" fill="{CREAM}" font-family="{MONO}" font-size="10">UPDATED {updated.isoformat()}</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def round_pcts(pcts: list[float]) -> list[float]:
    """Round to 1 decimal using largest remainders so labels sum to exactly 100.0."""
    tenths = [int(p * 10) for p in pcts]
    diff = 1000 - sum(tenths)
    order = sorted(range(len(pcts)), key=lambda i: pcts[i] * 10 - tenths[i], reverse=True)
    for i in order[:abs(diff)]:
        tenths[i] += 1 if diff > 0 else -1
    return [t / 10 for t in tenths]


def render_languages(top: list[tuple[str, int]]) -> str:
    total = sum(bytes_count for _, bytes_count in top)
    bar_x, bar_y, bar_w, bar_h = 18, 34, 371, 22
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 407 190" width="407" height="190" role="img" aria-label="Most used languages">',
        f'  <rect width="407" height="190" fill="{NAVY}"/>',
        f'  <rect x="{bar_x}" y="12" width="5" height="13" rx="2" fill="{CORAL}"/>',
        f'  <text x="{bar_x + 12}" y="23" fill="{CREAM}" font-family="{MONO}" font-size="11" font-weight="700" letter-spacing="0.88">MOST USED LANGUAGES</text>',
    ]
    if total > 0:
        parts.append(f'  <clipPath id="bar-clip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6"/></clipPath>')
        parts.append('  <g clip-path="url(#bar-clip)">')
        offset = bar_x
        pcts = round_pcts([100.0 * byte_count / total for _, byte_count in top])
        for i, (_, byte_count) in enumerate(top):
            width = (bar_x + bar_w - offset) if i == len(top) - 1 else bar_w * byte_count / total
            parts.append(f'    <rect x="{offset:.2f}" y="{bar_y}" width="{width:.2f}" height="{bar_h}" fill="{PALETTE[i]}"/>')
            offset += width
        parts.append("  </g>")
        # Exact footnote wrapped to two lines so it stays inside 371px at 10px.
        parts.append(f'  <text x="{bar_x}" y="71" fill="{CREAM}" font-family="{MONO}" font-size="10">By code bytes in public, non-fork repos.</text>')
        parts.append(f'  <text x="{bar_x}" y="85" fill="{CREAM}" font-family="{MONO}" font-size="10">Excludes HTML/CSS/notebooks/config.</text>')
        for i, (language, _) in enumerate(top):
            col, row = i % 2, i // 2
            lx = bar_x + col * 190
            ly = 112 + row * 24
            parts.append(f'  <rect x="{lx}" y="{ly - 9}" width="10" height="10" rx="2" fill="{PALETTE[i]}"/>')
            parts.append(
                f'  <text x="{lx + 16}" y="{ly}" fill="{CREAM}" font-family="{MONO}" font-size="12" font-weight="700">{html.escape(language)}</text>'
            )
            parts.append(
                f'  <text x="{lx + 120}" y="{ly}" fill="{CORAL}" font-family="{MONO}" font-size="12">{pcts[i]:.1f}%</text>'
            )
    else:
        parts.append(f'  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="6" fill="{NAVY}" stroke="{CORAL}" stroke-opacity="0.4"/>')
        parts.append(f'  <text x="{bar_x + 12}" y="94" fill="{CREAM}" font-family="{MONO}" font-size="12">—</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def atomic_write(path: Path, content: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    try:
        public_repos, live_demos, followers, contributions, top, updated = collect_data()
    except ApiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    stats_svg = render_stats(public_repos, live_demos, followers, contributions, updated)
    languages_svg = render_languages(top)
    ASSETS.mkdir(parents=True, exist_ok=True)
    atomic_write(ASSETS / "stats.svg", stats_svg)
    atomic_write(ASSETS / "languages.svg", languages_svg)

    print(f"public repos: {public_repos}, live demos: {live_demos}, followers: {followers}, contributions: {contributions if contributions is not None else '—'}")
    print("languages:", ", ".join(f"{name} {100 * b / sum(x for _, x in top):.1f}%" for name, b in top) if top else "—")
    print(f"updated: {updated.isoformat()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
