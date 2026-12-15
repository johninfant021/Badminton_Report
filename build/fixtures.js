/* ------------------------------------------------------------------ Smart Fixture Generator 2.0 (see build/fixtures.py) */
// Hard rules: four different players a match, everyone the matches asked for, nobody before they arrive, and no partner
// pair twice unless the numbers force it. Then one cost out of 100, lowest wins (user's brief, 2026-12-15):
//   40 even teams, 30 new partners, 20 new opponents, 10 fair playing time. Fixture quality = 100 - cost.
// The search walks every possible set of matches, skipping a branch only when its lowest possible cost is already
// beaten, so when it finishes (`proven`) the answer is the best there is. It works to a fixed number of steps and uses no
// clock and a fixed random seed: the same players and settings always give the same draw.
const AIM = { even: 40, part: 30, opp: 20, fair: 10 };
// inside each aim: what a repeat today, a pair from the last session and the season's count weigh (each adds up to 1)
const MIX = { partToday: 0.5, partLast: 0.25, partHist: 0.25, oppToday: 0.6, oppHist: 0.3, teams: 0.1, count: 0.7, rest: 0.3 };
// partner repeats allowed beyond the forced ones. 0 = only when there is no other way (brief 2.0, 2026-12-15). Earlier that day
// the user had allowed 1 for closer teams: with six players that halves the average gap (about 0.6 instead of 1.3).
const REPEATS = 0;
const HIST = CFG.hist || { pairs: {}, clash: {}, day: '', n: 0 };
const hp = (x, y) => HIST.pairs[pk(x, y)] || [0, 0, 0, '', ''];          // [partners, opponents, days both played, last as partners, last as opponents]
const clashKey = (a, b) => { const p = pk(...a), q = pk(...b); return p < q ? p + '#' + q : q + '#' + p; };
const met = (a, b) => HIST.clash[clashKey(a, b)] || 0;
const gapOf = (a, b) => Math.round(10 * Math.abs(str(a) - str(b))) / 10;   // from the two numbers on screen, so they always agree
// how bad a strength gap is: 0 for none, 1 for a gap of 4 (about eight points). It rises faster the wider it gets, so one
// lopsided match costs more than two slightly uneven ones.
const gapLoss = (g) => (g + g * g) / 20;
// two players meeting as opponents again today: the second time counts 1, the third 3 more, the fourth 6 more
const AGAIN = (c) => c * (c + 1) / 2;
// repeat meetings nobody can avoid: `slots` meetings shared as evenly as possible over `np` pairs
const oppFloor = (slots, np) => { let c = 0; for (let h = 0; slots > 0 && np > 0; h++) { const t = Math.min(slots, np); c += t * AGAIN(h); slots -= t; } return c; };
const forcedRep = (R, np) => Math.max(0, 2 * R - np);

// how often each pair of today's players was used for the days both were there, from 0 (least of today's pairs) to 1 (most)
const USE = {};
function usage(ps) {
  const id = ps.join('|'); if (USE[id]) return USE[id];
  const keys = []; ps.forEach((x, i) => ps.slice(i + 1).forEach((y) => keys.push([pk(x, y), hp(x, y)])));
  const scale = (k) => { const v = keys.map(([, h]) => h[k] / Math.max(1, h[2])), lo = Math.min(...v), hi = Math.max(...v); return v.map((x) => (hi > lo ? (x - lo) / (hi - lo) : 0)); };
  const p = scale(0), o = scale(1);
  return (USE[id] = Object.fromEntries(keys.map(([k, h], i) => [k, { part: p[i], opp: o[i], last: HIST.day && h[3] === HIST.day ? 1 : 0 }])));
}
// the aims as the cost of one match, one team or one meeting in a day of R matches
const weights = (R, aim = AIM) => ({ even: aim.even / R, partToday: aim.part * MIX.partToday / (2 * R), partLast: aim.part * MIX.partLast / (2 * R), partHist: aim.part * MIX.partHist / (2 * R),
  oppToday: aim.opp * MIX.oppToday / (4 * R), oppHist: aim.opp * MIX.oppHist / (4 * R), teams: aim.opp * MIX.teams / (6 * R) });

// repeatable random numbers: the search uses them only to find a good first answer and good round orders
function seeded(f) {
  let s = 20261215; const was = rnd;
  rnd = () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  try { return f(); } finally { rnd = was; }
}

function buildProblem(sh) {
  const ps = sh.ps, n = ps.length, id = [], pairs = [], U = usage(ps);
  for (let i = 0; i < n; i++) { id.push(new Int16Array(n)); }
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) { id[i][j] = id[j][i] = pairs.length; pairs.push([i, j]); }
  const use = pairs.map(([i, j]) => U[pk(ps[i], ps[j])]);
  const extra = 4 * sh.R - sum(ps.map((x) => sh.base[x]));
  const base = ps.map((x) => sh.base[x]), up = ps.map((x) => (extra > 0 && sh.base[x] < sh.cap[x] ? sh.base[x] + 1 : sh.base[x]));
  const M = [];
  for (let x = 0; x < pairs.length; x++) for (let y = x + 1; y < pairs.length; y++) {
    const [a, b] = pairs[x], [c, d] = pairs[y];
    if (a === c || a === d || b === c || b === d) continue;
    const A = [ps[a], ps[b]], B = [ps[c], ps[d]], o = [id[a][c], id[a][d], id[b][c], id[b][d]];
    M.push({ p: [a, b, c, d], t: [x, y], o, g: gapOf(A, B), rel: Math.max(...[a, b, c, d].map((i) => sh.from[ps[i]])),
      partH: use[x].part + use[y].part, last: use[x].last + use[y].last, oppH: sum(o.map((k) => use[k].opp)), met: Math.min(6, met(A, B)) });
  }
  return { ps, n, R: sh.R, base, up, pairs, M, from: ps.map((x) => sh.from[x]) };
}

