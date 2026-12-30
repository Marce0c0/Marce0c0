#!/usr/bin/env python3
"""Daily updater for Marce0c0's Windows XP GitHub profile widgets (stdlib only).

Updates:
  1. assets/marce0c0.svg  -> live PUBLIC REPOS, STARS, FOLLOWERS, FOLLOWING, YYYY.MM
  2. assets/xp/defrag.svg -> Windows XP Disk Defragmenter built from real GitHub commits
  3. assets/xp/omikuji.svg -> Windows XP MessageBox daily Japanese dev fortune (UTC-4)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

USER = "Marce0c0"
ROOT = Path(__file__).resolve().parent.parent
HERO_SVG = ROOT / "assets" / "marce0c0.svg"
DEFRAG_SVG = ROOT / "assets" / "xp" / "defrag.svg"
OMIKUJI_SVG = ROOT / "assets" / "xp" / "omikuji.svg"
TASKBAR_SVG = ROOT / "assets" / "xp" / "taskbar.svg"
BOLIVIA_TZ = dt.timezone(dt.timedelta(hours=-4))

FORTUNES = [
    ("大吉", "DAIKICHI", "Great Blessing", "AWS Free Tier holds steady at $0.00 all month.", "Your next deploy ships clean on the very first run.", "Amazon CloudFront + Lambda"),
    ("大吉", "DAIKICHI", "Great Blessing", "BGP converges in 0 ms — zero packet loss today.", "Great day to refactor that architecture you planned.", "AWS Application Networking"),
    ("中吉", "CHUKICHI", "Middle Blessing", "Clear night on the Wangan: clean code, no merge conflicts.", "Double-check IAM policies before pushing to prod.", "TypeScript + Amplify Gen 3"),
    ("中吉", "CHUKICHI", "Middle Blessing", "Cumulo cloud community energy is peaking today.", "Share one lab or tip — someone will thank you later.", "Amazon Bedrock + Kiro"),
    ("吉", "KICHI", "Good Fortune", "Steady commits beat midnight heroics every time.", "Keep your Docker images slim and your logs crisp.", "Docker Compose + Rust"),
    ("吉", "KICHI", "Good Fortune", "Submarine fiber holds strong across every region.", "Good day for networking labs and reading RFCs.", "BGP Failover + Packet Tracer"),
    ("小吉", "SHOKICHI", "Small Blessing", "Watch out for stray NAT Gateways and unused EBS volumes.", "Small cleanup today saves big headaches tomorrow.", "AWS Budgets + S3 Lifecycle"),
    ("中吉", "CHUKICHI", "Middle Blessing", "AE86 parked, lo-fi on, focus mode locked in.", "One focused PR today beats five half-finished branches.", "React + Next.js + Supabase"),
    ("大吉", "DAIKICHI", "Great Blessing", "New badge energy detected on the road to AWS SBG.", "Practice one hands-on lab — everything will click.", "AWS Serverless + DynamoDB"),
    ("吉", "KICHI", "Good Fortune", "Warm engine on the VTZ250H, cool temps on the CPU.", "Take a short break, then squash that stubborn bug.", "PostgreSQL + Prisma"),
]


def http_get(url: str, accept: str = "application/vnd.github+json") -> str:
    headers = {"User-Agent": f"{USER}-xp-profile-updater", "Accept": accept}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_github_stats(username: str) -> dict[str, int]:
    profile = json.loads(http_get(f"https://api.github.com/users/{username}"))
    stars = 0
    page = 1
    while page <= 10:
        repos = json.loads(
            http_get(f"https://api.github.com/users/{username}/repos?per_page=100&type=owner&page={page}")
        )
        if not repos:
            break
        stars += sum(int(r.get("stargazers_count", 0)) for r in repos if not r.get("fork"))
        if len(repos) < 100:
            break
        page += 1
    return {
        "public_repos": int(profile.get("public_repos", 0)),
        "stars": stars,
        "followers": int(profile.get("followers", 0)),
        "following": int(profile.get("following", 0)),
    }


def fetch_contributions(username: str) -> tuple[list[tuple[str, int]], int]:
    """Return sorted [(YYYY-MM-DD, level 0..4)] and total contributions from GitHub's public calendar."""
    # shortcut: parses GitHub's public calendar HTML (zero token needed); switch to GraphQL if GitHub changes data-level markup
    raw = http_get(f"https://github.com/users/{username}/contributions", accept="text/html")
    days: dict[str, int] = {}
    for tag in re.findall(r"<td\b[^>]*ContributionCalendar-day[^>]*>", raw):
        m_date = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        m_lvl = re.search(r'data-level="([0-4])"', tag)
        if m_date and m_lvl:
            days[m_date.group(1)] = int(m_lvl.group(1))
    ordered = sorted(days.items())
    m_total = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", raw, re.I)
    total = int(m_total.group(1).replace(",", "")) if m_total else sum(lvl for _, lvl in ordered)
    return ordered, total


def compute_streak(days: list[tuple[str, int]]) -> tuple[int, int, int]:
    """Return (longest_streak, longest_start_idx, active_days)."""
    best = cur = 0
    best_end = -1
    active = 0
    for idx, (_, lvl) in enumerate(days):
        if lvl > 0:
            active += 1
            cur += 1
            if cur > best:
                best = cur
                best_end = idx
        else:
            cur = 0
    best_start = best_end - best + 1 if best > 0 else -1
    return best, best_start, active


