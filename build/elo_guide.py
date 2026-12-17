"""Elo explained, on the home page after the player cards (user, 2026-12-17: nobody understood how Elo is worked out,
and players should know what moves it next session).

Everything here is the season's own Elo (analysis.run_elo), replayed from tables.json in match order: start 1500, a team's
rating is the average of its two players, win chance = 1 / (1 + 10^(-gap/400)), and after each match both winners gain and
both losers lose  32 x margin factor x (result - win chance), margin factor = ln(margin + 1) / ln 6 (a 5-point win = x1).
The replay must land on the published ratings to the hundredth, or the build stops. Nothing here changes the Elo itself.

"Next session" numbers are worked out with the same formula for a typical match: the player with a partner rated at the
average of the rest of the group, against a pair rated at that same average. They are what the formula gives, not forecasts.
"""
import json, math, os
from html import escape
from cards import TIERS, tier_i, emblem, tier_style

K, START = 32, 1500


def _chance(gap):
    return 1 / (1 + 10 ** (-gap / 400))


def _factor(margin):
    return math.log(margin + 1) / math.log(6)


def _change(team, opp, won, margin):
    """Elo each player of `team` gains (+) or loses (-)."""
    return K * _factor(margin) * ((1.0 if won else 0.0) - _chance(team - opp))


def _replay(T):
    """Every player's rating after the last match, and the last match with the ratings just before it."""
    P = [x['player'] for x in T['players']]
    R = {p: float(START) for p in P}
    last = None
    for m in T['matches']:
        a, b = m['team_a'].split(' + '), m['team_b'].split(' + ')
        before = {p: R[p] for p in a + b}
        ra, rb = (R[a[0]] + R[a[1]]) / 2, (R[b[0]] + R[b[1]]) / 2
        d = _change(ra, rb, m['score_a'] > m['score_b'], abs(m['score_a'] - m['score_b']))
        for p in a:
            R[p] += d
        for p in b:
            R[p] -= d
        last = (m, before, a, b, d)
    return R, last


def _n(x):
    return f'{round(x):,}'


def _s(x):
    v = round(x)
    return f'+{v}' if v > 0 else f'−{-v}' if v < 0 else '0'


