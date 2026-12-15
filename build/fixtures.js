/* ------------------------------------------------------------------ fixture optimizer (see build/fixtures.py) */
// Hard rules: four different players a match, everyone the matches asked for, nobody before they arrive.
// Then one cost, smallest wins. It adds up: how far apart the teams are; a partner repeated today; a partner from the
// last session, or an often-used one; opponents meeting again today, or often before; two teams that have met before.
// The search walks every possible set of matches, skipping a branch only when its lowest possible cost is already
// beaten, so when it finishes in time the answer is the best there is (`proven`), not a lucky shuffle.
const HIST = CFG.hist || { pairs: {}, clash: {}, day: '' };
const hp = (x, y) => HIST.pairs[pk(x, y)] || [0, 0, 0, ''];          // [partners, opponents, days both played, last as partners]
const clashKey = (a, b) => { const p = pk(...a), q = pk(...b); return p < q ? p + '#' + q : q + '#' + p; };
const met = (a, b) => HIST.clash[clashKey(a, b)] || 0;
const gapOf = (a, b) => Math.abs(sum(a.map(STR)) - sum(b.map(STR)));
// what each thing costs. A gap of 1.0 (about two points on the scoreboard) costs 20, 2.0 costs 60;
// past 2.5 the match is lopsided and each further 1.0 costs 40 more.
// opponents meeting again today: the second time costs 1, the third 3 more, the fourth 6 more (times COST.oppToday)
const AGAIN = (c) => c * (c + 1) / 2;
const COST = { gap: 10, gap2: 10, far: 40, partToday: 100, partLast: 6, partHist: 3, oppToday: 12, oppHist: 3, clash: 0.5, rest: 0.25 };

// A partner repeat (user, 2026-12-15): at most one more than the numbers force, and only when it makes the teams much more
// even. Its cost of 100 is what the closer matches have to win back first.
const REPEATS = 1;
const gapCost = (g, w = COST) => w.gap * g + w.gap2 * g * g + w.far * Math.max(0, g - 2.5);

function buildProblem(sh) {
  const ps = sh.ps, n = ps.length, id = [], pairs = [];
  for (let i = 0; i < n; i++) { id.push(new Int16Array(n)); }
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) { id[i][j] = id[j][i] = pairs.length; pairs.push([i, j]); }
  // how often a pair was used for the days both were there, from 0 (least of today's players) to 1 (most)
  const spread = (k) => { const v = pairs.map(([i, j]) => { const h = hp(ps[i], ps[j]); return h[k] / Math.max(1, h[2]); }), lo = Math.min(...v), hi = Math.max(...v); return v.map((x) => (hi > lo ? (x - lo) / (hi - lo) : 0)); };
  const partH = spread(0), oppH = spread(1), lastDay = pairs.map(([i, j]) => HIST.day && hp(ps[i], ps[j])[3] === HIST.day);
  const extra = 4 * sh.R - sum(ps.map((x) => sh.base[x]));
  const base = ps.map((x) => sh.base[x]), up = ps.map((x) => (extra > 0 && sh.base[x] < sh.cap[x] ? sh.base[x] + 1 : sh.base[x]));
  const M = [];
  for (let x = 0; x < pairs.length; x++) for (let y = x + 1; y < pairs.length; y++) {
    const [a, b] = pairs[x], [c, d] = pairs[y];
    if (a === c || a === d || b === c || b === d) continue;
    const A = [ps[a], ps[b]], B = [ps[c], ps[d]], o = [id[a][c], id[a][d], id[b][c], id[b][d]], g = gapOf(A, B);
    M.push({ p: [a, b, c, d], t: [x, y], o, g, rel: Math.max(...[a, b, c, d].map((i) => sh.from[ps[i]])),
      partH: partH[x] + partH[y], last: lastDay[x] + lastDay[y], oppH: sum(o.map((k) => oppH[k])) / 4, met: Math.min(6, met(A, B)) });
  }
  return { ps, n, R: sh.R, base, up, pairs, M, from: ps.map((x) => sh.from[x]) };
}

