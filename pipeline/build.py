#!/usr/bin/env python3
"""Build the Star Tax dataset from public sources.

Inputs (pipeline/data/):
  - games.csv          nflverse/nfldata, CC-BY 4.0
  - win_totals.csv     parsed from Sports Odds History / Covers (2000–2026)
  - pbp_summary.json   compact nflverse play-by-play summaries (optional)
  - dallas_curves.json Dallas hope curves from nflfastR home_wp (optional)

Output: web/public/data/star-tax.json
"""
from __future__ import annotations

import json
import math
import urllib.request
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
WEB_OUT = ROOT.parent / "web" / "public" / "data"
WEB_OUT.mkdir(parents=True, exist_ok=True)

GAMES_URL = "https://github.com/nflverse/nfldata/raw/master/data/games.csv"
FRANCHISE = {"STL": "LA", "SD": "LAC", "OAK": "LV"}
START, END_COMPLETE, LIVE = 2000, 2025, 2026

TEAM_NAMES = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
    "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
    "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs", "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers",
    "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
    "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
    "SEA": "Seattle Seahawks", "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers",
    "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
}

NFC_EAST = {"DAL", "PHI", "NYG", "WAS"}
WIN_TOTAL_NAME = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LA", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}


def fr(t: str) -> str:
    return FRANCHISE.get(t, t)


def thanksgiving_date(year: int) -> date:
    """Fourth Thursday of November."""
    d = date(year, 11, 1)
    first_thu = 1 + (3 - d.weekday()) % 7
    return date(year, 11, first_thu + 21)


def result_for(team: str, r) -> str:
    if r.home == team:
        if r.hs > r.ascore:
            return "W"
        if r.hs < r.ascore:
            return "L"
        return "T"
    if r.ascore > r.hs:
        return "W"
    if r.ascore < r.hs:
        return "L"
    return "T"


def margin_for(team: str, r) -> int:
    return int(r.hs - r.ascore) if r.home == team else int(r.ascore - r.hs)


def implied_ml(ml) -> float | None:
    try:
        n = float(ml)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(n) or n == 0:
        return None
    return 100.0 / (n + 100.0) if n > 0 else abs(n) / (abs(n) + 100.0)


def is_favored(team: str, r) -> bool | None:
    sl = r.spread_line
    if pd.isna(sl):
        return None
    return (sl > 0) if r.home == team else (sl < 0)


def team_spread(team: str, r) -> float | None:
    """Points this team is favored by (positive = favored)."""
    sl = r.spread_line
    if pd.isna(sl):
        return None
    sl = float(sl)
    return sl if r.home == team else -sl


def is_primetime(r) -> bool:
    wd = str(r.weekday)
    if wd in {"Monday", "Thursday"}:
        return True
    if wd == "Sunday":
        gt = str(r.gametime) if pd.notna(r.gametime) else ""
        # Sunday Night and late windows typically 20:00+ or 19:00+ CT; nflverse is local/ET style HH:MM
        try:
            hh = int(gt.split(":")[0])
            return hh >= 19
        except (ValueError, AttributeError):
            return False
    return wd in {"Saturday"} and str(r.game_type) != "REG"  # playoff Saturday often national