def update_hero_banner(stats: dict[str, int], now: dt.datetime) -> bool:
    svg = HERO_SVG.read_text(encoding="utf-8")
    ym = now.strftime("%Y.%m")
    updated = svg
    updated = re.sub(
        r'(<text class="xp-font" x="728" y="533"[^>]*>)\d{4}\.\d{2}(</text>)',
        rf"\g<1>{ym}\g<2>",
        updated,
        count=1,
    )
    replacements = [
        ("59.5", f"{stats['public_repos']:02d}"),
        ("154.5", f"{stats['stars']:02d}"),
        ("249.5", f"{stats['followers']:02d}"),
        ("344.5", f"{stats['following']:02d}"),
    ]
    for x_pos, val in replacements:
        updated = re.sub(
            rf'(<text x="{re.escape(x_pos)}" y="382">)\d+(</text>)',
            rf"\g<1>{val}\g<2>",
            updated,
            count=1,
        )
    if updated != svg:
        HERO_SVG.write_text(updated, encoding="utf-8")
        return True
    return False


def update_taskbar_year(now: dt.datetime) -> bool:
    svg = TASKBAR_SVG.read_text(encoding="utf-8")
    updated = re.sub(r"(BO · )\d{4}", rf"\g<1>{now.year}", svg)
    if updated != svg:
        TASKBAR_SVG.write_text(updated, encoding="utf-8")
        return True
    return False


