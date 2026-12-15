"""Versus page: head-to-head compare for any two players, and a match predictor / team balancer.

Everything is computed here from the build tables and shipped as one JSON blob; the page script only
looks things up and draws. The predictor uses the season model directly: a team's expected margin is
the sum of its two players' values minus the other pair's, and the model's leftover spread (sigma)
turns that margin into a win chance.
"""
import json
from html import escape

import ranking as RK
import insights as IN
import season_data as SD


def _team(s):
    return [x.strip() for x in s.split(' + ')]


def versus_data(T, P, slug, col, sigma):
    PL = {r['player']: r for r in T['players']}
    E = {r['player']: r for r in T['estimates']}
    PR = {r['player']: r for r in T['pressure']}
    OPP = {(r['player'], r['opponent']): r for r in T['opponents']}
    PAIR = {}
    for r in T['pairs']:
        PAIR[(r['a'], r['b'])] = PAIR[(r['b'], r['a'])] = r
    rank = {p: E[p]['overall_rank'] for p in P}   # the site's one overall ranking (ranking.py)
    players = {}
    for p in P:
        pl, e = PL[p], E[p]
        players[p] = dict(slug=slug[p], col=col(p), rank=rank[p], rec=pl['record'], win=pl['win_pct'], dpm=pl['dpm'], adj=e['adj'],
                          radj=e['recent_adj'], elo=e['elo'], titles=pl['titles'], fw=pl['fin_W'], fl=pl['fin_L'],
                          r20=pl.get('recent_record', ''), r20d=pl.get('recent_dpm', 0), clutch=PR[p]['clutch'] if p in PR else 0, days=pl['days'],
                          ov=e['overall'], f10=e['form10'], f10r=e['form10_record'], mv=e.get('rank_move', 0),
                          oc={k: e['oc_' + k] for k in ('win_pct', 'elo', 'adj', 'titles', 'form10')})
    # every meeting between two players on opposite sides, and every match they played together
    h2h = {}
    for m in T['matches']:
        A, B = _team(m['team_a']), _team(m['team_b'])
        for side, other, sf, so in ((A, B, m['score_a'], m['score_b']), (B, A, m['score_b'], m['score_a'])):
            for x in side:
                for y in other:
                    h2h.setdefault(f'{x}|{y}', []).append([m['day'], m['stage'], ' + '.join(side), ' + '.join(other), sf, so])
    vs = {}
    for x in P:
        for y in P:
            if x == y:
                continue
            o = OPP.get((x, y)); pr = PAIR.get((x, y))
            vs[f'{x}|{y}'] = dict(P=o['P'] if o else 0, W=o['W'] if o else 0, L=o['L'] if o else 0, dpm=o['dpm'] if o else 0,
                                 expW=o['exp_W'] if o else 0, last=h2h.get(f'{x}|{y}', [])[-6:],
                                 tP=pr['P'] if pr else 0, tW=pr['W'] if pr else 0, tL=pr['L'] if pr else 0, tdpm=pr['dpm'] if pr else 0,
                                 tvs=pr['vs_exp'] if pr else 0)
    fin = next((m for m in reversed(T['matches']) if m['stage'] == 'Final'), None)
    start = dict(a=_team(fin['team_a']), b=_team(fin['team_b']), day=fin['day']) if fin else None
    return dict(runs=IN.runs(T, P), days=SD.days(T), players=players, order=sorted(P, key=lambda q: rank[q]), vs=vs, sigma=round(sigma, 3), start=start,
                n=len(T['matches']), weights={k: round(w * 100) for k, _, w, _ in RK.WEIGHTS}, help={k: RK.HELP[k] for k, _, _, _ in RK.WEIGHTS})


SWAP = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M7 4 3 8l4 4"/><path d="M3 8h14"/><path d="m17 20 4-4-4-4"/><path d="M21 16H7"/></svg>')