// the best `keep` sets of matches for the weights w, cheapest first
// limit: { moves, nodes } steps of the quick search and of the full one; cap: the most partner repeats a set may have
function bestSets(P, w, limit, keep = 1, cap = Infinity) {
  const { n, R, base, up, pairs } = P, np = pairs.length, nm = P.M.length;
  const stat = (m) => w.even * gapLoss(m.g) + w.partLast * m.last + w.partHist * m.partH + w.oppHist * m.oppH + w.teams * m.met;
  const M = P.M.map((m) => ({ ...m, c: stat(m) })).sort((x, y) => x.c - y.c);
  const cnt = new Int16Array(n), part = new Int16Array(np), opp = new Int16Array(np), ban = new Uint8Array(nm), late = new Int16Array(R + 2);
  const lateAny = P.from.some((f) => f > 1);
  const now = (m) => {   // what this match adds to the day as it stands
    let c = m.c + w.partToday * (part[m.t[0]] + part[m.t[1]]);
    for (let k = 0; k < 4; k++) c += w.oppToday * AGAIN(opp[m.o[k]]);
    return c;
  };
  const fits = (m) => { for (let k = 0; k < 4; k++) if (cnt[m.p[k]] >= up[m.p[k]]) return false; if (reps + again(m) > cap) return false; return !lateAny || m.rel < 2 || lateOk(m.rel); };
  // rounds r..R must hold every match with someone who arrives in round r or later
  const lateOk = (rel) => { for (let f = 2; f <= rel; f++) if (late[f] + 1 > R - f + 1) return false; return true; };
  const add = (m, d) => { for (let k = 0; k < 4; k++) { cnt[m.p[k]] += d; opp[m.o[k]] += d; } part[m.t[0]] += d; part[m.t[1]] += d; for (let f = 2; f <= m.rel; f++) late[f] += d; };
  let top = [], bar = Infinity, proven = true, nodes = 0, reps = 0;
  const again = (m) => (part[m.t[0]] > 0) + (part[m.t[1]] > 0);
  const seen = new Set(), sig = (pick) => pick.slice().sort((x, y) => x - y).join();
  const record = (pick, c) => {
    if (c >= bar) return;
    const k = sig(pick); if (seen.has(k)) return; seen.add(k);
    top.push({ c, pick: pick.slice() }); top.sort((x, y) => x.c - y.c); if (top.length > keep) seen.delete(sig(top.pop().pick));
    if (top.length === keep) bar = top[top.length - 1].c - 1e-9;
  };
  // 1. a quick improving search, so the full search starts with a good answer to beat
  const full = (pick) => { let c = 0; for (const i of pick) { c += now(M[i]); add(M[i], 1); } for (const i of pick) add(M[i], -1); return c; };
  const at = new Map(M.map((m, i) => [m.p.join(), i]));
  const idx = (a, b, c, d) => { let x = a < b ? [a, b] : [b, a], y = c < d ? [c, d] : [d, c]; if (x[0] > y[0] || (x[0] === y[0] && x[1] > y[1])) [x, y] = [y, x]; return at.get([...x, ...y].join()); };
  const start = () => {   // random but valid: whoever still needs most matches goes in first
    const pick = [];
    for (let r = R; r >= 1; r--) {   // from the last round back, so the late arrivals are placed while they can be
      const here = []; for (let i = 0; i < n; i++) if (P.from[i] <= r && cnt[i] < up[i]) here.push(i);
      if (here.length < 4) break;
      const z = here.map((i) => [i, (base[i] - cnt[i]) / Math.max(1, r - P.from[i] + 1) + rnd() * 0.3]).sort((x, y) => y[1] - x[1]).slice(0, 4).map((x) => x[0]);
      const i = [idx(z[0], z[1], z[2], z[3]), idx(z[0], z[2], z[1], z[3]), idx(z[0], z[3], z[1], z[2])].sort((x, y) => now(M[x]) - now(M[y]))[0];
      pick.push(i); add(M[i], 1);
    }
    const ok = pick.length === R && base.every((b, i) => cnt[i] >= b);
    for (const i of pick) add(M[i], -1);
    return ok ? pick : null;
  };
  const tooMany = (pick) => Math.max(0, 2 * R - new Set(pick.flatMap((i) => M[i].t)).size - cap);   // partner repeats over the limit
  const legal = (pick) => { const c = new Int16Array(n), l = new Int16Array(R + 2); for (const i of pick) { for (const p of M[i].p) c[p]++; for (let f = 2; f <= M[i].rel; f++) l[f]++; } for (let i = 0; i < n; i++) if (c[i] < base[i] || c[i] > up[i]) return false; for (let f = 2; f <= R; f++) if (l[f] > R - f + 1) return false; return true; };
  const anyMove = (pick) => {
    const t = pick.slice(), i = rnd() * R | 0, A = M[t[i]].p.slice();
    const re = (q) => { const s = rnd() * 3 | 0; return s === 0 ? idx(q[0], q[1], q[2], q[3]) : s === 1 ? idx(q[0], q[2], q[1], q[3]) : idx(q[0], q[3], q[1], q[2]); };
    if (R > 1 && n > 4 && rnd() < 0.75) {   // two matches swap a player, so everyone's count stays the same
      let j = rnd() * (R - 1) | 0; if (j >= i) j++;
      const B = M[t[j]].p.slice(), xs = A.filter((x) => !B.includes(x)), ys = B.filter((y) => !A.includes(y));
      if (!xs.length || !ys.length) { t[i] = re(A); return t; }
      const x = xs[rnd() * xs.length | 0], y = ys[rnd() * ys.length | 0];
      A[A.indexOf(x)] = y; B[B.indexOf(y)] = x; t[i] = re(A); t[j] = re(B);
    } else if (n > 4 && up.some((u, k) => u > base[k]) && rnd() < 0.5) {   // the extra match goes to someone else
      const out = [...Array(n).keys()].filter((x) => !A.includes(x)); A[rnd() * 4 | 0] = out[rnd() * out.length | 0]; t[i] = re(A);
    } else t[i] = re(A);
    return t;
  };
  for (let run = 0, RUN = 2500; run < limit.moves / RUN; run++) {
    let cur = null; for (let k = 0; k < 60 && !cur; k++) cur = start();
    if (!cur) break;
    // a repeat over the limit is walked through at a price, never kept
    let over = tooMany(cur), c = full(cur) + 5 * over; if (!over) record(cur, c);
    for (let k = 0, T = 2; k < RUN; k++, T *= 0.9975) {
      const t = anyMove(cur); if (!legal(t)) continue;
      over = tooMany(t); const d = full(t) + 5 * over;
      if (d < c || rnd() < Math.exp((c - d) / T)) { cur = t; c = d; if (!over) record(cur, c); }
    }
  }
  // 2. the full search
  const pick = [], val = new Float64Array(nm), need = new Int16Array(n);
  const oppFill = (left) => {   // the fewest repeat meetings the matches still to come must bring
    if (!w.oppToday) return 0;
    let c = 0, h = 0, slots = 4 * left; const lv = new Int16Array(R + 2);
    for (let k = 0; k < np; k++) lv[opp[k]]++;
    while (slots > 0) { const take = Math.min(slots, lv[h]); c += take * AGAIN(h); slots -= take; if (h + 1 < lv.length) lv[h + 1] += take; h++; if (h > R) break; }
    return c * w.oppToday;
  };
  const go = (cost) => {
    if (++nodes > limit.nodes) proven = false;
    if (!proven) return;
    const left = R - pick.length;
    let tot = 0; for (let i = 0; i < n; i++) { need[i] = Math.max(0, base[i] - cnt[i]); tot += need[i]; }
    if (!left) { if (!tot) record(pick, cost); return; }
    if (tot > 4 * left) return;
    const open = []; for (let i = 0; i < nm; i++) if (!ban[i] && fits(M[i])) { val[i] = now(M[i]); open.push(i); }
    if (!open.length) return;
    // lowest cost still possible: every match needs four players, so each player carries a quarter of it
    let lbNow = 0, lbStat = 0, who = -1, few = 1e9, slack = 4 * left - tot;
    let minV = Infinity; for (const i of open) if (val[i] < minV) minV = val[i];
    for (let x = 0; x < n; x++) {
      if (!need[x]) continue;
      let ways = 0, cheap = Infinity, st = Infinity;
      for (const i of open) { const p = M[i].p; if (p[0] === x || p[1] === x || p[2] === x || p[3] === x) { ways++; if (val[i] < cheap) cheap = val[i]; if (M[i].c < st) st = M[i].c; } }
      if (!ways) return;
      lbNow += need[x] * cheap / 4; lbStat += need[x] * st / 4;
      if (ways < few) { few = ways; who = x; }
    }
    lbNow += slack * minV / 4;
    if (cost + lbNow >= bar || cost + lbStat + oppFill(left) >= bar) return;
    const opts = (who < 0 ? open : open.filter((i) => M[i].p.includes(who))).sort((x, y) => val[x] - val[y] || x - y), vs = opts.map((i) => val[i]), shut = [];
    for (let k = 0; k < opts.length && proven; k++) {
      const i = opts[k]; if (cost + vs[k] >= bar) break;
      const ag = again(M[i]); reps += ag; pick.push(i); add(M[i], 1);
      // the same match twice only when there are too few different ones
      const own = ban[i]; if (n > 4) ban[i] = 1;
      go(cost + vs[k]);
      ban[i] = own; add(M[i], -1); pick.pop(); reps -= ag;
      ban[i] = 1; shut.push(i);   // tried: every set with it has been seen
    }
    for (const i of shut) ban[i] = 0;
  };
  go(0);
  return { sets: top.map((t) => ({ cost: t.c, ms: t.pick.map((i) => M[i]) })), proven, nodes };
}

