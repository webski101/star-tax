import { useEffect, useMemo, useState } from "react";
import type { Data, Game, TeamRow } from "./types";
import HopeCurve from "./components/HopeCurve";
import { droughtSince, fmtDate, NAMES, pct, record, roundName, vs } from "./lib/format";

function StarMark() {
  return (
    <svg className="star-mark" viewBox="0 0 100 100" aria-hidden="true">
      <polygon
        fill="none"
        stroke="currentColor"
        strokeWidth="1.2"
        points="50,4 61,38 97,38 68,59 79,93 50,72 21,93 32,59 3,38 39,38"
      />
    </svg>
  );
}

function GapChart({ teams }: { teams: TeamRow[] }) {
  const top = teams.slice(0, 12);
  const max = Math.max(...top.map((t) => t.gap_con), 0.1);
  return (
    <div className="chart-card">
      {top.map((t) => (
        <div className={`bar-row${t.team === "DAL" ? " dal" : ""}`} key={t.team}>
          <div className="lab">{t.team === "DAL" ? "Cowboys" : NAMES[t.team] ?? t.team}</div>
          <div className="bar-track">
            <div className="bar-fill" style={{ width: `${(t.gap_con / max) * 100}%` }} />
          </div>
          <div className="val">{t.gap_con.toFixed(2)}</div>
        </div>
      ))}
      <div className="cap">
        Conference-game Hope Tax: expected NFC/AFC championship appearances given each team’s 2000–2025 regular-season win totals, minus the number they actually played. Dallas is first, at 3.70. The Chargers are second, at 2.50.
      </div>
    </div>
  );
}

function Clock({ iso }: { iso: string }) {
  const [now, setNow] = useState(() => droughtSince(iso));
  useEffect(() => {
    const id = setInterval(() => setNow(droughtSince(iso)), 60_000);
    return () => clearInterval(id);
  }, [iso]);
  return (
    <div className="clock">
      <div>
        <span className="n">{now.years}</span>
        <span className="l">years</span>
      </div>
      <div>
        <span className="n">{now.days}</span>
        <span className="l">days since Super Bowl XXX</span>
      </div>
      <div>
        <span className="n">{now.totalDays.toLocaleString()}</span>
        <span className="l">days in all</span>
      </div>
    </div>
  );
}

