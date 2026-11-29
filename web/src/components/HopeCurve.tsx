import type { CurvePt, Game } from "../types";
import { fmtDate, vs, roundName } from "../lib/format";

type Props = { game: Game; curve: CurvePt[] };

export default function HopeCurve({ game, curve }: Props) {
  const w = 860;
  const h = 320;
  const p = { t: 18, r: 16, b: 32, l: 40 };
  const iw = w - p.l - p.r;
  const ih = h - p.t - p.b;
  const maxT = 3600;
  const pts = curve.filter((c) => c.t != null);
  const x = (t: number) => p.l + ((maxT - t) / maxT) * iw;
  const y = (wp: number) => p.t + (1 - wp) * ih;
  const d = pts
    .map((c, i) => `${i === 0 ? "M" : "L"} ${x(c.t as number).toFixed(1)} ${y(c.dwp).toFixed(1)}`)
    .join(" ");
  const last = pts[pts.length - 1];
  const peak = pts.reduce((a, b) => (b.dwp > a.dwp ? b : a), pts[0]);
  const area = `${d} L ${x(last.t as number).toFixed(1)} ${y(0)} L ${x(pts[0].t as number).toFixed(1)} ${y(0)} Z`;
  const kick = game.pfr;

  return (
    <div className="curve-box">
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Dallas win probability over the game">
        <rect x="0" y="0" width={w} height={h} fill="#0d1218" />
        {[0.25, 0.5, 0.75, 1].map((g) => (
          <g key={g}>
            <line x1={p.l} x2={w - p.r} y1={y(g)} y2={y(g)} stroke="rgba(207,214,224,0.1)" />
            <text x={p.l - 8} y={y(g) + 4} fill="#6c7786" fontSize="11" textAnchor="end">
              {Math.round(g * 100)}%
            </text>
          </g>
        ))}
        {[1, 2, 3, 4].map((q) => (
          <text key={q} x={x(3600 - q * 900 + 450)} y={h - 10} fill="#6c7786" fontSize="11" textAnchor="middle">
            Q{q}
          </text>
        ))}
        {[1, 2, 3].map((q) => (
          <line key={q} x1={x(3600 - q * 900)} x2={x(3600 - q * 900)} y1={p.t} y2={h - p.b} stroke="rgba(207,214,224,0.08)" />
        ))}
        <path d={area} fill="rgba(226,74,74,0.16)" />
        <path d={d} fill="none" stroke="#e24a4a" strokeWidth="2.2" />
        {peak && (
          <>
            <circle cx={x(peak.t as number)} cy={y(peak.dwp)} r="4" fill="#e8cf8a" />
            <text x={x(peak.t as number)} y={y(peak.dwp) - 10} fill="#e8cf8a" fontSize="11" textAnchor="middle">
              peak {(peak.dwp * 100).toFixed(0)}%
            </text>
          </>
        )}
        <circle cx={x(last.t as number)} cy={y(last.dwp)} r="4" fill="#e24a4a" />
      </svg>
      <div className="curve-meta">
        <span>
          <b>{fmtDate(game.date)}</b> · {game.type !== "REG" ? roundName(game.type) + " · " : ""}
          {vs(game)} · {game.score_for}–{game.score_against}
        </span>
        {game.max_lead != null && (
          <span>
            Max lead <b>{game.max_lead}</b>
          </span>
        )}
        {game.max_wp != null && (
          <span>
            Max win prob. <b>{(game.max_wp * 100).toFixed(1)}%</b>
          </span>
        )}
        {game.ht_for != null && (
          <span>
            Halftime <b>{game.ht_for}–{game.ht_against}</b>
          </span>
        )}
        {game.spread != null && game.favored && (
          <span>
            Favored by <b>{game.spread}</b>
          </span>
        )}
        {kick && (
          <a href={kick} target="_blank" rel="noreferrer">
            Box score
          </a>
        )}
      </div>
    </div>
  );
}