def versus_html(T, P, slug, col, sigma):
    data = versus_data(T, P, slug, col, sigma)
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    order = data['order']
    av = lambda p: f'<img class="vs-av" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">'
    chips = lambda side: ''.join(f'<button type="button" class="vx-c vs-chip" data-side="{side}" data-p="{escape(p)}" style="--pc:{col(p)}" aria-pressed="false">{av(p)}<span>{escape(p)}</span></button>' for p in order)
    ports = ''.join(f'<img class="vs-ph" data-ph-portrait="{escape(p)}" data-p="{escape(p)}" alt="" style="--pc:{col(p)}">' for p in order)
    pool = ''.join(f'<button type="button" class="vx-c pr-chip" data-p="{escape(p)}" style="--pc:{col(p)}" aria-pressed="false">{av(p)}<span>{escape(p)}</span><i class="pr-tag" aria-hidden="true"></i></button>' for p in order)
    side = lambda s: (f'<div class="vs-side {s}"><div class="vs-frame">{ports}</div>'
                      f'<div class="vs-who"><small data-k="{s}-rank"></small><b data-k="{s}-name"></b><span data-k="{s}-rec"></span></div></div>')
    pick = lambda s, n: f'<div class="vs-pick {s}" role="group" aria-label="Player {n}"><small>Player {n}</small><div class="vx-cs">{chips(s)}</div></div>'
    slot = lambda k: f'<button type="button" class="pr-slot" data-slot="{k}"></button>'
    return (
        '<section class="bx-sec vs" id="versus" data-panel="versus" hidden>\n'
        '<h2 id="vs-h2h-h">Head to head</h2>\n'
        # ---------------- compare two players
        '<div class="vx">'
        '<p class="vx-lede">Pick any two players to compare them.</p>'
        '<div class="vs-card vx-hero">' + side('a')
        + '<div class="vs-mid"><div class="vs-score"><b data-k="a-w">0</b><i>–</i><b data-k="b-w">0</b></div>'
        '<div class="vx-split" data-k="share" aria-hidden="true"><i class="a"></i><i class="b"></i></div>'
        '<small data-k="h2h-sub" aria-live="polite"></small>'
        f'<button type="button" class="vs-swap" aria-label="Swap the two players">{SWAP}Swap</button></div>'
        + side('b') + pick('a', 1) + pick('b', 2) + '</div>'
        '<div class="vx-duo">'
        '<div class="vs-card vx-box"><h3>Against each other</h3><div data-k="against"></div></div>'
        '<div class="vs-card vx-box"><h3>As partners</h3><div data-k="together"></div></div>'
        '<div class="vs-card vx-box vx-last"><h3>Latest meetings</h3><div data-k="meets"></div></div>'
        '</div>'
        '<div class="vs-card vx-box"><h3>How the record built up</h3><div class="vx-run" data-k="run"></div></div>'
        '<div class="vs-card vx-nums"><div class="vx-nh"><h3>Season numbers</h3><p data-k="leads"></p></div>'
        '<div class="vx-cols"><div><h4>Counts for the ranking</h4><div data-k="rank-rows"></div></div><div><h4>Other season stats</h4><div data-k="other-rows"></div></div></div>'
        '<details class="vx-help"><summary>What these numbers mean</summary><dl data-k="help"></dl></details></div>'
        '</div>\n'
        # ---------------- predictor
        '<div class="ar-block vx-pred" id="vs-pred"><div class="ar-head"><h2 class="ar-h" id="vs-pred-h">Match predictor</h2></div>'
        '<p class="vx-lede">Choose four players to see who should win, and the fairest way to split them.</p>'
        '<div class="pr-card">'
        '<div class="pr-hd"><p data-k="pr-tip"></p>'
        '<div class="pr-mode" role="group" aria-label="Strength used"><button type="button" data-mode="adj" aria-pressed="true">Season</button><button type="button" data-mode="radj" aria-pressed="false">Current form</button></div></div>'
        '<div class="vx-cs pr-pool">' + pool + '</div>'
        '<div class="pr-court">'
        '<div class="pr-team a"><small>Team A</small><div class="pr-slots">' + slot('a0') + slot('a1') + '</div></div>'
        '<div class="pr-res" data-k="res" aria-live="polite"></div>'
        '<div class="pr-team b"><small>Team B</small><div class="pr-slots">' + slot('b0') + slot('b1') + '</div></div>'
        '</div>'
        '<div class="pr-acts"><button type="button" class="pr-b go" data-act="balance">Balance teams</button>'
        '<button type="button" class="pr-b" data-act="random">Random four</button><button type="button" class="pr-b" data-act="clear">Clear</button></div>'
        '<div class="pr-splits" data-k="splits"></div>'
        '<details class="vx-help"><summary>How the prediction works</summary>'
        f'<p>Each player has a strength in points a game, learned from all {data["n"]} matches. A team’s strength is its two players added together, '
        f'and the stronger team is expected to win by the difference. Real games still swing by about {data["sigma"]:.1f} points either way, so the weaker team always has a chance; '
        'that sets the win %. “Current form” counts recent days more.</p></details>'
        '</div></div>\n'
        f'<script type="application/json" id="vs-data">{blob}</script>\n'
        '</section>\n')


