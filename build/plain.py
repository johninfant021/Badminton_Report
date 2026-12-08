<<<<<<< HEAD
"""Plain-words guide to the numbers on the site ("What the numbers mean").

Every term the site uses (overall score, adjusted strength, Elo, recent form, expected, likely range,
day-to-day change, ratings 1-5, points difference) explained for casual players, each with a live
example from the current tables so the guide never goes stale.
"""
from html import escape

MINUS = '−'


def _sg(x, d=2):
    return f'{x:+.{d}f}'.replace('-', MINUS)


def glossary_html(T, P, col):
    E = {x['player']: x for x in T['estimates']}
    PL = {x['player']: x for x in T['players']}
    top = max(P, key=lambda p: E[p]['adj'])
    low = min(P, key=lambda p: E[p]['adj'])
    etop = max(P, key=lambda p: E[p]['elo'])
    ftop = max(P, key=lambda p: E[p]['form10'])
    steady = min(P, key=lambda p: E[p]['daily_sd'])
    wild = max(P, key=lambda p: E[p]['daily_sd'])
    dtop = max(P, key=lambda p: PL[p]['dpm'])
    b = lambda p: f'<b style="color:{col(p)}">{escape(p)}</b>'
    items = [
        ('Overall score', 'The one number behind the leaderboard',
         'A score out of 100 that mixes five things: win % (30%), Elo (30%), adjusted strength (20%), titles (10%) and recent form (10%). '
         'In each one the best player in the group gets 100 and the lowest gets 0, then the five are added up with those weights.',
         f'{b(P[0] if E[P[0]]["overall_rank"] == 1 else min(P, key=lambda p: E[p]["overall_rank"]))} leads with '
         f'{max(E[p]["overall"] for p in P):.1f}.'),
        ('Adjusted strength', 'How good a player really is',
         'Teams are drawn to be fair, so a strong player often gets a weaker partner. This number allows for that: it is how many points a game '
         'a player adds to their side compared with an average player, whoever they were drawn with and against. 0 is average; plus is better, minus is below.',
         f'{b(top)} is {_sg(E[top]["adj"])}: a side with {escape(top)} scores about {E[top]["adj"]:.1f} points a game more than with an average player. '
         f'{b(low)} is {_sg(E[low]["adj"])}.'),
        ('Elo rating', 'Goes up when you win',
         'Everyone started at 1500. Win and your rating goes up, lose and it goes down. Beating a stronger pair earns more than beating a weaker one, '
         'and a big win earns a little extra. Both partners move by the same amount.',
         f'{b(etop)} is highest at {E[etop]["elo"]:,}.'),
        ('Recent form', 'How the last 10 matches went',
         'Only the latest 10 matches: how many points a match better (plus) or worse (minus) a player did than their partner and opponents suggested.',
         f'{b(ftop)} is in the best form: {_sg(E[ftop]["form10"])} a match.'),
        ('Expected and predicted', 'What should have happened',
         'From how strong all four players on court are, the site works out who should win and by how much. “Above expected” means a player '
         'won more than that; “below expected” means fewer. It shows who beats the odds, not just who had the strongest partners.',
         'Close matches and knockouts are the most common places to beat the odds.'),
        ('Likely range', 'How sure we are',
         'Every number comes from a limited number of matches, so it could be a bit higher or lower. The range shows where the true value most likely is. '
         'When two players’ ranges overlap, the order between them could still change; when they don’t, the gap is real, not luck.',
         f'{b(top)}’s adjusted strength is most likely between {_sg(E[top]["adj_lo"])} and {_sg(E[top]["adj_hi"])}.'),
        ('Day-to-day change', 'Steady or up and down',
         'How much a player’s level moves from one match day to the next. A small number means a steady player with few bad days; a big number means '
         'great days and poor days.',
         f'{b(steady)} is the steadiest (±{E[steady]["daily_sd"]:.2f} points a game); {b(wild)} swings the most (±{E[wild]["daily_sd"]:.2f}).'),
        ('Points difference', 'Points won minus points lost',
         'Add up every point a player’s side won and take away every point it lost. Shown per match (“+2.5 a match”) so players who played more are not favoured.',
         f'{b(dtop)} has the best: {_sg(PL[dtop]["dpm"])} a match.'),
        ('Player ratings (1–5)', 'Used to draw fair teams',
         'Before each match day the workbook gives every player a rating from 1 to 5 (5 is strongest) from their recent results, and pairs strong with weak '
         'so that teams are even.',
         'It is a quick whole-number guide; adjusted strength is the finer measure.'),
    ]
    cards = ''.join(f'<div class="gl-c"><h4>{escape(t)}</h4><p class="gl-s">{escape(s)}</p><p>{escape(d)}</p><p class="gl-x">{x}</p></div>'
                    for t, s, d, x in items)
    return (f'<details class="ar-gl" id="numbers-guide"><summary><span class="gl-i">?</span><span><b>What the numbers mean</b>'
            f'<small>Adjusted strength, Elo, recent form and the rest, in plain words</small></span><span class="gl-t">Open guide</span></summary>'
            f'<div class="gl-g">{cards}</div></details>')