// Puts one set of matches in round order: the order never changes who plays with whom, only the rests.
function orderSet(set, sh, tries, best3 = 3) {
  const pl = set.map((m) => ({ a: [sh.ps[m.p[0]], sh.ps[m.p[1]]], b: [sh.ps[m.p[2]], sh.ps[m.p[3]]], rel: m.rel }));
  const tops = [];
  for (let k = 0; k < tries; k++) { const r = orderRounds(pl, sh.ps, sh.R, sh.from); if (r) tops.push({ r, c: evaluate(r, sh.ps, sh.from, false).cost }); }
  if (!tops.length) tops.push({ r: pl.slice().sort((x, y) => x.rel - y.rel).map(({ a, b }) => ({ a, b })), c: 0 });   // always valid with late arrivals
  tops.sort((x, y) => x.c - y.c);
  let best = null;
  for (const t of tops.slice(0, best3)) { const p = polish(t.r, sh.ps, sh.from, false); if (!best || p.ev.cost < best.ev.cost) best = p; }
  return best;
}

// The day's draw: the best sets of matches, each in its best order. The first is the draw; the rest are the next best, for
// "Regenerate". `alone` is what each aim could reach if nothing else counted, to show the trade-off.
// Steps allowed. Up to seven players the full search always finishes (about 100,000 steps for seven); with more there are far
// too many sets, so the quick search does most of the work and the full one tidies up.
const limitFor = (P) => (P.n < 7 ? { moves: 5000, nodes: 250000 } : P.n === 7 ? { moves: 15000, nodes: 250000 } : { moves: 40000, nodes: Math.round(120000 * (105 / P.M.length) ** 1.5) });
function drawOptions(sh) {
  return seeded(() => {
    const P = buildProblem(sh), np = P.pairs.length, w = weights(sh.R), forced = forcedRep(sh.R, np);
    // no partner repeats beyond the forced ones; a late start can leave no such set, then one more at a time
    let res = null, extra = REPEATS;
    for (; extra <= 2 * sh.R; extra++) { res = bestSets(P, w, limitFor(P), 40, forced + extra); if (res.sets.length) break; }
    if (!res.sets.length) return null;
    const many = sh.R > 8, list = res.sets.slice(0, many ? 14 : 40).map((s, i) => {   // ordering long days is the slow part
     
      const o = orderSet(s.ms, sh, i < 5 ? 20 : 6, many ? 1 : 3), tgt = Object.fromEntries(sh.ps.map((n) => [n, 0]));
      o.rounds.forEach((r) => r.a.concat(r.b).forEach((n) => { tgt[n]++; }));
      const L = drawLoss(o.rounds, sh.ps, sh.from);
      return { rounds: o.rounds, ev: evaluate(o.rounds, sh.ps, sh.from, true), tgt, total: L.total, i };
    }).sort((x, y) => (Math.abs(x.total - y.total) > 1e-9 ? x.total - y.total : x.i - y.i));   // ties: always the same one
    // the choices behind "Regenerate": each differs from every one before it in at least three matches
    const near = [], set = (x) => x.rounds.map((r) => clashKey(r.a, r.b)), far = Math.min(3, sh.R - 1);
    for (const x of list) {
      if (near.length === 10 || x.total > list[0].total + 8) break;
      const k = set(x); if (near.every((y) => { const o = set(y); return k.filter((m) => !o.includes(m)).length >= far; })) near.push(x);
    }
    const tally = (ms) => { const o = {}; ms.forEach((m) => m.o.forEach((k) => { o[k] = (o[k] || 0) + 1; })); return { gap: sum(ms.map((m) => m.g)) / ms.length, opp: sum(Object.values(o).map((c) => c - 1)), most: Math.max(...Object.values(o)) }; };
    const only = (aim) => { const r = bestSets(P, weights(sh.R, { even: 0, part: 0, opp: 0, ...aim }), { moves: 10000, nodes: 6000 }, 1, forced + extra); return r.sets.length ? tally(r.sets[0].ms) : null; };
    const mixW = () => { const o = bestSets(P, { ...weights(sh.R, { even: 0, part: 0, opp: 20 }), oppHist: 0, teams: 0 }, { moves: 10000, nodes: 6000 }, 1, forced + extra); return o.sets.length ? tally(o.sets[0].ms) : null; };
    return { list: near, proven: res.proven, nodes: res.nodes, alone: { even: only({ even: 40 }), mix: mixW() } };
  });
}