VERSUS_CSS = r"""
/* ================= versus page ================= */
.vs { --ca: var(--ar-lime); --cb: var(--ar-cyan); }
.vx { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
.vx-lede { margin: 0; font-size: 16px; line-height: 1.5; color: var(--ar-fg); }
.vs-card, .pr-card { position: relative; min-width: 0; padding: 22px; border-radius: 20px; background: var(--ar-glass); border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); }
.vs h3 { margin: 0; font: 700 15px/1.2 var(--ar-h, var(--m-display)); letter-spacing: .03em; color: var(--ar-fg); }

/* the two players */
.vx-hero { display: grid; grid-template-columns: minmax(0, 1fr) minmax(200px, 260px) minmax(0, 1fr); grid-template-areas: "sa mid sb" "pa mid pb"; gap: 20px 28px; align-items: center;
  background: radial-gradient(60% 90% at 0% 0%, color-mix(in srgb, var(--ca) 15%, transparent), transparent 70%), radial-gradient(60% 90% at 100% 0%, color-mix(in srgb, var(--cb) 15%, transparent), transparent 70%), var(--ar-glass); }
.vs-side { --cur: var(--ca); grid-area: sa; display: flex; align-items: flex-end; gap: 20px; min-width: 0; }
.vs-side.b { --cur: var(--cb); grid-area: sb; flex-direction: row-reverse; text-align: right; }
.vs-frame { position: relative; flex: none; width: clamp(140px, 15vw, 200px); aspect-ratio: 4 / 5; border-radius: 16px; overflow: hidden; background: #0D121B; border: 2px solid var(--cur); }
.vs-ph { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: 50% 15%; opacity: 0; transition: opacity .3s ease; }
.vs-ph.on { opacity: 1; }
.vs-who { display: grid; gap: 6px; min-width: 0; padding-bottom: 4px; }
.vs-who b { font: 800 clamp(22px, 2.5vw, 34px)/1.05 var(--ar-h, var(--m-display)); letter-spacing: .02em; color: var(--ar-fg); }
.vs-who small { font-size: 14px; font-weight: 700; color: var(--cur); }
.vs-who span i { font-style: normal; }
.vs-who span { font-size: 14px; color: var(--ar-mut); font-variant-numeric: tabular-nums; }
.vs-mid { grid-area: mid; display: grid; justify-items: center; gap: 12px; text-align: center; }
.vs-score { display: flex; align-items: baseline; justify-content: center; gap: 10px; font: 800 clamp(38px, 4.2vw, 56px)/1 var(--ar-h, var(--m-display)); font-variant-numeric: tabular-nums; }
.vs-score [data-k="a-w"] { color: var(--ca); } .vs-score [data-k="b-w"] { color: var(--cb); }
.vs-score i { font-style: normal; color: rgba(255, 255, 255, .3); }
.vs-mid small { font-size: 14px; line-height: 1.45; color: var(--ar-mut); }
.vx-split { display: flex; gap: 3px; width: 100%; height: 8px; }
.vx-split i { display: block; height: 100%; min-width: 4px; border-radius: 4px; transition: flex-grow .5s var(--ar-ease); }
.vx-split .a { background: var(--ca); } .vx-split .b { background: var(--cb); }
.vs-swap { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 18px; border-radius: 12px; cursor: pointer; font: 700 14px/1 var(--m-body); color: var(--ar-fg); background: rgba(255, 255, 255, .04); border: 1px solid var(--ar-line2); }
.vs-swap svg { width: 17px; height: 17px; }
.vs-swap:hover { border-color: var(--ar-cyan); }

/* player buttons: one row of seven (two rows on the narrowest phones) */
.vs-pick { min-width: 0; align-self: start; } .vs-pick.a { grid-area: pa; } .vs-pick.b { grid-area: pb; }
.vs-pick small { display: block; margin: 0 0 8px; font-size: 13px; font-weight: 700; color: var(--ar-mut); }
.vs-pick.b small { text-align: right; }
.vx-cs { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; }
.vx-c { position: relative; display: grid; justify-items: center; align-content: start; gap: 6px; min-width: 0; padding: 8px 2px; border-radius: 12px; cursor: pointer; font: 600 12.5px/1.15 var(--m-body); text-align: center; color: var(--ar-mut);
  background: transparent; border: 1px solid transparent; transition: background-color .2s ease, border-color .2s ease; }
.vx-c:hover { background: rgba(255, 255, 255, .05); color: var(--ar-fg); }
.vx-c[aria-pressed="true"] { color: var(--ar-fg); border-color: var(--pc); background: color-mix(in srgb, var(--pc) 16%, transparent); }
.vx-c.other .vs-av { opacity: .4; }
.vs-av { width: 38px; height: 38px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc); background: #0D121B; flex: none; }
.vs button:focus-visible, .vs summary:focus-visible { outline: 2px solid var(--ar-cyan); outline-offset: 2px; }

/* against each other, as partners, latest meetings */
.vx-duo { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1.45fr); gap: 16px; }
.vx-box { display: grid; align-content: start; gap: 12px; }
.vx-box .vx-say { margin: 0; padding-bottom: 12px; font-size: 15px; line-height: 1.5; color: var(--ar-fg); }
.vx-f { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; padding: 10px 0; border-top: 1px solid var(--ar-line); font-size: 14px; color: var(--ar-mut); }
.vx-f b { font-size: 16px; font-weight: 700; color: var(--ar-fg); font-variant-numeric: tabular-nums; white-space: nowrap; }
.vx-m { display: grid; grid-template-columns: 62px minmax(0, 1fr) auto; align-items: center; gap: 2px 12px; padding: 9px 0; border-top: 1px solid var(--ar-line); font-size: 14px; }
.vx-m:first-child { border-top: 0; padding-top: 0; }
.vx-m > span { color: var(--ar-mut); font-size: 13px; }
.vx-m p { margin: 0; line-height: 1.35; color: var(--ar-mut); font-size: 13px; }
.vx-m p b { display: block; color: var(--ar-fg); font-size: 14.5px; font-weight: 700; }
.vx-m > b { font: 700 16px/1 var(--ar-h, var(--m-display)); font-variant-numeric: tabular-nums; }
.vx-m.w > b { color: var(--ca); } .vx-m.l > b { color: var(--cb); }

/* season numbers: bars grow outwards from the middle */
.vx-nums { display: grid; gap: 18px; }
.vx-nh { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px 20px; }
.vx-nh p { margin: 0; font-size: 14px; color: var(--ar-mut); }
.vx-cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px 48px; }
.vx-cols > div { min-width: 0; }
.vx-cols h4 { margin: 0 0 8px; font: 600 13px/1.3 var(--m-body); color: var(--ar-mut); }
.vx-r { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: start; gap: 8px 10px; padding: 12px 0; border-top: 1px solid var(--ar-line); }
.vx-v { display: grid; gap: 3px; font: 700 18px/1.1 var(--ar-h, var(--m-display)); font-variant-numeric: tabular-nums; color: var(--ar-mut); }
.vx-v.b { text-align: right; }
.vx-v.a.win { color: var(--ca); } .vx-v.b.win { color: var(--cb); }
.vx-v small, .vx-l small { font: 500 12.5px/1.2 var(--m-body); color: var(--ar-mut); }
.vx-l { display: grid; gap: 3px; text-align: center; font: 600 14px/1.25 var(--m-body); color: var(--ar-fg); }
.vx-bar { grid-column: 1 / -1; display: grid; grid-template-columns: 1fr 1fr; gap: 4px; height: 8px; }
.vx-bar span { display: flex; border-radius: 4px; overflow: hidden; background: rgba(255, 255, 255, .06); }
.vx-bar span:first-child { justify-content: flex-end; }
.vx-bar i { display: block; border-radius: 4px; transition: width .5s var(--ar-ease); }
.vx-bar .a { background: var(--ca); } .vx-bar .b { background: var(--cb); }
.vx-bar i:not(.win) { opacity: .45; }
.vx-help { border-top: 1px solid var(--ar-line); }
.vx-help summary { display: flex; align-items: center; min-height: 44px; font-size: 14px; font-weight: 600; color: var(--ar-cyan); cursor: pointer; list-style: none; }
.vx-help summary::-webkit-details-marker { display: none; }
.vx-help summary::after { content: ""; width: 7px; height: 7px; margin: -4px 0 0 10px; border: solid currentColor; border-width: 0 2px 2px 0; transform: rotate(45deg); }
.vx-help[open] summary::after { margin-top: 4px; transform: rotate(225deg); }
.vx-help p { margin: 0; max-width: 75ch; font-size: 14px; line-height: 1.6; color: var(--ar-mut); }
.vx-help dl { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 48px; margin: 4px 0 0; }
.vx-help dt { font-size: 14px; font-weight: 700; color: var(--ar-fg); }
.vx-help dd { margin: 2px 0 0; font-size: 14px; line-height: 1.5; color: var(--ar-mut); }

/* ---------------- predictor ---------------- */
.vs .vx-pred { margin-top: 46px; gap: 16px; scroll-margin-top: 130px; }
.vx-pred { --ca: var(--ar-lime); --cb: var(--ar-cyan); }
.pr-card { display: grid; grid-template-columns: minmax(0, 1fr); gap: 18px; }
.pr-hd { display: flex; align-items: center; justify-content: space-between; gap: 12px 20px; flex-wrap: wrap; }
.pr-hd p { margin: 0; font-size: 14px; color: var(--ar-mut); }
.pr-mode { display: inline-flex; padding: 4px; border-radius: 12px; background: rgba(5, 8, 13, .55); border: 1px solid var(--ar-line); }
.pr-mode button { min-height: 40px; padding: 0 16px; border: 0; border-radius: 9px; cursor: pointer; font: 700 14px/1 var(--m-body); color: var(--ar-mut); background: none; }
.pr-mode button[aria-pressed="true"] { color: #0A0E14; background: var(--ar-cyan); }
.pr-tag { position: absolute; top: 4px; left: calc(50% + 10px); min-width: 18px; padding: 3px 4px; border-radius: 6px; font: 800 11px/1.1 var(--m-body); font-style: normal; color: #0A0E14; display: none; }
.pr-chip.in-a .pr-tag { display: block; background: var(--ca); } .pr-chip.in-a .pr-tag::before { content: "A"; }
.pr-chip.in-b .pr-tag { display: block; background: var(--cb); } .pr-chip.in-b .pr-tag::before { content: "B"; }
.pr-court { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr) minmax(0, 1fr); gap: 20px 32px; align-items: center; padding: 20px 0; border: solid var(--ar-line); border-width: 1px 0; }
.pr-team { min-width: 0; }
.pr-team small { display: block; margin-bottom: 8px; font-size: 14px; font-weight: 700; color: var(--ca); }
.pr-team.b small { color: var(--cb); }
.pr-slots { display: grid; gap: 8px; }
.pr-slot { display: flex; align-items: center; gap: 10px; min-width: 0; min-height: 56px; padding: 8px 12px; border-radius: 14px; cursor: pointer; text-align: left; color: var(--ar-mut); font: 600 15px/1.2 var(--m-body); background: none; border: 1.5px dashed var(--ar-line2); }
.pr-slot.full { color: var(--ar-fg); border-style: solid; border-color: color-mix(in srgb, var(--pc) 60%, transparent); background: color-mix(in srgb, var(--pc) 12%, transparent); }
.pr-slot .vs-av { width: 36px; height: 36px; }
.pr-slot em { margin-left: auto; font-style: normal; font-size: 14px; color: var(--ar-mut); font-variant-numeric: tabular-nums; }
.pr-res { display: grid; justify-items: center; gap: 12px; min-width: 0; text-align: center; }
.pr-hint { color: var(--ar-mut); font-size: 15px; }
.pr-verdict { font: 700 15px/1.3 var(--m-body); color: var(--ar-gold); }
.pr-sc { font: 800 clamp(40px, 4.4vw, 58px)/1 var(--ar-h, var(--m-display)); font-variant-numeric: tabular-nums; }
.pr-sc .a { color: var(--ca); } .pr-sc .b { color: var(--cb); } .pr-sc i { font-style: normal; color: rgba(255, 255, 255, .3); margin: 0 8px; }
.pr-prob { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 12px; width: 100%; font: 700 16px/1 var(--m-body); font-variant-numeric: tabular-nums; }
.pr-prob .qa { color: var(--ca); } .pr-prob .qb { color: var(--cb); }
.pr-say { margin: 0; font-size: 14px; line-height: 1.45; color: var(--ar-mut); }
.pr-acts { display: flex; flex-wrap: wrap; gap: 10px; }
.pr-b { min-height: 46px; padding: 0 20px; border-radius: 12px; cursor: pointer; font: 700 15px/1.1 var(--m-body); color: var(--ar-fg); background: rgba(255, 255, 255, .04); border: 1px solid var(--ar-line2); }
.pr-b:hover { border-color: var(--ar-cyan); }
.pr-b.go { color: #0A0E14; background: var(--ar-lime); border-color: var(--ar-lime); }
.pr-splits { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.pr-splits:empty { display: none; }
.pr-splits > h3 { grid-column: 1 / -1; }
.pr-split { display: grid; align-content: start; gap: 6px; min-width: 0; padding: 14px; border-radius: 14px; cursor: pointer; text-align: left; color: var(--ar-mut); font: 500 14.5px/1.3 var(--m-body); background: rgba(255, 255, 255, .02); border: 1px solid var(--ar-line); }
.pr-split:hover { border-color: var(--ar-line2); background: rgba(255, 255, 255, .05); }
.pr-split.cur { border-color: var(--ar-cyan); }
.pr-split > span { display: flex; justify-content: space-between; gap: 10px; font-variant-numeric: tabular-nums; }
.pr-split > span.fav { color: var(--ar-fg); font-weight: 700; }
.pr-split em { font-style: normal; font-size: 13px; font-weight: 700; min-height: 1.3em; color: var(--ar-gold); }

@media (max-width: 1000px) {
  .vx-hero { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); grid-template-areas: "sa sb" "mid mid" "pa pb"; gap: 18px 24px; }
  .vx-duo { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .vx-last { grid-column: 1 / -1; }
  .vx-cols { gap: 24px 28px; }
  .vs-pick .vs-av { width: 34px; height: 34px; }
  .pr-court { gap: 20px; }
}
@media (max-width: 760px) {
  .vs-card, .pr-card { padding: 14px; border-radius: 18px; }
  .vx-hero { gap: 14px 10px; grid-template-areas: "sa sb" "mid mid" "pa pa" "pb pb"; }
  /* the name sits on the photo, so both players and the score fit on one phone screen */
  .vs-side, .vs-side.b { position: relative; display: block; }
  .vs-frame { width: 100%; aspect-ratio: 1 / 1.12; max-height: 300px; }
  .vs-who { position: absolute; inset: auto 2px 2px; gap: 3px; padding: 34px 10px 10px; border-radius: 0 0 14px 14px; background: linear-gradient(180deg, transparent, rgba(5, 8, 13, .72) 34px, rgba(5, 8, 13, .92)); }
  .vs-who b { font-size: clamp(16px, 5vw, 22px); }
  .vs-who small, .vs-who span { font-size: 13px; }
  .vs-who span { color: #C3CBD7; }
  /* score on its own line, then the sentence with Swap beside it */
  .vs-mid { grid-template-columns: minmax(0, 1fr) auto; gap: 10px 14px; justify-items: start; align-items: center; text-align: left; }
  .vs-score, .vs-mid .vx-split { grid-column: 1 / -1; justify-self: center; }
  .vs-pick.b small { text-align: left; }
  .vs-pick .vs-av, .pr-pool .vs-av { width: 36px; height: 36px; }
  .vx-cs { gap: 2px; }
  .vx-c { padding: 6px 0; font-size: 12px; }
  .vx-duo, .vx-cols, .vx-help dl { grid-template-columns: minmax(0, 1fr); }
  .vx-duo, .vx { gap: 12px; }
  .vx-fs { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 10px; padding-top: 10px; border-top: 1px solid var(--ar-line); }
  .vx-f { display: flex; flex-direction: column-reverse; justify-content: flex-end; align-items: flex-start; gap: 3px; padding: 0; border: 0; font-size: 13px; line-height: 1.3; }
  .vx-f b { font-size: 18px; }
  .vx-m { grid-template-columns: 54px minmax(0, 1fr) auto; gap: 2px 10px; }
  .vx-r { padding: 10px 0; }
  .vs .vx-pred { margin-top: 34px; }
  .pr-mode { width: 100%; } .pr-mode button { flex: 1; }
  .pr-court { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px 10px; padding: 16px 0; }
  .pr-res { grid-column: 1 / -1; grid-row: 2; }
  .pr-slot { gap: 8px; padding: 6px 8px; font-size: 14.5px; }
  .pr-slot .vs-av { width: 32px; height: 32px; }
  .pr-slot em { display: none; }
  .pr-acts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .pr-b { padding: 0 8px; } .pr-b.go { grid-column: 1 / -1; }
  .pr-splits { grid-template-columns: minmax(0, 1fr); }
  .pr-split em:empty { display: none; }
}
@media (max-width: 350px) {
  /* seven names no longer fit on one line: two rows */
  .vx-cs { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 4px; }
  .vs-frame { aspect-ratio: 1 / 1.3; }
  .vs-who span i { display: none; }
}
@media (prefers-reduced-motion: reduce) { .vs-ph, .vx-split i, .vx-bar i { transition: none; } }
"""