def elo_html(T, P, slug, col, model_elo=None):
    R, (m, before, a, b, d) = _replay(T)
    if model_elo is None:
        model_elo = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'model.json'), encoding='utf-8'))['elo']
    if model_elo:
        bad = [p for p in P if abs(R[p] - model_elo[p]) > .01]
        assert not bad, f'elo_guide: the replay does not match the published Elo for {bad}'
    E = {x['player']: x for x in T['estimates']}
    assert all(round(R[p]) == E[p]['elo'] for p in P), 'elo_guide: replayed Elo differs from the site'
    day = m['day']

    # ---- the worked example: the latest match of the season (the final of the latest day)
    win_a = m['score_a'] > m['score_b']
    W, L = (a, b) if win_a else (b, a)
    ws, ls = max(m['score_a'], m['score_b']), min(m['score_a'], m['score_b'])
    tw, tl = sum(before[p] for p in W) / 2, sum(before[p] for p in L) / 2
    ch = _chance(tw - tl); gain = abs(d); mg = ws - ls
    stage = 'final' if m.get('stage') == 'Final' else (m.get('label') or 'match').lower()
    ex = (f'<div class="eg-ex"><p class="eg-k">Worked example · the {escape(day)} {escape(stage)}</p>'
          f'<ol>'
          f'<li><b>Team ratings.</b> {escape(W[0])} {_n(before[W[0]])} and {escape(W[1])} {_n(before[W[1]])} make <b>{_n(tw)}</b>; '
          f'{escape(L[0])} {_n(before[L[0]])} and {escape(L[1])} {_n(before[L[1]])} make <b>{_n(tl)}</b>.</li>'
          f'<li><b>Win chance.</b> A gap of {_n(abs(tw - tl))} gives {escape(" + ".join(W))} {"an" if round(ch * 100) in (8, 11, 18) or 80 <= round(ch * 100) <= 89 else "a"} <b>{ch:.0%}</b> chance.</li>'
          f'<li><b>Margin.</b> {ws}–{ls} is a {mg}-point win: margin factor <b>×{_factor(mg):.2f}</b>.</li>'
          f'<li><b>Change.</b> 32 × {_factor(mg):.2f} × (1 − {ch:.2f}) = <b>{_s(gain)}</b> each for {escape(W[0])} and {escape(W[1])}; '
          f'<b>{_s(-gain)}</b> each for {escape(L[0])} and {escape(L[1])}.</li></ol>'
          f'<p class="eg-mut">{"The favourites won, so they gained less than an upset would have given." if ch > .5 else "The underdogs won, so they gained more than the favourites would have." if ch < .5 else "An even match, so the full half of 32 × margin factor changed hands."}</p></div>')

    # ---- what each player can expect from a typical match next session
    order = sorted(P, key=lambda p: -R[p])
    cards = []
    for p in order:
        rest = [q for q in P if q != p]
        avg = sum(R[q] for q in rest) / len(rest)
        team = (R[p] + avg) / 2
        c = _chance(team - avg)
        w5, l5, l2, w10 = _change(team, avg, True, 5), _change(team, avg, False, 5), _change(team, avg, False, 2), _change(team, avg, True, 10)
        top2 = sorted(rest, key=lambda q: -R[q])[:2]
        strong = sum(R[q] for q in top2) / 2
        wbig = _change(team, strong, True, 5)
        i = tier_i(R[p])
        name = TIERS[i][0]
        if i + 1 < len(TIERS):
            need = TIERS[i + 1][1] - R[p]
            k = max(1, math.ceil(need / w5))
            goal = (f'<p class="eg-goal"><b>{_n(need)}</b> to {TIERS[i + 1][0]} · about <b>{k}</b> win{"" if k == 1 else "s"} by 5 with no losses</p>')
        else:
            spare = R[p] - TIERS[i][1]
            k = max(1, math.ceil(spare / -l5))
            goal = f'<p class="eg-goal">Top tier · <b>{_n(spare)}</b> above the {TIERS[i][0]} line, about <b>{k}</b> losses by 5 from dropping</p>'
        if c >= .65:
            tip = (f'Expected to win most matches, so a loss costs more than a win adds ({_s(l5)} against {_s(w5)}). '
                   f'Keep losses close: a 2-point loss costs {_s(l2)}.')
        elif c <= .35:
            tip = (f'Every win counts big ({_s(w5)}), and a 2-point loss costs only {_s(l2)}. '
                   f'Beating the strongest pair, {escape(top2[0])} + {escape(top2[1])}, adds {_s(wbig)}.')
        else:
            tip = (f'Wins and losses count about the same ({_s(w5)} / {_s(l5)}). '
                   f'Winning by 10 instead of 5 adds {_s(w10)}; beating {escape(top2[0])} + {escape(top2[1])} adds {_s(wbig)}.')
        cards.append(
            f'<article class="eg-p" style="--pc:{col(p)};{tier_style(i)}">'
            f'<header><img data-ph-avatar="{escape(p)}" alt=""><span><b>{escape(p)}</b><small>{emblem(i)}{name} · {_n(R[p])} Elo</small></span></header>'
            f'<dl><div><dt>Win chance</dt><dd>{c:.0%}</dd></div><div class="up"><dt>Win by 5</dt><dd>{_s(w5)}</dd></div>'
            f'<div class="dn"><dt>Lose by 5</dt><dd>{_s(l5)}</dd></div><div class="dn soft"><dt>Lose by 2</dt><dd>{_s(l2)}</dd></div></dl>'
            f'{goal}<p class="eg-tip">{tip}</p></article>')

    gaps = ''.join(f'<li><b>{g}</b><span>{_chance(g):.0%}</span></li>' for g in (0, 100, 200, 300, 400))
    facs = ''.join(f'<li><b>{x} pt{"" if x == 1 else "s"}</b><span>×{_factor(x):.2f}</span></li>' for x in (1, 2, 5, 10, 15, 21))
    tiers = ' · '.join(f'{t[0]} {t[1]:,}+' if t[1] else f'{t[0]} below {TIERS[1][1]:,}' for t in TIERS)
    return (
        f'<section class="ar-block eg" id="elo"><div class="ar-head"><p class="ar-eyebrow">Elo explained · through {escape(day)}</p><h2 class="ar-h">How Elo works</h2></div>'
        f'<p class="ar-story">Elo is a rating that moves after every match: win and it goes up, lose and it goes down. '
        f'How much depends on how strong the two teams were and how big the win was. Here is the whole calculation, then what it means for each player next session.</p>'
        f'<div class="eg-steps">'
        f'<div class="eg-st"><i>1</i><h3>Everyone starts at 1,500</h3><p>What the two winners gain, the two losers lose, so the group still averages 1,500.</p></div>'
        f'<div class="eg-st"><i>2</i><h3>Team rating = average</h3><p>A team’s rating is the average of its two players’ Elo. Both partners then move by the same amount.</p></div>'
        f'<div class="eg-st"><i>3</i><h3>Win chance from the gap</h3><p>The higher-rated team is expected to win more often. Gap between team ratings → its win chance:</p><ul class="eg-tb">{gaps}</ul></div>'
        f'<div class="eg-st"><i>4</i><h3>The change</h3><p class="eg-f">32 × margin factor × (result − win chance)</p>'
        f'<p>Result is 1 for a win and 0 for a loss. Bigger wins count a little more:</p><ul class="eg-tb">{facs}</ul></div>'
        f'</div>{ex}'
        f'<div class="eg-rules"><h3>What raises your Elo</h3><ul>'
        f'<li><b>Win.</b> Every win adds and every loss takes away; nothing else counts.</li>'
        f'<li><b>Beat stronger pairs.</b> The less likely the win, the more it is worth. Losing to a weaker pair costs the most.</li>'
        f'<li><b>Margin helps, a little.</b> A 10-point win is worth ×{_factor(10):.2f} of a 5-point win, a 2-point one ×{_factor(2):.2f}. Close losses cost less too.</li>'
        f'<li><b>Your partner changes the stakes.</b> With a strong partner the team is expected to win, so a win adds less and a loss costs more. With a weaker partner it is the other way round.</li>'
        f'</ul></div>'
        f'<h3 class="eg-h3">Next session, player by player</h3>'
        f'<p class="ar-note eg-lede">For a typical match: a partner and two opponents all rated at the average of the rest of the group today. '
        f'Real changes depend on who you are drawn with and against.</p>'
        f'<div class="eg-ps">{"".join(cards)}</div>'
        f'<p class="ar-note">Tiers: {tiers}. Worked out from the same Elo as the player cards; it only moves when new matches are played.</p></section>')


