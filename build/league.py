<<<<<<< HEAD
"""Home page league overview for the Arena site (Phase 1 dashboard).

Six parts, top of the Overview page:
  A. Season overview      - players, matches, wins, session days, titles, how far the season has run
  B. Top 3                - the first three of the official overall ranking
  C. Player of the season - overall #1, with how the score is made up
  D. Latest champions     - the last final played, and the ones before it
  E. Coming milestones    - the nearest round numbers (season_data.milestones)
  F. Season highlights    - streak, partnership, rivalry, titles, margin (season_data.records / rivalries)
plus a small chart that compares all seven players on one measure at a time.

Nothing here holds a number of its own: every figure comes from tables.json (via season_data.py) on each rebuild,
and the order of players is always the existing overall ranking (ranking.py), never re-weighted here.
"""
import math
from collections import Counter
from html import escape
import season_data as SD
import ranking as RK

MINUS = '−'


def _num(x):
    return f'{int(round(x)):,}'.replace('-', MINUS)


def _sg(x, d=2):
    return f'{x:+.{d}f}'.replace('-', MINUS)


def _pct(x, d=1):
    return f'{x * 100:.{d}f}%'


_I = {
    'users': '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    'court': '<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M12 4v16"/><path d="M3 12h18"/>',
    'check': '<path d="M20 6 9 17l-5-5"/>',
    'cal': '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4"/><path d="M8 2v4"/><path d="M3 10h18"/>',
    'trophy': '<path d="M8 21h8"/><path d="M12 17v4"/><path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3"/><path d="M7 5H4v2a3 3 0 0 0 3 3"/>',
    'flag': '<path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/>',
    'crown': '<path d="m2 18 2-11 5 5 3-7 3 7 5-5 2 11z"/><path d="M4 21h16"/>',
    'fire': '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    'hand': '<path d="M7 11V7a5 5 0 0 1 10 0v4"/><rect x="3" y="11" width="18" height="11" rx="2"/>',
    'swords': '<path d="m14.5 17.5 6-6V4h-7.5l-6 6"/><path d="m13 19 6-6"/><path d="M16 16l4 4"/><path d="M9.5 17.5 3.5 11.5V4H11l6 6"/><path d="m11 19-6-6"/><path d="m8 16-4 4"/>',
    'medal': '<circle cx="12" cy="15" r="6"/><path d="M8.5 9.5 6 2h4l2 5"/><path d="M15.5 9.5 18 2h-4l-2 5"/>',
    'bolt': '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    'target': '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    'chart': '<path d="M3 3v18h18"/><path d="M7 15h3"/><path d="M7 11h8"/><path d="M7 7h12"/>',
    'arrow': '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
}