GL_CSS = r"""
.ar-gl { margin: 18px 0 4px; border-radius: 18px; border: 1px solid var(--ar-line2); background: rgba(0, 217, 255, .04); }
.ar-gl summary { display: flex; align-items: center; gap: 12px; padding: 14px 16px; cursor: pointer; list-style: none; }
.ar-gl summary::-webkit-details-marker { display: none; }
.ar-gl summary > span:nth-child(2) { display: flex; flex-direction: column; gap: 2px; flex: 1; min-width: 0; }
.ar-gl summary b { font: 800 14px/1.2 var(--ar-h); letter-spacing: .08em; text-transform: uppercase; color: var(--ar-fg); }
.ar-gl summary small { font-size: 12.5px; color: var(--ar-mut); }
.gl-i { flex: none; display: grid; place-items: center; width: 30px; height: 30px; border-radius: 50%; font-weight: 800; color: #080B12; background: var(--ar-cyan); }
.gl-t { flex: none; font-size: 12px; font-weight: 700; color: var(--ar-cyan); }
.ar-gl[open] .gl-t { font-size: 0; }
.ar-gl[open] .gl-t::after { content: 'Close'; font-size: 12px; }
.gl-g { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; padding: 0 16px 16px; }
.gl-c { padding: 14px; border-radius: 14px; border: 1px solid var(--ar-line); background: var(--ar-card2); }
.gl-c h4 { margin: 0; font: 800 14px/1.25 var(--ar-h); color: var(--ar-fg); }
.gl-c p { margin: 6px 0 0; font-size: 13px; line-height: 1.5; color: var(--ar-mut); }
.gl-c .gl-s { margin-top: 2px; font-size: 11px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-cyan); }
.gl-c .gl-x { padding-top: 8px; border-top: 1px solid var(--ar-line); color: var(--ar-fg); }
.bx-plain { margin: 0 0 18px; padding: 12px 16px; max-width: 80ch; border-radius: 12px; border-left: 3px solid var(--ar-cyan); background: rgba(0, 217, 255, .05); font-size: 14px; line-height: 1.6; color: var(--ar-mut); }
.bx-plain b { color: var(--ar-fg); }
@media (max-width: 1000px) { .gl-g { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .gl-g { grid-template-columns: 1fr; padding: 0 12px 12px; } .ar-gl summary { padding: 12px; } .gl-t { display: none; } }
"""
=======
"""Plain-words guide to the numbers on the site ("What the numbers mean").

Every term the site uses (overall score, adjusted strength, Elo, recent form, expected, likely range,
day-to-day change, ratings 1-5, points difference) explained for casual players, each with a live
example from the current tables so the guide never goes stale.
"""
from html import escape

MINUS = '−'


def _sg(x, d=2):
    return f'{x:+.{d}f}'.replace('-', MINUS)


