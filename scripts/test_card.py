#!/usr/bin/env python3
"""Draw an SVG card with the number of automated tests in my public repositories.

Usage: python scripts/test_card.py OUTPUT.svg

Counts test functions written in the code (pytest and Playwright/Jest style), so a
parametrized test counts once. Nothing from the repositories is installed or run.
"""

import io
import json
import os
import re
import sys
import tarfile
import urllib.request
from html import escape
from pathlib import PurePosixPath

USER = "branislav0"
MAX_ROWS = 4
SKIP_DIRS = {"node_modules", ".venv", "venv", "site-packages", "tests-examples"}
PY_TEST = re.compile(r"^[ \t]*(?:async )?def test_", re.M)
JS_TEST = re.compile(r"^[ \t]*(?:test|it)\(\s*['\"`]", re.M)
JS_FILE = re.compile(r"\.(?:spec|test)\.[cm]?[jt]sx?$")


def fetch(url: str) -> bytes:
    headers = {"User-Agent": USER}
    token = os.getenv("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        return r.read()


def count_tests(archive: bytes) -> int:
    total = 0
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar:
            path = PurePosixPath(member.name)
            if not member.isfile() or SKIP_DIRS & set(path.parts):
                continue
            if path.suffix == ".py":
                pattern = PY_TEST
            elif JS_FILE.search(path.name):
                pattern = JS_TEST
            else:
                continue
            total += len(pattern.findall(tar.extractfile(member).read().decode("utf-8", "replace")))
    return total


def collect() -> list[tuple[str, int]]:
    repos = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100"))
    counts = []
    for repo in repos:
        if repo["fork"] or repo["archived"] or repo["name"] == USER:
            continue
        url = f"https://codeload.github.com/{USER}/{repo['name']}/tar.gz/refs/heads/{repo['default_branch']}"
        if tests := count_tests(fetch(url)):
            counts.append((repo["name"], tests))
    return sorted(counts, key=lambda item: (-item[1], item[0]))


def render(counts: list[tuple[str, int]]) -> str:
    total = sum(n for _, n in counts)
    repos = "1 public repo" if len(counts) == 1 else f"{len(counts)} public repos"
    rows = counts
    if len(rows) > MAX_ROWS:
        rest = rows[MAX_ROWS - 1 :]
        rows = [*rows[: MAX_ROWS - 1], (f"{len(rest)} other repos", sum(n for _, n in rest))]

    left, right, step = 212, 470, 42
    top = (195 - step * len(rows)) / 2 + 16
    biggest = max(n for _, n in rows)
    bars = []
    for i, (name, n) in enumerate(rows):
        y = top + i * step
        w = max(8, (right - left) * n / biggest)
        label = name if len(name) <= 26 else name[:25] + "…"
        bars.append(
            f'<text x="{left}" y="{y:g}" class="name">{escape(label)}</text>'
            f'<text x="{right}" y="{y:g}" class="value">{n}</text>'
            f'<path d="M{left} {y + 8:g}h{w - 4:.1f}a4 4 0 0 1 0 8h-{w - 4:.1f}z" fill="#fff"/>'
        )
    summary = ", ".join(f"{name}: {n}" for name, n in counts)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="495" height="195" viewBox="0 0 495 195" role="img" aria-labelledby="t d">
<title id="t">{total} automated tests in {repos}</title>
<desc id="d">{escape(summary)}</desc>
<style>
text {{ font-family: "Segoe UI", -apple-system, Ubuntu, "Helvetica Neue", sans-serif; }}
.total {{ font-size: 52px; font-weight: 700; fill: #fff; text-anchor: middle; }}
.label {{ font-size: 14px; font-weight: 700; fill: #fff; text-anchor: middle; }}
.note {{ font-size: 12px; fill: #8b949e; text-anchor: middle; }}
.name {{ font-size: 14px; fill: #c9d1d9; }}
.value {{ font-size: 14px; font-weight: 700; fill: #fff; text-anchor: end; }}
</style>
<rect x="0.5" y="0.5" width="494" height="194" rx="4.5" fill="#0d1117" stroke="#30363d"/>
<path d="M185.5 28v139" stroke="#30363d"/>
<text x="93" y="98" class="total">{total}</text>
<text x="93" y="126" class="label">Automated Tests</text>
<text x="93" y="147" class="note">in {repos}</text>
{chr(10).join(bars)}
</svg>
"""


def main() -> None:
    counts = collect()
    if not counts:
        sys.exit("no tests found - keeping the previous card")
    print(counts)
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        f.write(render(counts))


if __name__ == "__main__":
    main()
