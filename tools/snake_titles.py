#!/usr/bin/env python3
"""Add per-day <title> tooltips to the Platane/snk contribution snake SVG.

Python 3.11, standard library only.

Usage:
    GH_TOKEN=<token> python3 tools/snake_titles.py

Optional: GH_USER, GH_API, SNAKE_SVG (defaults: agniv-dutta,
https://api.github.com, dist/snake.svg).

Every failure is a warning: dist/snake.svg is left untouched and the script
exits 0 so the Contribution snake workflow never breaks because of tooltips.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

GH_TOKEN = os.environ.get("GH_TOKEN", "")
GH_USER = os.environ.get("GH_USER", "agniv-dutta")
API = os.environ.get("GH_API", "https://api.github.com").rstrip("/")
SNAKE_SVG = Path(os.environ.get("SNAKE_SVG", "dist/snake.svg"))

CELL = re.compile(
    r'<rect\b([^>]*\bclass="c(?:\s[^"]*)?"[^>]*?)\s*/>',
    re.DOTALL,
)
GRID_STEP = 16
GRID_OFFSET = 2
MAX_MISSING_FUTURE_DAYS = 7  # at most one partial week of future cells
MAX_ATTEMPTS = 3


def warn(message: str) -> None:
    print(f"warning: {message}", file=sys.stderr)


def request_json(url: str, payload: dict) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "agniv-dutta-snake-titles/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
    }
    if GH_TOKEN:
        headers["Authorization"] = f"Bearer {GH_TOKEN}"
    body = json.dumps(payload).encode("utf-8")
    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.load(resp)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = exc
            warn(f"GraphQL request failed ({attempt}/{MAX_ATTEMPTS}): {exc}")
            if attempt < MAX_ATTEMPTS:
                time.sleep(2 * attempt)
    raise RuntimeError(f"GraphQL request failed after {MAX_ATTEMPTS} attempts: {last_error}")


def fetch_calendar() -> dict[dt.date, int]:
    """Return date -> contribution count for the last 12 months."""
    now = dt.datetime.now(dt.timezone.utc)
    query = """
    query ($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            weeks {
              contributionDays {
                date
                contributionCount
                weekday
              }
            }
          }
        }
      }
    }
    """
    # snk's calendar starts on the Sunday of the week ~365 days ago, so align
    # `from` to that Sunday (GitHub otherwise starts at the exact timestamp and
    # drops the first 1-6 days of that week).
    start = (now - dt.timedelta(days=365)).date()
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    variables = {
        "login": GH_USER,
        "from": start.strftime("%Y-%m-%dT00:00:00Z"),
        "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    result = request_json(f"{API}/graphql", {"query": query, "variables": variables})
    if not isinstance(result, dict) or result.get("errors"):
        raise RuntimeError(f"GraphQL errors: {result.get('errors') if isinstance(result, dict) else result}")
    weeks = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days: dict[dt.date, int] = {}
    for week in weeks:
        for day in week["contributionDays"]:
            date = dt.date.fromisoformat(day["date"])
            # weekday is Sunday=0..Saturday=6; cross-check against the date.
            sunday0 = (date.weekday() + 1) % 7
            if day["weekday"] != sunday0:
                raise RuntimeError(f"weekday mismatch for {date}: {day['weekday']} != {sunday0}")
            days[date] = int(day["contributionCount"])
    if not days:
        raise RuntimeError("empty contribution calendar")
    return days


def tooltip(count: int, date: dt.date) -> str:
    label = "No contributions" if count == 0 else ("1 contribution" if count == 1 else f"{count} contributions")
    return f"{label} on {date.strftime('%b %d, %Y')}"


def add_titles(svg: str, days: dict[dt.date, int]) -> tuple[str, int, int, int]:
    """Return (new_svg, titled_cells, calendar_days, missing_future_days)."""
    origin = min(days)
    origin -= dt.timedelta(days=(origin.weekday() + 1) % 7)  # back up to Sunday

    used: set[dt.date] = set()
    titles: list[str] = []

    def replace(match: re.Match[str]) -> str:
        attrs = match.group(1)
        x = re.search(r'\bx="([-\d.]+)"', attrs)
        y = re.search(r'\by="([-\d.]+)"', attrs)
        if not x or not y:
            raise RuntimeError(f"cell without x/y attributes: <rect{attrs}/>")
        col_f, row_f = (float(x.group(1)) - GRID_OFFSET) / GRID_STEP, (float(y.group(1)) - GRID_OFFSET) / GRID_STEP
        col, row = round(col_f), round(row_f)
        if abs(col_f - col) > 0.01 or abs(row_f - row) > 0.01 or col < 0 or not 0 <= row < 7:
            raise RuntimeError(f"cell outside 16px grid: x={x.group(1)} y={y.group(1)}")
        date = origin + dt.timedelta(days=7 * col + row)
        if date not in days:
            raise RuntimeError(f"no calendar day for grid cell (col={col}, row={row}) -> {date}")
        if date in used:
            raise RuntimeError(f"duplicate grid cell for {date}")
        used.add(date)
        text = html.escape(tooltip(days[date], date), quote=False)
        titles.append(text)
        return f'<rect{attrs}><title>{text}</title></rect>'

    result = CELL.sub(replace, svg)
    titled_cells = len(titles)
    if titled_cells == 0:
        raise RuntimeError("no <rect class='c ...'/> cells found in SVG")

    # Only trailing future days may be absent from the SVG grid.
    missing = sorted(set(days) - used)
    if missing:
        if len(missing) > MAX_MISSING_FUTURE_DAYS or max(used) >= min(missing):
            raise RuntimeError(f"unexpected missing calendar days: {[d.isoformat() for d in missing[:10]]}")
    if titled_cells != len(days) - len(missing):
        raise RuntimeError(f"titled cells {titled_cells} != expected calendar days {len(days) - len(missing)}")

    ET.fromstring(result)  # validate well-formed XML before writing
    return result, titled_cells, len(days), len(missing)


def main() -> None:
    try:
        if not GH_TOKEN:
            raise RuntimeError("GH_TOKEN is not set")
        if not SNAKE_SVG.is_file():
            raise RuntimeError(f"missing SVG: {SNAKE_SVG}")
        original = SNAKE_SVG.read_text(encoding="utf-8")
        days = fetch_calendar()
        updated, titled, total_days, missing = add_titles(original, days)
        SNAKE_SVG.write_text(updated, encoding="utf-8")
        print(
            f"snake tooltips: {titled} titled cells, {total_days} calendar days, "
            f"{missing} missing future cell(s), {len(updated.encode('utf-8'))} bytes, valid XML"
        )
    except Exception as exc:
        warn(f"could not add snake tooltips; leaving {SNAKE_SVG} untouched: {exc}")


if __name__ == "__main__":
    main()