/* ---------- the score: the same sum the search minimises, read back from the rounds */
function drawLoss(rounds, ps, from) {
  const R = rounds.length, np = ps.length * (ps.length - 1) / 2, U = usage(ps), part = {}, opp = {}, none = { part: 0, opp: 0, last: 0 };
  if (!R) return { even: 0, part: 0, opp: 0, fair: 0, total: 0, each: [] };
  let even = 0, pt = 0, op = 0;
  const each = rounds.map((r) => {
    const e = gapLoss(gapOf(r.a, r.b)); let p = 0, o = 0;
    for (const t of [r.a, r.b]) { const k = pk(...t), u = U[k] || none; p += MIX.partToday * (part[k] || 0) + MIX.partLast * u.last + MIX.partHist * u.part; part[k] = (part[k] || 0) + 1; }
    for (const x of r.a) for (const y of r.b) { const k = pk(x, y); o += MIX.oppToday * AGAIN(opp[k] || 0) + MIX.oppHist * (U[k] || none).opp; }
    for (const x of r.a) for (const y of r.b) { const k = pk(x, y); opp[k] = (opp[k] || 0) + 1; }
    o += 4 * MIX.teams * Math.min(6, met(r.a, r.b)) / 6;
    even += e; pt += p; op += o;
    return Math.max(0, Math.round(100 - (AIM.even * e + AIM.part * p / 2 + AIM.opp * o / 4) * 100 / (100 - AIM.fair)));
  });
  // repeats nobody could avoid are not held against the draw
  pt = (pt - MIX.partToday * forcedRep(R, np)) / (2 * R); op = (op - MIX.oppToday * oppFloor(4 * R, np)) / (4 * R); even /= R;
  const c = ps.map((n) => rounds.filter((r) => r.a.includes(n) || r.b.includes(n)).length), ev = evaluate(rounds, ps, from, false);
  const fair = MIX.count * Math.min(1, (Math.max(...c) - Math.min(...c)) * ps.length / (4 * R)) + MIX.rest * Math.min(1, (ev.run3 + ev.longRest) / (2 * R));
  return { even, part: pt, opp: op, fair, each, total: AIM.even * even + AIM.part * pt + AIM.opp * op + AIM.fair * fair };
}