def render_defrag_svg(days: list[tuple[str, int]], total_commits: int, now: dt.datetime) -> str:
    if not days:
        days = [(now.strftime("%Y-%m-%d"), 0)]
    longest_streak, streak_start, active_days = compute_streak(days)
    streak_end = streak_start + longest_streak - 1 if longest_streak > 0 else -1

    # Map each day into authentic Windows XP Defrag categories:
    #   G = Green (System / Longest streak), B = Blue (Contiguous steady), R = Red (Fragmented peak), W = White (Free)
    slots: list[str] = []
    for idx, (_, lvl) in enumerate(days):
        if lvl == 0:
            slots.append("W")
        elif streak_start <= idx <= streak_end and longest_streak >= 3:
            slots.append("G")
        elif lvl >= 3:
            slots.append("R")
        else:
            slots.append("B")

    # Resample cleanly into 198 crisp 4px-wide columns across the 792px disk map bar
    bar_x = 24
    bar_w = 792
    cols = 198
    col_w = bar_w / cols
    priority = {"R": 3, "G": 2, "B": 1, "W": 0}
    sampled: list[str] = []
    n = len(slots)
    for c in range(cols):
        a = int(c * n / cols)
        b = max(a + 1, int((c + 1) * n / cols))
        bucket = slots[a:b]
        sampled.append(max(bucket, key=lambda k: priority[k]))

    palette = {"R": "#D92B2B", "B": "#1F6FEB", "G": "#2FA839", "W": "#FFFFFF"}

    def build_runs(seq: list[str], y_top: int, height: int) -> str:
        rects = []
        i = 0
        while i < len(seq):
            kind = seq[i]
            j = i + 1
            while j < len(seq) and seq[j] == kind:
                j += 1
            if kind != "W":
                rx = bar_x + i * col_w
                rw = (j - i) * col_w
                rects.append(f'<rect x="{rx:.1f}" y="{y_top}" width="{rw:.1f}" height="{height}" fill="{palette[kind]}"/>')
            i = j
        return "\n    ".join(rects)

    # Compacted "After defragmentation" order: System (Green) -> Contiguous (Blue) -> Peak (Red) -> Free (White)
    g_cnt = sampled.count("G")
    b_cnt = sampled.count("B")
    r_cnt = sampled.count("R")
    after_seq = ["G"] * g_cnt + ["B"] * b_cnt + ["R"] * r_cnt + ["W"] * (cols - g_cnt - b_cnt - r_cnt)

    before_rects = build_runs(sampled, 121, 26)
    after_rects = build_runs(after_seq, 173, 26)

    used_pct = round(100 * active_days / max(1, len(days)))
    free_pct = 100 - used_pct
    frag_pct = round(100 * r_cnt / max(1, g_cnt + b_cnt + r_cnt))
    stamp = now.strftime("%Y-%m-%d")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="258" viewBox="0 0 840 258" role="img" aria-labelledby="title desc">
  <title id="title">Disk Defragmenter — C:\\Marce0c0\\commits (dfrg.msc)</title>
  <desc id="desc">Windows XP Disk Defragmenter visualizing {total_commits} real GitHub contributions over the last year ({active_days} active days, longest streak {longest_streak} days).</desc>
  <defs>
    <clipPath id="tc"><path d="M8,1 H832 A7,7 0 0 1 839,8 V30 H1 V8 A7,7 0 0 1 8,1 Z"/></clipPath>
    <clipPath id="after-bar-clip"><rect x="24" y="173" width="792" height="26"/></clipPath>
    <linearGradient id="luna" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#3D95FF"/><stop offset="8%" stop-color="#0D6DFF"/>
      <stop offset="22%" stop-color="#0055EA"/><stop offset="78%" stop-color="#0054E3"/>
      <stop offset="92%" stop-color="#0044CF"/><stop offset="100%" stop-color="#0035A6"/>
    </linearGradient>
    <linearGradient id="btnB" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#7EB5FF"/><stop offset="45%" stop-color="#276DF2"/><stop offset="100%" stop-color="#174EC6"/>
    </linearGradient>
    <linearGradient id="btnR" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#F48A73"/><stop offset="45%" stop-color="#DF4224"/><stop offset="100%" stop-color="#B6210A"/>
    </linearGradient>
    <linearGradient id="hdd-metal" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#F5F8FC"/><stop offset="60%" stop-color="#C6D0DF"/><stop offset="100%" stop-color="#7F8DA3"/>
    </linearGradient>
    <linearGradient id="scan-beam" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#34D058" stop-opacity="0"/>
      <stop offset="50%" stop-color="#34D058" stop-opacity=".55"/>
      <stop offset="100%" stop-color="#34D058" stop-opacity="0"/>
    </linearGradient>
    <style>
      .xp {{ font-family: Tahoma, 'Segoe UI', Verdana, sans-serif; }}
      .mono {{ font-family: Consolas, 'Liberation Mono', monospace; }}
      .defrag-head {{ animation: scan-disk 7.5s ease-in-out infinite; }}
      @keyframes scan-disk {{
        0% {{ transform: translateX(-36px); }}
        50% {{ transform: translateX(792px); }}
        100% {{ transform: translateX(-36px); }}
      }}
      @media (prefers-reduced-motion: reduce) {{
        .defrag-head {{ animation: none; opacity: 0; }}
      }}
    </style>
  </defs>

  <!-- Outer XP Luna Window Frame -->
  <path d="M8,0 H832 A8,8 0 0 1 840,8 V258 H0 V8 A8,8 0 0 1 8,0 Z" fill="#0054E3"/>
  <path d="M8,0.5 H832 A7.5,7.5 0 0 1 839.5,8 V257.5 H0.5 V8 A7.5,7.5 0 0 1 8,0.5 Z" fill="none" stroke="#001E7A" stroke-width="1"/>
  <g clip-path="url(#tc)">
    <rect x="1" y="1" width="838" height="29" fill="url(#luna)"/>
    <rect x="8" y="2" width="824" height="1" fill="#8CC4FF" opacity=".65"/>
  </g>

  <!-- Glossy XP Disk Defragmenter HDD + Blocks Icon -->
  <g transform="translate(9 6.5)">
    <rect x=".8" y="2.2" width="16.4" height="12.6" rx="2" fill="url(#hdd-metal)" stroke="#2E3B52" stroke-width=".9"/>
    <rect x="2.5" y="4" width="3.2" height="3.2" fill="#D92B2B"/>
    <rect x="6.3" y="4" width="3.2" height="3.2" fill="#1F6FEB"/>
    <rect x="10.1" y="4" width="4.4" height="3.2" fill="#2FA839"/>
    <rect x="2.5" y="8.4" width="12" height="1.8" rx=".6" fill="#475569"/>
    <circle cx="13.8" cy="12.4" r="1.2" fill="#4ADE80" stroke="#166534" stroke-width=".5"/>
  </g>

  <text class="xp" x="34" y="21" fill="#0A246A" font-size="13" font-weight="700">Disk Defragmenter — C:\\Marce0c0\\commits (dfrg.msc)</text>
  <text class="xp" x="33" y="20" fill="#FFFFFF" font-size="13" font-weight="700">Disk Defragmenter — C:\\Marce0c0\\commits (dfrg.msc)</text>

  <!-- Luna Window Controls -->
  <rect x="762" y="5" width="21" height="21" rx="3" fill="url(#btnB)" stroke="#FFFFFF" stroke-opacity=".82" stroke-width="1"/>
  <path d="M767 20h8" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="square"/>
  <rect x="786" y="5" width="21" height="21" rx="3" fill="url(#btnB)" stroke="#FFFFFF" stroke-opacity=".82" stroke-width="1"/>
  <rect x="791" y="10" width="11" height="10" fill="none" stroke="#FFFFFF" stroke-width="1.6"/>
  <path d="M791 11.2h11" stroke="#FFFFFF" stroke-width="2.4"/>
  <rect x="810" y="5" width="21" height="21" rx="3" fill="url(#btnR)" stroke="#FFFFFF" stroke-opacity=".9" stroke-width="1"/>
  <path d="M815.5 10.5l10 10m0-10l-10 10" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round"/>

  <!-- Classic XP Body Surface (#ECE9D8) -->
  <rect x="3" y="30" width="834" height="225" fill="#ECE9D8"/>
  <path d="M3 30h834" stroke="#FFFFFF" stroke-width="1"/>

  <!-- Menu bar -->
  <g class="xp" font-size="11" fill="#111111">
    <text x="12" y="45">File</text>
    <text x="42" y="45">Action</text>
    <text x="86" y="45">View</text>
    <text x="122" y="45">Help</text>
    <text x="826" y="45" fill="#555555" font-size="10.5" text-anchor="end">Real GitHub 12-Month Contribution Map</text>
  </g>
  <path d="M3 52h834" stroke="#ACA899" stroke-width="1"/>
  <path d="M3 53h834" stroke="#FFFFFF" stroke-width="1"/>

  <!-- Volume List Table (authentic XP MMC ListView) -->
  <g shape-rendering="crispEdges">
    <rect x="14" y="60" width="812" height="42" fill="#FFFFFF" stroke="#7F9DB9" stroke-width="1"/>
    <rect x="15" y="61" width="810" height="19" fill="#ECE9D8"/>
    <path d="M15 80h810" stroke="#ACA899" stroke-width="1"/>
    <!-- Highlighted selected volume row -->
    <rect x="15" y="81" width="810" height="20" fill="#316AC5"/>
  </g>
  <g class="xp" font-size="11" fill="#222222">
    <text x="24" y="74">Volume</text>
    <text x="200" y="74">File System</text>
    <text x="312" y="74">Commits (12m)</text>
    <text x="444" y="74">Active Days</text>
    <text x="568" y="74">Longest Streak</text>
    <text x="700" y="74">Free Space</text>
  </g>
  <g class="xp" font-size="11" font-weight="700" fill="#FFFFFF">
    <text x="24" y="95">(C:) Marce0c0</text>
    <text x="200" y="95">GITFS</text>
    <text x="312" y="95">{total_commits:,} commits</text>
    <text x="444" y="95">{active_days} / {len(days)} ({used_pct}%)</text>
    <text x="568" y="95">{longest_streak} days</text>
    <text x="700" y="95">{free_pct}% idle</text>
  </g>

  <!-- Map 1: Before Defragmentation (Chronological real contribution map) -->
  <text class="xp" x="24" y="116" fill="#222222" font-size="11">Estimated disk usage before defragmentation (chronological GitHub activity):</text>
  <rect x="23" y="120" width="794" height="28" fill="#FFFFFF" stroke="#7F9DB9" stroke-width="1"/>
  <g shape-rendering="crispEdges">
    {before_rects}
  </g>
  <path d="M24 121h792" stroke="#000000" stroke-opacity=".12" stroke-width="1"/>

  <!-- Map 2: After Defragmentation (Compacted clusters + subtle moving scan head) -->
  <text class="xp" x="24" y="168" fill="#222222" font-size="11">Estimated disk usage after defragmentation (compacted clusters — {frag_pct}% peak bursts):</text>
  <rect x="23" y="172" width="794" height="28" fill="#FFFFFF" stroke="#7F9DB9" stroke-width="1"/>
  <g shape-rendering="crispEdges">
    {after_rects}
  </g>
  <g clip-path="url(#after-bar-clip)">
    <rect class="defrag-head" x="24" y="173" width="36" height="26" fill="url(#scan-beam)"/>
  </g>
  <path d="M24 173h792" stroke="#000000" stroke-opacity=".12" stroke-width="1"/>

  <!-- Classic XP Color Legend -->
  <g class="xp" font-size="10.5" fill="#222222" shape-rendering="crispEdges">
    <rect x="24" y="210" width="12" height="10" fill="#D92B2B" stroke="#666666" stroke-width=".8"/>
    <text x="42" y="219">Peak commit bursts</text>
    <rect x="178" y="210" width="12" height="10" fill="#1F6FEB" stroke="#666666" stroke-width=".8"/>
    <text x="196" y="219">Contiguous commits</text>
    <rect x="336" y="210" width="12" height="10" fill="#2FA839" stroke="#666666" stroke-width=".8"/>
    <text x="354" y="219">Longest streak (system)</text>
    <rect x="514" y="210" width="12" height="10" fill="#FFFFFF" stroke="#666666" stroke-width=".8"/>
    <text x="532" y="219">Free / idle days</text>
  </g>

  <!-- XP Status Bar -->
  <g shape-rendering="crispEdges">
    <path d="M3 231h834" stroke="#ACA899" stroke-width="1"/>
    <path d="M3 232h834" stroke="#FFFFFF" stroke-width="1"/>
    <rect x="7" y="235" width="340" height="16" fill="none" stroke="#ACA899" stroke-width="1"/>
    <rect x="13" y="240" width="6" height="6" fill="#3BB137"/>
    <text class="xp" x="24" y="246.5" fill="#222222" font-size="10.5">Defragmentation complete — Volume (C:) Healthy</text>
    <rect x="351" y="235" width="320" height="16" fill="none" stroke="#ACA899" stroke-width="1"/>
    <text class="xp" x="359" y="246.5" fill="#222222" font-size="10.5">Auto-synced via GitHub Actions ($0.00 public runner)</text>
    <rect x="675" y="235" width="158" height="16" fill="none" stroke="#ACA899" stroke-width="1"/>
    <text class="xp" x="683" y="246.5" fill="#222222" font-size="10.5">Synced: {stamp}</text>
    <path d="M827 248h2v2h-2zm-4 0h2v2h-2zm-4 0h2v2h-2zm8-4h2v2h-2zm-4 0h2v2h-2zm4-4h2v2h-2z" fill="#8C897B"/>
  </g>
</svg>
"""


def render_taskmgr_svg(
    days: list[tuple[str, int]],
    total_commits: int,
    stats: dict[str, int],
    now: dt.datetime,
) -> str:
    """Authentic Windows XP Task Manager (Performance tab) with real weekly commit pulse + $0.00 AWS guard."""
    # Group daily activity levels into 52 weekly intensity points (0..28)
    padded = list(days[-364:])
    if not padded:
        padded = [(now.strftime("%Y-%m-%d"), 0)]
    weeks: list[int] = []
    for i in range(0, len(padded), 7):
        chunk = padded[i : i + 7]
        weeks.append(sum(lvl for _, lvl in chunk))
    while len(weeks) < 52:
        weeks.insert(0, 0)
    weeks = weeks[-52:]

    peak_week = max(weeks) if weeks else 0
    active_weeks = sum(1 for w in weeks if w > 0)
    recent_load = min(100, round(100 * weeks[-1] / max(1, peak_week))) if peak_week else 0
    longest_streak, _, active_days = compute_streak(days)

    # Graph 1 coordinates (x=104..450, y=94..168 -> width=346, height=74)
    gx0, gy0, gw, gh = 104, 94, 346, 74
    pts = []
    for idx, val in enumerate(weeks):
        px = gx0 + (idx / max(1, len(weeks) - 1)) * gw
        norm = val / max(1, peak_week)
        py = gy0 + gh - 4 - norm * (gh - 10)
        pts.append((px, py))
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{gx0},{gy0 + gh} " + poly + f" {gx0 + gw},{gy0 + gh}"
    last_x, last_y = pts[-1]

    # Build classic XP green LED meter bars for Commit Load (12 rows)
    lit_bars = max(1 if total_commits > 0 else 0, round(12 * max(recent_load, 25) / 100))
    led_rows = []
    for r in range(12):
        by = 152 - r * 5
        color = "#00FF41" if r < lit_bars else "#004614"
        led_rows.append(f'<rect x="34" y="{by}" width="16" height="3" fill="{color}"/>')
        led_rows.append(f'<rect x="52" y="{by}" width="16" height="3" fill="{color}"/>')
    led_svg = "\n    ".join(led_rows)

    # Grid lines helper for both black XP monitor charts
    def grid_lines(x0: int, y0: int, w: int, h: int, step: int = 16) -> str:
        segs = []
        for x in range(x0 + step, x0 + w, step):
            segs.append(f"M{x} {y0}v{h}")
        for y in range(y0 + step, y0 + h, step):
            segs.append(f"M{x0} {y}h{w}")
        return "".join(segs)

    g1_grid = grid_lines(gx0, gy0, gw, gh)
    g2_grid = grid_lines(552, 94, 260, 74)
    stamp = now.strftime("%Y-%m-%d")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="840" height="252" viewBox="0 0 840 252" role="img" aria-labelledby="title desc">
  <title id="title">Windows Task Manager — Commit Pulse &amp; AWS $0.00 Billing Guard (taskmgr.exe)</title>
  <desc id="desc">Authentic Windows XP Task Manager Performance view tracking {total_commits} real GitHub commits across {active_weeks} active weeks and a flat $0.00 AWS Free Tier billing monitor.</desc>
  <defs>
    <clipPath id="tc"><path d="M8,1 H832 A7,7 0 0 1 839,8 V30 H1 V8 A7,7 0 0 1 8,1 Z"/></clipPath>
    <linearGradient id="luna" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#3D95FF"/><stop offset="8%" stop-color="#0D6DFF"/>
      <stop offset="22%" stop-color="#0055EA"/><stop offset="78%" stop-color="#0054E3"/>
      <stop offset="92%" stop-color="#0044CF"/><stop offset="100%" stop-color="#0035A6"/>
    </linearGradient>
    <linearGradient id="btnB" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#7EB5FF"/><stop offset="45%" stop-color="#276DF2"/><stop offset="100%" stop-color="#174EC6"/>
    </linearGradient>
    <linearGradient id="btnR" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#F48A73"/><stop offset="45%" stop-color="#DF4224"/><stop offset="100%" stop-color="#B6210A"/>
    </linearGradient>
    <linearGradient id="pulse-fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#00FF41" stop-opacity=".28"/>
      <stop offset="100%" stop-color="#00FF41" stop-opacity=".02"/>
    </linearGradient>
    <style>
      .xp {{ font-family: Tahoma, 'Segoe UI', Verdana, sans-serif; }}
      .mono {{ font-family: Consolas, 'Liberation Mono', monospace; }}
      .pulse-dot {{ animation: tm-blink 1.6s ease-in-out infinite; }}
      @keyframes tm-blink {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: .35; }}
      }}
      @media (prefers-reduced-motion: reduce) {{
        .pulse-dot {{ animation: none; opacity: 1; }}
      }}
    </style>
  </defs>

  <!-- Outer XP Luna Frame -->
  <path d="M8,0 H832 A8,8 0 0 1 840,8 V252 H0 V8 A8,8 0 0 1 8,0 Z" fill="#0054E3"/>
  <path d="M8,0.5 H832 A7.5,7.5 0 0 1 839.5,8 V251.5 H0.5 V8 A7.5,7.5 0 0 1 8,0.5 Z" fill="none" stroke="#001E7A" stroke-width="1"/>
  <g clip-path="url(#tc)">
    <rect x="1" y="1" width="838" height="29" fill="url(#luna)"/>
    <rect x="8" y="2" width="824" height="1" fill="#8CC4FF" opacity=".65"/>
  </g>

  <!-- Glossy XP Task Manager mini monitor icon -->
  <g transform="translate(9 6.5)">
    <rect x=".6" y=".6" width="16.8" height="15.8" rx="2" fill="#09150E" stroke="#B6D4FF" stroke-width="1"/>
    <path d="M2.5 11.5h3l2-6 2.5 8 2-4.5h3" fill="none" stroke="#00FF41" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
  </g>

  <text class="xp" x="34" y="21" fill="#0A246A" font-size="13" font-weight="700">Windows Task Manager — Commit Pulse &amp; AWS Billing Guard (taskmgr.exe)</text>
  <text class="xp" x="33" y="20" fill="#FFFFFF" font-size="13" font-weight="700">Windows Task Manager — Commit Pulse &amp; AWS Billing Guard (taskmgr.exe)</text>

  <!-- Luna Window Controls -->
  <rect x="762" y="5" width="21" height="21" rx="3" fill="url(#btnB)" stroke="#FFFFFF" stroke-opacity=".82" stroke-width="1"/>
  <path d="M767 20h8" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="square"/>
  <rect x="786" y="5" width="21" height="21" rx="3" fill="url(#btnB)" stroke="#FFFFFF" stroke-opacity=".82" stroke-width="1"/>
  <rect x="791" y="10" width="11" height="10" fill="none" stroke="#FFFFFF" stroke-width="1.6"/>
  <path d="M791 11.2h11" stroke="#FFFFFF" stroke-width="2.4"/>
  <rect x="810" y="5" width="21" height="21" rx="3" fill="url(#btnR)" stroke="#FFFFFF" stroke-opacity=".9" stroke-width="1"/>
  <path d="M815.5 10.5l10 10m0-10l-10 10" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round"/>

  <!-- Classic XP Body Surface -->
  <rect x="3" y="30" width="834" height="219" fill="#ECE9D8"/>
  <path d="M3 30h834" stroke="#FFFFFF" stroke-width="1"/>

  <!-- Menu Bar + Property Sheet Tabs -->
  <g class="xp" font-size="11" fill="#111111">
    <text x="12" y="44">File</text>
    <text x="42" y="44">Options</text>
    <text x="92" y="44">View</text>
    <text x="128" y="44">Help</text>
    <text x="826" y="44" fill="#555555" font-size="10.5" text-anchor="end">Live Telemetry · Free Tier Guard Active</text>
  </g>
  <g shape-rendering="crispEdges">
    <path d="M3 50h834" stroke="#ACA899" stroke-width="1"/>
    <rect x="14" y="56" width="82" height="18" fill="#F4F3EE" stroke="#919B9C" stroke-width="1"/>
    <rect x="98" y="56" width="76" height="18" fill="#F4F3EE" stroke="#919B9C" stroke-width="1"/>
    <!-- Active Performance Tab with XP orange highlight -->
    <rect x="176" y="54" width="92" height="21" fill="#F7F6F0" stroke="#919B9C" stroke-width="1"/>
    <rect x="176" y="54" width="92" height="2" fill="#E68B2C"/>
    <rect x="270" y="56" width="84" height="18" fill="#F4F3EE" stroke="#919B9C" stroke-width="1"/>
    <!-- Main Tab Panel -->
    <rect x="14" y="74" width="812" height="148" fill="#F7F6F0" stroke="#919B9C" stroke-width="1"/>
    <rect x="177" y="73" width="90" height="2" fill="#F7F6F0"/>
  </g>
  <g class="xp" font-size="10.5" text-anchor="middle">
    <text x="55" y="68" fill="#444444">Applications</text>
    <text x="136" y="68" fill="#444444">Processes</text>
    <text x="222" y="68" fill="#111111" font-weight="700">Performance</text>
    <text x="312" y="68" fill="#444444">Networking</text>
  </g>

  <!-- Left Panel: Commit Load Meter + 52-Week Commit Pulse Graph -->
  <g shape-rendering="crispEdges">
    <rect x="24" y="84" width="434" height="92" fill="none" stroke="#D0CCC0" stroke-width="1"/>
    <rect x="30" y="94" width="42" height="74" fill="#000000" stroke="#7F9DB9" stroke-width="1"/>
    {led_svg}
    <rect x="104" y="94" width="346" height="74" fill="#000000" stroke="#7F9DB9" stroke-width="1"/>
    <path d="{g1_grid}" stroke="#004D1A" stroke-width="1"/>
  </g>
  <text class="xp" x="30" y="88" fill="#0046D5" font-size="10" font-weight="700">Commit Pulse (52-Week GitHub Activity)</text>
  <text class="mono" x="51" y="165" fill="#00FF41" font-size="9.5" text-anchor="middle">{active_weeks}w</text>
  <polygon points="{area}" fill="url(#pulse-fill)"/>
  <polyline points="{poly}" fill="none" stroke="#00FF41" stroke-width="1.6" stroke-linejoin="round"/>
  <circle class="pulse-dot" cx="{last_x:.1f}" cy="{last_y:.1f}" r="3" fill="#7BFF9E"/>

  <!-- Right Panel: AWS Billing Guard ($0.00 flatline) -->
  <g shape-rendering="crispEdges">
    <rect x="468" y="84" width="350" height="92" fill="none" stroke="#D0CCC0" stroke-width="1"/>
    <rect x="476" y="94" width="64" height="74" fill="#000000" stroke="#7F9DB9" stroke-width="1"/>
    <rect x="552" y="94" width="260" height="74" fill="#000000" stroke="#7F9DB9" stroke-width="1"/>
    <path d="{g2_grid}" stroke="#004D1A" stroke-width="1"/>
  </g>
  <text class="xp" x="476" y="88" fill="#0046D5" font-size="10" font-weight="700">AWS Billing Guard (Free Tier Monitor)</text>
  <text class="mono" x="508" y="128" fill="#00FF41" font-size="14" font-weight="700" text-anchor="middle">$0.00</text>
  <text class="mono" x="508" y="146" fill="#52D16F" font-size="9" text-anchor="middle">BUDGET OK</text>
  <text class="mono" x="508" y="161" fill="#008F2B" font-size="8.5" text-anchor="middle">NAT GW: 0</text>
  <!-- Perfect flat $0.00 line along bottom of graph -->
  <path d="M554 162 H810" stroke="#00FF41" stroke-width="2"/>
  <circle class="pulse-dot" cx="808" cy="162" r="2.8" fill="#7BFF9E"/>
  <text class="mono" x="562" y="112" fill="#00D936" font-size="9.5">REGION: us-east-2  ·  LIMIT: $0.01</text>
  <text class="mono" x="562" y="128" fill="#00AA2B" font-size="9">EC2 PAID: 0   RDS MULTI-AZ: 0   EIP IDLE: 0</text>
  <text class="mono" x="562" y="148" fill="#7BFF9E" font-size="9.5">STATUS: NO SURPRISE CLOUD BILL</text>

  <!-- Bottom Classic XP Telemetry Counters -->
  <g class="xp" font-size="10.5" fill="#222222">
    <rect x="24" y="182" width="254" height="34" fill="#FFFFFF" stroke="#D0CCC0" stroke-width="1"/>
    <text x="32" y="196" fill="#555555">Commits (12m):</text><text x="268" y="196" font-weight="700" text-anchor="end">{total_commits:,}</text>
    <text x="32" y="210" fill="#555555">Active Days / Streak:</text><text x="268" y="210" font-weight="700" text-anchor="end">{active_days}d · {longest_streak}d max</text>

    <rect x="288" y="182" width="254" height="34" fill="#FFFFFF" stroke="#D0CCC0" stroke-width="1"/>
    <text x="296" y="196" fill="#555555">Public Repos / Stars:</text><text x="532" y="196" font-weight="700" text-anchor="end">{stats['public_repos']:02d} repos · {stats['stars']:02d} stars</text>
    <text x="296" y="210" fill="#555555">Network Stack:</text><text x="532" y="210" font-weight="700" text-anchor="end">BGP · CloudFront · AWS</text>

    <rect x="552" y="182" width="266" height="34" fill="#FFFFFF" stroke="#D0CCC0" stroke-width="1"/>
    <text x="560" y="196" fill="#555555">AWS Monthly Spend:</text><text x="808" y="196" fill="#187A24" font-weight="700" text-anchor="end">$0.00 (Free Tier)</text>
    <text x="560" y="210" fill="#555555">Last Snapshot:</text><text x="808" y="210" font-weight="700" text-anchor="end">{stamp}</text>
  </g>

  <!-- XP Status Bar -->
  <g shape-rendering="crispEdges">
    <path d="M3 226h834" stroke="#ACA899" stroke-width="1"/>
    <path d="M3 227h834" stroke="#FFFFFF" stroke-width="1"/>
    <rect x="7" y="230" width="230" height="16" fill="none" stroke="#ACA899" stroke-width="1"/>
    <text class="xp" x="14" y="241.5" fill="#222222" font-size="10.5">Processes: {stats['public_repos']} public repos</text>
    <rect x="241" y="230" width="290" height="16" fill="none" stroke="#ACA899" stroke-width="1"/>
    <text class="xp" x="249" y="241.5" fill="#222222" font-size="10.5">Commit Pulse: {active_weeks}/52 active weeks</text>
    <rect x="535" y="230" width="298" height="16" fill="none" stroke="#ACA899" stroke-width="1"/>
    <text class="xp" x="543" y="241.5" fill="#222222" font-size="10.5">AWS Billing Guard: $0.00 / $0.01</text>
    <path d="M827 243h2v2h-2zm-4 0h2v2h-2zm-4 0h2v2h-2zm8-4h2v2h-2zm-4 0h2v2h-2zm4-4h2v2h-2z" fill="#8C897B"/>
  </g>
</svg>
"""


def render_omikuji_svg(now: dt.datetime) -> str:
    day_key = now.strftime("%Y-%m-%d")
    idx = int(hashlib.sha256(f"{USER}:{day_key}".encode()).hexdigest(), 16) % len(FORTUNES)
    kanji, romaji, label, line1, line2, lucky = FORTUNES[idx]

    e = html.escape
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="520" height="168" viewBox="0 0 520 168" role="img" aria-labelledby="title desc">
  <title id="title">Omikuji.exe — Daily Japanese Dev Fortune ({e(romaji)})</title>
  <desc id="desc">{e(kanji)} {e(romaji)} ({e(label)}): {e(line1)} {e(line2)} Lucky stack: {e(lucky)}.</desc>
  <defs>
    <clipPath id="tc"><path d="M8,1 H512 A7,7 0 0 1 519,8 V29 H1 V8 A7,7 0 0 1 8,1 Z"/></clipPath>
    <linearGradient id="luna" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#3D95FF"/><stop offset="10%" stop-color="#0D6DFF"/>
      <stop offset="25%" stop-color="#0055EA"/><stop offset="80%" stop-color="#0054E3"/>
      <stop offset="100%" stop-color="#0035A6"/>
    </linearGradient>
    <linearGradient id="btnR" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#F48A73"/><stop offset="45%" stop-color="#DF4224"/><stop offset="100%" stop-color="#B6210A"/>
    </linearGradient>
    <linearGradient id="xpbtn" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF"/><stop offset="82%" stop-color="#ECE9D8"/><stop offset="100%" stop-color="#D4CFC0"/>
    </linearGradient>
    <linearGradient id="hanko" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#E64632"/><stop offset="100%" stop-color="#B52112"/>
    </linearGradient>
  </defs>

  <!-- Authentic XP MessageBox outer frame -->
  <path d="M8,0 H512 A8,8 0 0 1 520,8 V168 H0 V8 A8,8 0 0 1 8,0 Z" fill="#0054E3"/>
  <path d="M8,0.5 H512 A7.5,7.5 0 0 1 519.5,8 V167.5 H0.5 V8 A7.5,7.5 0 0 1 8,0.5 Z" fill="none" stroke="#001E7A" stroke-width="1"/>
  <g clip-path="url(#tc)">
    <rect x="1" y="1" width="518" height="28" fill="url(#luna)"/>
    <rect x="8" y="2" width="504" height="1" fill="#8CC4FF" opacity=".65"/>
  </g>

  <!-- Mini red Japanese Omikuji shrine icon in titlebar -->
  <g transform="translate(10 6.5)">
    <rect x=".5" y=".5" width="16" height="16" rx="2.5" fill="url(#hanko)" stroke="#FFF5E8" stroke-width=".9"/>
    <text x="8.5" y="12.5" fill="#FFFDF7" font-family="'Yu Gothic', 'Meiryo', sans-serif" font-size="10.5" font-weight="700" text-anchor="middle">吉</text>
  </g>

  <text x="34" y="20.5" fill="#0A246A" font-family="Tahoma, Verdana, sans-serif" font-size="12.5" font-weight="700">Omikuji.exe — おみくじ · Daily Dev Fortune</text>
  <text x="33" y="19.5" fill="#FFFFFF" font-family="Tahoma, Verdana, sans-serif" font-size="12.5" font-weight="700">Omikuji.exe — おみくじ · Daily Dev Fortune</text>

  <!-- Close X button (authentic MessageBox only shows Close) -->
  <rect x="491" y="5" width="21" height="20" rx="3" fill="url(#btnR)" stroke="#FFFFFF" stroke-opacity=".9" stroke-width="1"/>
  <path d="M496.5 10l10 10m0-10l-10 10" stroke="#FFFFFF" stroke-width="2.1" stroke-linecap="round"/>

  <!-- Dialog Body (#ECE9D8) -->
  <rect x="3" y="29" width="514" height="136" fill="#ECE9D8"/>
  <path d="M3 29h514" stroke="#FFFFFF" stroke-width="1"/>

  <!-- Left: Traditional Japanese Vermilion Hanko Fortune Stamp -->
  <g transform="translate(20 46)">
    <rect x="0" y="0" width="54" height="62" rx="6" fill="#FFFDF5" stroke="#B52112" stroke-width="2.2"/>
    <rect x="4" y="4" width="46" height="54" rx="3" fill="none" stroke="#E04B38" stroke-width="1" opacity=".7"/>
    <text x="27" y="37" fill="#C42514" font-family="'Yu Gothic', 'Meiryo', 'MS Gothic', sans-serif" font-size="22" font-weight="700" text-anchor="middle">{e(kanji)}</text>
    <text x="27" y="52" fill="#8C1D11" font-family="Tahoma, Verdana, sans-serif" font-size="8.5" font-weight="700" text-anchor="middle" letter-spacing=".4">{e(romaji)}</text>
  </g>

  <!-- Right: Fortune Text -->
  <text x="90" y="59" fill="#0B2252" font-family="Tahoma, Verdana, sans-serif" font-size="13" font-weight="700">{e(romaji)} — {e(label)}</text>
  <text x="500" y="59" fill="#666666" font-family="Tahoma, Verdana, sans-serif" font-size="10" text-anchor="end">{day_key} · BO</text>
  <path d="M90 66h410" stroke="#D2CEBE" stroke-width="1"/>
  <text x="90" y="84" fill="#1C1C1C" font-family="Tahoma, Verdana, sans-serif" font-size="11.5">{e(line1)}</text>
  <text x="90" y="101" fill="#333333" font-family="Tahoma, Verdana, sans-serif" font-size="11.5">{e(line2)}</text>
  <text x="90" y="119" fill="#555555" font-family="Tahoma, Verdana, sans-serif" font-size="10.5">Lucky Stack: <tspan fill="#0046B8" font-weight="700">{e(lucky)}</tspan></text>

  <!-- Classic XP Default OK Button -->
  <rect x="218" y="133" width="84" height="22" rx="3" fill="url(#xpbtn)" stroke="#003C74" stroke-width="1.2"/>
  <rect x="219.5" y="134.5" width="81" height="19" rx="2" fill="none" stroke="#8CC4FF" stroke-width="1"/>
  <text x="260" y="148" fill="#111111" font-family="Tahoma, Verdana, sans-serif" font-size="11.5" font-weight="700" text-anchor="middle">OK</text>
</svg>
"""


def run_self_test() -> None:
    sample_days = [(f"2026-01-{d:02d}", d % 5) for d in range(1, 31)]
    streak, start, active = compute_streak(sample_days)
    assert streak == 4 and start == 0 and active == 24, (streak, start, active)
    now = dt.datetime(2026, 12, 30, 10, 0, tzinfo=BOLIVIA_TZ)
    ET.fromstring(render_defrag_svg(sample_days, 123, now))
    ET.fromstring(render_omikuji_svg(now))
    # Verify determinism on same date
    assert render_omikuji_svg(now) == render_omikuji_svg(now)
    print("Self-test PASSED")


def main() -> int:
    if "--test" in sys.argv:
        run_self_test()
        return 0

    now = dt.datetime.now(BOLIVIA_TZ)
    stats = fetch_github_stats(USER)
    days, total_commits = fetch_contributions(USER)

    hero_changed = update_hero_banner(stats, now)
    taskbar_changed = update_taskbar_year(now)
    defrag_xml = render_defrag_svg(days, total_commits, now)
    omikuji_xml = render_omikuji_svg(now)

    # Validate XML before writing to disk
    ET.fromstring(defrag_xml)
    ET.fromstring(omikuji_xml)
    ET.parse(HERO_SVG)

    DEFRAG_SVG.write_text(defrag_xml, encoding="utf-8")
    OMIKUJI_SVG.write_text(omikuji_xml, encoding="utf-8")

    print(
        f"Updated widgets for {USER} ({now.strftime('%Y-%m-%d')}): "
        f"repos={stats['public_repos']} stars={stats['stars']} "
        f"followers={stats['followers']} following={stats['following']} "
        f"commits_12m={total_commits} days={len(days)} hero_changed={hero_changed}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