VERSUS_JS = r"""
(() => {
const root = document.getElementById('versus'); const raw = document.getElementById('vs-data');
if (!root || !raw) return;
const D = JSON.parse(raw.textContent); const PLR = D.players;
const $ = (s, el = root) => el.querySelector(s); const $$ = (s, el = root) => [...el.querySelectorAll(s)];
const K = (k) => $(`[data-k="${k}"]`);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const sg = (v, d = 2) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d);
const pct = (v) => Math.round(v * 100) + '%';
const avSrc = (p) => document.querySelector(`img[data-ph-avatar="${CSS.escape(p)}"][src]`)?.src || '';
const av = (p) => `<img class="vs-av" src="${avSrc(p)}" alt="" style="--pc:${PLR[p].col}">`;

/* ---------------- compare ---------------- */
let A = D.order[0], B = D.order[1];
const W = D.weights;
// [label, value, format, ranking measure (its points count towards the overall score), meaning]
const RANK = [
  ['Overall score', (p) => p.ov, (v) => v.toFixed(1), null, 'The official ranking score: the five measures below it added up, out of 100.'],
  ['Win rate', (p) => p.win, pct, 'win_pct'], ['Elo', (p) => p.elo, String, 'elo'], ['Adjusted strength', (p) => p.adj, (v) => sg(v), 'adj'],
  ['Titles', (p) => p.titles, String, 'titles'], ['Recent form', (p) => p.f10, (v) => sg(v), 'form10'],
];
const OTHER = [
  ['Points a match', (p) => p.dpm, (v) => sg(v), null, 'Average winning or losing margin over the whole season.'],
  ['Last 20 matches', (p) => p.r20d, (v) => sg(v), null, 'The same average over the player’s last 20 matches.'],
  ['Finals won', (p) => (p.fw + p.fl ? p.fw / (p.fw + p.fl) : 0), pct, null, 'Share of the finals they played that they won.'],
  ['Under pressure', (p) => p.clutch, (v) => sg(v, 1), null, 'Wins above what was expected, in close games (3 points or fewer) and knockout games.'],
];
const everyone = Object.values(PLR);
// bar length: where the player sits between the lowest and the highest value in the group
const len = (f, v) => { const all = everyone.map(f), lo = Math.min(...all), hi = Math.max(...all); return hi > lo ? Math.max(3, (v - lo) / (hi - lo) * 100) : 100; };
const row = ([lab, f, fmt, ock]) => {
  const a = PLR[A], b = PLR[B], x = f(a), y = f(b);
  const under = (p) => (ock ? `<small>${p.oc[ock].toFixed(1)} pts</small>` : lab === 'Finals won' ? `<small>${p.fw} of ${p.fw + p.fl}</small>` : '');
  const sub = ock ? `<small>up to ${W[ock]} pts</small>` : lab === 'Overall score' ? '<small>out of 100</small>' : '';
  const cell = (s, p, v, win) => `<span class="vx-v ${s}${win ? ' win' : ''}">${fmt(v)}${under(p)}</span>`;
  return `<div class="vx-r">${cell('a', a, x, x > y)}<span class="vx-l">${lab}${sub}</span>${cell('b', b, y, y > x)}`
    + `<div class="vx-bar" aria-hidden="true"><span><i class="a${x >= y ? ' win' : ''}" style="width:${len(f, x).toFixed(1)}%"></i></span><span><i class="b${y >= x ? ' win' : ''}" style="width:${len(f, y).toFixed(1)}%"></i></span></div></div>`;
};
const facts = (...fs) => `<div class="vx-fs">${fs.map(([lab, v]) => `<div class="vx-f"><span>${lab}</span><b>${v}</b></div>`).join('')}</div>`;
// every meeting in order: [day number, A won, was a final]; together: A and B on the same side
const runOf = (tog) => {
  const r = D.runs[`${A}|${B}`], s = (r || D.runs[`${B}|${A}`])[tog ? 1 : 0], turn = !r && !tog;
  return (s.match(/.{3}/g) || []).map((x) => [+x.slice(0, 2), (x[2].toUpperCase() === 'W') !== turn, x[2] !== x[2].toUpperCase()]);
};
function runBox(tog) {
  const m = runOf(tog), a = esc(A), b = esc(B), head = tog ? 'Together: wins minus losses' : `Against each other: ${a}’s wins minus ${b}’s`;
  if (!m.length) return `<div><h4>${head}</h4><p>${tog ? 'They have never been partners.' : 'They have never met.'}</p></div>`;
  let v = 0, lv = 0, best = [0, 0], cur = 0; const pts = [0];
  m.forEach(([, w]) => { v += w ? 1 : -1; pts.push(v); cur = w === lv ? cur + 1 : 1; lv = w; best[w ? 0 : 1] = Math.max(best[w ? 0 : 1], cur); });
  const hi = Math.max(1, ...pts), lo = Math.min(-1, ...pts), y = (x) => (hi - x) / (hi - lo) * 100;
  const fin = m.filter((x) => x[2]), fw = fin.filter((x) => x[1]).length, who = lv ? a : b, top = Math.max(...pts), low = Math.min(...pts);
  const dif = (x) => (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x);
  const say = tog ? `${v > 0 ? `${v} more wins than losses` : v < 0 ? `${-v} more losses than wins` : 'As many wins as losses'}, and ${cur > 1 ? `${lv ? 'won' : 'lost'} the last ${cur}` : `${lv ? 'won' : 'lost'} the last one`}.`
    : `${v ? `${v > 0 ? a : b} leads by ${Math.abs(v)}` : 'All level'}${top > 0 && low < 0 ? `; the lead has been as big as ${top} for ${a} and ${-low} for ${b}` : ''}. ${who} won the last ${cur > 1 ? cur : 'one'}.`;
  const f = tog ? [['Finals', `${fw}–${fin.length - fw}`], ['Longest winning run', best[0]], ['Longest losing run', best[1]]] : [['Finals', `${fw}–${fin.length - fw}`], [`${a}’s longest run`, best[0]], [`${b}’s longest run`, best[1]]];
  return `<div><h4>${head}</h4><p>${say}</p><div class="vx-ch" role="img" aria-label="Running record over ${m.length} matches, now ${dif(v)}"><svg viewBox="0 0 100 100" preserveAspectRatio="none"><line x1="0" x2="100" y1="${y(0)}" y2="${y(0)}"/>`
    + `<polyline style="--c:${tog ? 'var(--ar-gold)' : v >= 0 ? 'var(--ca)' : 'var(--cb)'}" points="${pts.map((x, i) => `${(i / m.length * 100).toFixed(2)},${y(x).toFixed(2)}`).join(' ')}"/></svg></div>`
    + `<div class="vx-ax"><span>${esc(D.days[m[0][0]])}</span><span>${m.length} match${m.length === 1 ? '' : 'es'}</span><span>${esc(D.days[m[m.length - 1][0]])}</span></div><dl>${f.map(([k, x]) => `<div><dt>${k}</dt><dd>${x}</dd></div>`).join('')}</dl></div>`;
}
function draw() {
  const a = PLR[A], b = PLR[B], v = D.vs[`${A}|${B}`];
  root.style.setProperty('--ca', a.col); root.style.setProperty('--cb', b.col);
  $$('.vs-chip').forEach((c) => {
    const [mine, other] = c.dataset.side === 'a' ? [A, B] : [B, A];
    c.setAttribute('aria-pressed', String(c.dataset.p === mine)); c.classList.toggle('other', c.dataset.p === other);
  });
  [['a', A, a], ['b', B, b]].forEach(([s, n, p]) => {
    $$(`.vs-side.${s} .vs-ph`).forEach((i) => i.classList.toggle('on', i.dataset.p === n));
    K(s + '-name').textContent = n; K(s + '-rank').textContent = `Rank ${p.rank}${p.mv > 0 ? ` ▲${p.mv}` : p.mv < 0 ? ` ▼${-p.mv}` : ''}`; K(s + '-rec').innerHTML = `${esc(p.rec)}<i> this season</i>`;
  });
  K('a-w').textContent = v.W; K('b-w').textContent = v.L;
  K('share').style.visibility = v.P ? '' : 'hidden';
  $('.a', K('share')).style.flexGrow = v.W; $('.b', K('share')).style.flexGrow = v.L;
  K('h2h-sub').textContent = !v.P ? 'Never on opposite sides' : v.W === v.L ? `Level after ${v.P} meetings` : `${v.W > v.L ? A : B} won ${pct(Math.max(v.W, v.L) / v.P)} of ${v.P} meetings`;

  const d = v.W - v.expW, nA = esc(A);
  K('against').innerHTML = v.P
    ? `<p class="vx-say">${Math.abs(d) < 1.5 ? `${nA}’s record is about what team strength predicts.` : `${nA} has won ${Math.abs(d).toFixed(1)} ${d > 0 ? 'more' : 'fewer'} matches than team strength predicts.`}</p>`
      + facts([`${nA}’s expected wins`, v.expW.toFixed(1)], [`${nA}’s points a match`, sg(v.dpm)])
    : '<p class="vx-say">These two have never played on opposite sides.</p>';
  K('together').innerHTML = v.tP
    ? `<p class="vx-say">${Math.abs(v.tvs) < 1 ? 'They do about as well together as expected.' : v.tvs > 0 ? 'They do better together than expected.' : 'They do worse together than expected.'}</p>`
      + facts(['Record together', `${v.tW}–${v.tL}`], ['Points a match', sg(v.tdpm)], ['Against expected', sg(v.tvs)])
    : '<p class="vx-say">These two have never been on the same side.</p>';
  // [day, stage, A's pair, B's pair, A's points, B's points]: the winning pair is named first
  K('meets').innerHTML = v.last.slice(-5).reverse().map((m) => {
    const w = m[4] > m[5]; const [win, lose, hi, lo] = w ? [m[2], m[3], m[4], m[5]] : [m[3], m[2], m[5], m[4]];
    return `<div class="vx-m ${w ? 'w' : 'l'}"><span>${esc(m[0])}</span><p><b>${esc(win)}</b>beat ${esc(lose)}${m[1] === 'Final' ? ' in the final' : ''}</p><b>${hi}–${lo}</b></div>`;
  }).join('') || '<p class="vx-say">No meetings yet.</p>';

  K('run').innerHTML = runBox(false) + runBox(true);
  K('rank-rows').innerHTML = RANK.map(row).join(''); K('other-rows').innerHTML = OTHER.map(row).join('');
  const five = RANK.slice(1), la = five.filter((r) => r[1](a) > r[1](b)).length, lb = five.filter((r) => r[1](b) > r[1](a)).length;
  const [ln, lc, on, oc] = la >= lb ? [A, la, B, lb] : [B, lb, A, la];
  K('leads').textContent = la === lb ? `Each leads ${la} of the five ranking measures.` : `${ln} leads ${lc === 5 ? 'all five' : `${lc} of the five`} ranking measures${oc ? `, ${on} leads ${oc}` : ''}.`;
}
K('help').innerHTML = [...RANK, ...OTHER].map(([lab, , , ock, help]) => `<div><dt>${lab}</dt><dd>${esc(ock ? D.help[ock] : help)}</dd></div>`).join('')
  + '<div><dt>Bars</dt><dd>A longer bar is better. A full bar is the best in the group; the shortest is the lowest.</dd></div>';
// a rivalry card anywhere on the site opens this page on its two players
document.addEventListener('click', (e) => {
  const c = e.target.closest('[data-vs]'); if (!c) return;
  [A, B] = c.dataset.vs.split('|'); draw(); window.arenaShow?.('versus');
});
root.addEventListener('click', (e) => {
  const c = e.target.closest('.vs-chip');
  if (c) {
    const p = c.dataset.p, s = c.dataset.side;
    if (p === (s === 'a' ? B : A)) [A, B] = [B, A];   // the other side's player: the two change places
    else if (s === 'a') A = p; else B = p;
    draw(); return;
  }
  if (e.target.closest('.vs-swap')) { [A, B] = [B, A]; draw(); }
});

/* ---------------- predictor ---------------- */
let mode = 'adj';
let S = { a0: null, a1: null, b0: null, b1: null };
if (D.start) { S = { a0: D.start.a[0], a1: D.start.a[1], b0: D.start.b[0], b1: D.start.b[1] }; }
const erf = (x) => { const t = 1 / (1 + .3275911 * Math.abs(x)); const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - .284496736) * t + .254829592) * t * Math.exp(-x * x); return x >= 0 ? y : -y; };
const phi = (z) => .5 * (1 + erf(z / Math.SQRT2));
const val = (p) => PLR[p][mode];
const margin = (ta, tb) => val(ta[0]) + val(ta[1]) - val(tb[0]) - val(tb[1]);
const score = (m) => { const l = Math.min(19, Math.max(0, Math.round(21 - Math.abs(m)))); return m >= 0 ? [21, l] : [l, 21]; };   // a game is won by two or more, so 21–19 is the closest
const verdict = (pa) => { const x = Math.max(pa, 1 - pa); return x < .58 ? 'Coin flip' : x < .7 ? 'Slight favourite' : x < .85 ? 'Clear favourite' : 'Heavy favourite'; };
function teams() { return [[S.a0, S.a1], [S.b0, S.b1]]; }
function splits(four) {
  const [p, q, r, s] = four;
  return [[[p, q], [r, s]], [[p, r], [q, s]], [[p, s], [q, r]]].map(([x, y]) => ({ x, y, m: margin(x, y) }));
}
function drawPr() {
  const used = Object.entries(S).filter(([, p]) => p);
  $$('.pr-chip').forEach((c) => {
    const at = used.find(([, p]) => p === c.dataset.p);
    c.setAttribute('aria-pressed', String(!!at)); c.classList.toggle('in-a', !!at && at[0][0] === 'a'); c.classList.toggle('in-b', !!at && at[0][0] === 'b');
  });
  $$('.pr-slot').forEach((s) => {
    const p = S[s.dataset.slot];
    s.classList.toggle('full', !!p);
    if (p) { s.style.setProperty('--pc', PLR[p].col); s.innerHTML = `${av(p)}<span>${esc(p)}</span><em>${sg(val(p))}</em>`; s.setAttribute('aria-label', `Remove ${p}`); }
    else { s.style.removeProperty('--pc'); s.innerHTML = '<span>Empty</span>'; s.setAttribute('aria-label', 'Empty place: choose a player above'); }
  });
  const res = K('res'), sp = K('splits');
  const left = 4 - used.length;
  K('pr-tip').textContent = left ? `Tap ${left}${left < 4 ? ' more' : ''} player${left === 1 ? '' : 's'}.` : 'Tap a chosen player to take them out.';
  if (left) { res.innerHTML = '<span class="pr-hint">The prediction shows once both teams are full.</span>'; sp.innerHTML = ''; return; }
  const [ta, tb] = teams(); const m = margin(ta, tb); const pa = phi(m / D.sigma); const [sa, sb] = score(m);
  const pA = Math.round(pa * 100);
  res.innerHTML = `<span class="pr-verdict">${verdict(pa)}</span><div class="pr-sc"><span class="a">${sa}</span><i>–</i><span class="b">${sb}</span></div>`
    + `<div class="pr-prob"><span class="qa">${pA}%</span><div class="vx-split" aria-hidden="true"><i class="a" style="flex-grow:${pA}"></i><i class="b" style="flex-grow:${100 - pA}"></i></div><span class="qb">${100 - pA}%</span></div>`
    + `<p class="pr-say">${Math.abs(m) < .05 ? 'The two teams are level.' : `${esc((m > 0 ? ta : tb).join(' + '))} expected to win by ${Math.abs(m).toFixed(1)} points`}</p>`;
  const all = splits([S.a0, S.a1, S.b0, S.b1]); const best = Math.min(...all.map((o) => Math.abs(o.m))) + .05;   // ties within 0.05 a game count as equally balanced
  const key = (t) => t.slice().sort().join('+');
  const cur = key(ta);
  sp.innerHTML = '<h3>All three ways to split these four</h3>' + all.map((o) => {
    const isCur = key(o.x) === cur || key(o.y) === cur; const p1 = Math.round(phi(o.m / D.sigma) * 100);
    const line = (t, p) => `<span${p > 50 ? ' class="fav"' : ''}><span>${esc(t.join(' + '))}</span><span>${p}%</span></span>`;
    return `<button type="button" class="pr-split${isCur ? ' cur' : ''}" aria-pressed="${isCur}" data-x="${esc(o.x.join('|'))}" data-y="${esc(o.y.join('|'))}">${line(o.x, p1)}${line(o.y, 100 - p1)}`
      + `<em>${[Math.abs(o.m) <= best ? 'Most balanced' : '', isCur ? 'Shown above' : ''].filter(Boolean).join(' · ')}</em></button>`;
  }).join('');
}
root.addEventListener('click', (e) => {
  const c = e.target.closest('.pr-chip');
  if (c) {
    const p = c.dataset.p; const at = Object.keys(S).find((k) => S[k] === p);
    if (at) S[at] = null; else { const k = ['a0', 'a1', 'b0', 'b1'].find((k) => !S[k]); if (k) S[k] = p; }
    drawPr(); return;
  }
  const s = e.target.closest('.pr-slot'); if (s) { S[s.dataset.slot] = null; drawPr(); return; }
  const md = e.target.closest('.pr-mode button');
  if (md) { mode = md.dataset.mode; $$('.pr-mode button').forEach((b) => b.setAttribute('aria-pressed', String(b === md))); drawPr(); return; }
  const sp = e.target.closest('.pr-split');
  if (sp) { const x = sp.dataset.x.split('|'), y = sp.dataset.y.split('|'); S = { a0: x[0], a1: x[1], b0: y[0], b1: y[1] }; drawPr(); return; }
  const act = e.target.closest('[data-act]'); if (!act) return;
  if (act.dataset.act === 'clear') S = { a0: null, a1: null, b0: null, b1: null };
  if (act.dataset.act === 'random') { const pool = D.order.slice().sort(() => Math.random() - .5).slice(0, 4); S = { a0: pool[0], a1: pool[1], b0: pool[2], b1: pool[3] }; }
  if (act.dataset.act === 'balance') {
    const four = Object.values(S).filter(Boolean);
    if (four.length < 4) { for (const p of D.order) { if (four.length >= 4) break; if (!four.includes(p)) four.push(p); } }
    const b = splits(four).sort((u, v) => Math.abs(u.m) - Math.abs(v.m))[0];
    S = { a0: b.x[0], a1: b.x[1], b0: b.y[0], b1: b.y[1] };
  }
  drawPr();
});

const go = () => { draw(); drawPr(); };
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
// avatars are filled by the photo script; redraw once they have sources
addEventListener('bx-photos', () => drawPr());
})();
"""
