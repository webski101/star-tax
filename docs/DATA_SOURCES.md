# Data sources

Every number on The Star Tax is computed from public files. Nothing is invented. Rebuild with `python3 pipeline/build.py` after placing (or letting the script download) the inputs in `pipeline/data/`.

## NFL game results

- File: [nflverse/nfldata `data/games.csv`](https://github.com/nflverse/nfldata)
- License: CC-BY 4.0
- Used for: scores, dates, weekdays, game types (regular season, Wild Card, Divisional, conference, Super Bowl), closing spreads, moneylines, listed starting quarterbacks, Pro-Football-Reference IDs, 1999 through the in-progress 2026 season.
- Relocations are merged: STL → LA, SD → LAC, OAK → LV. The Texans enter in 2002.

The complete-season index covers **2000–2025**. Games from **2026** are a live chapter and are excluded from the Hope Tax ranking.

## Play-by-play leads and win probability

- Files: [nflverse/nflverse-data play-by-play releases](https://github.com/nflverse/nflverse-data/releases) (`play_by_play_YYYY.parquet`)
- License: CC-BY 4.0
- Used for: maximum score differential, halftime score, and `home_wp` (the nflfastR home-team win probability), converted to Dallas’s perspective for hope curves.
- Helper scripts: `pipeline/extract_pbp.py`, then a `home_wp` curve pass written to `dallas_curves.json`.

A blown 80% or 90% lead is a loss after that team’s in-game win probability reached the threshold at least once.

## Preseason win totals

- Source: [Sports Odds History (Covers) regular-season win total results by team](https://www.sportsoddshistory.com/nfl-regular-season-win-total-results-by-team/), including the [2000s](https://www.sportsoddshistory.com/nfl-regular-season-win-total-results-by-team-2000s/) and [2010s](https://www.sportsoddshistory.com/nfl-regular-season-win-total-results-by-team-2010s/) tables
- Parsed into `pipeline/data/win_totals.csv`
- 2026 is a published line only; the season is still in progress
- The 2025 Cowboys finished 7–9–1. The table records 7 wins and an Under against a 7.5 line (ties were not counted as half-wins)

## Championship history and other sports

Fetched November 29, 2026:

- [List of Super Bowl champions](https://en.wikipedia.org/wiki/List_of_Super_Bowl_champions) — Super Bowl XXX on January 28, 1996, Cowboys 27, Steelers 17, Sun Devil Stadium
- [1995–96 NFL playoffs](https://en.wikipedia.org/wiki/1995%E2%80%9396_NFL_playoffs) — NFC Championship on January 14, 1996, Cowboys 38, Packers 27
- [List of Dallas Cowboys seasons](https://en.wikipedia.org/wiki/List_of_Dallas_Cowboys_seasons) — no NFC Championship game after the 1995 season
- [Stanley Cup](https://en.wikipedia.org/wiki/List_of_Stanley_Cup_champions), [NBA](https://en.wikipedia.org/wiki/List_of_NBA_champions), [World Series](https://en.wikipedia.org/wiki/List_of_World_Series_champions), [English football champions](https://en.wikipedia.org/wiki/List_of_English_football_champions)

Note: the New York Knicks won the 2026 NBA Finals. Cross-sport copy on this site uses that result. Older pages that still describe a Knicks title drought are out of date.

## Box scores

Individual games link out to [Pro-Football-Reference](https://www.pro-football-reference.com/) using the `pfr` id in the nflverse schedule file.

## The Hope Tax, in one paragraph

For every team-season from 2000 to 2025, look up how often *all* NFL franchises with that many regular-season wins reached a conference championship game, a Super Bowl, or won a playoff game. Sum those empirical rates over a team’s 26 seasons. Subtract what actually happened. Dallas’s conference-game gap is 3.70 expected minus 0 actual, first among 32 franchises.
