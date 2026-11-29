# The Star Tax

A public, open-source web app that measures how miserable it has been to be a Dallas Cowboys fan since 2000.

**Live:** [https://the-star-tax.vercel.app](https://the-star-tax.vercel.app)

Dallas is not the worst team in football. That is the problem. From 2000 through 2025 the Cowboys went 224–196–1 in the regular season, reached the playoffs 10 times, and won four January games. A typical NFL franchise with the same regular-season win totals would have reached **3.7 conference championship games** and **1.56 Super Bowls**. Dallas reached **zero**. That gap — the Hope Tax — is the largest in the league.

The last time Dallas played for the NFC title was January 14, 1996. The last time they won a Super Bowl was two weeks later, on January 28, 1996.

This project was built for [poidh bounty 1571](https://poidh.xyz/base/bounty/1571) on Base.

## What is different here

Most entries in this bounty build a “Misery Index” with editorial weights. The Star Tax does not. It asks the league’s own history what a résumé like Dallas’s usually buys, then shows the unpaid bill.

It also does the work the bounty text actually asked for:

- **Preseason expectations versus results.** Sports Odds History win totals, 2000–2026. All five “golden years” (10+ wins, zero playoff wins: 2003, 2007, 2016, 2021, 2023) also beat the preseason Vegas number.
- **Thanksgiving as a first-class chapter.** All 27 holiday games in the window, including November 26, 2026: Dallas led the Eagles 28–10 at half as an 8.5-point home favorite, peaked at 98.5% win probability, and lost 38–39.
- **Hope curves.** Play-by-play win probability for the worst collapses, not just a count of 80% blown leads.
- **A live 2026 chapter.** The season is in progress (5–7 through the Thanksgiving game) and is *not* silently folded into the 2000–2025 index.
- **Cross-sport comparisons that are current.** The Knicks ended a 53-year title drought in 2026. This site says so. Older drought lists that still include them are out of date.

## Run it

```sh
# Rebuild the dataset (needs Python 3, pandas, pyarrow)
python3 pipeline/build.py

# Web app
npm run dev
```

The index is a static Vite + React app. The data file is `web/public/data/star-tax.json`. Play-by-play extraction is optional and documented in `pipeline/extract_pbp.py`; the committed data file is already built.

## Sources

Full citations are in [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) and on the Methods page of the site.

- [nflverse/nfldata](https://github.com/nflverse/nfldata) `games.csv` (CC-BY 4.0)
- [nflverse play-by-play](https://github.com/nflverse/nflverse-data/releases) (CC-BY 4.0)
- [Sports Odds History / Covers](https://www.sportsoddshistory.com/nfl-regular-season-win-total-results-by-team/) preseason win totals
- Wikipedia championship lists (Super Bowl, Stanley Cup, NBA, World Series, English football), fetched November 29, 2026
- Box-score links: Pro-Football-Reference

## License

Code is MIT. Data remains under the licenses of its sources (nflverse is CC-BY 4.0). This is independent fan analysis, not affiliated with the NFL or the Dallas Cowboys, and uses no official marks.