def ic(n, cls='lg-ic'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{_I[n]}</svg>')


def _av(p, col, cls='lg-av'):
    return f'<img class="{cls}" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">'


def _pair(ps, col, cls='lg-av'):
    return f'<span class="lg-pair">{"".join(_av(p, col, cls) for p in ps)}</span>'


def _names(ps):
    return ' + '.join(escape(p) for p in ps)


def _h3(icon, title, note=''):
    return f'<div class="lg-h3">{ic(icon)}<h3>{title}</h3>{f"<small>{note}</small>" if note else ""}</div>'


def league_html(T, P, slug, col):
    PL = {x['player']: x for x in T['players']}
    E = {x['player']: x for x in T['estimates']}
    order = sorted(P, key=lambda p: E[p]['overall_rank'])        # the official overall ranking
    M = SD.matches(T)
    D = SD.days(T)
    last_day = D[-1]
    wk_days = Counter(d.split()[0] for d in D)                   # 'W3' -> days played that week
    weeks = sorted(wk_days, key=lambda w: int(w[1:]))
    st = Counter(m['stage'] for m in M)
    H = SD.honours(T, P)
    finals = len(H['roll'])
    player_titles = sum(H['titles'].values())
    player_wins = sum(PL[p]['W'] for p in P)

    # ------------------------------------------------------------ A. season overview
    spark = ''.join(f'<i style="--h:{wk_days[w] / max(wk_days.values()) * 100:.0f}%" title="Week {w[1:]}: {wk_days[w]} day{"s" if wk_days[w] != 1 else ""}"></i>'
                    for w in weeks)
    lw, ld = last_day.split()
    kpis = [
        ('users', 'Players', len(P), 'in the league this season', ''),
        ('court', 'Matches', _num(len(M)), f'{st["Qualifier"]} qualifier · {st["Eliminator"]} eliminator · {st["Final"]} final', ''),
        ('check', 'Wins', _num(player_wins), f'player wins: {len(M)} matches, two winners each', ''),
        ('cal', 'Tournament days', len(D), f'over {len(weeks)} weeks', ''),
        ('trophy', 'Championship titles', finals, f'{finals} finals · {player_titles} player titles', ''),
        ('flag', 'Season progress', f'Week {lw[1:]}', f'Day {ld[1:]} is the latest · {len(D)} days so far', f'<span class="lg-spark" aria-hidden="true">{spark}</span>'),
    ]
    a_html = ''.join(
        f'<div class="lg-kpi">{ic(i)}<p class="lg-kpi-l">{lbl}</p><p class="lg-kpi-v">{v}</p><p class="lg-kpi-s">{s}</p>{x}</div>'
        for i, lbl, v, s, x in kpis)

    # ------------------------------------------------------------ B. top 3
    def podium(p, place):
        e, x = E[p], PL[p]
        return (f'<button type="button" class="lg-pod p{place}" data-goto-player="{slug[p]}" style="--pc:{col(p)}" '
                f'aria-label="Number {place}: {escape(p)}, overall {e["overall"]:.1f}. Open profile">'
                f'<span class="lg-pod-rk">#{place}</span>'
                f'<span class="lg-pod-ph"><img data-ph-portrait="{escape(p)}" alt=""></span>'
                f'<span class="lg-pod-n">{escape(p)}</span>'
                f'<span class="lg-pod-sc"><b>{e["overall"]:.1f}</b><small>/100 overall</small></span>'
                f'<span class="lg-pod-st"><span><small>Elo</small><b>{_num(e["elo"])}</b></span>'
                f'<span><small>Win %</small><b>{_pct(x["win_pct"])}</b></span>'
                f'<span><small>Titles</small><b>{x["titles"]}</b></span></span></button>')
    top3 = order[:3]
    b_html = (f'<div class="lg-card lg-top">{_h3("medal", "Top 3 players", "official overall ranking")}'
              f'<div class="lg-podium">{podium(top3[1], 2)}{podium(top3[0], 1)}{podium(top3[2], 3)}</div></div>')

    # ------------------------------------------------------------ C. player of the season
    p1, p2 = order[0], order[1]
    e1, x1 = E[p1], PL[p1]
    parts = ''.join(
        f'<span class="lg-mix-r"><span>{escape(lbl)} <small>{int(w * 100)}%</small></span>'
        f'<span class="lg-mix-b"><i style="--w:{e1["ov_" + k]:.1f}%"></i></span><b>{e1["oc_" + k]:.1f}</b></span>'
        for k, lbl, w, _ in RK.WEIGHTS)
    lead = e1['overall'] - E[p2]['overall']
    c_html = (f'<div class="lg-card lg-pots" style="--pc:{col(p1)}">{_h3("crown", "Player of the season", "overall #1 to date")}'
              f'<button type="button" class="lg-pots-in" data-goto-player="{slug[p1]}" aria-label="Player of the season: {escape(p1)}. Open profile">'
              f'<span class="lg-pots-ph"><img data-ph-portrait="{escape(p1)}" alt=""></span>'
              f'<span class="lg-pots-tx"><span class="lg-pots-n">{escape(p1)}</span>'
              f'<span class="lg-pots-sc"><b>{e1["overall"]:.1f}</b><small>/100</small><em>{lead:.1f} ahead of {escape(p2)}</em></span>'
              f'<span class="lg-pots-row"><span><small>Record</small><b>{escape(x1["record"])}</b></span><span><small>Win %</small><b>{_pct(x1["win_pct"])}</b></span>'
              f'<span><small>Elo</small><b>{_num(e1["elo"])}</b></span><span><small>Titles</small><b>{x1["titles"]}</b></span></span>'
              f'<span class="lg-mix" aria-label="How the overall score is made up">{parts}</span></span></button></div>')

    # ------------------------------------------------------------ D. latest champions
    roll = H['roll']
    f = roll[-1]
    prev = ''.join(
        f'<li><span class="lg-prev-d">{escape(r["day"])}</span>{_pair(r["champs"], col, "lg-av sm")}'
        f'<span class="lg-prev-n">{_names(r["champs"])}</span><b>{escape(r["score"])}</b></li>'
        for r in reversed(roll[-5:-1]))
    d_html = (f'<div class="lg-card lg-champ">{_h3("trophy", "Latest champions", SD.day_name(f["day"]))}'
              f'<div class="lg-champ-in"><span class="lg-champ-cup" aria-hidden="true">{ic("trophy", "lg-cup")}</span>'
              f'<div class="lg-champ-w">{_pair(f["champs"], col, "lg-av lg")}<p class="lg-champ-n">{_names(f["champs"])}</p>'
              f'<p class="lg-champ-t">Champions · final {finals} of the season</p></div>'
              f'<p class="lg-champ-sc"><b>{escape(f["score"])}</b><small>final score</small></p>'
              f'<div class="lg-champ-r"><small>Runners-up</small>{_pair(f["runners"], col, "lg-av sm")}<span>{_names(f["runners"])}</span></div>'
              + (f'<p class="lg-note">{escape(f["note"])}</p>' if f['note'] else '')
              + f'</div><p class="lg-sub">Previous finals</p><ol class="lg-prev">{prev}</ol></div>')

    # ------------------------------------------------------------ E. coming milestones
    ms = SD.milestones(T, P)
    e_rows = ''.join(
        f'<li><button type="button" data-goto-player="{slug[r["player"]]}" style="--pc:{col(r["player"])}" '
        f'aria-label="{escape(r["player"])}: {r["cur"]:,} {escape(r["label"].lower())}, {r["left"]:,} to go to {r["target"]:,}">'
        f'{_av(r["player"], col)}<span class="lg-ms-t"><b>{escape(r["player"])}</b><small>{escape(r["label"])}</small></span>'
        f'<span class="lg-ms-v"><b>{r["cur"]:,}</b><small>of {r["target"]:,}</small></span>'
        f'<span class="lg-ms-bar"><i style="--w:{r["pct"] * 100:.1f}%"></i></span>'
        f'<span class="lg-ms-left">{r["left"]:,} {escape(r["unit"])} to go</span></button></li>'
        for r in ms)
    e_html = (f'<div class="lg-card lg-ms">{_h3("target", "Coming milestones", "nearest first")}'
              f'<ol class="lg-ms-l">{e_rows}</ol>'
              f'<button type="button" class="lg-more" data-lg-jump="milestones">All milestones {ic("arrow")}</button></div>') if ms else ''

    # ------------------------------------------------------------ F. season highlights
    rec = SD.records(T, P)
    riv = SD.rivalries(T, P)
    hl = []
    s = rec['streak']
    hl.append(('fire', 'Biggest winning streak', f'{s["value"]} wins in a row',
               '; '.join(f'{escape(i["player"])}, {escape(i["start"])} – {escape(i["end"])}' if i['start'] != i['end'] else f'{escape(i["player"])}, {escape(i["start"])}'
                         for i in s['items']), [i['player'] for i in s['items']]))
    bp = riv['best_pair']
    if bp:
        hl.append(('hand', 'Best partnership', f'{escape(bp["a"])} + {escape(bp["b"])}',
                   f'{escape(bp["record"])} together ({_pct(bp["win_pct"], 0)}), {_sg(bp["dpm"])} points a match', [bp['a'], bp['b']]))
    if riv['closest']:
        r = riv['closest'][0]
        hl.append(('swords', 'Biggest rivalry', f'{escape(r["a"])} v {escape(r["b"])}',
                   f'{r["W"]}–{r["L"]} in {r["P"]} meetings: the most even head-to-head of any two players who have met {SD.OPP_MIN}+ times', [r['a'], r['b']]))
    t = rec['titles']
    hl.append(('crown', 'Most titles', f'{_names(t["items"])} · {t["value"]}',
               f'of {finals} finals; next best {max(v for p, v in H["titles"].items() if p not in t["items"])}', t['items']))
    mg = rec['margin']
    m0 = mg['items'][0]
    more = len(mg['items']) - 1
    hl.append(('bolt', 'Highest winning margin', f'{m0["ws"]}–{m0["ls"]}',
               f'{_names(m0["win"])} over {_names(m0["lose"])}, {escape(m0["day"])}' + (f' (and {more} more by {mg["value"]})' if more else ''), m0['win']))
    f_html = (f'<div class="lg-card lg-hl">{_h3("bolt", "Season highlights")}<ul class="lg-hl-l">'
              + ''.join(f'<li style="--pc:{col(ps[0])}">{ic(i)}<span class="lg-hl-tx"><small>{lbl}</small><b>{v}</b><span>{sub}</span></span>{_pair(ps, col, "lg-av sm")}</li>'
                        for i, lbl, v, sub, ps in hl)
              + '</ul></div>')

    # ------------------------------------------------------------ chart: compare the field
    lo_elo = 100 * math.floor(min(E[p]['elo'] for p in P) / 100) - 100
    mets = [
        ('overall', 'Overall', lambda p: E[p]['overall'], lambda v: f'{v:.1f}', 0),
        ('elo', 'Elo', lambda p: E[p]['elo'], _num, lo_elo),
        ('win', 'Win %', lambda p: PL[p]['win_pct'], _pct, 0),
        ('titles', 'Titles', lambda p: PL[p]['titles'], str, 0),
        ('wins', 'Wins', lambda p: PL[p]['W'], _num, 0),
    ]
    rows = []
    for p in order:
        attrs = []
        for k, _, get, fmt, base in mets:
            vals = [get(q) for q in P]
            hi = max(vals)
            v = get(p)
            rk = 1 + sum(get(q) > v for q in P)
            attrs.append(f'data-{k}-w="{(v - base) / (hi - base) * 100 if hi > base else 0:.1f}" data-{k}-v="{fmt(v)}" data-{k}-r="{rk}"')
        rows.append(f'<button type="button" class="lg-bar" data-goto-player="{slug[p]}" style="--pc:{col(p)};--w:{E[p]["overall"]:.1f}%;order:{E[p]["overall_rank"]}" {" ".join(attrs)}>'
                    f'{_av(p, col, "lg-av sm")}<span class="lg-bar-n">{escape(p)}</span><span class="lg-bar-t"><i></i></span>'
                    f'<b class="lg-bar-v">{E[p]["overall"]:.1f}</b></button>')
    tabs = ''.join(f'<button type="button" role="tab" data-m="{k}" aria-selected="{"true" if k == "overall" else "false"}">{lbl}</button>'
                   for k, lbl, *_ in mets)
    g_html = (f'<div class="lg-card lg-chart">{_h3("chart", "Compare all seven", "tap a measure, tap a player for the profile")}'
              f'<div class="lg-tabs" role="tablist" aria-label="Measure to compare">{tabs}</div>'
              f'<div class="lg-bars" data-base-elo="{_num(lo_elo)}">{"".join(rows)}</div>'
              f'<p class="lg-cap" data-cap>Overall season score (win % 30%, Elo 30%, adjusted strength 20%, titles 10%, last-10 form 10%), the site’s one official order.</p></div>')

    return (f'<section class="ar-block lg" id="league"><div class="ar-head"><p class="ar-eyebrow">Season so far · after {escape(SD.day_name(last_day))}</p>'
            f'<h2 class="ar-h">League overview</h2></div>'
            f'<div class="lg-kpis">{a_html}</div>'
            f'{b_html}'
            f'<div class="lg-two">{c_html}{d_html}</div>'
            f'<div class="lg-two">{e_html}{f_html}</div>'
            f'{g_html}</section><script>{LEAGUE_JS}</script>')


LEAGUE_JS = r"""
(() => {
  const box = document.querySelector('#league'); if (!box) return;
  const caps = {
    overall: 'Overall season score (win % 30%, Elo 30%, adjusted strength 20%, titles 10%, last-10 form 10%), the site’s one official order.',
    elo: 'Elo rating after every match (start 1,500). Bars start at ' + box.querySelector('.lg-bars').dataset.baseElo + ' so the gaps show.',
    win: 'Share of matches won this season.',
    titles: 'Finals won this season.',
    wins: 'Matches won this season.'
  };
  const bars = [...box.querySelectorAll('.lg-bar')];
  const show = (m) => {
    box.querySelectorAll('.lg-tabs [data-m]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.m === m)));
    bars.forEach((b, i) => {
      b.style.setProperty('--w', b.dataset[m + 'W'] + '%');
      b.style.order = b.dataset[m + 'R'] * 10 + i;
      b.querySelector('.lg-bar-v').textContent = b.dataset[m + 'V'];
    });
    box.querySelector('[data-cap]').textContent = caps[m];
  };
  box.querySelector('.lg-tabs').addEventListener('click', (e) => { const b = e.target.closest('[data-m]'); if (b) show(b.dataset.m); });
  box.addEventListener('click', (e) => {
    const j = e.target.closest('[data-lg-jump]'); if (!j) return;
    const t = document.querySelector('.jb [data-jump="' + j.dataset.lgJump + '"]');
    if (t) t.click(); else document.getElementById(j.dataset.lgJump)?.scrollIntoView({ behavior: 'smooth' });
  });
})();
"""


LEAGUE_CSS = r"""
/* ================= home: league overview (Phase 1) ================= */
.lg { --lg-navy: #070c18; gap: 16px; }
.lg-ic { width: 18px; height: 18px; flex: none; }
.lg-av { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc, var(--ar-line2)); flex: none; }
.lg-av.sm { width: 26px; height: 26px; }
.lg-av.lg { width: 58px; height: 58px; box-shadow: 0 0 18px color-mix(in srgb, var(--pc) 45%, transparent); }
.lg-pair { display: inline-flex; flex: none; }
.lg-pair .lg-av + .lg-av { margin-left: -10px; }
.lg-card { position: relative; display: grid; align-content: start; gap: 14px; padding: 18px; border-radius: 20px; min-width: 0;
  background: linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .88)); border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); }
.lg-h3 { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; color: var(--ar-cyan); }
.lg-h3 h3 { margin: 0; font: 800 14px/1.2 var(--ar-h); letter-spacing: .12em; text-transform: uppercase; color: var(--ar-fg); }
.lg-h3 small { margin-left: auto; font-size: 11.5px; letter-spacing: .06em; color: var(--ar-mut); }
.lg-two { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 16px; }

/* A */
.lg-kpis { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; }
.lg-kpi { position: relative; display: grid; align-content: start; gap: 4px; padding: 14px 14px 12px; border-radius: 16px; overflow: hidden;
  background: linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .88)); border: 1px solid var(--ar-line); }
.lg-kpi::before { content: ""; position: absolute; inset: 0 0 auto; height: 2px; background: linear-gradient(90deg, var(--ar-cyan), var(--ar-lime)); opacity: .8; }
.lg-kpi > .lg-ic { color: var(--ar-cyan); margin-bottom: 4px; }
.lg-kpi-l { margin: 0; font-size: 10.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.lg-kpi-v { margin: 0; font: 900 clamp(22px, 2.3vw, 30px)/1.05 var(--ar-h); color: var(--ar-fg); font-variant-numeric: tabular-nums; }
.lg-kpi-s { margin: 0; font-size: 11.5px; line-height: 1.35; color: var(--ar-mut); }
.lg-spark { display: flex; align-items: flex-end; gap: 3px; height: 22px; margin-top: 6px; }
.lg-spark i { flex: 1; height: var(--h); min-height: 3px; border-radius: 2px; background: linear-gradient(180deg, var(--ar-lime), color-mix(in srgb, var(--ar-cyan) 60%, transparent)); }
.lg-spark i:nth-last-child(1 of :not(sr-fx)) { box-shadow: 0 0 8px var(--ar-lime); }

/* B */
.lg-podium { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; align-items: end; }
.lg-pod { position: relative; display: grid; justify-items: center; gap: 8px; padding: 16px 12px 14px; font: inherit; color: var(--ar-fg); text-align: center; cursor: pointer;
  border-radius: 18px; border: 1px solid color-mix(in srgb, var(--pc) 35%, var(--ar-line));
  background: radial-gradient(110% 70% at 50% 0%, color-mix(in srgb, var(--pc) 22%, transparent), transparent 70%), rgba(7, 12, 24, .7);
  transition: transform .2s ease, border-color .2s ease; }
.lg-pod:hover, .lg-pod:focus-visible { transform: translateY(-3px); border-color: var(--pc); }
.lg-pod.p1 { padding-top: 22px; border-color: color-mix(in srgb, var(--ar-gold) 60%, transparent); box-shadow: 0 0 0 1px color-mix(in srgb, var(--ar-gold) 25%, transparent), 0 18px 40px rgba(0, 0, 0, .45); }
.lg-pod-rk { position: absolute; top: 10px; left: 12px; font: 900 15px/1 var(--ar-h); color: var(--ar-mut); }
.lg-pod.p1 .lg-pod-rk { color: var(--ar-gold); font-size: 18px; }
.lg-pod-ph { width: min(130px, 70%); aspect-ratio: 3 / 4; border-radius: 14px; overflow: hidden; background: #0D121B; border: 2px solid var(--pc); }
.lg-pod.p1 .lg-pod-ph { width: min(150px, 78%); border-color: var(--ar-gold); box-shadow: 0 0 26px color-mix(in srgb, var(--ar-gold) 35%, transparent); }
.lg-pod-ph img { width: 100%; height: 100%; object-fit: cover; display: block; }
.lg-pod-n { font: 800 16px/1.1 var(--ar-h); letter-spacing: .04em; }
.lg-pod-sc { display: flex; align-items: baseline; gap: 5px; }
.lg-pod-sc b { font: 900 26px/1 var(--ar-h); color: var(--pc); }
.lg-pod.p1 .lg-pod-sc b { color: var(--ar-gold); }
.lg-pod-sc small, .lg-pod-st small { font-size: 10.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.lg-pod-st { display: grid; grid-template-columns: repeat(3, auto); justify-content: center; gap: 4px 14px; }
.lg-pod-st span { display: grid; gap: 2px; }
.lg-pod-st b { font: 800 14px/1 var(--ar-h); font-variant-numeric: tabular-nums; }

/* C */
.lg-pots { background: radial-gradient(90% 80% at 0% 0%, color-mix(in srgb, var(--ar-gold) 16%, transparent), transparent 60%), linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .9)); }
.lg-pots .lg-h3 { color: var(--ar-gold); }
.lg-pots-in { display: grid; grid-template-columns: minmax(110px, 160px) minmax(0, 1fr); gap: 18px; align-items: start; padding: 0; border: 0; background: none; font: inherit; color: inherit; text-align: left; cursor: pointer; }
.lg-pots-ph { aspect-ratio: 3 / 4; border-radius: 16px; overflow: hidden; background: #0D121B; border: 2px solid var(--ar-gold); box-shadow: 0 0 30px color-mix(in srgb, var(--ar-gold) 30%, transparent); }
.lg-pots-ph img { width: 100%; height: 100%; object-fit: cover; display: block; }
.lg-pots-tx { display: grid; gap: 12px; min-width: 0; }
.lg-pots-n { font: 900 clamp(24px, 2.6vw, 34px)/1 var(--ar-h); letter-spacing: .03em; background: linear-gradient(90deg, #fff, var(--ar-gold)); -webkit-background-clip: text; background-clip: text; color: transparent; }
.lg-pots-sc { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 8px; }
.lg-pots-sc b { font: 900 34px/1 var(--ar-h); color: var(--ar-gold); }
.lg-pots-sc small { color: var(--ar-mut); font-size: 13px; }
.lg-pots-sc em { font-style: normal; font-size: 12.5px; font-weight: 700; color: var(--ar-lime); }
.lg-pots-row { display: grid; grid-template-columns: repeat(4, auto); justify-content: start; gap: 4px 18px; }
.lg-pots-row span { display: grid; gap: 3px; }
.lg-pots-row small { font-size: 10.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.lg-pots-row b { font: 800 15px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.lg-mix { display: grid; gap: 6px; }
.lg-mix-r { display: grid; grid-template-columns: minmax(118px, auto) 1fr 38px; align-items: center; gap: 10px; font-size: 12px; color: var(--ar-fg); }
.lg-mix-r small { color: var(--ar-mut); }
.lg-mix-r > b { text-align: right; font: 800 12.5px/1 var(--ar-h); color: var(--ar-gold); }
.lg-mix-b { height: 6px; border-radius: 99px; background: rgba(255, 255, 255, .07); overflow: hidden; }
.lg-mix-b i { display: block; height: 100%; width: var(--w); border-radius: inherit; background: linear-gradient(90deg, color-mix(in srgb, var(--ar-gold) 50%, transparent), var(--ar-gold)); }

/* D */
.lg-champ { background: radial-gradient(80% 70% at 100% 0%, color-mix(in srgb, var(--ar-gold) 13%, transparent), transparent 60%), linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .9)); }
.lg-champ .lg-h3 { color: var(--ar-gold); }
.lg-champ-in { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 12px 16px; align-items: center; padding: 16px; border-radius: 16px; overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--ar-gold) 35%, transparent); background: linear-gradient(135deg, rgba(255, 200, 60, .08), rgba(7, 12, 24, .4)); }
.lg-champ-cup { position: absolute; right: -14px; bottom: -22px; color: var(--ar-gold); opacity: .09; pointer-events: none; }
.lg-cup { width: 150px; height: 150px; }
.lg-champ-w { display: grid; gap: 6px; min-width: 0; }
.lg-champ-n { margin: 0; font: 900 clamp(18px, 1.9vw, 22px)/1.15 var(--ar-h); letter-spacing: .03em; }
.lg-champ-t { margin: 0; font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-gold); }
.lg-champ-sc { margin: 0; display: grid; justify-items: end; gap: 3px; }
.lg-champ-sc b { font: 900 clamp(30px, 3.4vw, 42px)/1 var(--ar-h); color: var(--ar-gold); text-shadow: 0 0 20px rgba(255, 200, 60, .35); font-variant-numeric: tabular-nums; white-space: nowrap; }
.lg-champ-sc small { font-size: 10.5px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.lg-champ-r { grid-column: 1 / -1; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13px; color: var(--ar-mut); padding-top: 10px; border-top: 1px dashed var(--ar-line); }
.lg-champ-r small { font-size: 10.5px; letter-spacing: .12em; text-transform: uppercase; }
.lg-champ-r span { color: var(--ar-fg); font-weight: 700; }
.lg-note { grid-column: 1 / -1; margin: 0; font-size: 12px; color: var(--ar-mut); }
.lg-sub { margin: 2px 0 -4px; font-size: 10.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.lg-prev { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.lg-prev li { display: grid; grid-template-columns: 58px auto minmax(0, 1fr) auto; align-items: center; gap: 10px; padding: 7px 10px; border-radius: 12px; background: rgba(255, 255, 255, .03); font-size: 13px; }
.lg-prev-d { font: 700 11.5px/1 var(--ar-h); color: var(--ar-mut); white-space: nowrap; }
.lg-prev-n { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lg-prev b { font: 800 13px/1 var(--ar-h); font-variant-numeric: tabular-nums; }

/* E */
.lg-ms-l { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.lg-ms-l button { width: 100%; display: grid; grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas: "av t v" "av bar left"; align-items: center; gap: 4px 12px;
  padding: 9px 12px; border-radius: 14px; border: 1px solid var(--ar-line); background: rgba(255, 255, 255, .03); font: inherit; color: var(--ar-fg); text-align: left; cursor: pointer; transition: border-color .2s ease; }
.lg-ms-l button:hover, .lg-ms-l button:focus-visible { border-color: color-mix(in srgb, var(--pc) 60%, transparent); }
.lg-ms-l .lg-av { grid-area: av; width: 38px; height: 38px; }
.lg-ms-t { grid-area: t; display: flex; align-items: baseline; gap: 8px; min-width: 0; }
.lg-ms-t b { font: 800 14px/1.1 var(--ar-h); }
.lg-ms-t small { font-size: 11.5px; color: var(--ar-mut); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lg-ms-v { grid-area: v; display: flex; align-items: baseline; gap: 5px; }
.lg-ms-v b { font: 900 18px/1 var(--ar-h); color: var(--pc); font-variant-numeric: tabular-nums; }
.lg-ms-v small { font-size: 11.5px; color: var(--ar-mut); white-space: nowrap; }
.lg-ms-bar { grid-area: bar; height: 6px; border-radius: 99px; background: rgba(255, 255, 255, .07); overflow: hidden; }
.lg-ms-bar i { display: block; height: 100%; width: var(--w); border-radius: inherit; background: linear-gradient(90deg, color-mix(in srgb, var(--pc) 50%, transparent), var(--pc)); }
.lg-ms-left { grid-area: left; font-size: 11.5px; font-weight: 700; color: var(--ar-lime); white-space: nowrap; }
.lg-more { justify-self: start; display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; border-radius: 99px; border: 1px solid var(--ar-line2); background: transparent;
  font: 700 12.5px/1 inherit; color: var(--ar-cyan); cursor: pointer; }
.lg-more:hover, .lg-more:focus-visible { background: color-mix(in srgb, var(--ar-cyan) 12%, transparent); }
.lg-more .lg-ic { width: 15px; height: 15px; }

/* F */
.lg-hl-l { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.lg-hl-l li { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 14px; background: rgba(255, 255, 255, .03);
  border-left: 3px solid var(--pc); }
.lg-hl-l li > .lg-ic { color: var(--pc); width: 20px; height: 20px; }
.lg-hl-tx { display: grid; gap: 2px; min-width: 0; }
.lg-hl-tx small { font-size: 10.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.lg-hl-tx b { font: 800 15px/1.2 var(--ar-h); letter-spacing: .02em; }
.lg-hl-tx span { font-size: 12.5px; line-height: 1.4; color: var(--ar-mut); }

/* chart */
.lg-tabs { display: flex; flex-wrap: wrap; gap: 6px; }
.lg-tabs button { padding: 7px 14px; border-radius: 99px; border: 1px solid var(--ar-line2); background: transparent; font: 700 12.5px/1 inherit; color: var(--ar-mut); cursor: pointer;
  transition: background .2s ease, color .2s ease, border-color .2s ease; }
.lg-tabs button[aria-selected="true"] { color: #031018; background: linear-gradient(90deg, var(--ar-cyan), var(--ar-lime)); border-color: transparent; }
.lg-bars { display: flex; flex-direction: column; gap: 7px; }
.lg-bar { display: grid; grid-template-columns: auto 92px minmax(0, 1fr) 58px; align-items: center; gap: 10px; padding: 5px 8px; border: 0; border-radius: 12px; background: transparent;
  font: inherit; color: var(--ar-fg); text-align: left; cursor: pointer; }
.lg-bar:hover, .lg-bar:focus-visible { background: rgba(255, 255, 255, .04); }
.lg-bar-n { font: 700 13px/1.1 var(--ar-h); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lg-bar-t { height: 14px; border-radius: 99px; background: rgba(255, 255, 255, .06); overflow: hidden; }
.lg-bar-t i { display: block; height: 100%; width: var(--w); min-width: 4px; border-radius: inherit; background: linear-gradient(90deg, color-mix(in srgb, var(--pc) 45%, transparent), var(--pc));
  box-shadow: 0 0 10px color-mix(in srgb, var(--pc) 50%, transparent); transition: width .5s var(--ar-ease); }
.lg-bar-v { text-align: right; font: 800 13.5px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.lg-cap { margin: 0; font-size: 12px; color: var(--ar-mut); }

@media (max-width: 1100px) {
  .lg-kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .lg-two { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 620px) {
  .lg-card { padding: 14px; border-radius: 16px; }
  .lg-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
  .lg-kpi { padding: 12px; }
  .lg-podium { gap: 8px; }
  .lg-pod { padding: 12px 6px 10px; }
  .lg-pod.p1 { padding-top: 18px; }
  .lg-pod-n { font-size: 13px; }
  .lg-pod-sc { flex-direction: column; align-items: center; gap: 3px; }
  .lg-pod-sc b { font-size: 20px; }
  .lg-pod-sc small { font-size: 9px; }
  .lg-pod-st { grid-template-columns: 1fr; gap: 5px; }
  .lg-pod-st span { grid-template-columns: auto auto; justify-content: center; align-items: baseline; gap: 4px; }
  .lg-pod-st small { white-space: nowrap; font-size: 9px; letter-spacing: .06em; }
  .lg-pod-st b { font-size: 12.5px; }
  .lg-pots-in { grid-template-columns: 96px minmax(0, 1fr); gap: 12px; }
  .lg-pots-row { grid-template-columns: repeat(2, auto); }
  .lg-mix-r { grid-template-columns: 1fr 34px; }
  .lg-mix-b { grid-column: 1 / -1; grid-row: 2; }
  .lg-champ-in { grid-template-columns: minmax(0, 1fr); }
  .lg-champ-sc { justify-items: start; }
  .lg-prev li { grid-template-columns: 50px auto minmax(0, 1fr) auto; gap: 8px; }
  .lg-ms-t { flex-direction: column; align-items: flex-start; gap: 2px; }
  .lg-ms-l button { align-items: end; }
  .lg-bar { grid-template-columns: auto 70px minmax(0, 1fr) 50px; gap: 8px; padding: 4px; }
  .lg-hl-l li { grid-template-columns: auto minmax(0, 1fr); }
  .lg-hl-l li > .lg-pair { display: none; }
}
@media (prefers-reduced-motion: reduce) { .lg-bar-t i, .lg-pod { transition: none; } }
"""
=======
"""Home page league overview for the Arena site (Phase 1 dashboard).

Six parts, top of the Overview page:
  A. Season overview      - players, matches, wins, session days, titles, how far the season has run
  B. Top 3                - the first three of the official overall ranking
  C. Player of the season - overall #1, with how the score is made up
  D. Latest champions     - the last final played, and the ones before it
  E. Coming milestones    - the nearest round numbers (season_data.milestones)
  F. Season highlights    - streak, partnership, rivalry, titles, margin (season_data.records / rivalries)
plus a small chart that compares all seven players on one measure at a time.

Nothing here holds a number of its own: every figure comes from tables.json (via season_data.py) on each rebuild,
and the order of players is always the existing overall ranking (ranking.py), never re-weighted here.
"""
import math
from collections import Counter
from html import escape
import season_data as SD
import ranking as RK

MINUS = '−'


def _num(x):
    return f'{int(round(x)):,}'.replace('-', MINUS)


def _sg(x, d=2):
    return f'{x:+.{d}f}'.replace('-', MINUS)


def _pct(x, d=1):
    return f'{x * 100:.{d}f}%'


_I = {
    'users': '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    'court': '<rect x="3" y="4" width="18" height="16" rx="1.5"/><path d="M12 4v16"/><path d="M3 12h18"/>',
    'check': '<path d="M20 6 9 17l-5-5"/>',
    'cal': '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4"/><path d="M8 2v4"/><path d="M3 10h18"/>',
    'trophy': '<path d="M8 21h8"/><path d="M12 17v4"/><path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3"/><path d="M7 5H4v2a3 3 0 0 0 3 3"/>',
    'flag': '<path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/>',
    'crown': '<path d="m2 18 2-11 5 5 3-7 3 7 5-5 2 11z"/><path d="M4 21h16"/>',
    'fire': '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    'hand': '<path d="M7 11V7a5 5 0 0 1 10 0v4"/><rect x="3" y="11" width="18" height="11" rx="2"/>',
    'swords': '<path d="m14.5 17.5 6-6V4h-7.5l-6 6"/><path d="m13 19 6-6"/><path d="M16 16l4 4"/><path d="M9.5 17.5 3.5 11.5V4H11l6 6"/><path d="m11 19-6-6"/><path d="m8 16-4 4"/>',
    'medal': '<circle cx="12" cy="15" r="6"/><path d="M8.5 9.5 6 2h4l2 5"/><path d="M15.5 9.5 18 2h-4l-2 5"/>',
    'bolt': '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    'target': '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    'chart': '<path d="M3 3v18h18"/><path d="M7 15h3"/><path d="M7 11h8"/><path d="M7 7h12"/>',
    'arrow': '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
}


def ic(n, cls='lg-ic'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{_I[n]}</svg>')


def _av(p, col, cls='lg-av'):
    return f'<img class="{cls}" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">'


def _pair(ps, col, cls='lg-av'):
    return f'<span class="lg-pair">{"".join(_av(p, col, cls) for p in ps)}</span>'


def _names(ps):
    return ' + '.join(escape(p) for p in ps)


def _h3(icon, title, note=''):
    return f'<div class="lg-h3">{ic(icon)}<h3>{title}</h3>{f"<small>{note}</small>" if note else ""}</div>'


def league_html(T, P, slug, col):
    PL = {x['player']: x for x in T['players']}
    E = {x['player']: x for x in T['estimates']}
    order = sorted(P, key=lambda p: E[p]['overall_rank'])        # the official overall ranking
    M = SD.matches(T)
    D = SD.days(T)
    last_day = D[-1]
    wk_days = Counter(d.split()[0] for d in D)                   # 'W3' -> days played that week
    weeks = sorted(wk_days, key=lambda w: int(w[1:]))
    st = Counter(m['stage'] for m in M)
    H = SD.honours(T, P)
    finals = len(H['roll'])
    player_titles = sum(H['titles'].values())
    player_wins = sum(PL[p]['W'] for p in P)

    # ------------------------------------------------------------ A. season overview
    spark = ''.join(f'<i style="--h:{wk_days[w] / max(wk_days.values()) * 100:.0f}%" title="Week {w[1:]}: {wk_days[w]} day{"s" if wk_days[w] != 1 else ""}"></i>'
                    for w in weeks)
    lw, ld = last_day.split()
    kpis = [
        ('users', 'Players', len(P), 'in the league this season', ''),
        ('court', 'Matches', _num(len(M)), f'{st["Qualifier"]} qualifier · {st["Eliminator"]} eliminator · {st["Final"]} final', ''),
        ('check', 'Wins', _num(player_wins), f'player wins: {len(M)} matches, two winners each', ''),
        ('cal', 'Tournament days', len(D), f'over {len(weeks)} weeks', ''),
        ('trophy', 'Championship titles', finals, f'{finals} finals · {player_titles} player titles', ''),
        ('flag', 'Season progress', f'Week {lw[1:]}', f'Day {ld[1:]} is the latest · {len(D)} days so far', f'<span class="lg-spark" aria-hidden="true">{spark}</span>'),
    ]
    a_html = ''.join(
        f'<div class="lg-kpi">{ic(i)}<p class="lg-kpi-l">{lbl}</p><p class="lg-kpi-v">{v}</p><p class="lg-kpi-s">{s}</p>{x}</div>'
        for i, lbl, v, s, x in kpis)

    # ------------------------------------------------------------ B. top 3
    def podium(p, place):
        e, x = E[p], PL[p]
        return (f'<button type="button" class="lg-pod p{place}" data-goto-player="{slug[p]}" style="--pc:{col(p)}" '
                f'aria-label="Number {place}: {escape(p)}, overall {e["overall"]:.1f}. Open profile">'
                f'<span class="lg-pod-rk">#{place}</span>'
                f'<span class="lg-pod-ph"><img data-ph-portrait="{escape(p)}" alt=""></span>'
                f'<span class="lg-pod-n">{escape(p)}</span>'
                f'<span class="lg-pod-sc"><b>{e["overall"]:.1f}</b><small>/100 overall</small></span>'
                f'<span class="lg-pod-st"><span><small>Elo</small><b>{_num(e["elo"])}</b></span>'
                f'<span><small>Win %</small><b>{_pct(x["win_pct"])}</b></span>'
                f'<span><small>Titles</small><b>{x["titles"]}</b></span></span></button>')
    top3 = order[:3]
    b_html = (f'<div class="lg-card lg-top">{_h3("medal", "Top 3 players", "official overall ranking")}'
              f'<div class="lg-podium">{podium(top3[1], 2)}{podium(top3[0], 1)}{podium(top3[2], 3)}</div></div>')

    # ------------------------------------------------------------ C. player of the season
    p1, p2 = order[0], order[1]
    e1, x1 = E[p1], PL[p1]
    parts = ''.join(
        f'<span class="lg-mix-r"><span>{escape(lbl)} <small>{int(w * 100)}%</small></span>'
        f'<span class="lg-mix-b"><i style="--w:{e1["ov_" + k]:.1f}%"></i></span><b>{e1["oc_" + k]:.1f}</b></span>'
        for k, lbl, w, _ in RK.WEIGHTS)
    lead = e1['overall'] - E[p2]['overall']
    c_html = (f'<div class="lg-card lg-pots" style="--pc:{col(p1)}">{_h3("crown", "Player of the season", "overall #1 to date")}'
              f'<button type="button" class="lg-pots-in" data-goto-player="{slug[p1]}" aria-label="Player of the season: {escape(p1)}. Open profile">'
              f'<span class="lg-pots-ph"><img data-ph-portrait="{escape(p1)}" alt=""></span>'
              f'<span class="lg-pots-tx"><span class="lg-pots-n">{escape(p1)}</span>'
              f'<span class="lg-pots-sc"><b>{e1["overall"]:.1f}</b><small>/100</small><em>{lead:.1f} ahead of {escape(p2)}</em></span>'
              f'<span class="lg-pots-row"><span><small>Record</small><b>{escape(x1["record"])}</b></span><span><small>Win %</small><b>{_pct(x1["win_pct"])}</b></span>'
              f'<span><small>Elo</small><b>{_num(e1["elo"])}</b></span><span><small>Titles</small><b>{x1["titles"]}</b></span></span>'
              f'<span class="lg-mix" aria-label="How the overall score is made up">{parts}</span></span></button></div>')

    # ------------------------------------------------------------ D. latest champions
    roll = H['roll']
    f = roll[-1]
    prev = ''.join(
        f'<li><span class="lg-prev-d">{escape(r["day"])}</span>{_pair(r["champs"], col, "lg-av sm")}'
        f'<span class="lg-prev-n">{_names(r["champs"])}</span><b>{escape(r["score"])}</b></li>'
        for r in reversed(roll[-5:-1]))
    d_html = (f'<div class="lg-card lg-champ">{_h3("trophy", "Latest champions", SD.day_name(f["day"]))}'
              f'<div class="lg-champ-in"><span class="lg-champ-cup" aria-hidden="true">{ic("trophy", "lg-cup")}</span>'
              f'<div class="lg-champ-w">{_pair(f["champs"], col, "lg-av lg")}<p class="lg-champ-n">{_names(f["champs"])}</p>'
              f'<p class="lg-champ-t">Champions · final {finals} of the season</p></div>'
              f'<p class="lg-champ-sc"><b>{escape(f["score"])}</b><small>final score</small></p>'
              f'<div class="lg-champ-r"><small>Runners-up</small>{_pair(f["runners"], col, "lg-av sm")}<span>{_names(f["runners"])}</span></div>'
              + (f'<p class="lg-note">{escape(f["note"])}</p>' if f['note'] else '')
              + f'</div><p class="lg-sub">Previous finals</p><ol class="lg-prev">{prev}</ol></div>')

    # ------------------------------------------------------------ E. coming milestones
    ms = SD.milestones(T, P)
    e_rows = ''.join(
        f'<li><button type="button" data-goto-player="{slug[r["player"]]}" style="--pc:{col(r["player"])}" '
        f'aria-label="{escape(r["player"])}: {r["cur"]:,} {escape(r["label"].lower())}, {r["left"]:,} to go to {r["target"]:,}">'
        f'{_av(r["player"], col)}<span class="lg-ms-t"><b>{escape(r["player"])}</b><small>{escape(r["label"])}</small></span>'
        f'<span class="lg-ms-v"><b>{r["cur"]:,}</b><small>of {r["target"]:,}</small></span>'
        f'<span class="lg-ms-bar"><i style="--w:{r["pct"] * 100:.1f}%"></i></span>'
        f'<span class="lg-ms-left">{r["left"]:,} {escape(r["unit"])} to go</span></button></li>'
        for r in ms)
    e_html = (f'<div class="lg-card lg-ms">{_h3("target", "Coming milestones", "nearest first")}'
              f'<ol class="lg-ms-l">{e_rows}</ol>'
              f'<button type="button" class="lg-more" data-lg-jump="milestones">All milestones {ic("arrow")}</button></div>') if ms else ''

    # ------------------------------------------------------------ F. season highlights
    rec = SD.records(T, P)
    riv = SD.rivalries(T, P)
    hl = []
    s = rec['streak']
    hl.append(('fire', 'Biggest winning streak', f'{s["value"]} wins in a row',
               '; '.join(f'{escape(i["player"])}, {escape(i["start"])} – {escape(i["end"])}' if i['start'] != i['end'] else f'{escape(i["player"])}, {escape(i["start"])}'
                         for i in s['items']), [i['player'] for i in s['items']]))
    bp = riv['best_pair']
    if bp:
        hl.append(('hand', 'Best partnership', f'{escape(bp["a"])} + {escape(bp["b"])}',
                   f'{escape(bp["record"])} together ({_pct(bp["win_pct"], 0)}), {_sg(bp["dpm"])} points a match', [bp['a'], bp['b']]))
    if riv['closest']:
        r = riv['closest'][0]
        hl.append(('swords', 'Biggest rivalry', f'{escape(r["a"])} v {escape(r["b"])}',
                   f'{r["W"]}–{r["L"]} in {r["P"]} meetings: the most even head-to-head of any two players who have met {SD.OPP_MIN}+ times', [r['a'], r['b']]))
    t = rec['titles']
    hl.append(('crown', 'Most titles', f'{_names(t["items"])} · {t["value"]}',
               f'of {finals} finals; next best {max(v for p, v in H["titles"].items() if p not in t["items"])}', t['items']))
    mg = rec['margin']
    m0 = mg['items'][0]
    more = len(mg['items']) - 1
    hl.append(('bolt', 'Highest winning margin', f'{m0["ws"]}–{m0["ls"]}',
               f'{_names(m0["win"])} over {_names(m0["lose"])}, {escape(m0["day"])}' + (f' (and {more} more by {mg["value"]})' if more else ''), m0['win']))
    f_html = (f'<div class="lg-card lg-hl">{_h3("bolt", "Season highlights")}<ul class="lg-hl-l">'
              + ''.join(f'<li style="--pc:{col(ps[0])}">{ic(i)}<span class="lg-hl-tx"><small>{lbl}</small><b>{v}</b><span>{sub}</span></span>{_pair(ps, col, "lg-av sm")}</li>'
                        for i, lbl, v, sub, ps in hl)
              + '</ul></div>')

    # ------------------------------------------------------------ chart: compare the field
    lo_elo = 100 * math.floor(min(E[p]['elo'] for p in P) / 100) - 100
    mets = [
        ('overall', 'Overall', lambda p: E[p]['overall'], lambda v: f'{v:.1f}', 0),
        ('elo', 'Elo', lambda p: E[p]['elo'], _num, lo_elo),
        ('win', 'Win %', lambda p: PL[p]['win_pct'], _pct, 0),
        ('titles', 'Titles', lambda p: PL[p]['titles'], str, 0),
        ('wins', 'Wins', lambda p: PL[p]['W'], _num, 0),
    ]
    rows = []
    for p in order:
        attrs = []
        for k, _, get, fmt, base in mets:
            vals = [get(q) for q in P]
            hi = max(vals)
            v = get(p)
            rk = 1 + sum(get(q) > v for q in P)
            attrs.append(f'data-{k}-w="{(v - base) / (hi - base) * 100 if hi > base else 0:.1f}" data-{k}-v="{fmt(v)}" data-{k}-r="{rk}"')
        rows.append(f'<button type="button" class="lg-bar" data-goto-player="{slug[p]}" style="--pc:{col(p)};--w:{E[p]["overall"]:.1f}%;order:{E[p]["overall_rank"]}" {" ".join(attrs)}>'
                    f'{_av(p, col, "lg-av sm")}<span class="lg-bar-n">{escape(p)}</span><span class="lg-bar-t"><i></i></span>'
                    f'<b class="lg-bar-v">{E[p]["overall"]:.1f}</b></button>')
    tabs = ''.join(f'<button type="button" role="tab" data-m="{k}" aria-selected="{"true" if k == "overall" else "false"}">{lbl}</button>'
                   for k, lbl, *_ in mets)
    g_html = (f'<div class="lg-card lg-chart">{_h3("chart", "Compare all seven", "tap a measure, tap a player for the profile")}'
              f'<div class="lg-tabs" role="tablist" aria-label="Measure to compare">{tabs}</div>'
              f'<div class="lg-bars" data-base-elo="{_num(lo_elo)}">{"".join(rows)}</div>'
              f'<p class="lg-cap" data-cap>Overall season score (win % 30%, Elo 30%, adjusted strength 20%, titles 10%, last-10 form 10%), the site’s one official order.</p></div>')

    return (f'<section class="ar-block lg" id="league"><div class="ar-head"><p class="ar-eyebrow">Season so far · after {escape(SD.day_name(last_day))}</p>'
            f'<h2 class="ar-h">League overview</h2></div>'
            f'<div class="lg-kpis">{a_html}</div>'
            f'{b_html}'
            f'<div class="lg-two">{c_html}{d_html}</div>'
            f'<div class="lg-two">{e_html}{f_html}</div>'
            f'{g_html}</section><script>{LEAGUE_JS}</script>')


LEAGUE_JS = r"""
(() => {
  const box = document.querySelector('#league'); if (!box) return;
  const caps = {
    overall: 'Overall season score (win % 30%, Elo 30%, adjusted strength 20%, titles 10%, last-10 form 10%), the site’s one official order.',
    elo: 'Elo rating after every match (start 1,500). Bars start at ' + box.querySelector('.lg-bars').dataset.baseElo + ' so the gaps show.',
    win: 'Share of matches won this season.',
    titles: 'Finals won this season.',
    wins: 'Matches won this season.'
  };
  const bars = [...box.querySelectorAll('.lg-bar')];
  const show = (m) => {
    box.querySelectorAll('.lg-tabs [data-m]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.m === m)));
    bars.forEach((b, i) => {
      b.style.setProperty('--w', b.dataset[m + 'W'] + '%');
      b.style.order = b.dataset[m + 'R'] * 10 + i;
      b.querySelector('.lg-bar-v').textContent = b.dataset[m + 'V'];
    });
    box.querySelector('[data-cap]').textContent = caps[m];
  };
  box.querySelector('.lg-tabs').addEventListener('click', (e) => { const b = e.target.closest('[data-m]'); if (b) show(b.dataset.m); });
  box.addEventListener('click', (e) => {
    const j = e.target.closest('[data-lg-jump]'); if (!j) return;
    const t = document.querySelector('.jb [data-jump="' + j.dataset.lgJump + '"]');
    if (t) t.click(); else document.getElementById(j.dataset.lgJump)?.scrollIntoView({ behavior: 'smooth' });
  });
})();
"""


LEAGUE_CSS = r"""
/* ================= home: league overview (Phase 1) ================= */
.lg { --lg-navy: #070c18; gap: 16px; }
.lg-ic { width: 18px; height: 18px; flex: none; }
.lg-av { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc, var(--ar-line2)); flex: none; }
.lg-av.sm { width: 26px; height: 26px; }
.lg-av.lg { width: 58px; height: 58px; box-shadow: 0 0 18px color-mix(in srgb, var(--pc) 45%, transparent); }
.lg-pair { display: inline-flex; flex: none; }
.lg-pair .lg-av + .lg-av { margin-left: -10px; }
.lg-card { position: relative; display: grid; align-content: start; gap: 14px; padding: 18px; border-radius: 20px; min-width: 0;
  background: linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .88)); border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); }
.lg-h3 { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; color: var(--ar-cyan); }
.lg-h3 h3 { margin: 0; font: 800 14px/1.2 var(--ar-h); letter-spacing: .12em; text-transform: uppercase; color: var(--ar-fg); }
.lg-h3 small { margin-left: auto; font-size: 11.5px; letter-spacing: .06em; color: var(--ar-mut); }
.lg-two { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 16px; }

/* A */
.lg-kpis { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; }
.lg-kpi { position: relative; display: grid; align-content: start; gap: 4px; padding: 14px 14px 12px; border-radius: 16px; overflow: hidden;
  background: linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .88)); border: 1px solid var(--ar-line); }
.lg-kpi::before { content: ""; position: absolute; inset: 0 0 auto; height: 2px; background: linear-gradient(90deg, var(--ar-cyan), var(--ar-lime)); opacity: .8; }
.lg-kpi > .lg-ic { color: var(--ar-cyan); margin-bottom: 4px; }
.lg-kpi-l { margin: 0; font-size: 10.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.lg-kpi-v { margin: 0; font: 900 clamp(22px, 2.3vw, 30px)/1.05 var(--ar-h); color: var(--ar-fg); font-variant-numeric: tabular-nums; }
.lg-kpi-s { margin: 0; font-size: 11.5px; line-height: 1.35; color: var(--ar-mut); }
.lg-spark { display: flex; align-items: flex-end; gap: 3px; height: 22px; margin-top: 6px; }
.lg-spark i { flex: 1; height: var(--h); min-height: 3px; border-radius: 2px; background: linear-gradient(180deg, var(--ar-lime), color-mix(in srgb, var(--ar-cyan) 60%, transparent)); }
.lg-spark i:nth-last-child(1 of :not(sr-fx)) { box-shadow: 0 0 8px var(--ar-lime); }

/* B */
.lg-podium { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; align-items: end; }
.lg-pod { position: relative; display: grid; justify-items: center; gap: 8px; padding: 16px 12px 14px; font: inherit; color: var(--ar-fg); text-align: center; cursor: pointer;
  border-radius: 18px; border: 1px solid color-mix(in srgb, var(--pc) 35%, var(--ar-line));
  background: radial-gradient(110% 70% at 50% 0%, color-mix(in srgb, var(--pc) 22%, transparent), transparent 70%), rgba(7, 12, 24, .7);
  transition: transform .2s ease, border-color .2s ease; }
.lg-pod:hover, .lg-pod:focus-visible { transform: translateY(-3px); border-color: var(--pc); }
.lg-pod.p1 { padding-top: 22px; border-color: color-mix(in srgb, var(--ar-gold) 60%, transparent); box-shadow: 0 0 0 1px color-mix(in srgb, var(--ar-gold) 25%, transparent), 0 18px 40px rgba(0, 0, 0, .45); }
.lg-pod-rk { position: absolute; top: 10px; left: 12px; font: 900 15px/1 var(--ar-h); color: var(--ar-mut); }
.lg-pod.p1 .lg-pod-rk { color: var(--ar-gold); font-size: 18px; }
.lg-pod-ph { width: min(130px, 70%); aspect-ratio: 3 / 4; border-radius: 14px; overflow: hidden; background: #0D121B; border: 2px solid var(--pc); }
.lg-pod.p1 .lg-pod-ph { width: min(150px, 78%); border-color: var(--ar-gold); box-shadow: 0 0 26px color-mix(in srgb, var(--ar-gold) 35%, transparent); }
.lg-pod-ph img { width: 100%; height: 100%; object-fit: cover; display: block; }
.lg-pod-n { font: 800 16px/1.1 var(--ar-h); letter-spacing: .04em; }
.lg-pod-sc { display: flex; align-items: baseline; gap: 5px; }
.lg-pod-sc b { font: 900 26px/1 var(--ar-h); color: var(--pc); }
.lg-pod.p1 .lg-pod-sc b { color: var(--ar-gold); }
.lg-pod-sc small, .lg-pod-st small { font-size: 10.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.lg-pod-st { display: grid; grid-template-columns: repeat(3, auto); justify-content: center; gap: 4px 14px; }
.lg-pod-st span { display: grid; gap: 2px; }
.lg-pod-st b { font: 800 14px/1 var(--ar-h); font-variant-numeric: tabular-nums; }

/* C */
.lg-pots { background: radial-gradient(90% 80% at 0% 0%, color-mix(in srgb, var(--ar-gold) 16%, transparent), transparent 60%), linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .9)); }
.lg-pots .lg-h3 { color: var(--ar-gold); }
.lg-pots-in { display: grid; grid-template-columns: minmax(110px, 160px) minmax(0, 1fr); gap: 18px; align-items: start; padding: 0; border: 0; background: none; font: inherit; color: inherit; text-align: left; cursor: pointer; }
.lg-pots-ph { aspect-ratio: 3 / 4; border-radius: 16px; overflow: hidden; background: #0D121B; border: 2px solid var(--ar-gold); box-shadow: 0 0 30px color-mix(in srgb, var(--ar-gold) 30%, transparent); }
.lg-pots-ph img { width: 100%; height: 100%; object-fit: cover; display: block; }
.lg-pots-tx { display: grid; gap: 12px; min-width: 0; }
.lg-pots-n { font: 900 clamp(24px, 2.6vw, 34px)/1 var(--ar-h); letter-spacing: .03em; background: linear-gradient(90deg, #fff, var(--ar-gold)); -webkit-background-clip: text; background-clip: text; color: transparent; }
.lg-pots-sc { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 8px; }
.lg-pots-sc b { font: 900 34px/1 var(--ar-h); color: var(--ar-gold); }
.lg-pots-sc small { color: var(--ar-mut); font-size: 13px; }
.lg-pots-sc em { font-style: normal; font-size: 12.5px; font-weight: 700; color: var(--ar-lime); }
.lg-pots-row { display: grid; grid-template-columns: repeat(4, auto); justify-content: start; gap: 4px 18px; }
.lg-pots-row span { display: grid; gap: 3px; }
.lg-pots-row small { font-size: 10.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.lg-pots-row b { font: 800 15px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.lg-mix { display: grid; gap: 6px; }
.lg-mix-r { display: grid; grid-template-columns: minmax(118px, auto) 1fr 38px; align-items: center; gap: 10px; font-size: 12px; color: var(--ar-fg); }
.lg-mix-r small { color: var(--ar-mut); }
.lg-mix-r > b { text-align: right; font: 800 12.5px/1 var(--ar-h); color: var(--ar-gold); }
.lg-mix-b { height: 6px; border-radius: 99px; background: rgba(255, 255, 255, .07); overflow: hidden; }
.lg-mix-b i { display: block; height: 100%; width: var(--w); border-radius: inherit; background: linear-gradient(90deg, color-mix(in srgb, var(--ar-gold) 50%, transparent), var(--ar-gold)); }

/* D */
.lg-champ { background: radial-gradient(80% 70% at 100% 0%, color-mix(in srgb, var(--ar-gold) 13%, transparent), transparent 60%), linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .9)); }
.lg-champ .lg-h3 { color: var(--ar-gold); }
.lg-champ-in { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 12px 16px; align-items: center; padding: 16px; border-radius: 16px; overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--ar-gold) 35%, transparent); background: linear-gradient(135deg, rgba(255, 200, 60, .08), rgba(7, 12, 24, .4)); }
.lg-champ-cup { position: absolute; right: -14px; bottom: -22px; color: var(--ar-gold); opacity: .09; pointer-events: none; }
.lg-cup { width: 150px; height: 150px; }
.lg-champ-w { display: grid; gap: 6px; min-width: 0; }
.lg-champ-n { margin: 0; font: 900 clamp(18px, 1.9vw, 22px)/1.15 var(--ar-h); letter-spacing: .03em; }
.lg-champ-t { margin: 0; font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-gold); }
.lg-champ-sc { margin: 0; display: grid; justify-items: end; gap: 3px; }
.lg-champ-sc b { font: 900 clamp(30px, 3.4vw, 42px)/1 var(--ar-h); color: var(--ar-gold); text-shadow: 0 0 20px rgba(255, 200, 60, .35); font-variant-numeric: tabular-nums; white-space: nowrap; }
.lg-champ-sc small { font-size: 10.5px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.lg-champ-r { grid-column: 1 / -1; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 13px; color: var(--ar-mut); padding-top: 10px; border-top: 1px dashed var(--ar-line); }
.lg-champ-r small { font-size: 10.5px; letter-spacing: .12em; text-transform: uppercase; }
.lg-champ-r span { color: var(--ar-fg); font-weight: 700; }
.lg-note { grid-column: 1 / -1; margin: 0; font-size: 12px; color: var(--ar-mut); }
.lg-sub { margin: 2px 0 -4px; font-size: 10.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.lg-prev { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.lg-prev li { display: grid; grid-template-columns: 58px auto minmax(0, 1fr) auto; align-items: center; gap: 10px; padding: 7px 10px; border-radius: 12px; background: rgba(255, 255, 255, .03); font-size: 13px; }
.lg-prev-d { font: 700 11.5px/1 var(--ar-h); color: var(--ar-mut); white-space: nowrap; }
.lg-prev-n { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lg-prev b { font: 800 13px/1 var(--ar-h); font-variant-numeric: tabular-nums; }

/* E */
.lg-ms-l { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.lg-ms-l button { width: 100%; display: grid; grid-template-columns: auto minmax(0, 1fr) auto; grid-template-areas: "av t v" "av bar left"; align-items: center; gap: 4px 12px;
  padding: 9px 12px; border-radius: 14px; border: 1px solid var(--ar-line); background: rgba(255, 255, 255, .03); font: inherit; color: var(--ar-fg); text-align: left; cursor: pointer; transition: border-color .2s ease; }
.lg-ms-l button:hover, .lg-ms-l button:focus-visible { border-color: color-mix(in srgb, var(--pc) 60%, transparent); }
.lg-ms-l .lg-av { grid-area: av; width: 38px; height: 38px; }
.lg-ms-t { grid-area: t; display: flex; align-items: baseline; gap: 8px; min-width: 0; }
.lg-ms-t b { font: 800 14px/1.1 var(--ar-h); }
.lg-ms-t small { font-size: 11.5px; color: var(--ar-mut); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lg-ms-v { grid-area: v; display: flex; align-items: baseline; gap: 5px; }
.lg-ms-v b { font: 900 18px/1 var(--ar-h); color: var(--pc); font-variant-numeric: tabular-nums; }
.lg-ms-v small { font-size: 11.5px; color: var(--ar-mut); white-space: nowrap; }
.lg-ms-bar { grid-area: bar; height: 6px; border-radius: 99px; background: rgba(255, 255, 255, .07); overflow: hidden; }
.lg-ms-bar i { display: block; height: 100%; width: var(--w); border-radius: inherit; background: linear-gradient(90deg, color-mix(in srgb, var(--pc) 50%, transparent), var(--pc)); }
.lg-ms-left { grid-area: left; font-size: 11.5px; font-weight: 700; color: var(--ar-lime); white-space: nowrap; }
.lg-more { justify-self: start; display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; border-radius: 99px; border: 1px solid var(--ar-line2); background: transparent;
  font: 700 12.5px/1 inherit; color: var(--ar-cyan); cursor: pointer; }
.lg-more:hover, .lg-more:focus-visible { background: color-mix(in srgb, var(--ar-cyan) 12%, transparent); }
.lg-more .lg-ic { width: 15px; height: 15px; }

/* F */
.lg-hl-l { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.lg-hl-l li { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 14px; background: rgba(255, 255, 255, .03);
  border-left: 3px solid var(--pc); }
.lg-hl-l li > .lg-ic { color: var(--pc); width: 20px; height: 20px; }
.lg-hl-tx { display: grid; gap: 2px; min-width: 0; }
.lg-hl-tx small { font-size: 10.5px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.lg-hl-tx b { font: 800 15px/1.2 var(--ar-h); letter-spacing: .02em; }
.lg-hl-tx span { font-size: 12.5px; line-height: 1.4; color: var(--ar-mut); }

/* chart */
.lg-tabs { display: flex; flex-wrap: wrap; gap: 6px; }
.lg-tabs button { padding: 7px 14px; border-radius: 99px; border: 1px solid var(--ar-line2); background: transparent; font: 700 12.5px/1 inherit; color: var(--ar-mut); cursor: pointer;
  transition: background .2s ease, color .2s ease, border-color .2s ease; }
.lg-tabs button[aria-selected="true"] { color: #031018; background: linear-gradient(90deg, var(--ar-cyan), var(--ar-lime)); border-color: transparent; }
.lg-bars { display: flex; flex-direction: column; gap: 7px; }
.lg-bar { display: grid; grid-template-columns: auto 92px minmax(0, 1fr) 58px; align-items: center; gap: 10px; padding: 5px 8px; border: 0; border-radius: 12px; background: transparent;
  font: inherit; color: var(--ar-fg); text-align: left; cursor: pointer; }
.lg-bar:hover, .lg-bar:focus-visible { background: rgba(255, 255, 255, .04); }
.lg-bar-n { font: 700 13px/1.1 var(--ar-h); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lg-bar-t { height: 14px; border-radius: 99px; background: rgba(255, 255, 255, .06); overflow: hidden; }
.lg-bar-t i { display: block; height: 100%; width: var(--w); min-width: 4px; border-radius: inherit; background: linear-gradient(90deg, color-mix(in srgb, var(--pc) 45%, transparent), var(--pc));
  box-shadow: 0 0 10px color-mix(in srgb, var(--pc) 50%, transparent); transition: width .5s var(--ar-ease); }
.lg-bar-v { text-align: right; font: 800 13.5px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.lg-cap { margin: 0; font-size: 12px; color: var(--ar-mut); }

@media (max-width: 1100px) {
  .lg-kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .lg-two { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 620px) {
  .lg-card { padding: 14px; border-radius: 16px; }
  .lg-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
  .lg-kpi { padding: 12px; }
  .lg-podium { gap: 8px; }
  .lg-pod { padding: 12px 6px 10px; }
  .lg-pod.p1 { padding-top: 18px; }
  .lg-pod-n { font-size: 13px; }
  .lg-pod-sc { flex-direction: column; align-items: center; gap: 3px; }
  .lg-pod-sc b { font-size: 20px; }
  .lg-pod-sc small { font-size: 9px; }
  .lg-pod-st { grid-template-columns: 1fr; gap: 5px; }
  .lg-pod-st span { grid-template-columns: auto auto; justify-content: center; align-items: baseline; gap: 4px; }
  .lg-pod-st small { white-space: nowrap; font-size: 9px; letter-spacing: .06em; }
  .lg-pod-st b { font-size: 12.5px; }
  .lg-pots-in { grid-template-columns: 96px minmax(0, 1fr); gap: 12px; }
  .lg-pots-row { grid-template-columns: repeat(2, auto); }
  .lg-mix-r { grid-template-columns: 1fr 34px; }
  .lg-mix-b { grid-column: 1 / -1; grid-row: 2; }
  .lg-champ-in { grid-template-columns: minmax(0, 1fr); }
  .lg-champ-sc { justify-items: start; }
  .lg-prev li { grid-template-columns: 50px auto minmax(0, 1fr) auto; gap: 8px; }
  .lg-ms-t { flex-direction: column; align-items: flex-start; gap: 2px; }
  .lg-ms-l button { align-items: end; }
  .lg-bar { grid-template-columns: auto 70px minmax(0, 1fr) 50px; gap: 8px; padding: 4px; }
  .lg-hl-l li { grid-template-columns: auto minmax(0, 1fr); }
  .lg-hl-l li > .lg-pair { display: none; }
}
@media (prefers-reduced-motion: reduce) { .lg-bar-t i, .lg-pod { transition: none; } }
"""
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