/* ---------- checks: every draw is read back from its rounds, however it was made */
const GAPS = [[0.5, 'Even', 'ok'], [1.25, 'Close', 'ok'], [2.5, 'Uneven', 'mid'], [Infinity, 'Lopsided', 'bad']];
const gapWord = (g) => GAPS.find(([x]) => g <= x);
const QUAL = [[80, 'Excellent', 'ok'], [65, 'Good', 'ok'], [50, 'Fair', 'mid'], [-1, 'Poor', 'bad']];
const qualWord = (q) => QUAL.find(([x]) => q >= x);
const infoOf = (n) => CFG.players.find((q) => q.n === n);
// what the site does not know about a player, in words ('' = nothing missing)
function gapsOf(n) {
  const x = infoOf(n); if (!x || guestOf(n)) return 'new player, rating only';
  const no = [['e', 'Elo'], ['a', 'adjusted strength'], ['w', 'win %'], ['f', 'last 10']].filter(([k]) => x[k] == null).map((t) => t[1]);
  if (!x.last) no.unshift('rating (counted as 3)');
  return no.length ? 'no ' + no.join(', ') : x.ln < 10 ? `only ${x.ln} match${x.ln === 1 ? '' : 'es'} played` : '';
}
function auditDraw(rounds, ps, from, want) {
  const part = {}, opp = {}, cl = {}, cnt = Object.fromEntries(ps.map((n) => [n, 0])), errs = [], twice = [], odd = [], R = rounds.length, np = ps.length * (ps.length - 1) / 2;
  const rows = rounds.map((r, i) => {
    const four = [...r.a, ...r.b], no = i + 1;
    if (r.a.length !== 2 || r.b.length !== 2 || new Set(four).size !== 4) twice.push(`Match ${no}: needs four different players.`);
    four.forEach((n) => { if (!(n in cnt)) odd.push(`Match ${no}: ${n} is not playing today.`); else { cnt[n]++; if ((from[n] || 1) > no) odd.push(`Match ${no}: ${n} only joins in round ${from[n]}.`); } });
    const teams = [r.a, r.b].map((t) => { const k = pk(...t), h = hp(...t); part[k] = (part[k] || 0) + 1; return { t, today: part[k], ever: h[0], last: !!HIST.day && h[3] === HIST.day }; });
    const faces = []; for (const x of r.a) for (const y of r.b) { const k = pk(x, y); opp[k] = (opp[k] || 0) + 1; faces.push({ x, y, nth: opp[k], ever: hp(x, y)[1] }); }
    const ck = clashKey(r.a, r.b); cl[ck] = (cl[ck] || 0) + 1;
    const g = gapOf(r.a, r.b);
    return { g, word: gapWord(g), teams, faces, again: faces.filter((f) => f.nth > 1), met: met(r.a, r.b), metToday: cl[ck] };
  });
  const reps = (o) => sum(Object.values(o).map((c) => c - 1)), short = [];
  if (want) for (const n of ps) if (cnt[n] < want[n] || (cnt[n] > want[n] && sum(Object.values(want)) === 4 * R)) short.push(`${n} has ${cnt[n]} matches, not ${want[n]}.`);
  errs.push(...twice, ...odd, ...short);
  const A = { rows, errs, twice, odd, short, cnt, part, opp, R, pairs: Object.keys(part).length, partRep: reps(part), partMin: forcedRep(R, np), oppRep: reps(opp), oppMin: Math.max(0, 4 * R - np),
    most: Math.max(0, ...Object.values(opp)), mostWho: Object.entries(opp).sort((x, y) => y[1] - x[1])[0], clashRep: reps(cl), lastPairs: sum(rows.map((r) => r.teams.filter((t) => t.last).length)),
    gap: R ? sum(rows.map((r) => r.g)) / R : 0, worst: Math.max(0, ...rows.map((r) => r.g)), lop: rows.filter((r) => r.word[1] === 'Lopsided').length, spread: Math.max(...Object.values(cnt)) - Math.min(...Object.values(cnt)),
    miss: ps.map((n) => [n, gapsOf(n)]).filter((x) => x[1]) };
  // last session's partners nobody can avoid: the pairs that were not together then can't fill every team
  A.lastMin = Math.max(0, 2 * R - (np - sum(Object.values(usage(ps)).map((u) => u.last))));
  const L = errs.length ? null : drawLoss(rounds, ps, from), pct = (x) => Math.max(0, Math.min(100, Math.round(100 * (1 - x))));
  A.q = L ? Math.max(0, Math.min(100, Math.round(100 - L.total))) : 0;
  A.qParts = L ? [L.even, L.part, L.opp, L.fair].map(pct) : [0, 0, 0, 0];
  rows.forEach((r, i) => { r.q = L ? L.each[i] : 0; });
  const w = qualWord(A.q); A.qWord = errs.length ? 'Not valid' : w[1]; A.qCls = errs.length ? 'bad' : w[2];
  // every check, as [2 passed / 1 worth a look / 0 not allowed, what, result, target]
  const cs = Object.values(cnt), lo = Math.min(...cs), hi = Math.max(...cs);
  A.checks = [
    [twice.length ? 0 : 2, 'Four different players in every match', twice.length ? `${twice.length} broken` : 'yes', 'every match'],
    [odd.length ? 0 : 2, 'Only players who are here in that round', odd.length ? `${odd.length} broken` : 'yes', 'every match'],
    [short.length ? 0 : hi - lo ? 1 : 2, 'Matches each', lo === hi ? `${lo} for everyone` : `${lo} to ${hi}`, 'the same for everyone'],
    [A.partRep > A.partMin ? 1 : 2, 'Partner pairs repeated', A.partRep, A.partMin ? `${A.partMin} forced` : 'none'],
    [A.lastPairs > A.lastMin ? 1 : 2, 'Partners from the last session', A.lastPairs, A.lastMin ? `at least ${A.lastMin}` : 'none'],
    [A.most > 2 ? 1 : 2, 'Opponents meeting again', `${A.oppRep}, at most ${times(A.most)} for any two`, A.oppMin ? `at least ${A.oppMin}` : 'none'],
    [A.clashRep ? 1 : 2, 'Same two teams again', A.clashRep, 'none'],
    [A.lop ? 1 : 2, 'Strength gap', `${A.gap.toFixed(1)} average, ${A.worst.toFixed(1)} widest`, '2.5 or less'],
    [A.miss.length ? 1 : 2, 'Player numbers', A.miss.length ? A.miss.map(([n, t]) => `${n}: ${t}`).join('; ') : 'complete', 'all five for everyone'],
    [HIST.n ? 2 : 1, 'Match history', HIST.n ? `${HIST.n} matches, up to ${HIST.day}` : 'none: partners and opponents count from today only', 'every match'],
  ];
  return A;
}