def ensure_games() -> Path:
    dest = DATA / "games.csv"
    if dest.exists() and dest.stat().st_size > 100_000:
        return dest
    print("downloading games.csv ...")
    req = urllib.request.Request(GAMES_URL, headers={"User-Agent": "star-tax-pipeline/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        f.write(r.read())
    return dest


def load_games() -> pd.DataFrame:
    df = pd.read_csv(ensure_games())
    df["home"] = df.home_team.map(fr)
    df["away"] = df.away_team.map(fr)
    df["hs"] = pd.to_numeric(df.home_score, errors="coerce")
    df["ascore"] = pd.to_numeric(df.away_score, errors="coerce")
    df["spread_line"] = pd.to_numeric(df.spread_line, errors="coerce")
    df["gameday_d"] = pd.to_datetime(df.gameday, errors="coerce").dt.date
    played = df[df.hs.notna() & df.ascore.notna()].copy()
    return played


def season_table(played: pd.DataFrame, start=START, end=END_COMPLETE) -> pd.DataFrame:
    rows = []
    sl = played[played.season.between(start, end)]
    for season, gseason in sl.groupby("season"):
        teams = set(gseason.home) | set(gseason.away)
        po_s = gseason[gseason.game_type != "REG"]
        con_s = gseason[gseason.game_type == "CON"]
        sb_s = gseason[gseason.game_type == "SB"]
        for team in teams:
            rg = gseason[(gseason.game_type == "REG") & ((gseason.home == team) | (gseason.away == team))]
            w = sum(result_for(team, r) == "W" for _, r in rg.iterrows())
            l = sum(result_for(team, r) == "L" for _, r in rg.iterrows())
            t = sum(result_for(team, r) == "T" for _, r in rg.iterrows())
            pog = po_s[(po_s.home == team) | (po_s.away == team)]
            powins = sum(result_for(team, r) == "W" for _, r in pog.iterrows())
            poloss = sum(result_for(team, r) == "L" for _, r in pog.iterrows())
            made_po = len(pog) > 0
            made_con = len(con_s[(con_s.home == team) | (con_s.away == team)]) > 0
            sb_g = sb_s[(sb_s.home == team) | (sb_s.away == team)]
            made_sb = len(sb_g) > 0
            won_sb = bool(made_sb and result_for(team, sb_g.iloc[0]) == "W")
            rows.append(
                dict(
                    team=team, season=int(season), w=w, l=l, t=t,
                    made_po=made_po, powins=powins, poloss=poloss,
                    made_con=made_con, made_sb=made_sb, won_sb=won_sb,
                )
            )
    return pd.DataFrame(rows)


def conversion_rates(S: pd.DataFrame) -> dict:
    rates = {}
    for w, g in S.groupby("w"):
        rates[int(w)] = {
            "n": int(len(g)),
            "p_con": float(g.made_con.mean()),
            "p_po_win": float((g.powins > 0).mean()),
            "p_sb": float(g.made_sb.mean()),
            "p_title": float(g.won_sb.mean()),
            "avg_powins": float(g.powins.mean()),
        }
    return rates


def team_tax(S: pd.DataFrame, rates: dict) -> pd.DataFrame:
    rows = []
    for team, g in S.groupby("team"):
        e_con = e_sb = e_pow = e_title = 0.0
        for _, r in g.iterrows():
            rt = rates.get(int(r.w))
            if not rt:
                continue
            e_con += rt["p_con"]
            e_sb += rt["p_sb"]
            e_pow += rt["avg_powins"]
            e_title += rt["p_title"]
        wins = int(g.w.sum())
        powins = int(g.powins.sum())
        rows.append(
            {
                "team": team,
                "name": TEAM_NAMES.get(team, team),
                "wins": wins,
                "losses": int(g.l.sum()),
                "ties": int(g.t.sum()),
                "ten": int((g.w >= 10).sum()),
                "twelve": int((g.w >= 12).sum()),
                "po_seasons": int(g.made_po.sum()),
                "powins": powins,
                "poloss": int(g.poloss.sum()),
                "con": int(g.made_con.sum()),
                "sb": int(g.made_sb.sum()),
                "titles": int(g.won_sb.sum()),
                "wins_per_powin": (wins / powins) if powins else None,
                "exp_con": round(e_con, 2),
                "gap_con": round(e_con - int(g.made_con.sum()), 2),
                "exp_sb": round(e_sb, 2),
                "gap_sb": round(e_sb - int(g.made_sb.sum()), 2),
                "exp_powins": round(e_pow, 2),
                "gap_powins": round(e_pow - powins, 2),
                "exp_titles": round(e_title, 2),
                "gap_titles": round(e_title - int(g.won_sb.sum()), 2),
            }
        )
    T = pd.DataFrame(rows).sort_values(["gap_con", "gap_powins"], ascending=False)
    T["rank_gap_con"] = range(1, len(T) + 1)
    T2 = T.sort_values("gap_sb", ascending=False)
    rank_sb = {t: i + 1 for i, t in enumerate(T2.team)}
    T["rank_gap_sb"] = T.team.map(rank_sb)
    return T.reset_index(drop=True)


def game_dict(team: str, r, extra=None) -> dict:
    opp = r.away if r.home == team else r.home
    home = r.home == team
    d = {
        "game_id": str(r.game_id) if "game_id" in r and pd.notna(r.game_id) else None,
        "season": int(r.season),
        "week": int(r.week) if pd.notna(r.week) else None,
        "date": str(r.gameday) if pd.notna(r.gameday) else None,
        "weekday": str(r.weekday) if pd.notna(r.weekday) else None,
        "type": str(r.game_type),
        "opponent": opp,
        "opponent_name": TEAM_NAMES.get(opp, opp),
        "home": bool(home),
        "score_for": int(r.hs if home else r.ascore),
        "score_against": int(r.ascore if home else r.hs),
        "result": result_for(team, r),
        "margin": margin_for(team, r),
        "spread": team_spread(team, r),
        "favored": is_favored(team, r),
        "primetime": is_primetime(r),
        "div": bool(r.div_game) if pd.notna(r.div_game) else (opp in NFC_EAST if team == "DAL" else None),
        "qb": (r.home_qb_name if home else r.away_qb_name) if pd.notna(r.home_qb_name if home else r.away_qb_name) else None,
        "pfr": f"https://www.pro-football-reference.com/boxscores/{r.pfr}.htm" if "pfr" in r and pd.notna(getattr(r, "pfr", None)) else None,
    }
    if extra:
        d.update(extra)
    return d


def main() -> None:
    played = load_games()
    S = season_table(played)
    rates = conversion_rates(S)
    tax = team_tax(S, rates)

    # 10+ and 12+ league conversion
    ten = S[S.w >= 10]
    twelve = S[S.w >= 12]
    headlines = {
        "complete_seasons": [START, END_COMPLETE],
        "live_season": LIVE,
        "league_ten_plus": {
            "n": int(len(ten)),
            "p_con": round(float(ten.made_con.mean()), 4),
            "p_po_win": round(float((ten.powins > 0).mean()), 4),
            "p_sb": round(float(ten.made_sb.mean()), 4),
        },
        "league_twelve_plus": {
            "n": int(len(twelve)),
            "p_con": round(float(twelve.made_con.mean()), 4),
            "p_po_win": round(float((twelve.powins > 0).mean()), 4),
            "p_sb": round(float(twelve.made_sb.mean()), 4),
        },
        "never_reached_con": sorted(
            set(S.team.unique()) - set(S[S.made_con].team.unique())
        ),
    }

    dal_s = S[S.team == "DAL"].sort_values("season")
    dal_played = played[(played.season >= START) & ((played.home == "DAL") | (played.away == "DAL"))].copy()
    dal_played["res"] = dal_played.apply(lambda r: result_for("DAL", r), axis=1)
    dal_played["is_tg"] = [
        (d == thanksgiving_date(int(s))) if pd.notna(d) else False
        for d, s in zip(dal_played.gameday_d, dal_played.season)
    ]

    # Season-by-season Dallas log (include 2026)
    live_S = season_table(played, START, LIVE)
    dal_live = live_S[live_S.team == "DAL"].sort_values("season")

    # win totals
    wt = pd.read_csv(DATA / "win_totals.csv")
    wt["team_abbr"] = wt.team.map(WIN_TOTAL_NAME)
    wt_map = {(r.team_abbr, int(r.season)): r for _, r in wt.iterrows() if pd.notna(r.team_abbr)}

    seasons = []
    for _, r in dal_live.iterrows():
        key = ("DAL", int(r.season))
        line = wt_map.get(key)
        seasons.append(
            {
                "season": int(r.season),
                "w": int(r.w),
                "l": int(r.l),
                "t": int(r.t),
                "made_po": bool(r.made_po),
                "powins": int(r.powins),
                "poloss": int(r.poloss),
                "made_con": bool(r.made_con),
                "complete": int(r.season) <= END_COMPLETE,
                "preseason_line": None if line is None or pd.isna(line.line) else float(line.line),
                "preseason_actual_wins_book": None if line is None or pd.isna(line.actual) else float(line.actual),
                "preseason_result": None if line is None or not isinstance(line.result, str) else line.result,
                "beat_line": (
                    None
                    if line is None or pd.isna(line.line) or int(r.season) > END_COMPLETE
                    else int(r.w) > float(line.line)
                ),
                "golden": bool(r.w >= 10 and r.powins == 0 and int(r.season) <= END_COMPLETE),
                "exp_con": None if int(r.season) > END_COMPLETE else round(rates.get(int(r.w), {}).get("p_con", 0), 3),
            }
        )

    # Over + zero playoff wins, 2000-2025, all teams
    over_zero = []
    for _, r in S.iterrows():
        line = wt_map.get((r.team, int(r.season)))
        if line is None or pd.isna(line.line):
            continue
        beat = int(r.w) > float(line.line)
        if beat and int(r.powins) == 0:
            over_zero.append((r.team, int(r.season), int(r.w), float(line.line), bool(r.made_po)))
    oz_counts = defaultdict(int)
    for team, *_ in over_zero:
        oz_counts[team] += 1
    over_zero_rank = sorted(oz_counts.items(), key=lambda kv: (-kv[1], kv[0]))

    # Thanksgiving
    tg = dal_played[dal_played.is_tg].sort_values("gameday")
    thanksgiving = {
        "n": int(len(tg)),
        "wins": int((tg.res == "W").sum()),
        "losses": int((tg.res == "L").sum()),
        "ties": int((tg.res == "T").sum()),
        "as_favorite_losses": int(sum(is_favored("DAL", r) is True and r.res == "L" for _, r in tg.iterrows())),
        "games": [game_dict("DAL", r, {"thanksgiving": True}) for _, r in tg.iterrows()],
    }

    # Playoff games
    po = dal_played[(dal_played.game_type != "REG") & (dal_played.season <= END_COMPLETE)].sort_values("gameday")
    playoffs = [game_dict("DAL", r) for _, r in po.iterrows()]

    # QBs
    qbs = []
    seen = set()
    for _, r in dal_played.iterrows():
        name = r.home_qb_name if r.home == "DAL" else r.away_qb_name
        if pd.notna(name) and name not in seen:
            seen.add(name)
            qbs.append(name)

    # PBP summaries
    pbp_games = {}
    pbp_path = DATA / "pbp_summary.json"
    if pbp_path.exists():
        raw = json.loads(pbp_path.read_text())
        for g in raw.get("games", []):
            pbp_games[g["game_id"]] = g

    def attach_pbp(gd: dict) -> dict:
        g = pbp_games.get(gd.get("game_id") or "")
        if not g:
            return gd
        home = gd["home"]
        max_lead = g["max_home_lead"] if home else g["max_away_lead"]
        max_wp = g["max_home_wp"] if home else g["max_away_wp"]
        ht_for = g["ht_home"] if home else g["ht_away"]
        ht_against = g["ht_away"] if home else g["ht_home"]
        gd["max_lead"] = max_lead
        gd["max_wp"] = max_wp
        gd["ht_for"] = ht_for
        gd["ht_against"] = ht_against
        gd["blown_double_digit"] = bool(gd["result"] == "L" and (max_lead or 0) >= 10)
        gd["blown_14"] = bool(gd["result"] == "L" and (max_lead or 0) >= 14)
        gd["blown_80wp"] = bool(gd["result"] == "L" and (max_wp or 0) >= 0.80)
        gd["blown_90wp"] = bool(gd["result"] == "L" and (max_wp or 0) >= 0.90)
        return gd

    thanksgiving["games"] = [attach_pbp(g) for g in thanksgiving["games"]]
    playoffs = [attach_pbp(g) for g in playoffs]

    # League-wide blown leads (complete seasons + live played)
    blown = {t: {"lead10": 0, "lead14": 0, "wp80": 0, "wp90": 0, "tg_lead14": 0, "po_wp80": 0} for t in TEAM_NAMES}
    # need game_type, date for each pbp game — join to played
    played_by_id = {str(r.game_id): r for _, r in played.iterrows()}
    for gid, g in pbp_games.items():
        r = played_by_id.get(gid)
        if r is None:
            continue
        if int(g["season"]) < START:
            continue
        # final already in pbp
        if g["final_home"] is None or g["final_away"] is None:
            continue
        home_won = g["final_home"] > g["final_away"]
        away_won = g["final_away"] > g["final_home"]
        is_tg = False
        if r is not None and pd.notna(r.gameday_d):
            is_tg = r.gameday_d == thanksgiving_date(int(r.season) if r.gameday_d.month == 11 else int(g["season"]))
        po_game = r is not None and r.game_type != "REG"
        # home
        ht = fr(g["home"])
        at = fr(g["away"])
        if not home_won and ht in blown:
            if (g["max_home_lead"] or 0) >= 10:
                blown[ht]["lead10"] += 1
            if (g["max_home_lead"] or 0) >= 14:
                blown[ht]["lead14"] += 1
                if is_tg:
                    blown[ht]["tg_lead14"] += 1
            if (g["max_home_wp"] or 0) >= 0.80:
                blown[ht]["wp80"] += 1
                if po_game:
                    blown[ht]["po_wp80"] += 1
            if (g["max_home_wp"] or 0) >= 0.90:
                blown[ht]["wp90"] += 1
        if not away_won and at in blown:
            if (g["max_away_lead"] or 0) >= 10:
                blown[at]["lead10"] += 1
            if (g["max_away_lead"] or 0) >= 14:
                blown[at]["lead14"] += 1
                if is_tg:
                    blown[at]["tg_lead14"] += 1
            if (g["max_away_wp"] or 0) >= 0.80:
                blown[at]["wp80"] += 1
                if po_game:
                    blown[at]["po_wp80"] += 1
            if (g["max_away_wp"] or 0) >= 0.90:
                blown[at]["wp90"] += 1

    # Dallas painful losses ranked
    dal_losses = dal_played[dal_played.res == "L"].copy()
    painful = []
    for _, r in dal_losses.iterrows():
        gd = attach_pbp(game_dict("DAL", r, {"thanksgiving": bool(r.is_tg)}))
        # crash score: documented, not a mystery
        score = 0.0
        if gd.get("max_wp"):
            score += max(0, gd["max_wp"] - 0.5) * 40
        if gd.get("max_lead"):
            score += max(0, gd["max_lead"]) * 0.8
        if gd["type"] != "REG":
            score += 25 if gd["type"] == "DIV" else 20 if gd["type"] == "WC" else 30
        if gd.get("thanksgiving"):
            score += 18
        if gd.get("favored"):
            score += 8
            if gd.get("spread") and gd["spread"] >= 7:
                score += 6
        if gd.get("primetime") and not gd.get("thanksgiving"):
            score += 6
        if gd.get("div"):
            score += 5
        gd["crash"] = round(score, 2)
        painful.append(gd)
    painful.sort(key=lambda x: -x["crash"])

    # Select hope curves for top crashes + all playoff losses + all TG losses + 90wp blows
    want_ids = set()
    for g in painful:
        if g.get("game_id") and (
            g in painful[:18]
            or g["type"] != "REG"
            or g.get("thanksgiving")
            or g.get("blown_90wp")
            or g.get("blown_14")
        ):
            want_ids.add(g["game_id"])
    curves = {}
    cpath = DATA / "dallas_curves.json"
    if cpath.exists():
        allc = json.loads(cpath.read_text()).get("curves", {})
        for gid in want_ids:
            if gid in allc:
                curves[gid] = allc[gid]

    # 2026 live snapshot
    d26 = dal_played[dal_played.season == LIVE]
    live = {
        "season": LIVE,
        "record": {
            "w": int((d26.res == "W").sum()),
            "l": int((d26.res == "L").sum()),
            "t": int((d26.res == "T").sum()),
            "played": int(len(d26)),
        },
        "preseason_line": 9.5,
        "games": [attach_pbp(game_dict("DAL", r, {"thanksgiving": bool(r.is_tg)})) for _, r in d26.sort_values("gameday").iterrows()],
    }
    # confirm preseason line from file
    line26 = wt_map.get(("DAL", LIVE))
    if line26 is not None and pd.notna(line26.line):
        live["preseason_line"] = float(line26.line)

    # attach blown counts to tax rows
    tax_rows = tax.to_dict(orient="records")
    for row in tax_rows:
        b = blown.get(row["team"], {})
        row["blown_lead10"] = b.get("lead10", 0)
        row["blown_lead14"] = b.get("lead14", 0)
        row["blown_wp80"] = b.get("wp80", 0)
        row["blown_wp90"] = b.get("wp90", 0)

    dal_tax = next(r for r in tax_rows if r["team"] == "DAL")

    # 2000-2025 dallas regular season / playoff totals
    dal_reg = dal_played[(dal_played.game_type == "REG") & (dal_played.season <= END_COMPLETE)]
    dal_po = dal_played[(dal_played.game_type != "REG") & (dal_played.season <= END_COMPLETE)]

    # Cross-sport (verified from Wikipedia champion lists, fetched 2026-11-29)
    cross_sport = [
        {
            "name": "Dallas Cowboys",
            "league": "NFL",
            "last_title": "Super Bowl XXX, January 28, 1996 (1995 season)",
            "last_title_year": 1996,
            "hook": "5 Super Bowl titles, then 0 NFC Championship games since January 14, 1996. A typical team with Dallas's 2000–2025 regular-season résumé would have reached 3.7 conference title games.",
            "status": "self",
        },
        {
            "name": "Toronto Maple Leafs",
            "league": "NHL",
            "last_title": "Stanley Cup, 1967",
            "last_title_year": 1967,
            "hook": "The longest active drought among the original Original Six. A longer wait than Dallas — and the closest cousin in 'this is our year' culture. They have still reached conference finals in the modern era; Dallas has not reached that round since January 1996.",
            "status": "peer",
            "source": "https://en.wikipedia.org/wiki/List_of_Stanley_Cup_champions",
        },
        {
            "name": "New York Knicks",
            "league": "NBA",
            "last_title": "NBA championship, 2026",
            "last_title_year": 2026,
            "hook": "The Knicks went 53 years between titles (1973–2026), then won the 2026 Finals 4–1 over the Spurs, with Jalen Brunson as Finals MVP. Proof that even a half-century drought can end — which is exactly why Cowboys fans still buy the next September.",
            "status": "ended",
            "source": "https://en.wikipedia.org/wiki/List_of_NBA_champions",
        },
        {
            "name": "Chicago Cubs",
            "league": "MLB",
            "last_title": "World Series, 2016",
            "last_title_year": 2016,
            "hook": "108 years, then a 4–3 win over Cleveland in 2016. Another drought that actually ended.",
            "status": "ended",
            "source": "https://en.wikipedia.org/wiki/List_of_World_Series_champions",
        },
        {
            "name": "Boston Red Sox",
            "league": "MLB",
            "last_title": "World Series, 2018 (also 2004, 2007, 2013)",
            "last_title_year": 2018,
            "hook": "86 years (1918–2004) before the curse broke. Not a current drought — a reminder that 'always almost' can become 'finally.'",
            "status": "ended",
            "source": "https://en.wikipedia.org/wiki/List_of_World_Series_champions",
        },
        {
            "name": "Seattle Mariners",
            "league": "MLB",
            "last_title": "Never reached a World Series (franchise began 1977)",
            "last_title_year": None,
            "hook": "The only current MLB franchise that has never appeared in a World Series. Different flavor of pain: Dallas reaches the dance and leaves early; Seattle has never reached the last dance at all.",
            "status": "peer",
            "source": "https://en.wikipedia.org/wiki/List_of_World_Series_champions",
        },
        {
            "name": "Los Angeles Clippers",
            "league": "NBA",
            "last_title": "Never won an NBA championship",
            "last_title_year": None,
            "hook": "A big-market club that has never taken a title. They have reached conference finals; the Cowboys have not done the football equivalent since the 1995 season.",
            "status": "peer",
            "source": "https://en.wikipedia.org/wiki/List_of_NBA_champions",
        },
        {
            "name": "Minnesota Vikings",
            "league": "NFL",
            "last_title": "No Super Bowl titles (0–4 in Super Bowls)",
            "last_title_year": None,
            "hook": "The classic NFL almost-franchise — but they have reached 3 conference championship games since 2000. Dallas, with more regular-season wins in that span, has reached 0.",
            "status": "nfl-peer",
            "source": "https://en.wikipedia.org/wiki/List_of_Super_Bowl_champions",
        },
        {
            "name": "Buffalo Bills",
            "league": "NFL",
            "last_title": "No Super Bowl titles (lost four straight, 1990–1993 seasons)",
            "last_title_year": None,
            "hook": "Four Super Bowl losses in a row is a unique scar. Since 2000 they have still reached 2 conference title games. Dallas: 0.",
            "status": "nfl-peer",
            "source": "https://en.wikipedia.org/wiki/List_of_Super_Bowl_champions",
        },
        {
            "name": "Manchester United",
            "league": "English football",
            "last_title": "Premier League, 2012–13",
            "last_title_year": 2013,
            "hook": "A global megaclub whose last league title was 2012–13. Arsenal, another 'always almost' side, actually won the 2025–26 title. Dynasties do come back — just not automatically.",
            "status": "peer",
            "source": "https://en.wikipedia.org/wiki/List_of_English_football_champions",
        },
    ]

    out = {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "title": "The Star Tax",
        "subtitle": "How much extra Dallas Cowboys fans have paid, in hope, since 2000.",
        "headline": {
            "expected_con": dal_tax["exp_con"],
            "actual_con": dal_tax["con"],
            "gap_con": dal_tax["gap_con"],
            "rank_gap_con": int(dal_tax["rank_gap_con"]),
            "teams": 32,
            "expected_sb": dal_tax["exp_sb"],
            "actual_sb": dal_tax["sb"],
            "ten_win_seasons": dal_tax["ten"],
            "twelve_win_seasons": dal_tax["twelve"],
            "playoff_wins": dal_tax["powins"],
            "playoff_losses": dal_tax["poloss"],
            "playoff_seasons": dal_tax["po_seasons"],
            "reg_wins": dal_tax["wins"],
            "reg_losses": dal_tax["losses"],
            "reg_ties": dal_tax["ties"],
            "wins_per_playoff_win": dal_tax["wins_per_powin"],
            "golden_years": [s["season"] for s in seasons if s["golden"]],
            "over_zero_playoff_wins": oz_counts.get("DAL", 0),
            "over_zero_rank": 1 + [t for t, _ in over_zero_rank].index("DAL") if "DAL" in oz_counts else None,
            "over_zero_league_leader": over_zero_rank[0] if over_zero_rank else None,
            "starting_qbs": len(qbs),
            "thanksgiving_record": [thanksgiving["wins"], thanksgiving["losses"], thanksgiving["ties"]],
            "last_super_bowl": {
                "name": "Super Bowl XXX",
                "date": "1996-01-28",
                "score": "Cowboys 27, Steelers 17",
                "site": "Sun Devil Stadium, Tempe, Arizona",
            },
            "last_conference_title_game": {
                "date": "1996-01-14",
                "result": "Cowboys 38, Packers 27",
                "round": "NFC Championship (1995 season)",
            },
        },
        "headlines": headlines,
        "conversion_rates": {str(k): v for k, v in sorted(rates.items())},
        "teams": tax_rows,
        "dallas_seasons": seasons,
        "playoffs": playoffs,
        "thanksgiving": thanksgiving,
        "painful_losses": painful[:40],
        "curves": curves,
        "live_2026": live,
        "quarterbacks": sorted(qbs),
        "over_zero_seasons": [
            {"team": t, "season": s, "wins": w, "line": line, "made_po": po}
            for t, s, w, line, po in over_zero
            if t == "DAL"
        ],
        "over_zero_counts": [{"team": t, "name": TEAM_NAMES[t], "n": n} for t, n in over_zero_rank],
        "blown_leads": {t: blown[t] for t in TEAM_NAMES},
        "cross_sport": cross_sport,
        "sources": [
            {
                "name": "nflverse/nfldata games.csv",
                "url": "https://github.com/nflverse/nfldata",
                "license": "CC-BY 4.0",
                "used_for": "Scores, dates, game types, spreads, moneylines, quarterbacks, stadiums, 1999–2026.",
            },
            {
                "name": "nflverse play-by-play (nflfastR model)",
                "url": "https://github.com/nflverse/nflverse-data/releases",
                "license": "CC-BY 4.0",
                "used_for": "In-game leads, halftime scores, and home-team win probability (home_wp) for hope curves and blown-lead counts, 2000–2026.",
            },
            {
                "name": "Sports Odds History (Covers) preseason win totals",
                "url": "https://www.sportsoddshistory.com/nfl-regular-season-win-total-results-by-team/",
                "license": "public web tables, cited",
                "used_for": "Preseason regular-season win totals and over/under results, 2000–2026 (2026 line only; season in progress).",
            },
            {
                "name": "Wikipedia: List of Super Bowl champions",
                "url": "https://en.wikipedia.org/wiki/List_of_Super_Bowl_champions",
                "used_for": "Super Bowl XXX date and score; last titles for other NFL franchises.",
            },
            {
                "name": "Wikipedia: 1995–96 NFL playoffs",
                "url": "https://en.wikipedia.org/wiki/1995%E2%80%9396_NFL_playoffs",
                "used_for": "NFC Championship date, January 14, 1996, Cowboys 38, Packers 27.",
            },
            {
                "name": "Wikipedia: List of Dallas Cowboys seasons",
                "url": "https://en.wikipedia.org/wiki/List_of_Dallas_Cowboys_seasons",
                "used_for": "Confirmation that Dallas has not played an NFC Championship game since the 1995 season.",
            },
            {
                "name": "Wikipedia championship lists (NHL, NBA, MLB, English football)",
                "url": "https://en.wikipedia.org/wiki/List_of_Stanley_Cup_champions",
                "used_for": "Cross-sport droughts and recently ended droughts (including the Knicks' 2026 title), fetched November 29, 2026.",
            },
            {
                "name": "Pro-Football-Reference box scores",
                "url": "https://www.pro-football-reference.com/",
                "used_for": "Outbound links to official box scores for individual games.",
            },
        ],
        "methods": {
            "window": "The Star Tax index uses 26 complete seasons, 2000–2025. The 2026 season is shown as a live chapter and is not in the index.",
            "hope_tax": "For every team-season, look up how often all 32 franchises with that many regular-season wins reached a conference championship game, a Super Bowl, or won a playoff game. Sum those league rates over a team's seasons. The gap between that expectation and what actually happened is the Hope Tax. No editorial weights.",
            "golden": "A golden year is a 10-or-more-win regular season with zero playoff wins, 2000–2025.",
            "over_zero": "A season counts if the team's regular-season wins finished strictly above its preseason Vegas win total and the team won zero playoff games. Ties in the 2025 Cowboys' 7–9–1 record are not counted as half-wins; Sports Odds History logged 7 wins and an Under vs. a 7.5 line.",
            "thanksgiving": "The NFL Thanksgiving game is the fourth Thursday of November. Other Thursday games in November are not counted.",
            "wp": "Win probability is nflfastR home_wp, converted to Dallas's perspective. A blown 80% or 90% lead is a loss after Dallas's in-game win probability reached that threshold at least once.",
            "leads": "Maximum lead is the largest score differential in the play-by-play file, including extra time.",
            "franchises": "Relocations are merged: St. Louis Rams → LA, San Diego Chargers → LAC, Oakland Raiders → LV. The Houston Texans enter in 2002.",
            "spreads": "nflverse spread_line is positive when the home team is favored. A 'favorite loss' is a defeat in a game where that spread favored Dallas.",
            "limitations": "Playoff formats changed in 2020 (14-team field). Conversion rates mix both eras. Preseason win totals are book lines, not a poll of fans. The Hope Tax is an argument built from real rates, not a law of football. 2026 games after November 26 were still unplayed when this dataset was built.",
        },
        "disclaimer": "Independent fan analysis. Not affiliated with the National Football League or the Dallas Cowboys. No official marks or logos are used.",
    }

    dest = WEB_OUT / "star-tax.json"
    dest.write_text(json.dumps(out, allow_nan=False, separators=(",", ":")))
    print(f"wrote {dest} ({dest.stat().st_size/1024:.0f} KB)")
    print("DAL tax:", {k: dal_tax[k] for k in ("wins", "powins", "con", "exp_con", "gap_con", "rank_gap_con", "ten", "twelve")})
    print("golden", [s["season"] for s in seasons if s["golden"]])
    print("over-zero DAL", oz_counts.get("DAL"), "rank", 1 + [t for t, _ in over_zero_rank].index("DAL"))
    print("TG", thanksgiving["n"], thanksgiving["wins"], thanksgiving["losses"])
    print("curves", len(curves), "painful", len(painful), "qbs", len(qbs))
    print("2026", live["record"], "line", live["preseason_line"])


if __name__ == "__main__":
    main()