// the best `keep` sets of matches for the weights w, cheapest first
// cap: the most partner repeats a set may have
function bestSets(P, w, ms, keep = 1, cap = Infinity) {
  const { n, R, base, up, pairs } = P, t0 = performance.now(), np = pairs.length, nm = P.M.length;
  const stat = (m) => gapCost(m.g, w) + w.partLast * m.last + w.partHist * m.partH + w.oppHist * m.oppH + w.clash * m.met;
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
  const seen = new Set();
  const record = (pick, c) => {
    if (c >= bar) return;
    const k = pick.slice().sort((x, y) => x - y).join(); if (seen.has(k)) return; seen.add(k);
    top.push({ c, pick: pick.slice() }); top.sort((x, y) => x.c - y.c); if (top.length > keep) seen.delete(top.pop().pick.slice().sort((x, y) => x - y).join());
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
      const z = here.map((i) => [i, (base[i] - cnt[i]) / Math.max(1, r - P.from[i] + 1) + Math.random() * 0.3]).sort((x, y) => y[1] - x[1]).slice(0, 4).map((x) => x[0]);
      const i = [idx(z[0], z[1], z[2], z[3]), idx(z[0], z[2], z[1], z[3]), idx(z[0], z[3], z[1], z[2])].sort((x, y) => now(M[x]) - now(M[y]))[0];
      pick.push(i); add(M[i], 1);
    }
    const ok = pick.length === R && base.every((b, i) => cnt[i] >= b);
    for (const i of pick) add(M[i], -1);
    return ok && legal(pick) ? pick : null;
  };
  const legal = (pick) => { const c = new Int16Array(n), l = new Int16Array(R + 2); if (2 * R - new Set(pick.flatMap((i) => M[i].t)).size > cap) return false; for (const i of pick) { for (const p of M[i].p) c[p]++; for (let f = 2; f <= M[i].rel; f++) l[f]++; } for (let i = 0; i < n; i++) if (c[i] < base[i] || c[i] > up[i]) return false; for (let f = 2; f <= R; f++) if (l[f] > R - f + 1) return false; return true; };
  const anyMove = (pick) => {
    const t = pick.slice(), i = Math.random() * R | 0, A = M[t[i]].p.slice();
    const re = (q) => { const s = Math.random() * 3 | 0; return s === 0 ? idx(q[0], q[1], q[2], q[3]) : s === 1 ? idx(q[0], q[2], q[1], q[3]) : idx(q[0], q[3], q[1], q[2]); };
    if (R > 1 && n > 4 && Math.random() < 0.75) {   // two matches swap a player, so everyone's count stays the same
      let j = Math.random() * (R - 1) | 0; if (j >= i) j++;
      const B = M[t[j]].p.slice(), xs = A.filter((x) => !B.includes(x)), ys = B.filter((y) => !A.includes(y));
      if (!xs.length || !ys.length) { t[i] = re(A); return t; }
      const x = xs[Math.random() * xs.length | 0], y = ys[Math.random() * ys.length | 0];
      A[A.indexOf(x)] = y; B[B.indexOf(y)] = x; t[i] = re(A); t[j] = re(B);
    } else if (n > 4 && up.some((u, k) => u > base[k]) && Math.random() < 0.5) {   // the extra match goes to someone else
      const out = [...Array(n).keys()].filter((x) => !A.includes(x)); A[Math.random() * 4 | 0] = out[Math.random() * out.length | 0]; t[i] = re(A);
    } else t[i] = re(A);
    return t;
  };
  const warm = Math.min(ms * 0.35, 60 + nm * 0.8);
  while (performance.now() - t0 < warm) {
    let cur = null; for (let k = 0; k < 60 && !cur; k++) cur = start();
    if (!cur) break;
    let c = full(cur); record(cur, c);
    for (let k = 0, T = 25; k < 2500; k++, T *= 0.9975) {
      const t = anyMove(cur); if (!legal(t)) continue;
      const d = full(t); if (d < c || Math.random() < Math.exp((c - d) / T)) { cur = t; c = d; record(cur, c); }
      if ((k & 127) === 0 && performance.now() - t0 > warm) break;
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
    if ((++nodes & 255) === 0 && performance.now() - t0 > ms) proven = false;
    if (!proven) return;
    const left = R - pick.length;
    let tot = 0; for (let i = 0; i < n; i++) { need[i] = Math.max(0, base[i] - cnt[i]); tot += need[i]; }
    if (!left) { if (!tot) record(pick, cost); return; }
    if (tot > 4 * left) return;
    const open = []; for (let i = 0; i < nm; i++) if (!ban[i] && fits(M[i])) { val[i] = now(M[i]); open.push(i); }
    if (open.length < left && open.length === 0) return;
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
    const opts = (who < 0 ? open : open.filter((i) => M[i].p.includes(who))).sort((x, y) => val[x] - val[y]), vs = opts.map((i) => val[i]), shut = [];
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
  return { sets: top.map((t) => ({ cost: t.c, ms: t.pick.map((i) => M[i]) })), proven, nodes, time: performance.now() - t0 };
}

// Puts one set of matches in round order: the order never changes who plays with whom, only the rests.
function orderSet(set, sh, fast) {
  const pl = set.map((m) => ({ a: [sh.ps[m.p[0]], sh.ps[m.p[1]]], b: [sh.ps[m.p[2]], sh.ps[m.p[3]]], rel: m.rel }));
  const tops = [];
  for (let k = 0; k < (fast ? 8 : 25); k++) { const r = orderRounds(pl, sh.ps, sh.R, sh.from); if (r) tops.push({ r, c: evaluate(r, sh.ps, sh.from, false).cost }); }
  if (!tops.length) tops.push({ r: pl.slice().sort((x, y) => x.rel - y.rel).map(({ a, b }) => ({ a, b })), c: 0 });   // always valid with late arrivals
  tops.sort((x, y) => x.c - y.c);
  let best = null;
  for (const t of tops.slice(0, fast ? 1 : 3)) { const p = polish(t.r, sh.ps, sh.from, false); if (!best || p.ev.cost < best.ev.cost) best = p; }
  return best;
}
const restCost = (ev) => 200 * ev.runPen + 45 * ev.b2b + 25 * ev.b2bTop + 14 * ev.restPen;

// The day's draw: the best sets of matches, each in its best order. The first is the draw; the rest are the next best,
// for "Next best draw". `alone` is what each aim could reach if nothing else counted, to show the trade-off.
function drawOptions(sh) {
  const P = buildProblem(sh), t0 = performance.now();
  const forced = Math.max(0, 2 * sh.R - P.pairs.length), keep = sh.R > 8 ? 16 : 60;
  let res = bestSets(P, COST, 1500, keep, forced + REPEATS);
  if (!res.sets.length) res = bestSets(P, { ...COST, partToday: 400 }, 1500, keep);   // late starts can force more: then the fewest there are
  if (!res.sets.length) return null;
  const list = [], t1 = performance.now();
  for (const s of res.sets) {
    if (list.length && performance.now() - t1 > 900) break;
    const o = orderSet(s.ms, sh, list.length > 2), tgt = Object.fromEntries(sh.ps.map((n) => [n, 0]));
    o.rounds.forEach((r) => r.a.concat(r.b).forEach((n) => { tgt[n]++; }));
    // rests decide between sets that are nearly as good as each other
    list.push({ rounds: o.rounds, ev: evaluate(o.rounds, sh.ps, sh.from, true), tgt, cost: s.cost, total: s.cost + COST.rest * restCost(o.ev) });
  }
  const top = Math.min(...list.map((x) => x.total));
  const near = list.filter((x) => x.total <= top * 1.2 + 25).sort((x, y) => x.total - y.total).slice(0, 10);
  const only = (w, cap = forced) => { const r = bestSets(P, { ...COST, gap: 0, gap2: 0, far: 0, partLast: 0, partHist: 0, oppToday: 0, oppHist: 0, clash: 0, ...w }, 220, 1, cap); return r.sets.length ? tally(r.sets[0].ms) : null; };
  const tally = (ms) => { const o = {}, t = {}; ms.forEach((m) => { m.o.forEach((k) => { o[k] = (o[k] || 0) + 1; }); m.t.forEach((k) => { t[k] = (t[k] || 0) + 1; }); }); return { gap: sum(ms.map((m) => m.g)) / ms.length, opp: sum(Object.values(o).map((c) => c - 1)), most: Math.max(...Object.values(o)), worst: Math.max(...ms.map((m) => m.g)), rep: sum(Object.values(t).map((c) => c - 1)) }; };
  return { list: near, proven: res.proven, nodes: res.nodes, alone: { even: only({ gap: COST.gap, gap2: COST.gap2, far: COST.far }), mix: only({ oppToday: COST.oppToday }), strict: near.some((x) => x.ev.rep > forced) ? only(COST) : null } };
}

/* ---------- checks: every draw is read back from its rounds, however it was made */
const GAPS = [[0.5, 'Even', 'ok'], [1.25, 'Close', 'ok'], [2.5, 'Uneven', 'mid'], [Infinity, 'Lopsided', 'bad']];
const shownGap = (a, b) => Math.round(10 * Math.abs(str(a) - str(b))) / 10;   // from the two numbers on screen, so they always agree
const gapWord = (g) => GAPS.find(([x]) => g <= x);
function auditDraw(rounds, ps, from, want) {
  const part = {}, opp = {}, cl = {}, cnt = Object.fromEntries(ps.map((n) => [n, 0])), errs = [], R = rounds.length, np = ps.length * (ps.length - 1) / 2;
  const rows = rounds.map((r, i) => {
    const four = [...r.a, ...r.b], no = i + 1;
    if (r.a.length !== 2 || r.b.length !== 2 || new Set(four).size !== 4) errs.push(`Match ${no}: needs four different players.`);
    four.forEach((n) => { if (!(n in cnt)) errs.push(`Match ${no}: ${n} is not playing today.`); else { cnt[n]++; if ((from[n] || 1) > no) errs.push(`Match ${no}: ${n} only joins in round ${from[n]}.`); } });
    const teams = [r.a, r.b].map((t) => { const k = pk(...t), h = hp(...t); part[k] = (part[k] || 0) + 1; return { t, today: part[k], ever: h[0], last: !!HIST.day && h[3] === HIST.day }; });
    const again = []; for (const x of r.a) for (const y of r.b) { const k = pk(x, y); opp[k] = (opp[k] || 0) + 1; if (opp[k] > 1) again.push({ x, y, nth: opp[k], ever: hp(x, y)[1] }); }
    const ck = clashKey(r.a, r.b); cl[ck] = (cl[ck] || 0) + 1;
    const g = shownGap(r.a, r.b);
    return { g, word: gapWord(g), teams, again, met: met(r.a, r.b), metToday: cl[ck] };
  });
  const reps = (o) => sum(Object.values(o).map((c) => c - 1));
  if (want) for (const n of ps) if (cnt[n] < want[n] || (cnt[n] > want[n] && sum(Object.values(want)) === 4 * R)) errs.push(`${n} has ${cnt[n]} matches, not ${want[n]}.`);
  const A = { rows, errs, cnt, R, pairs: Object.keys(part).length, partRep: reps(part), partMin: Math.max(0, 2 * R - np), oppRep: reps(opp), oppMin: Math.max(0, 4 * R - np),
    most: Math.max(0, ...Object.values(opp)), mostWho: Object.entries(opp).sort((x, y) => y[1] - x[1])[0], clashRep: reps(cl), lastPairs: sum(rows.map((r) => r.teams.filter((t) => t.last).length)),
    gap: R ? sum(rows.map((r) => r.g)) / R : 0, worst: Math.max(0, ...rows.map((r) => r.g)), lop: rows.filter((r) => r.word[1] === 'Lopsided').length, spread: Math.max(...Object.values(cnt)) - Math.min(...Object.values(cnt)) };
  // quality out of 100: half is how even the matches are, on the same scale the search uses (a gap of 4 scores nothing), 30 partners, 20 opponents; repeats
  // nobody could avoid are not held against the draw
  const bal = 100 * (R ? sum(rows.map((r) => Math.max(0, 1 - gapCost(r.g) / gapCost(4)))) / R : 0);
  const prt = 100 * Math.max(0, 1 - (A.partRep - A.partMin) / Math.max(1, R)), ops = 100 * Math.max(0, 1 - (A.oppRep - A.oppMin) / Math.max(1, 2 * R) - 0.1 * Math.max(0, A.most - 2));
  A.q = errs.length ? 0 : Math.round(0.5 * bal + 0.3 * prt + 0.2 * ops);
  A.qParts = [bal, prt, ops].map(Math.round);
  A.qWord = errs.length ? 'Not valid' : A.q >= 85 && !A.lop ? 'Excellent' : A.q >= 70 && !A.lop ? 'Good' : A.q >= 50 ? 'Fair' : 'Poor';
  return A;
}

/* ---------- display */
const times = (k) => (k === 1 ? 'once' : k === 2 ? 'twice' : `${k} times`);
const nth = (k) => (k === 2 ? '2nd' : k === 3 ? '3rd' : `${k}th`);
const chip = (cls, t, tip = '') => `<span class="fo-c ${cls}"${tip ? ` title="${esc(tip)}"` : ''}>${t}</span>`;
function fixtureInfo(r, x) {
  const A = str(r.a), B = str(r.b), p = predTxt(r.a, r.b);
  const partner = (t) => {
    const nm = `<b>${esc(t.t.join(' + '))}</b>`;
    if (t.today > 1) return chip('mid', `${nm} partners again today (${nth(t.today)})`);
    if (!t.ever) return chip('ok', `${nm} first time as partners`);
    return chip(t.last ? 'mid' : '', `${nm} partners ${times(t.ever)}${t.last ? ', also last session' : ''}`);
  };
  const opp = x.again.length ? x.again.map((o) => chip(o.nth > 2 ? 'bad' : 'mid', `<b>${esc(o.x)} v ${esc(o.y)}</b> ${nth(o.nth)} time today`, `${o.ever} meetings this season`)).join('') : chip('ok', 'All opponents new today');
  const teams = x.metToday > 1 ? chip('bad', 'Same two teams again today') : x.met ? chip('', `These teams met ${times(x.met)} before`) : chip('ok', 'First time these teams meet');
  return `<div class="fo-s" role="group" aria-label="Team strength"><span class="${A > B ? 'up' : ''}"><small>Strength</small><b>${A.toFixed(1)}</b></span>
      <span class="fo-g ${x.word[2]}"><b>${x.word[1]}</b><small>gap ${x.g.toFixed(1)}</small></span><span class="r ${B > A ? 'up' : ''}"><small>Strength</small><b>${B.toFixed(1)}</b></span></div>
    <div class="fo-cs">${x.teams.map(partner).join('')}${opp}${teams}</div>${p ? `<div class="md-m-f"><span>${esc(p)}</span></div>` : ''}`;
}
// the numbers behind the draw, and what had to give
function drawReport(d, A) {
  const n = d.ps.length, o = d.opt, al = o && o.alone, warn = [], np = n * (n - 1) / 2, best = !!(o && o.proven && !o.i);   // best: a reason can be given only for a draw the full search picked
  if (A.partRep > A.partMin) {
    const who = [...new Set(A.rows.flatMap((x) => x.teams.filter((t) => t.today > 1).map((t) => t.t.join(' + '))))].join(', '), al0 = al && al.strict;
    warn.push(`${who} ${A.partRep > 1 ? 'repeat as partners' : 'are partners twice'}.${al0 && al0.gap > A.gap ? ` The best draw with no repeat has a widest gap of ${al0.worst.toFixed(1)} and an average of ${al0.gap.toFixed(1)}; this one has ${A.worst.toFixed(1)} and ${A.gap.toFixed(1)}.` : d.ps.some((x) => d.from[x] > 1) ? ' The late start leaves little room to avoid it.' : ''}`);
  } else if (A.partRep) warn.push(`${A.partRep} partner repeat${A.partRep > 1 ? 's' : ''}: ${n} players make only ${np} pairs, so this can't be avoided.`);
  if (A.lop) warn.push(`${A.lop} lopsided ${A.lop > 1 ? 'matches' : 'match'} (strength gap over 2.5, about five points or more).${2 * A.R === np && !A.partRep ? ' Every possible pair plays once here, the two strongest together included.' : best ? ' The draws without it scored worse overall.' : ''}`);
  if (A.most > 2) { const [x, y] = A.mostWho[0].split('|'); warn.push(`${x} and ${y} meet ${A.most} times.${best ? ' The draws that keep them apart more scored worse overall.' : ''}`); }
  if (A.clashRep) warn.push(`${A.clashRep} match${A.clashRep > 1 ? 'es repeat' : ' repeats'} the same two teams.`);
  const L = (ok, name, res, want) => `<tr><td>${name}</td><td class="${ok === 2 ? 'ok' : ok ? 'mid' : 'bad'}">${ok === 2 ? '✓' : ok ? '!' : '✕'} ${res}</td><td>${want}</td></tr>`;
  const cnts = Object.values(A.cnt), lo = Math.min(...cnts), hi = Math.max(...cnts);
  const checks = `<div class="fo-tw"><table class="fo-t"><thead><tr><th>Check</th><th>This draw</th><th>Target</th></tr></thead><tbody>
    ${L(A.errs.length ? 0 : 2, 'Invalid players, or twice in a match', A.errs.length, 'none')}
    ${L(A.partRep > A.partMin + REPEATS ? 1 : 2, 'Partner repeats', A.partRep, A.partMin ? `${A.partMin} forced, one more at most` : 'none, or one for much closer teams')}
    ${L(A.most > 2 ? 1 : 2, 'Opponents meeting again', `${A.oppRep}, at most ${times(A.most)} for any two`, A.oppMin ? `at least ${A.oppMin}` : 'none')}
    ${L(A.clashRep ? 1 : 2, 'Same two teams again', A.clashRep, 'none')}
    ${L(A.lop ? 1 : 2, 'Strength gap', `${A.gap.toFixed(1)} average, ${A.worst.toFixed(1)} widest`, '2.5 or less')}
    ${L(hi - lo ? 1 : 2, 'Matches each', lo === hi ? `${lo} for everyone` : `${lo} to ${hi}`, 'the same for everyone')}</tbody></table></div>`;
  const trade = al && al.even && al.mix ? `<p class="md-note"><b>The trade-off.</b> Even teams alone: average gap ${al.even.gap.toFixed(1)}, ${al.even.opp} repeat meetings, the same two up to ${times(al.even.most)}. New opponents alone: gap ${al.mix.gap.toFixed(1)}, ${al.mix.opp} repeats, up to ${times(al.mix.most)}. This draw: gap ${A.gap.toFixed(1)}, ${A.oppRep} repeats, up to ${times(A.most)}.</p>` : '';
  const how = o ? `<p class="md-note">${o.i ? `Choice ${o.i + 1} of ${o.n}, the next best after the ones before it.` : o.proven ? 'Every possible draw for these players was checked. This is the pick of the best few, with rests and the season’s partners and opponents deciding between them.' : 'There are too many possible draws to check them all here. This is the best one found in the time allowed.'}</p>` : '';
  const row = (p) => { const g = guestOf(p), x = CFG.players.find((q) => q.n === p); return g || !x ? `<tr><td>${esc(p)}</td><td>${RATE(p)}</td><td colspan="3">new player: rating only</td><td><b>${STR(p).toFixed(1)}</b></td></tr>` : `<tr><td>${esc(p)}</td><td>${x.r}</td><td>${x.elo}</td><td>${esc(x.l10)}</td><td>${x.ov.toFixed(1)}</td><td><b>${STR(p).toFixed(1)}</b></td></tr>`; };
  return (A.errs.length ? `<div class="md-err"><b>This draw is not valid.</b> ${A.errs.map(esc).join(' ')}</div>` : '')
    + (warn.length ? `<div class="fo-w"><b>Worth knowing before you start</b><ul>${warn.map((t) => `<li>${esc(t)}</li>`).join('')}</ul></div>` : '')
    + how
    + `<details class="fo-d"><summary>Checks and trade-off</summary>${checks}${trade}<p class="md-note">Quality ${A.q} of 100: even teams ${A.qParts[0]} (half), partners ${A.qParts[1]} (30%), opponents ${A.qParts[2]} (20%). Repeats the numbers force don't count against it.</p></details>`
    + `<details class="fo-d"><summary>Player strengths</summary><div class="fo-tw"><table class="fo-t"><thead><tr><th>Player</th><th>Rating</th><th>Elo</th><th>Last 10</th><th>Overall</th><th>Strength</th></tr></thead><tbody>${d.ps.slice().sort((x, y) => STR(y) - STR(x)).map(row).join('')}</tbody></table></div><p class="md-note">Strength (1 to 5) is the last session's rating 30%, Elo 30%, last 10 matches 20% and the leaderboard's overall score 20%. Partners and opponents are counted from all ${HIST.n || 0} matches up to ${esc(HIST.day)}.</p></details>`;
}
