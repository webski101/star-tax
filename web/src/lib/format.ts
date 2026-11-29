export const NAMES: Record<string, string> = {
  ARI: "Cardinals", ATL: "Falcons", BAL: "Ravens", BUF: "Bills", CAR: "Panthers",
  CHI: "Bears", CIN: "Bengals", CLE: "Browns", DAL: "Cowboys", DEN: "Broncos",
  DET: "Lions", GB: "Packers", HOU: "Texans", IND: "Colts", JAX: "Jaguars",
  KC: "Chiefs", LA: "Rams", LAC: "Chargers", LV: "Raiders", MIA: "Dolphins",
  MIN: "Vikings", NE: "Patriots", NO: "Saints", NYG: "Giants", NYJ: "Jets",
  PHI: "Eagles", PIT: "Steelers", SEA: "Seahawks", SF: "49ers", TB: "Buccaneers",
  TEN: "Titans", WAS: "Commanders",
};

export function fmtDate(iso: string | null): string {
  if (!iso) return "";
  const [y, m, d] = iso.split("-").map(Number);
  const months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  return `${months[m - 1]} ${d}, ${y}`;
}

export function record(w: number, l: number, t = 0): string {
  return t ? `${w}–${l}–${t}` : `${w}–${l}`;
}

export function scoreline(g: { score_for: number; score_against: number; home: boolean; opponent: string }): string {
  const them = NAMES[g.opponent] ?? g.opponent;
  return g.home ? `Cowboys ${g.score_for}, ${them} ${g.score_against}` : `${them} ${g.score_against}, Cowboys ${g.score_for}`;
}

export function vs(g: { home: boolean; opponent: string }): string {
  const them = NAMES[g.opponent] ?? g.opponent;
  return g.home ? `vs ${them}` : `@ ${them}`;
}

export function roundName(t: string): string {
  return ({ WC: "Wild Card", DIV: "Divisional", CON: "Conference", SB: "Super Bowl", REG: "Regular season" } as Record<string, string>)[t] ?? t;
}

export function pct(n: number, d = 0): string {
  return `${(n * 100).toFixed(d)}%`;
}

export function droughtSince(isoDate: string): { years: number; days: number; totalDays: number } {
  const start = new Date(`${isoDate}T00:00:00-07:00`); // Tempe, Arizona, MST
  const now = new Date();
  const ms = now.getTime() - start.getTime();
  const totalDays = Math.max(0, Math.floor(ms / 86_400_000));
  const years = Math.floor(totalDays / 365.25);
  const days = Math.floor(totalDays - years * 365.25);
  return { years, days, totalDays };
}