def glossary_html(T, P, col):
    E = {x['player']: x for x in T['estimates']}
    PL = {x['player']: x for x in T['players']}
    top = max(P, key=lambda p: E[p]['adj'])
    low = min(P, key=lambda p: E[p]['adj'])
    etop = max(P, key=lambda p: E[p]['elo'])
    ftop = max(P, key=lambda p: E[p]['form10'])
    steady = min(P, key=lambda p: E[p]['daily_sd'])
    wild = max(P, key=lambda p: E[p]['daily_sd'])
    dtop = max(P, key=lambda p: PL[p]['dpm'])
    b = lambda p: f'<b style="color:{col(p)}">{escape(p)}</b>'
    items = [
        ('Overall score', 'The one number behind the leaderboard',
         'A score out of 100 that mixes five things: win % (30%), Elo (30%), adjusted strength (20%), titles (10%) and recent form (10%). '
         'In each one the best player in the group gets 100 and the lowest gets 0, then the five are added up with those weights.',
         f'{b(P[0] if E[P[0]]["overall_rank"] == 1 else min(P, key=lambda p: E[p]["overall_rank"]))} leads with '
         f'{max(E[p]["overall"] for p in P):.1f}.'),
        ('Adjusted strength', 'How good a player really is',
         'Teams are drawn to be fair, so a strong player often gets a weaker partner. This number allows for that: it is how many points a game '
         'a player adds to their side compared with an average player, whoever they were drawn with and against. 0 is average; plus is better, minus is below.',
         f'{b(top)} is {_sg(E[top]["adj"])}: a side with {escape(top)} scores about {E[top]["adj"]:.1f} points a game more than with an average player. '
         f'{b(low)} is {_sg(E[low]["adj"])}.'),
        ('Elo rating', 'Goes up when you win',
         'Everyone started at 1500. Win and your rating goes up, lose and it goes down. Beating a stronger pair earns more than beating a weaker one, '
         'and a big win earns a little extra. Both partners move by the same amount.',
         f'{b(etop)} is highest at {E[etop]["elo"]:,}.'),
        ('Recent form', 'How the last 10 matches went',
         'Only the latest 10 matches: how many points a match better (plus) or worse (minus) a player did than their partner and opponents suggested.',
         f'{b(ftop)} is in the best form: {_sg(E[ftop]["form10"])} a match.'),
        ('Expected and predicted', 'What should have happened',
         'From how strong all four players on court are, the site works out who should win and by how much. “Above expected” means a player '
         'won more than that; “below expected” means fewer. It shows who beats the odds, not just who had the strongest partners.',
         'Close matches and knockouts are the most common places to beat the odds.'),
        ('Likely range', 'How sure we are',
         'Every number comes from a limited number of matches, so it could be a bit higher or lower. The range shows where the true value most likely is. '
         'When two players’ ranges overlap, the order between them could still change; when they don’t, the gap is real, not luck.',
         f'{b(top)}’s adjusted strength is most likely between {_sg(E[top]["adj_lo"])} and {_sg(E[top]["adj_hi"])}.'),
        ('Day-to-day change', 'Steady or up and down',
         'How much a player’s level moves from one match day to the next. A small number means a steady player with few bad days; a big number means '
         'great days and poor days.',
         f'{b(steady)} is the steadiest (±{E[steady]["daily_sd"]:.2f} points a game); {b(wild)} swings the most (±{E[wild]["daily_sd"]:.2f}).'),
        ('Points difference', 'Points won minus points lost',
         'Add up every point a player’s side won and take away every point it lost. Shown per match (“+2.5 a match”) so players who played more are not favoured.',
         f'{b(dtop)} has the best: {_sg(PL[dtop]["dpm"])} a match.'),
        ('Player ratings (1–5)', 'Used to draw fair teams',
         'Before each match day the workbook gives every player a rating from 1 to 5 (5 is strongest) from their recent results, and pairs strong with weak '
         'so that teams are even.',
         'It is a quick whole-number guide; adjusted strength is the finer measure.'),
    ]
    cards = ''.join(f'<div class="gl-c"><h4>{escape(t)}</h4><p class="gl-s">{escape(s)}</p><p>{escape(d)}</p><p class="gl-x">{x}</p></div>'
                    for t, s, d, x in items)
    return (f'<details class="ar-gl" id="numbers-guide"><summary><span class="gl-i">?</span><span><b>What the numbers mean</b>'
            f'<small>Adjusted strength, Elo, recent form and the rest, in plain words</small></span><span class="gl-t">Open guide</span></summary>'
            f'<div class="gl-g">{cards}</div></details>')


GL_CSS = r"""
.ar-gl { margin: 18px 0 4px; border-radius: 18px; border: 1px solid var(--ar-line2); background: rgba(0, 217, 255, .04); }
.ar-gl summary { display: flex; align-items: center; gap: 12px; padding: 14px 16px; cursor: pointer; list-style: none; }
.ar-gl summary::-webkit-details-marker { display: none; }
.ar-gl summary > span:nth-child(2) { display: flex; flex-direction: column; gap: 2px; flex: 1; min-width: 0; }
.ar-gl summary b { font: 800 14px/1.2 var(--ar-h); letter-spacing: .08em; text-transform: uppercase; color: var(--ar-fg); }
.ar-gl summary small { font-size: 12.5px; color: var(--ar-mut); }
.gl-i { flex: none; display: grid; place-items: center; width: 30px; height: 30px; border-radius: 50%; font-weight: 800; color: #080B12; background: var(--ar-cyan); }
.gl-t { flex: none; font-size: 12px; font-weight: 700; color: var(--ar-cyan); }
.ar-gl[open] .gl-t { font-size: 0; }
.ar-gl[open] .gl-t::after { content: 'Close'; font-size: 12px; }
.gl-g { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; padding: 0 16px 16px; }
.gl-c { padding: 14px; border-radius: 14px; border: 1px solid var(--ar-line); background: var(--ar-card2); }
.gl-c h4 { margin: 0; font: 800 14px/1.25 var(--ar-h); color: var(--ar-fg); }
.gl-c p { margin: 6px 0 0; font-size: 13px; line-height: 1.5; color: var(--ar-mut); }
.gl-c .gl-s { margin-top: 2px; font-size: 11px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-cyan); }
.gl-c .gl-x { padding-top: 8px; border-top: 1px solid var(--ar-line); color: var(--ar-fg); }
.bx-plain { margin: 0 0 18px; padding: 12px 16px; max-width: 80ch; border-radius: 12px; border-left: 3px solid var(--ar-cyan); background: rgba(0, 217, 255, .05); font-size: 14px; line-height: 1.6; color: var(--ar-mut); }
.bx-plain b { color: var(--ar-fg); }
@media (max-width: 1000px) { .gl-g { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .gl-g { grid-template-columns: 1fr; padding: 0 12px 12px; } .ar-gl summary { padding: 12px; } .gl-t { display: none; } }
"""
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