export default function App() {
  const [data, setData] = useState<Data | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [cmp, setCmp] = useState("LAC");
  const [curveId, setCurveId] = useState<string | null>(null);

  useEffect(() => {
    fetch("/data/star-tax.json")
      .then((r) => {
        if (!r.ok) throw new Error(`Could not load data (${r.status})`);
        return r.json();
      })
      .then(setData)
      .catch((e) => setErr(String(e)));
  }, []);

  const featuredCurves: Game[] = useMemo(() => {
    if (!data) return [];
    const ids = new Set(Object.keys(data.curves));
    const pick = data.painful_losses.filter((g) => g.game_id && ids.has(g.game_id));
    // Put 2026 Thanksgiving first, then playoff losses, then the rest
    const score = (g: Game) =>
      (g.thanksgiving && g.season === 2026 ? 1000 : 0) +
      (g.type !== "REG" ? 200 : 0) +
      (g.crash ?? 0);
    return [...pick].sort((a, b) => score(b) - score(a)).slice(0, 12);
  }, [data]);

  useEffect(() => {
    if (!curveId && featuredCurves[0]?.game_id) setCurveId(featuredCurves[0].game_id);
  }, [featuredCurves, curveId]);

  if (err) return <div className="wrap" style={{ padding: 40 }}>{err}</div>;
  if (!data) return <div className="wrap" style={{ padding: 80, color: "var(--muted)" }}>Loading the receipt…</div>;

  const h = data.headline;
  const live = data.live_2026;
  const tg26 = data.thanksgiving.games.find((g) => g.season === 2026);
  const dal = data.teams.find((t) => t.team === "DAL")!;
  const other = data.teams.find((t) => t.team === cmp) ?? data.teams[1];
  const twelve = data.headlines.league_twelve_plus;
  const ten = data.headlines.league_ten_plus;
  const activeCurve = featuredCurves.find((g) => g.game_id === curveId) ?? featuredCurves[0];
  const never = data.headlines.never_reached_con.map((t) => (t === "DAL" ? "Dallas" : NAMES[t] ?? t)).join(", ");

  return (
    <>
      <header className="hero wrap">
        <StarMark />
        <nav className="nav">
          <strong>The Star Tax</strong>
          <div>
            <a href="#tax">The tax</a>
            <a href="#thanksgiving">Thanksgiving</a>
            <a href="#curves">Hope curves</a>
            <a href="#league">The league</a>
            <a href="#methods">Methods</a>
          </div>
        </nav>
        <h1 className="display-xl">
          <span>The</span>
          <span>Star</span>
          <span>Tax.</span>
        </h1>
        <p className="hero-sub">
          America’s Team has been a regular-season business and an January debtor since 2000. This is the receipt, built from every official NFL game in that span, the betting market’s preseason numbers, and play-by-play win probability.
        </p>
        <Clock iso={h.last_super_bowl.date} />
        {tg26 && (
          <div className="banner">
            <div className="tag">This week · Thanksgiving 2026</div>
            <p>
              On November 26, Dallas led the Eagles {tg26.ht_for}–{tg26.ht_against} at halftime, as an {tg26.spread}-point home favorite, with a peak win probability of {((tg26.max_wp ?? 0) * 100).toFixed(1)}%. They lost {tg26.score_for}–{tg26.score_against}. They are {record(live.record.w, live.record.l)} with a preseason win total of {live.preseason_line}.
            </p>
          </div>
        )}
      </header>

      <section className="section" id="tax">
        <div className="wrap">
          <p className="kicker">The Hope Tax · 2000–2025</p>
          <h2>A résumé like this usually buys January. Dallas has been issued a refund.</h2>
          <p className="lede">
            Take every team-season in the league. Ask a simple question: if a club wins this many regular-season games, how often does it actually reach a conference championship? Add those league rates up over Dallas’s 26 seasons. A typical franchise with the same win totals would have reached <em>{h.expected_con} conference title games</em> and {h.expected_sb} Super Bowls. Dallas reached <em>none</em>. That gap is the largest in the NFL. No sliders. No invented weights. Just the league’s own conversion rate, applied to America’s most-watched almosts.
          </p>
          <div className="tax-grid">
            <div className="tax-num expect">
              <div className="n">{h.expected_con}</div>
              <div className="l">conference championship games a team with Dallas’s regular-season résumé would be expected to reach</div>
            </div>
            <div className="tax-num zero">
              <div className="n">{h.actual_con}</div>
              <div className="l">conference championship games the Cowboys have actually played since the 1995 season</div>
            </div>
          </div>
          <div className="rank-pill">#{h.rank_gap_con} of {h.teams} franchises in unpaid January bills</div>

          <div className="facts">
            <div className="fact">
              <div className="n">{record(h.reg_wins, h.reg_losses, h.reg_ties)}</div>
              <div className="l">Regular season, 2000–2025</div>
            </div>
            <div className="fact">
              <div className="n">{h.playoff_wins}–{h.playoff_losses}</div>
              <div className="l">Playoffs in {h.playoff_seasons} trips ({h.wins_per_playoff_win} regular-season wins per playoff win)</div>
            </div>
            <div className="fact">
              <div className="n">{h.twelve_win_seasons}</div>
              <div className="l">Seasons with 12 or more wins — and 0 conference title games. League rate: {pct(twelve.p_con, 0)} of {twelve.n} such seasons reach one</div>
            </div>
            <div className="fact">
              <div className="n">{h.starting_qbs}</div>
              <div className="l">Different starting quarterbacks in the nflverse game log since 2000</div>
            </div>
          </div>

          <GapChart teams={data.teams} />

          <p className="lede" style={{ marginTop: 8 }}>
            Only four franchises have failed to reach a conference title game since 2000: {never}. Of those four, only Dallas has 224 regular-season wins and nine seasons with 10 or more victories. The Browns, Texans and Dolphins did not manufacture this much hope first.
          </p>
        </div>
      </section>

      <section className="section" id="seasons">
        <div className="wrap">
          <p className="kicker">False hope, on a schedule</p>
          <h2>Five golden years. Ten-win seasons. Zero January wins.</h2>
          <p className="lede">
            {h.golden_years.join(", ").replace(/, ([0-9]+)$/, " and $1")} — five seasons of 10 or more regular-season wins and zero playoff wins. Every one of those five also beat the preseason Vegas win total. The market, the record, and the fans all agreed it was a contender year. Then January posted a zero. Across the league, {pct(ten.p_po_win, 0)} of 10-win seasons produce at least one playoff victory.
          </p>
          <div className="season-grid">
            {data.dallas_seasons.map((s) => (
              <div key={s.season} className={`season${s.golden ? " golden" : s.powins > 0 ? " powin" : ""}${!s.complete ? " live" : ""}`}>
                <div className="yr">{s.season}</div>
                <div className="rec">{record(s.w, s.l, s.t)}</div>
                <div className="tag">
                  {!s.complete
                    ? "in progress"
                    : s.golden
                      ? "golden: 0 January wins"
                      : s.powins
                        ? `${s.powins} playoff win${s.powins > 1 ? "s" : ""}`
                        : s.made_po
                          ? "exited in January"
                          : "missed the cut"}
                </div>
                {s.preseason_line != null && (
                  <div className="tag" style={{ color: "var(--faint)", textTransform: "none", letterSpacing: 0 }}>
                    line {s.preseason_line}
                    {s.beat_line === true ? " · over" : s.beat_line === false ? " · under" : ""}
                  </div>
                )}
              </div>
            ))}
          </div>
          <div className="legend">
            <span><i className="g" /> 10+ wins, 0 playoff wins</span>
            <span><i className="b" /> Won a playoff game</span>
            <span><i className="l" /> 2026 season in progress</span>
          </div>
        </div>
      </section>

      <section className="section" id="graveyard">
        <div className="wrap">
          <p className="kicker">The playoff door</p>
          <h2>Fourteen January games. The conference championship is still on the other side.</h2>
          <p className="lede">
            Dallas has played {h.playoff_wins + h.playoff_losses} playoff games since 2000, all of them Wild Card or Divisional. Four wins, ten losses. The last time they played for the NFC title was {fmtDate(h.last_conference_title_game.date)}: {h.last_conference_title_game.result}. Two weeks later they won {h.last_super_bowl.name}. That was the last time.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Round</th>
                  <th>Game</th>
                  <th>Score</th>
                  <th>What it cost</th>
                </tr>
              </thead>
              <tbody>
                {data.playoffs.map((g) => (
                  <tr key={g.game_id ?? g.date} className={g.result === "L" ? "loss" : ""}>
                    <td>{fmtDate(g.date)}</td>
                    <td>{roundName(g.type)}</td>
                    <td>
                      {vs(g)}
                      {g.home ? " · home" : ""}
                      {g.favored ? " · favorite" : ""}
                    </td>
                    <td>
                      {g.score_for}–{g.score_against} {g.result === "W" ? "W" : "L"}
                      {g.pfr && (
                        <>
                          {" "}
                          <a href={g.pfr} target="_blank" rel="noreferrer">box</a>
                        </>
                      )}
                    </td>
                    <td>
                      {g.result === "L" && g.max_lead != null && g.max_lead >= 7 && <span className="pill pain">led by {g.max_lead}</span>}
                      {g.result === "L" && g.max_wp != null && g.max_wp >= 0.8 && <span className="pill pain">{(g.max_wp * 100).toFixed(0)}% WP</span>}
                      {g.result === "W" && <span className="pill gold">won</span>}
                      {g.result === "L" && g.margin >= -8 && g.margin < 0 && <span className="pill">one-score</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="section" id="thanksgiving">
        <div className="wrap">
          <p className="kicker">National television · the fourth Thursday</p>
          <h2>Thanksgiving is not a cameo. It is the Cowboys’ second season.</h2>
          <p className="lede">
            Dallas has played the holiday game every year in this dataset: {data.thanksgiving.n} times, {record(data.thanksgiving.wins, data.thanksgiving.losses, data.thanksgiving.ties)}. {data.thanksgiving.as_favorite_losses} of those were losses as a betting favorite. The bounty this project answers asked, specifically, how you measure the damage of blowing a massive lead on Thanksgiving against a hated rival. We do not have to go looking in the 2000s for that game. It happened on November 26, 2026.
          </p>
          {tg26 && (
            <p className="lede">
              Eagles at Cowboys. Dallas favored by {tg26.spread} points at home. Halftime {tg26.ht_for}–{tg26.ht_against}. A lead as large as {tg26.max_lead} points. Peak win probability {((tg26.max_wp ?? 0) * 100).toFixed(1)}%. Final: 38–39. Dak Prescott started. It is the highest-scoring crash in this entire project.
            </p>
          )}
          <div className="table-wrap" style={{ maxHeight: 440 }}>
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Opponent</th>
                  <th>Score</th>
                  <th>Spread</th>
                  <th>Lead / WP</th>
                </tr>
              </thead>
              <tbody>
                {[...data.thanksgiving.games].reverse().map((g) => (
                  <tr key={g.game_id ?? g.date} className={g.season === 2026 ? "dal" : ""}>
                    <td>{fmtDate(g.date)}</td>
                    <td>{vs(g)}</td>
                    <td>{g.score_for}–{g.score_against} {g.result}</td>
                    <td>{g.spread == null ? "—" : g.favored ? `−${g.spread}` : `+${Math.abs(g.spread)}`}</td>
                    <td>
                      {g.max_lead != null ? `max lead ${g.max_lead}` : "—"}
                      {g.max_wp != null ? ` · ${(g.max_wp * 100).toFixed(0)}%` : ""}
                      {g.ht_for != null ? ` · HT ${g.ht_for}–${g.ht_against}` : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="section" id="curves">
        <div className="wrap">
          <p className="kicker">Hope curves · nflfastR win probability</p>
          <h2>The shape of a Cowboys collapse, play by play.</h2>
          <p className="lede">
            Most misery indexes only count losses. These charts show the hope as it was happening. The line is Dallas’s in-game win probability from the nflverse play-by-play model. Watch it rise with a lead, then fall through the floor. The 2013 Packers game — 26–3 at half, 36–37 at the end — is in here. So is Thanksgiving 2026. So are the January exits.
          </p>
          <div className="curve-select">
            {featuredCurves.map((g) => (
              <button
                key={g.game_id ?? g.date}
                className={curveId === g.game_id ? "on" : ""}
                onClick={() => setCurveId(g.game_id)}
              >
                {g.season} {g.thanksgiving ? "Thanksgiving " : g.type !== "REG" ? roundName(g.type) + " " : ""}
                {NAMES[g.opponent] ?? g.opponent} {g.score_for}–{g.score_against}
              </button>
            ))}
          </div>
          {activeCurve && activeCurve.game_id && data.curves[activeCurve.game_id] && (
            <HopeCurve game={activeCurve} curve={data.curves[activeCurve.game_id]} />
          )}
        </div>
      </section>

      <section className="section" id="league">
        <div className="wrap">
          <p className="kicker">All 32 franchises · 2000–2025</p>
          <h2>Put Dallas next to anyone. The tax is still due.</h2>
          <div className="compare">
            <span>Compare the Cowboys with</span>
            <select value={cmp} onChange={(e) => setCmp(e.target.value)}>
              {data.teams.filter((t) => t.team !== "DAL").map((t) => (
                <option key={t.team} value={t.team}>{t.name}</option>
              ))}
            </select>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th></th>
                  <th>Cowboys</th>
                  <th>{other.name}</th>
                </tr>
              </thead>
              <tbody>
                {[
                  ["Regular-season record", record(dal.wins, dal.losses, dal.ties), record(other.wins, other.losses, other.ties)],
                  ["10-win seasons", String(dal.ten), String(other.ten)],
                  ["12-win seasons", String(dal.twelve), String(other.twelve)],
                  ["Playoff seasons", String(dal.po_seasons), String(other.po_seasons)],
                  ["Playoff wins", String(dal.powins), String(other.powins)],
                  ["Conference title games", String(dal.con), String(other.con)],
                  ["Super Bowls", String(dal.sb), String(other.sb)],
                  ["Titles", String(dal.titles), String(other.titles)],
                  ["Expected conference games", dal.exp_con.toFixed(2), other.exp_con.toFixed(2)],
                  ["Hope Tax (conference gap)", dal.gap_con.toFixed(2), other.gap_con.toFixed(2)],
                  ["Expected Super Bowls", dal.exp_sb.toFixed(2), other.exp_sb.toFixed(2)],
                ].map(([k, a, b]) => (
                  <tr key={k}>
                    <td>{k}</td>
                    <td>{a}</td>
                    <td>{b}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="table-wrap" style={{ maxHeight: 520 }}>
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Team</th>
                  <th>Reg. W-L</th>
                  <th>10+ / 12+</th>
                  <th>Playoff W</th>
                  <th>Conf.</th>
                  <th>Exp. conf.</th>
                  <th>Hope Tax</th>
                </tr>
              </thead>
              <tbody>
                {data.teams.map((t) => (
                  <tr key={t.team} className={t.team === "DAL" ? "dal" : t.team === cmp ? "" : ""}>
                    <td>{t.rank_gap_con}</td>
                    <td>{t.name}</td>
                    <td>{record(t.wins, t.losses, t.ties)}</td>
                    <td>{t.ten} / {t.twelve}</td>
                    <td>{t.powins}</td>
                    <td>{t.con}</td>
                    <td>{t.exp_con.toFixed(2)}</td>
                    <td>{t.gap_con.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="paper" id="sports">
        <div className="wrap">
          <p className="kicker">Bonus · other professional sports</p>
          <h2>Droughts end. That is why this one still hurts.</h2>
          <p className="lede">
            Several other entries in this bounty still list the New York Knicks as a 50-year cautionary tale. The Knicks won the 2026 NBA title. The Cubs ended 108 years in 2016. The Red Sox ended 86 in 2004. The lesson is not that Dallas is uniquely cursed forever. It is that fans keep paying the Star Tax because, every so often, someone in a similar waiting room finally cashes the ticket.
          </p>
          <div className="cards">
            {data.cross_sport.map((c) => (
              <article key={c.name} className={`card ${c.status}`}>
                <div className="league">{c.league}</div>
                <h3>{c.name}</h3>
                <div className="title-line">{c.last_title}</div>
                <p style={{ margin: 0, fontSize: 14 }}>{c.hook}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="section" id="methods">
        <div className="wrap">
          <p className="kicker">Methods and sources</p>
          <h2>Every number can be rebuilt.</h2>
          <dl className="methods">
            {Object.entries(data.methods).map(([k, v]) => (
              <div key={k}>
                <dt>{k.replace(/_/g, " ")}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          <h3 style={{ marginTop: 36 }}>Sources</h3>
          <ul>
            {data.sources.map((s) => (
              <li key={s.url}>
                <a href={s.url} target="_blank" rel="noreferrer">{s.name}</a>
                {s.license ? ` · ${s.license}` : ""} — {s.used_for}
              </li>
            ))}
          </ul>
          <p style={{ color: "var(--muted)" }}>
            Dataset built {data.generated.replace("T", " ")} (Africa/Lagos time on the build machine). Open-source under the MIT License.
          </p>
        </div>
      </section>

      <footer>
        <div className="wrap">
          <p>{data.disclaimer}</p>
          <p>
            Built for a public poidh bounty on Base: “Quantify the misery of being a Dallas Cowboys fan.” Code and pipeline are on GitHub. If a number is wrong, the script is wrong — not the memory of a game.
          </p>
        </div>
      </footer>
    </>
  );
}