/* ---------- display */
const times = (k) => (k === 1 ? 'once' : k === 2 ? 'twice' : `${k} times`);
const nth = (k) => (k === 2 ? '2nd' : k === 3 ? '3rd' : `${k}th`);
const chip = (cls, t) => `<span class="fo-c ${cls}">${t}</span>`;
const span = (v) => { const lo = Math.min(...v), hi = Math.max(...v); return lo === hi ? times(lo) : `${lo} to ${hi} times`; };
function fixtureInfo(r, x) {
  const A = str(r.a), B = str(r.b), p = predTxt(r.a, r.b);
  const partner = (t) => {
    const nm = `<b>${esc(t.t.join(' + '))}</b>`;
    if (t.today > 1) return chip('bad', `${nm} partners again today (${nth(t.today)})`);
    if (!t.ever) return chip('ok', `${nm} first time as partners`);
    return chip(t.last ? 'mid' : '', `${nm} partners ${times(t.ever)}${t.last ? ', also last session' : ''}`);
  };
  const opp = x.again.length ? x.again.map((o) => chip(o.nth > 2 ? 'bad' : 'mid', `<b>${esc(o.x)} v ${esc(o.y)}</b> ${nth(o.nth)} time today`)).join('') : chip('ok', 'All opponents new today');
  const teams = x.metToday > 1 ? chip('bad', 'Same two teams again today') : x.met ? chip('', `These teams met ${times(x.met)} before`) : chip('ok', 'First time these teams meet');
  return `<div class="fo-s" role="group" aria-label="Team strength"><span class="${A > B ? 'up' : ''}"><small>Strength</small><b>${A.toFixed(1)}</b></span>
      <span class="fo-g ${x.word[2]}"><b>${x.word[1]}</b><small>gap ${x.g.toFixed(1)}</small></span><span class="r ${B > A ? 'up' : ''}"><small>Strength</small><b>${B.toFixed(1)}</b></span></div>
    <div class="fo-cs">${x.teams.map(partner).join('')}${opp}${HIST.n ? chip('', `Opponents met ${span(x.faces.map((f) => f.ever))} this season`) : ''}${teams}</div>${p ? `<div class="md-m-f"><span>${esc(p)}</span></div>` : ''}`;
}
const PARTN = ['Even teams', 'New partners', 'New opponents', 'Fair playing time'];
const qualityHead = (A) => {
  const look = A.checks.filter((c) => c[0] === 1).length, v = A.errs.length ? ['bad', 'Not valid'] : look ? ['mid', `Valid · ${look} worth a look`] : ['ok', 'Valid · every check passed'];
  return `<div class="fo-q ${A.qCls}"><b>${A.q}</b><span><strong>${A.qWord} draw</strong><small>Fixture quality out of 100</small></span>${chip(v[0], v[1])}</div>
    <div class="fo-ps">${A.qParts.map((v, i) => `<div><span>${PARTN[i]} <small>${Object.values(AIM)[i]}%</small></span><b>${v}</b><i style="--v:${v}%"></i></div>`).join('')}</div>`;
};
// what had to give, and how sure the pick is
function drawReport(d, A) {
  const n = d.ps.length, o = d.opt, warn = [], np = n * (n - 1) / 2, best = !!(o && o.proven && !o.i), late = d.ps.some((x) => d.from[x] > 1);   // best: a reason can be given only for a draw the full search picked
  if (A.partRep > A.partMin) {
    const who = [...new Set(A.rows.flatMap((x) => x.teams.filter((t) => t.today > 1).map((t) => t.t.join(' + '))))].join(', ');
    warn.push(`${who} play together more than once.${late ? ' The late start leaves no way round it.' : ''}`);
  } else if (A.partRep) warn.push(`${A.partRep} partner repeat${A.partRep > 1 ? 's' : ''}: ${n} players make only ${np} pairs, so this can't be avoided.`);
  if (A.oppMin) warn.push(`${A.R} matches bring ${4 * A.R} meetings between opponents, and ${n} players make only ${np} pairs: at least ${A.oppMin} repeat meeting${A.oppMin > 1 ? 's' : ''} can't be avoided. This draw has ${A.oppRep}.`);
  if (A.lop) warn.push(`${A.lop} lopsided ${A.lop > 1 ? 'matches' : 'match'} (strength gap over 2.5, about five points or more).${2 * A.R === np && !A.partRep ? ' Every possible pair plays once here, the two strongest together included.' : best ? ' The draws without it scored worse overall.' : ''}`);
  if (A.most > 2) { const [x, y] = A.mostWho[0].split('|'); warn.push(`${x} and ${y} meet ${A.most} times.${best ? ' The draws that keep them apart more scored worse overall.' : ''}`); }
  if (A.clashRep) warn.push(`${A.clashRep} match${A.clashRep > 1 ? 'es repeat' : ' repeats'} the same two teams.`);
  if (A.miss.length) warn.push(`Less to go on for ${A.miss.map(([p, t]) => `${p} (${t})`).join(', ')}.`);
  return (A.errs.length ? `<div class="md-err"><b>This draw is not valid and can't be started.</b> ${A.errs.map(esc).join(' ')}</div>` : '')
    + (warn.length ? `<div class="fo-w"><b>Worth knowing before you start</b><ul>${warn.map((t) => `<li>${esc(t)}</li>`).join('')}</ul></div>` : '')
    + (o ? `<p class="md-note">${o.i ? `Choice ${o.i + 1} of ${o.n}, the next best after the ones before it.` : o.proven ? 'Every possible set of matches for these players was weighed; the best few were then compared on rests too.' : 'There are too many possible draws to weigh them all here. This is the best one found.'} The same players and settings always give the same draw.</p>` : '');
}