ELO_CSS = r"""
/* ================= Elo explained ================= */
.eg-steps { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.eg-st { position: relative; padding: 18px 16px 16px; border-radius: 16px; background: linear-gradient(160deg, rgba(0, 217, 255, .07), rgba(255, 255, 255, .02)); border: 1px solid rgba(255, 255, 255, .08); }
.eg-st i { position: absolute; top: 14px; right: 14px; display: grid; place-items: center; width: 28px; height: 28px; border-radius: 9px; font: 800 14px/1 var(--ar-h, sans-serif); font-style: normal; color: #0a0f00; background: var(--ar-lime); }
.eg-st h3 { margin: 0 40px 8px 0; font-size: 15px; letter-spacing: .04em; color: var(--ar-fg); }
.eg-st p { margin: 0 0 8px; font-size: 13.5px; line-height: 1.55; color: #C9D1DD; }
.eg-f { padding: 8px 10px; border-radius: 10px; background: rgba(198, 255, 0, .08); border: 1px solid rgba(198, 255, 0, .25); font-weight: 700; color: var(--ar-lime) !important; }
.eg-tb { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(62px, 1fr)); gap: 6px; }
.eg-tb li { display: grid; gap: 2px; padding: 6px 8px; border-radius: 9px; background: rgba(255, 255, 255, .04); text-align: center; }
.eg-tb b { font-size: 12px; color: var(--ar-mut); font-weight: 600; }
.eg-tb span { font-size: 14px; font-weight: 800; color: var(--ar-cyan); font-variant-numeric: tabular-nums; }
.eg-ex, .eg-rules { padding: 18px 20px; border-radius: 16px; background: rgba(255, 255, 255, .03); border: 1px solid rgba(255, 255, 255, .08); }
.eg-k { margin: 0 0 10px; font-size: 11.5px; font-weight: 700; letter-spacing: .2em; text-transform: uppercase; color: var(--ar-cyan); }
.eg-ex ol { margin: 0; padding-left: 20px; display: grid; gap: 6px; font-size: 14px; line-height: 1.55; color: #C9D1DD; }
.eg-ex b, .eg-rules b { color: var(--ar-fg); }
.eg-mut { margin: 10px 0 0; font-size: 13px; color: var(--ar-mut); }
.eg-rules h3, .eg-h3 { margin: 0 0 10px; font-size: 17px; letter-spacing: .05em; color: var(--ar-fg); }
.eg-h3 { margin: 6px 0 0; }
.eg-rules ul { margin: 0; padding-left: 18px; display: grid; gap: 6px; font-size: 14px; line-height: 1.55; color: #C9D1DD; }
.eg-lede { margin-top: -12px; }
.eg-ps { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 14px; }
.eg-p { display: grid; gap: 10px; align-content: start; padding: 16px; border-radius: 16px; background: linear-gradient(170deg, color-mix(in srgb, var(--pc) 14%, transparent), rgba(255, 255, 255, .02) 60%); border: 1px solid color-mix(in srgb, var(--pc) 35%, transparent); }
.eg-p header { display: flex; align-items: center; gap: 10px; }
.eg-p header img { width: 42px; height: 42px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc); flex: none; }
.eg-p header b { display: block; font-size: 16px; color: var(--ar-fg); }
.eg-p header small { display: inline-flex; align-items: center; gap: 4px; font-size: 12.5px; color: var(--tc); }
.eg-p header .tr-em { width: 16px; height: 16px; }
.eg-p dl { margin: 0; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
.eg-p dl div { padding: 7px 4px; border-radius: 10px; background: rgba(255, 255, 255, .04); text-align: center; }
.eg-p dt { font-size: 10.5px; color: var(--ar-mut); line-height: 1.2; }
.eg-p dd { margin: 3px 0 0; font-size: 16px; font-weight: 800; color: var(--ar-fg); font-variant-numeric: tabular-nums; }
.eg-p .up dd { color: var(--ar-lime); }
.eg-p .dn dd { color: #FF6B81; }
.eg-p .dn.soft dd { color: #FFB020; }
.eg-goal, .eg-tip { margin: 0; font-size: 13px; line-height: 1.5; color: #C9D1DD; }
.eg-goal b { color: var(--tc); }
.eg-tip { color: var(--ar-mut); }
@media (max-width: 1100px) { .eg-steps { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .eg-steps { grid-template-columns: 1fr; } .eg-ex, .eg-rules { padding: 14px; } .eg-p dl { gap: 4px; } .eg-p dd { font-size: 15px; } }
"""
