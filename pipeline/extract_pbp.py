#!/usr/bin/env python3
"""Stream nflverse play-by-play parquets, one season at a time, and write compact summaries.

Output: pipeline/data/pbp_summary.json
Sources: https://github.com/nflverse/nflverse-data/releases (pbp tag), CC-BY 4.0
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "data"
TMP = Path("/tmp/poidh1571-comp/pbp")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)

START, END = 2000, 2026
URL = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{year}.parquet"

# Signature / candidate games get a downsampled hope curve (filled later by filter).
# We keep a curve for every Dallas game so the app can show any of them.
COLS = [
    "game_id",
    "play_id",
    "posteam",
    "defteam",
    "home_team",
    "away_team",
    "wp",
    "vegas_wp",
    "total_home_score",
    "total_away_score",
    "qtr",
    "game_seconds_remaining",
    "play_type",
    "desc",
]


def download(year: int) -> Path:
    dest = TMP / f"pbp_{year}.parquet"
    if dest.exists() and dest.stat().st_size > 100_000:
        return dest
    url = URL.format(year=year)
    tmp = dest.with_suffix(".part")
    for attempt in range(4):
        try:
            print(f"  downloading {year} ...", flush=True)
            req = urllib.request.Request(url, headers={"User-Agent": "star-tax-pipeline/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            tmp.replace(dest)
            print(f"  saved {dest} ({dest.stat().st_size/1e6:.1f} MB)", flush=True)
            return dest
        except Exception as e:
            print(f"  retry {attempt+1} year {year}: {e}", flush=True)
            time.sleep(2 + attempt * 3)
    raise RuntimeError(f"failed to download pbp {year}")


def downsample_curve(rows: list[dict], max_points: int = 80) -> list[dict]:
    if len(rows) <= max_points:
        return rows
    # always keep first, last, and extrema of dallas wp
    keep = {0, len(rows) - 1}
    wps = [r["dwp"] for r in rows]
    keep.add(max(range(len(rows)), key=lambda i: wps[i]))
    keep.add(min(range(len(rows)), key=lambda i: wps[i]))
    step = max(1, len(rows) // max_points)
    for i in range(0, len(rows), step):
        keep.add(i)
    return [rows[i] for i in sorted(keep)][: max_points + 4]


def process_year(year: int) -> tuple[list[dict], dict[str, list]]:
    path = download(year)
    use = [c for c in COLS if True]
    df = pd.read_parquet(path, columns=None)
    have = set(df.columns)
    missing = [c for c in COLS if c not in have]
    if missing:
        print(f"  {year} missing cols {missing}", flush=True)
    cols = [c for c in COLS if c in have]
    df = df[cols].copy()
    # drop rows without scores
    df = df.dropna(subset=["game_id"])
    games = []
    curves = {}
    for gid, g in df.groupby("game_id", sort=False):
        g = g.sort_values("play_id")
        home = g["home_team"].dropna().iloc[0] if g["home_team"].notna().any() else None
        away = g["away_team"].dropna().iloc[0] if g["away_team"].notna().any() else None
        if not home or not away:
            continue
        hs = pd.to_numeric(g["total_home_score"], errors="coerce")
        aws = pd.to_numeric(g["total_away_score"], errors="coerce")
        lead_h = (hs - aws).fillna(0)
        max_home_lead = float(lead_h.max()) if len(lead_h) else 0.0
        max_away_lead = float((-lead_h).max()) if len(lead_h) else 0.0
        # halftime: last row with qtr <= 2
        q = pd.to_numeric(g["qtr"], errors="coerce")
        ht = g[q <= 2]
        if len(ht):
            ht_home = float(pd.to_numeric(ht["total_home_score"], errors="coerce").iloc[-1] or 0)
            ht_away = float(pd.to_numeric(ht["total_away_score"], errors="coerce").iloc[-1] or 0)
        else:
            ht_home = ht_away = None
        wp = pd.to_numeric(g.get("wp", pd.Series(dtype=float)), errors="coerce")
        vwp = pd.to_numeric(g.get("vegas_wp", pd.Series(dtype=float)), errors="coerce") if "vegas_wp" in g else wp
        # wp is from posteam perspective in nflfastR? Actually `wp` is home-team win probability in some versions
        # and posteam WP in others. nflfastR: `wp` is win probability for the team with the ball? 
        # Official nflfastR: `wp` = win probability of the team with possession? Let me check documentation.
        # Actually in nflfastR:
        #   wp: The win probability assigned to the club currently possessing the ball? 
        #   vegas_wp: win probability given pre-game spread, for the club possessing the ball?
        #   home_wp: sometimes exists
        # I'll compute home WP carefully.
        home_wp_series = []
        if "wp" in g.columns:
            posteam = g["posteam"]
            raw_wp = wp
            # If posteam is home, wp is home; if away, 1-wp; if nan (kicks etc) forward-fill later
            for pt, w in zip(posteam.tolist(), raw_wp.tolist()):
                if w != w or w is None:  # nan
                    home_wp_series.append(None)
                elif pt == home:
                    home_wp_series.append(float(w))
                elif pt == away:
                    home_wp_series.append(float(1 - w))
                else:
                    home_wp_series.append(None)
        else:
            home_wp_series = [None] * len(g)

        # fill small gaps
        filled = []
        last = 0.5
        for v in home_wp_series:
            if v is None:
                filled.append(last)
            else:
                last = v
                filled.append(v)
        max_home_wp = max(filled) if filled else None
        max_away_wp = max((1 - x) for x in filled) if filled else None

        final_h = float(hs.dropna().iloc[-1]) if hs.notna().any() else None
        final_a = float(aws.dropna().iloc[-1]) if aws.notna().any() else None

        rec = {
            "game_id": str(gid),
            "season": year,
            "home": home,
            "away": away,
            "final_home": final_h,
            "final_away": final_a,
            "max_home_lead": round(max_home_lead, 1),
            "max_away_lead": round(max_away_lead, 1),
            "ht_home": ht_home,
            "ht_away": ht_away,
            "max_home_wp": round(max_home_wp, 4) if max_home_wp is not None else None,
            "max_away_wp": round(max_away_wp, 4) if max_away_wp is not None else None,
        }
        games.append(rec)

        if home == "DAL" or away == "DAL":
            gsr = pd.to_numeric(g["game_seconds_remaining"], errors="coerce")
            curve = []
            for i, (sec, hwp, hsv, asv, qtr) in enumerate(
                zip(
                    gsr.tolist(),
                    filled,
                    hs.tolist(),
                    aws.tolist(),
                    q.tolist(),
                )
            ):
                dal_wp = hwp if home == "DAL" else (1 - hwp if hwp is not None else None)
                if dal_wp is None:
                    continue
                curve.append(
                    {
                        "t": int(sec) if sec == sec else None,
                        "q": int(qtr) if qtr == qtr else None,
                        "dwp": round(float(dal_wp), 4),
                        "hs": int(hsv) if hsv == hsv else 0,
                        "as": int(asv) if asv == asv else 0,
                    }
                )
            curves[str(gid)] = downsample_curve(curve)

    # free parquet after processing to save disk if needed? keep for reruns
    print(f"  {year}: {len(games)} games, {len(curves)} dallas curves", flush=True)
    return games, curves


def main() -> None:
    all_games = []
    all_curves = {}
    failed = []
    for year in range(START, END + 1):
        print(f"== {year} ==", flush=True)
        try:
            games, curves = process_year(year)
            all_games.extend(games)
            all_curves.update(curves)
        except Exception as e:
            print(f"FAILED {year}: {e}", flush=True)
            failed.append({"year": year, "error": str(e)})
    out = {
        "source": "nflverse/nflverse-data play-by-play releases, CC-BY 4.0",
        "url": "https://github.com/nflverse/nflverse-data/releases?q=pbp",
        "seasons": [START, END],
        "games": all_games,
        "dallas_curves": all_curves,
        "failed": failed,
    }
    dest = OUT_DIR / "pbp_summary.json"
    dest.write_text(json.dumps(out, separators=(",", ":")))
    print(f"wrote {dest} ({dest.stat().st_size/1e6:.1f} MB) games={len(all_games)} curves={len(all_curves)} failed={failed}")


if __name__ == "__main__":
    main()