/* ---------- the four views: strength, partners, opponents, quality */
let fxView = '';
const VIEWS = [['strength', 'Player strength'], ['partners', 'Pairing history'], ['opponents', 'Opponent history'], ['quality', 'Fixture quality']];
const viewBar = (has) => `<div class="fo-v" role="group" aria-label="Numbers behind the fixtures">${VIEWS.map(([k, t]) => `<button type="button" data-fx="${k}" aria-pressed="${fxView === k}" aria-controls="fo-panel"${k === 'quality' && !has ? ' disabled title="Generate the fixtures first"' : ''}>${t}</button>`).join('')}</div>`;
const tbl = (head, rows, cls = '') => `<div class="fo-tw ${cls}" tabindex="0"><table class="fo-t"><thead><tr>${head.map((h) => `<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
function viewHTML(ps, d) {
  if (fxView === 'strength') {
    const f = (v, k = 0) => (v == null ? '–' : k ? v.toFixed(k) : v);
    const row = (p) => { const x = guestOf(p) ? null : infoOf(p), m = gapsOf(p); return `<tr><td><b>${esc(p)}</b>${m ? `<small>${esc(m)}</small>` : ''}</td><td>${RATE(p)}</td>${x ? `<td>${f(x.elo)}</td><td>${x.adj == null ? '–' : sg(x.adj, 2)}</td><td>${x.win == null ? '–' : Math.round(100 * x.win) + '%'}</td><td>${esc(x.l10 || '–')}</td>` : '<td>–</td><td>–</td><td>–</td><td>–</td>'}<td><b class="fo-n">${STR(p).toFixed(1)}</b></td></tr>`; };
    return tbl(['Player', 'Rating', 'Elo', 'Adjusted', 'Win %', 'Last 10', 'Strength'], ps.slice().sort((x, y) => STR(y) - STR(x)).map(row))
      + '<p class="md-note">Strength (1 to 5) is the plain average of the five numbers, each put on the same 1 to 5 scale. The last 10 count by points won above what partners and opponents predict, not just wins. It is used only for the fixtures: ratings and the leaderboard stay as they are.</p>';
  }
  if (fxView === 'partners' || fxView === 'opponents') {
    const k = fxView === 'partners' ? 0 : 1, now = {}; if (d) d.rounds.forEach((r) => { for (const [x, y] of k ? r.a.flatMap((x) => r.b.map((y) => [x, y])) : [r.a, r.b]) now[pk(x, y)] = (now[pk(x, y)] || 0) + 1; });
    const prs = ps.flatMap((x, i) => ps.slice(i + 1).map((y) => ({ x, y, h: hp(x, y), n: now[pk(x, y)] || 0 }))).map((p) => ({ ...p, rate: p.h[k] / Math.max(1, p.h[2]) })).sort((x, y) => x.rate - y.rate || x.h[k] - y.h[k]);
    return tbl(['Pair', k ? 'Met' : 'Together', 'A day', k ? 'Last met' : 'Last together', ...(d ? ['In this draw'] : [])], prs.map((p) => `<tr><td><b>${esc(p.x)} ${k ? 'v' : '+'} ${esc(p.y)}</b></td><td>${p.h[k] || 'never'}</td><td>${p.h[2] ? p.rate.toFixed(1) : '–'}</td><td class="${HIST.day && p.h[3 + k] === HIST.day && !k ? 'mid' : ''}">${esc(p.h[3 + k] || '–')}</td>${d ? `<td class="${p.n > (k ? 2 : 1) ? 'bad' : p.n ? 'ok' : ''}">${p.n ? times(p.n) : '–'}</td>` : ''}</tr>`), 'tall')
      + `<p class="md-note">${k ? 'Opponents' : 'Partners'} over all ${HIST.n} matches up to ${esc(HIST.day)}, least used first. "A day" is the count for each day both played, so a missed day doesn't look like a fresh pair; the draw uses that number.</p>`;
  }
  if (fxView === 'quality' && d) {
    const A = auditDraw(d.rounds, d.ps, d.from, d.base), al = d.opt && d.opt.alone;
    const rows = d.rounds.map((r, i) => { const x = A.rows[i], w = qualWord(x.q); return `<tr><td>${i + 1}</td><td><b>${esc(tname(r.a))}</b></td><td>${str(r.a).toFixed(1)}</td><td><b>${esc(tname(r.b))}</b></td><td>${str(r.b).toFixed(1)}</td><td class="${x.word[2]}">${x.g.toFixed(1)}</td><td>${x.teams.map((t) => t.ever).join(' · ')}</td><td>${x.faces.map((f) => f.ever).join(' · ')}</td><td class="${w[2]}">${x.q} ${w[1]}</td></tr>`; });
    return tbl(['#', 'Team A', 'Strength', 'Team B', 'Strength', 'Gap', 'Partners before', 'Opponents before', 'Quality'], rows, 'wide')
      + `<p class="md-note">Before: matches this season as partners (team A · team B) and as opponents (the four pairs across the net).</p>`
      + tbl(['Check', 'This draw', 'Target'], A.checks.map(([ok, t, v, w]) => `<tr><td>${esc(t)}</td><td class="${ok === 2 ? 'ok' : ok ? 'mid' : 'bad'}">${ok === 2 ? '✓' : ok ? '!' : '✕'} ${esc(v)}</td><td>${esc(w)}</td></tr>`))
      + (al && al.even && al.mix ? `<p class="md-note"><b>The trade-off.</b> Even teams alone: average gap ${al.even.gap.toFixed(1)}, ${al.even.opp} repeat meetings, the same two up to ${times(al.even.most)}. New opponents alone: gap ${al.mix.gap.toFixed(1)}, ${al.mix.opp} repeats, up to ${times(al.mix.most)}. This draw: gap ${A.gap.toFixed(1)}, ${A.oppRep} repeats, up to ${times(A.most)}.</p>` : '')
      + `<p class="md-note">Quality is 100 less what each aim loses: ${PARTN.map((t, i) => `${t.toLowerCase()} ${Object.values(AIM)[i]}%`).join(', ')}. Repeats the numbers force don't count against it.</p>`;
  }
  return '';
}
