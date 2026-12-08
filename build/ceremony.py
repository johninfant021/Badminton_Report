<<<<<<< HEAD
"""Season awards ceremony: its own "Awards" page in the Arena nav.

Every award is worked out from tables.json (the processed match records) on each rebuild. Nothing is assigned by hand,
no existing calculation is changed: the awards only read measures the site already computes (adjusted strength, Elo,
daily adjusted scores, knockout records, pair records) plus plain counts from the match list.

Rules shared by every award:
- Eligibility: a minimum amount of play (stated on each card), so a short lucky run cannot win.
- Order: the award's measure, then the stated tie-breaks. Players still level after every tie-break share the award.
- Runner-up and third come from the same order; the gap shown is winner minus runner-up on the award's measure.
- If nobody is eligible the card says the award is not given, rather than picking someone.

Run `python -P ceremony.py` for the validation report (every award's full order, eligibility and tie-breaks).
"""
import os
import sys
from collections import Counter
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import season_data as SD  # noqa: E402
import streaks as SK  # noqa: E402
MINUS = '−'
MIN_SHARE = 0.5          # must have played at least half as much as the most active player (matches or days)
KO_MIN = 20              # knockout matches before a player can be Best Finisher
PAIR_MIN = SD.PARTNER_MIN  # matches together before a pair counts (same rule as the History page)
RECENT_DAYS, RECENT_MIN = 5, 3   # Rising Star: must have played 3 of the last 5 match days
SLUMP_DAYS = 3           # Comeback: a slump is the worst run of 3 played days in a row...
SLUMP_BELOW = 2.0        # ...at least 2 points a game below the player's own season level...
AFTER_MIN = 5            # ...followed by at least 5 more played days


def _sg(x, d=2):
    return f'{x:+.{d}f}'.replace('-', MINUS)


def _f(x, d=2):
    return f'{x:.{d}f}'.replace('-', MINUS)


def _pct(x, d=1):
    return f'{x * 100:.{d}f}%'


def _order(rows, keys):
    """rows: dicts with 'who'; keys: [(field, higher_is_better)]. Sorted, with standard competition places (1, 1, 3)."""
    kf = lambda r: tuple(r[f] if hi else -r[f] for f, hi in keys)
    rows = sorted(rows, key=kf, reverse=True)
    for i, r in enumerate(rows):
        r['place'] = rows[i - 1]['place'] if i and kf(r) == kf(rows[i - 1]) else i + 1
    return rows


def compute(T, P):
    PL = {x['player']: x for x in T['players']}
    E = {x['player']: x for x in T['estimates']}
    M = SD.matches(T)
    D = SD.days(T)
    played = {p: [r for r in T['daily'] if r['player'] == p and r['played']] for p in P}
    for p in P:
        played[p].sort(key=lambda r: r['day_index'])
    min_matches = MIN_SHARE * max(PL[p]['P'] for p in P)
    min_days = MIN_SHARE * max(len(played[p]) for p in P)
    H = SK.day_honours(T, P)
    A = []

    def award(key, title, icon, measure, unit, rule, rows, keys, metric, gapfmt, why, stats, eligible_note):
        el = [r for r in rows if r['ok']]
        out = _order(el, keys)
        win = [r for r in out if r['place'] == 1]
        rest = [r for r in out if r['place'] > 1]
        ru = rest[0] if rest else None
        A.append(dict(key=key, title=title, icon=icon, measure=measure, unit=unit, rule=rule, eligible=eligible_note,
                      order=out, excluded=[r for r in rows if not r['ok']], winners=win, runner=ru,
                      third=next((r for r in rest if r['place'] > (ru['place'] if ru else 0)), None) if ru else None,
                      gap=(gapfmt(abs(win[0][metric] - ru[metric])) if win and ru else None),
                      why=why(win, ru) if win else '', stats=stats(win[0]) if win else [], metric=metric, keys=keys))

    # 1. Player of the season: highest adjusted strength
    rows = [dict(who=[p], ok=PL[p]['P'] >= min_matches, adj=E[p]['adj'], lo=E[p]['adj_lo'], hi=E[p]['adj_hi'], elo=E[p]['elo'],
                 P=PL[p]['P'], rec=PL[p]['record'], win=PL[p]['win_pct'], titles=PL[p]['titles']) for p in P]

    def why_pots(w, ru):
        a = w[0]
        s = (f'{_names(a["who"])} is the strongest player in the league: their side gains {_sg(a["adj"])} points a game on an average player, '
             f'after allowing for who they played with and against. That is {_f(a["adj"] - ru["adj"])} more than {_names(ru["who"])} ({_sg(ru["adj"])}).')
        s += (' The gap is too big to be luck of the draw.' if a['lo'] > ru['hi']
              else ' The two are close enough that the order could still change.')
        return s
    award('pots', 'Player of the Season', 'crown', 'Adjusted strength', 'points a game', 'Highest adjusted strength over the whole season: '
          'the points a game a player adds to their side, after allowing for the partners and opponents they were drawn with. Tie-break: Elo rating.', rows, [('adj', True), ('elo', True)], 'adj', lambda v: f'{_f(v)} points a game',
          why_pots, lambda a: [('Adjusted', _sg(a['adj'])), ('Record', a['rec']), ('Win %', _pct(a['win'])), ('Elo', f'{a["elo"]:,}'), ('Titles', a['titles'])],
          f'{min_matches:.0f}+ matches')

    # 2. Most valuable player: most daily MVP awards
    rows = [dict(who=[p], ok=len(played[p]) >= min_days, mvp=len(H[p]['mvp']), days=len(played[p]), rate=len(H[p]['mvp']) / max(1, len(played[p])),
                 adj=E[p]['adj'], best=max(H[p]['mvp'], key=lambda t: t[1]) if H[p]['mvp'] else None) for p in P]

    def why_mvp(w, ru):
        a = w[0]
        return (f'{_names(a["who"])} was the best player on court on {a["mvp"]} of {a["days"]} match days ({_pct(a["rate"], 0)}), '
                f'{a["mvp"] - ru["mvp"]} more days than {_names(ru["who"])} ({ru["mvp"]} of {ru["days"]}). The day\u2019s best is judged after allowing for partners and opponents, so a lucky draw does not win it.'
                + (f' Best single day: {_sg(a["best"][1])} points a game on {a["best"][0]}.' if a['best'] else ''))
    award('mvp', 'Most Valuable Player', 'star', 'Daily MVP awards', 'MVP days', 'Most days as the best player on court (the MVP on the '
          'Final streaks board: the best adjusted score of the day). Tie-break: share of days as MVP, then adjusted strength.', rows, [('mvp', True), ('rate', True), ('adj', True)], 'mvp',
          lambda v: f'{v:.0f} MVP day{"s" if v != 1 else ""}', why_mvp,
          lambda a: [('MVP days', a['mvp']), ('Days played', a['days']), ('MVP rate', _pct(a['rate'], 0))], f'{min_days:.0f}+ match days')

    # 3. Best attacker: points scored per match
    rows = [dict(who=[p], ok=PL[p]['P'] >= min_matches, ppm=PL[p]['PF'] / PL[p]['P'], PF=PL[p]['PF'], P=PL[p]['P'],
                 share=PL[p]['PF'] / (PL[p]['PF'] + PL[p]['PA'])) for p in P]

    def why_att(w, ru):
        a = w[0]
        return (f'{_names(a["who"])}’s side scored {_f(a["ppm"])} points a match with them on court ({a["PF"]:,} in {a["P"]} matches, '
                f'{_pct(a["share"])} of all points played), {_f(a["ppm"] - ru["ppm"])} a match more than {_names(ru["who"])} ({_f(ru["ppm"])}). '
                f'Doubles scores are not split between partners, so this is the side’s total while the player was on court.')
    award('attack', 'Best Attacker', 'bolt', 'Points scored per match', 'points a match', 'Most points scored per match by the player’s side '
          'over the season. Tie-break: total points.', rows, [('ppm', True), ('PF', True)], 'ppm', lambda v: f'{_f(v)} points a match', why_att,
          lambda a: [('Per match', _f(a['ppm'])), ('Points', f'{a["PF"]:,}'), ('Share won', _pct(a['share']))], f'{min_matches:.0f}+ matches')

    # 4. Most consistent: lowest day-to-day spread of the daily adjusted score
    rows = [dict(who=[p], ok=len(played[p]) >= min_days, sd=E[p]['daily_sd'], wsd=E[p]['weekly_sd'], days=len(played[p]), adj=E[p]['adj']) for p in P]

    def why_con(w, ru):
        a = w[0]
        tie = ' Level on the daily figure; the steadier week-to-week figure decides it.' if a['sd'] == ru['sd'] else ''
        return (f'{_names(a["who"])} is the steadiest player: their level moves by only about {_f(a["sd"])} points a game from one match day to the next '
                f'({a["days"]} days), against {_f(ru["sd"])} for {_names(ru["who"])}. Week to week it moves by just {_f(a["wsd"])}. A smaller number means fewer bad days.{tie}')
    award('steady', 'Most Consistent Player', 'shield', 'Day-to-day spread', 'points', 'Smallest change in the daily adjusted score from one match day to the next '
          '(the standard deviation; partners and opponents allowed for). Tie-break: the same measure week to week.', rows, [('sd', False), ('wsd', False)], 'sd', lambda v: f'{_f(v)} points steadier',
          why_con, lambda a: [('Daily spread', _f(a['sd'])), ('Weekly spread', _f(a['wsd'])), ('Days', a['days'])], f'{min_days:.0f}+ match days')

    # 5. Best finisher: knockout win rate
    rows = [dict(who=[p], ok=PL[p]['ko_P'] >= KO_MIN, ko=PL[p]['ko_pct'], koP=PL[p]['ko_P'], korec=PL[p]['ko_record'], fin=PL[p]['fin_pct'],
                 finrec=PL[p]['fin_record'], kodpm=PL[p]['ko_dpm'], titles=PL[p]['titles']) for p in P]

    def why_fin(w, ru):
        a = w[0]
        return (f'{_names(a["who"])} won {_pct(a["ko"])} of knockout matches ({a["korec"]} in eliminators and finals), '
                f'{_f((a["ko"] - ru["ko"]) * 100, 1)} points ahead of {_names(ru["who"])} ({_pct(ru["ko"])}, {ru["korec"]}). '
                f'In finals alone: {a["finrec"]}, {a["titles"]} titles.')
    award('finish', 'Best Finisher', 'target', 'Knockout win rate', '', f'Highest win rate in eliminators and finals. Tie-break: finals win rate, '
          f'then knockout points difference per match.', rows, [('ko', True), ('fin', True), ('kodpm', True)], 'ko', lambda v: f'{v * 100:.1f} points of win rate',
          why_fin, lambda a: [('Knockouts', a['korec']), ('Win rate', _pct(a['ko'])), ('Finals', a['finrec'])], f'{KO_MIN}+ knockout matches')

    # 6. Best partnership: strongest pair, judged on the bottom of its 95% range so few matches cannot flatter it
    qual = Counter(); qualw = Counter(); fins = Counter(); finw = Counter()
    for m in M:
        for side, won in ((m['A'], m['sa'] > m['sb']), (m['B'], m['sb'] > m['sa'])):
            k = ' + '.join(sorted(side, key=P.index))
            if m['stage'] == 'Qualifier':
                qual[k] += 1; qualw[k] += won
            if m['stage'] == 'Final':
                fins[k] += 1; finw[k] += won
    rows = []
    for r in T['pairs']:
        k = ' + '.join(sorted((r['a'], r['b']), key=P.index))
        rows.append(dict(who=sorted((r['a'], r['b']), key=P.index), ok=r['P'] >= PAIR_MIN, lo=r['ci_lo'], win=r['win_pct'], dpm=r['dpm'], P=r['P'],
                         rec=r['record'], q=f'{qualw[k]}–{qual[k] - qualw[k]}', f=f'{finw[k]}–{fins[k] - finw[k]}', titles=finw[k]))

    def why_pair(w, ru):
        a = w[0]
        return (f'{_names(a["who"])} are {a["rec"]} together ({_pct(a["win"], 0)}, {_sg(a["dpm"])} points a match; qualifier rounds {a["q"]}, '
                f'finals {a["f"]}). Even on a cautious estimate that allows for the number of matches, the pair wins {_pct(a["lo"], 0)} of the time, against {_pct(ru["lo"], 0)} for '
                f'{_names(ru["who"])} ({ru["rec"]}).')
    award('pair', 'Best Partnership', 'hand', 'Pair win rate, low end of its 95% range', '', f'Pairs with {PAIR_MIN}+ matches together, ranked on '
          f'the low end of the win-rate range so a short perfect run does not beat a long strong one by default. Tie-break: win rate, then points '
          f'difference per match.', rows, [('lo', True), ('win', True), ('dpm', True)], 'lo', lambda v: f'{v * 100:.1f} points of win rate (low end)',
          why_pair, lambda a: [('Together', a['rec']), ('Per match', _sg(a['dpm'])), ('Titles together', a['titles'])], f'{PAIR_MIN}+ matches together')

    # 7. Rising star: recent (recency-weighted) adjusted strength against the season figure
    last = set(D[-RECENT_DAYS:])
    rows = [dict(who=[p], ok=sum(r['day'] in last for r in played[p]) >= RECENT_MIN, rise=E[p]['recent_adj'] - E[p]['adj'], rec=E[p]['recent_adj'],
                 adj=E[p]['adj'], r20=PL[p]['recent_dpm'] - PL[p]['dpm'], rrec=PL[p]['recent_record'],
                 recent_days=sum(r['day'] in last for r in played[p]), half=(E[p]['recent_hi'] - E[p]['recent_lo']) / 2) for p in P]

    def why_rise(w, ru):
        a = w[0]
        return (f'{_names(a["who"])} is playing {_f(a["rise"])} points a game above their season level: {_sg(a["rec"])} lately (recent days count most) '
                f'against {_sg(a["adj"])} for the whole season, the biggest rise in the league; '
                f'{_names(ru["who"])} is next at {_sg(ru["rise"])}. Last 20 matches: {a["rrec"]}.'
                + (f' Recent form rests on fewer matches (it could be about {_f(a["half"])} either way), so it is a good sign rather than a sure thing.'
                   if a['rise'] < a['half'] else ''))
    award('rise', 'Rising Star', 'up', 'Recent v season adjusted strength', 'points a game', f'Biggest rise of the recency-weighted adjusted '
          f'strength over the season figure. Tie-break: last-20 points difference against the season. Must have played {RECENT_MIN} of the last '
          f'{RECENT_DAYS} match days.', rows, [('rise', True), ('r20', True)], 'rise', lambda v: f'{_f(v)} points a game', why_rise,
          lambda a: [('Recent', _sg(a['rec'])), ('Season', _sg(a['adj'])), ('Rise', _sg(a['rise']))], f'{RECENT_MIN} of the last {RECENT_DAYS} days')

    # 8. Comeback player: recovery after the worst run of days
    rows = []
    for p in P:
        d = played[p]
        best = None
        for i in range(len(d) - SLUMP_DAYS - AFTER_MIN + 1):
            s = sum(r['adj'] for r in d[i:i + SLUMP_DAYS]) / SLUMP_DAYS
            if best is None or s < best[0]:
                best = (s, i)
        if best is None:
            rows.append(dict(who=[p], ok=False, why_out='not enough days played', back=0, since=0, slump=0))
            continue
        s, i = best
        after = d[i + SLUMP_DAYS:]
        since = sum(r['adj'] for r in after) / len(after)
        deep = E[p]['adj'] - s
        rows.append(dict(who=[p], ok=deep >= SLUMP_BELOW, why_out=None if deep >= SLUMP_BELOW else f'worst run only {_f(deep)} below season level',
                         slump=s, since=since, back=since - s, start=d[i]['day'], end=d[i + SLUMP_DAYS - 1]['day'], after=len(after), season=E[p]['adj'],
                         deep=deep))

    def why_back(w, ru):
        a = w[0]
        return (f'{_names(a["who"])}’s worst run was {_sg(a["slump"])} a game over {a["start"]} – {a["end"]}, '
                f'{_f(a["deep"])} below their season level. In the {a["after"]} days since they have averaged {_sg(a["since"])}, a recovery of '
                f'{_f(a["back"])} points a game, against {_f(ru["back"])} for {_names(ru["who"])}.')
    award('back', 'Comeback Player', 'fire', 'Recovery after the worst run', 'points a game', f'Worst run of {SLUMP_DAYS} played days in a row '
          f'(daily adjusted score), at least {_f(SLUMP_BELOW, 0)} points a game below the player’s season level, then the average over every day '
          f'played since ({AFTER_MIN}+ days). The award goes to the biggest climb. Tie-break: level since the slump.', rows,
          [('back', True), ('since', True)], 'back', lambda v: f'{_f(v)} points a game', why_back,
          lambda a: [('Slump', _sg(a['slump'])), ('Since', _sg(a['since'])), ('Climb', _sg(a['back']))],
          f'a slump {_f(SLUMP_BELOW, 0)}+ below form, {AFTER_MIN}+ days after')
    return A


def _names(ps):
    return ' + '.join(ps)


# ================================================================== drawing
_I = {
    'crown': '<path d="m2 18 2-11 5 5 3-7 3 7 5-5 2 11z"/><path d="M4 21h16"/>',
    'star': '<path d="m12 2 3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>',
    'bolt': '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    'shield': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    'target': '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    'hand': '<path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.2L21 4"/><path d="m21 3 1 11h-2"/><path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3"/><path d="M3 4h8"/>',
    'up': '<path d="m22 7-8.5 8.5-5-5L2 17"/><path d="M16 7h6v6"/>',
    'fire': '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    'trophy': '<path d="M8 21h8"/><path d="M12 17v4"/><path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3"/><path d="M7 5H4v2a3 3 0 0 0 3 3"/>',
    'info': '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    'medal': '<circle cx="12" cy="15" r="6"/><path d="M8.5 9.5 6 2h4l2 5"/><path d="M15.5 9.5 18 2h-4l-2 5"/>',
    'swords': '<path d="m14.5 17.5 6-6V4h-7.5l-6 6"/><path d="m13 19 6-6"/><path d="M16 16l4 4"/><path d="M9.5 17.5 3.5 11.5V4H11l6 6"/><path d="m11 19-6-6"/><path d="m8 16-4 4"/>',
}


def ic(n, cls='aw-ic'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{_I[n]}</svg>')


def _val(a, r):
    """The award's measure for one row, formatted for the podium list."""
    k, v = a['metric'], r[a['metric']]
    return {'adj': _sg(v), 'mvp': f'{v} MVP', 'ppm': _f(v), 'sd': _f(v), 'ko': _pct(v), 'lo': _pct(v, 0), 'rise': _sg(v), 'back': _sg(v)}[k]


def _place_row(a, r, medal, col, slug):
    p = r['who'][0]
    avs = ''.join(f'<img class="aw-av sm" data-ph-avatar="{escape(q)}" alt="" style="--pc:{col(q)}">' for q in r['who'])
    return (f'<li class="aw-pl {medal}"><span class="aw-medal">{r["place"]}</span><span class="aw-avs">{avs}</span>'
            f'<span class="aw-pl-n">{escape(_names(r["who"]))}</span><b>{_val(a, r)}</b></li>')


def _nick(p, bios):
    n = bios.get(p, {}).get('nickname', '')
    return f'<span class="aw-nick">“{escape(n)}”</span>' if n else ''


def _card(a, col, slug, bios, hero=False):
    if not a['winners']:
        return (f'<article class="aw-card aw-none"><div class="aw-top">{ic(a["icon"], "aw-tro")}<h3>{a["title"]}</h3></div>'
                f'<p class="aw-why">Not awarded: no player meets the minimum ({escape(a["eligible"])}), so there is no reliable winner.</p></article>')
    w = a['winners']
    shared = len(w) > 1
    who = [p for r in w for p in r['who']]
    p0 = who[0]
    stats = ''.join(f'<span><small>{escape(str(k))}</small><b>{escape(str(v))}</b></span>' for k, v in a['stats'])
    ph = ''.join(f'<span class="aw-ph"><img data-ph-portrait="{escape(q)}" alt="" style="--pc:{col(q)}"></span>' for q in who)
    names = ''.join(f'<button type="button" class="aw-name" data-goto-player="{slug[q]}">{escape(q)}{_nick(q, bios)}</button>' for q in who)
    podium = [r for r in a['order'] if r['place'] > 1][:2]
    plist = ''.join(_place_row(a, r, 'silver' if r['place'] == podium[0]['place'] else 'bronze', col, slug) for r in podium)
    gap = (f'<p class="aw-gap">{ic("trophy")}<span>Margin over {escape(_names(a["runner"]["who"]))}: <b>{escape(a["gap"])}</b></span></p>'
           if a['runner'] and not shared else '')
    sh = f'<p class="aw-shared">Shared award: level on every tie-break.</p>' if shared else ''
    cls = 'aw-hero' if hero else 'aw-card'
    return (f'<article class="{cls}{" pair" if a["key"] == "pair" else ""}" style="--pc:{col(p0)}">'
            f'<div class="aw-top">{ic(a["icon"], "aw-tro")}<div><p class="aw-kind">{escape(a["measure"])}</p><h3>{a["title"]}</h3></div></div>'
            f'<div class="aw-win"><div class="aw-phs">{ph}</div><div class="aw-who">{names}{sh}<div class="aw-stats">{stats}</div></div></div>'
            f'<p class="aw-why">{escape(a["why"])}</p>{gap}'
            + (f'<ol class="aw-pod" aria-label="Next places">{plist}</ol>' if plist else '')
            + f'<details class="aw-rule"><summary>{ic("info")}How it is decided</summary><p>{escape(a["rule"])} Eligibility: {escape(a["eligible"])}.'
            + (f' Not eligible: {escape(", ".join(_names(r["who"]) for r in a["excluded"]))}.' if a['excluded'] and a['key'] != 'pair' else '')
            + '</p></details></article>')


# ================================================================== one award for every player
def _ordinal(n):
    return f'{n}{"th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")}'


def every_player(T, P, A=None):
    """One season award for each player, from whole-season measures the site already computes.

    Measures are listed in a fixed priority order. Going through the places (all firsts, then all seconds, ...) and, within a
    place, the priority order, each measure is given to the player in that place if neither the measure nor the player has an
    award yet. So every player gets exactly one award, each award goes to one player, and where the leader of a table already
    holds another award the next player in that table takes it (the card says so).
    """
    A = A or compute(T, P)
    by = {a['key']: a for a in A}
    PL = {x['player']: x for x in T['players']}
    E = {x['player']: x for x in T['estimates']}
    PR = {x['player']: x for x in T['pressure']}
    BD = {x['key']: x for x in T['bands']}
    min_matches = MIN_SHARE * max(PL[p]['P'] for p in P)

    def from_award(k, fmt):
        a = by[k]
        return [(r['who'][0], r[a['metric']], r['place']) for r in a['order'] if len(r['who']) == 1], fmt

    def table(get, fmt, higher=True, tie=None, positive=False):
        # positive: an 'above expectation' or 'improvement' award needs a value above zero to be an achievement at all
        rows = [dict(who=[p], v=get(p), t=(tie(p) if tie else 0)) for p in P if PL[p]['P'] >= min_matches and (not positive or round(get(p), 1) > 0)]
        out = _order(rows, [('v', higher), ('t', True)])
        return [(r['who'][0], r['v'], r['place']) for r in out], fmt

    M = [  # key, title, icon, what it measures, (order, value format)
        ('pots', 'Player of the Season', 'crown', 'highest adjusted strength', from_award('pots', lambda v: f'{_sg(v)} a game')),
        ('mvp', 'Most Valuable Player', 'star', 'most days as the day’s best player', from_award('mvp', lambda v: f'{v} MVP days')),
        ('finish', 'Best Finisher', 'target', 'best knockout win rate', from_award('finish', _pct)),
        ('steady', 'Mr Consistent', 'shield', 'smallest change from day to day', from_award('steady', lambda v: f'±{_f(v)} a day')),
        ('attack', 'Best Attacker', 'bolt', 'most points scored per match', from_award('attack', lambda v: f'{_f(v)} a match')),
        ('rise', 'Rising Star', 'up', 'biggest rise of recent form over the season level', from_award('rise', lambda v: f'{_sg(v)} a game')),
        ('back', 'Comeback Player', 'fire', 'biggest climb after the worst run of days', from_award('back', lambda v: f'{_sg(v)} a game')),
        ('improved', 'Most Improved', 'up', 'biggest rise from the first half of the season to the second',
         table(lambda p: E[p]['change'], lambda v: f'{_sg(v)} a game', tie=lambda p: E[p]['trend21'], positive=True)),
        ('bigmatch', 'Big-Match Player', 'trophy', 'most knockout wins above what the pairings predicted',
         table(lambda p: PR[p]['ko_vs'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: PL[p]['ko_pct'], positive=True)),
        ('clutch', 'Clutch Player', 'target', 'most close-match wins (3 points or fewer) above expectation',
         table(lambda p: PR[p]['c3_vs'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: PR[p]['c3_pct'], positive=True)),
        ('over', 'Overachiever', 'star', 'most wins above what partners and opponents predicted',
         table(lambda p: E[p]['wins_vs_exp'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: PL[p]['win_pct'], positive=True)),
        ('reliable', 'Mr Reliable', 'shield', 'most wins above expectation against lower-rated pairs',
         table(lambda p: BD[p + '|weak']['vs_exp'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: BD[p + '|weak']['win_pct'], positive=True)),
        ('giant', 'Giant Killer', 'swords', 'most wins above expectation against strong pairs',
         table(lambda p: BD[p + '|strong']['vs_exp'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: BD[p + '|strong']['win_pct'], positive=True)),
        ('work', 'Workhorse', 'shield', 'most matches played', table(lambda p: PL[p]['P'], lambda v: f'{v} matches', tie=lambda p: PL[p]['W'])),
        ('wins', 'Win Machine', 'trophy', 'most matches won', table(lambda p: PL[p]['W'], lambda v: f'{v} wins', tie=lambda p: PL[p]['win_pct'])),
    ]
    got, used, out = {}, set(), {}
    places = sorted({pl for *_, (rows, _f2) in M for _p, _v, pl in rows})
    for place in places:
        for key, title, icon, what, (rows, fmt) in M:
            if key in used:
                continue
            for p, v, pl in rows:
                if pl == place and p not in got:
                    got[p] = key; used.add(key)
                    ahead = [(q, w) for q, w, ql in rows if ql < pl]
                    after = next(((q, w) for q, w, ql in rows if ql > pl), None)
                    if pl == 1:
                        how = (f'Best in the league for {what}: {fmt(v)}' + (f', ahead of {after[0]} ({fmt(after[1])}).' if after else '.'))
                    else:
                        how = (f'{_ordinal(pl)} in the league for {what}: {fmt(v)}. '
                               + f'{_names([q for q, _ in ahead])} {"is" if len(ahead) == 1 else "are"} ahead ({", ".join(fmt(w) for _, w in ahead)}) '
                               + f'but already {"holds" if len(ahead) == 1 else "hold"} another award, so this one passes to {p}.')
                    out[p] = dict(player=p, key=key, title=title, icon=icon, what=what, value=fmt(v), place=pl, why=how,
                                  ahead=[(q, fmt(w)) for q, w in ahead], after=(after[0], fmt(after[1])) if after else None)
                    break
    return [out[p] for p in P if p in out]


def _every_html(EV, col, slug, bios):
    cards = ''.join(
        f'<button type="button" class="aw-ep{" first" if e["place"] == 1 else ""}" data-goto-player="{slug[e["player"]]}" style="--pc:{col(e["player"])}">'
        f'<span class="aw-ep-ph"><img data-ph-portrait="{escape(e["player"])}" alt=""></span>'
        f'<span class="aw-ep-tx"><span class="aw-ep-t">{ic(e["icon"], "aw-ep-ic")}{escape(e["title"])}</span>'
        f'<b class="aw-ep-n">{escape(e["player"])}</b>{_nick(e["player"], bios)}'
        f'<span class="aw-ep-v"><b>{escape(e["value"])}</b><small>{"1st in the league" if e["place"] == 1 else _ordinal(e["place"]) + " in the league"}</small></span>'
        f'<span class="aw-ep-w">{escape(e["why"])}</span></span></button>'
        for e in EV)
    return (f'<div class="aw-every"><div class="aw-sum-h">{ic("medal")}<h3>One award for every player</h3></div>'
            '<p class="aw-every-p">Each player’s best showing of the whole season. Every player gets one award and no award is given twice: '
            'awards go out place by place (every table’s leader first, then the runners-up), in the order listed under “How it is decided”, '
            'and when a table’s leader already holds an award the next player in that table takes it.</p>'
            f'<div class="aw-ep-grid">{cards}</div></div>')


# Award names and lines for the page: (name on the card, tagline, what the player did, in plain words).
# The measure behind each award is in every_player(); these only say it the way a trophy would.
STORY = {
    'pots': ('Player of the Season', 'The final boss', 'The strongest player in the league, after allowing for who they played with and against.'),
    'mvp': ('Day Dominator', 'Owns the day', 'Best player on court on more match days than anyone.'),
    'finish': ('Knockout King', 'Closes it out', 'The best win rate in the league once the knockout starts.'),
    'steady': ('Mr Consistent', 'Same level, every day', 'Varies least from one match day to the next.'),
    'attack': ('Point Machine', 'Points on demand', 'The side scores more points a match with this player on court than with anyone else.'),
    'rise': ('Rising Star', 'Hottest form right now', 'Recent form is further above the season level than anyone else’s.'),
    'back': ('Comeback King', 'Back from the brink', 'The biggest climb after the worst run of days of the season.'),
    'improved': ('Most Improved', 'Levelled up', 'The biggest step up from the first half of the season to the second.'),
    'bigmatch': ('Big-Match Player', 'Lives for the knockout', 'Wins more knockout matches than their teams were expected to: most dangerous when it matters.'),
    'clutch': ('Ice Cold', 'Wins the tight ones', 'Wins more of the close ones (3 points or fewer) than expected.'),
    'over': ('Overachiever', 'Beats the odds', 'Wins more often than their partners and opponents would suggest.'),
    'reliable': ('Mr Reliable', 'Never drops the easy ones', 'Wins the matches that should be won, against lower-rated pairs, more often than anyone.'),
    'giant': ('Giant Killer', 'Topples the favourites', 'Beats the strongest pairs more often than anyone expected.'),
    'work': ('Workhorse', 'Always on court', 'More matches played than anyone.'),
    'wins': ('Win Machine', 'Racks up the wins', 'More matches won than anyone.'),
}


def _aw_card(e, k, n, PL, E, col, slug, bios, hero=False):
    p = e['player']
    name, tag, line = STORY.get(e['key'], (e['title'], '', e['why']))
    x, est = PL[p], E[p]
    if e['place'] == 1:
        nxt = (f'Next best: <b>{escape(e["after"][0])}</b> ({escape(e["after"][1])})' if e['after'] else 'Nobody else qualifies.')
    else:
        led = _names([q for q, _ in e['ahead']])
        nxt = (f'<b>{escape(led)}</b> {"led" if len(e["ahead"]) == 1 else "were ahead in"} this table ({escape(", ".join(w for _, w in e["ahead"]))}) '
               f'but already {"has" if len(e["ahead"]) == 1 else "have"} an award, so it goes to {escape(p)}, '
               f'{_ordinal(e["place"])} in the league.')
    chips = [('Record', x['record']), ('Win %', _pct(x['win_pct'], 0)), ('Titles', x['titles']), ('Adjusted', _sg(est['adj']))]
    chip = ''.join(f'<span><small>{escape(str(a))}</small><b>{escape(str(b))}</b></span>' for a, b in chips)
    return (f'<article class="a7{" a7-hero" if hero else ""}" style="--pc:{col(p)}" data-tilt>'
            f'<div class="a7-in">'
            f'<div class="a7-ph"><img data-ph-portrait="{escape(p)}" alt=""><i class="a7-sheen"></i>'
            f'<span class="a7-no">{k}<small>/{n}</small></span></div>'
            f'<div class="a7-tx">'
            f'<p class="a7-kick">{ic(e["icon"], "a7-ic")}<span>{escape(tag)}</span></p>'
            f'<h3 class="a7-t">{escape(name)}</h3>'
            f'<button type="button" class="a7-n" data-goto-player="{slug[p]}">{escape(p)}</button>{_nick(p, bios)}'
            f'<p class="a7-v"><b>{escape(e["value"])}</b><small>{escape(e["what"])}</small></p>'
            f'<p class="a7-w">{escape(line)}</p>'
            f'<p class="a7-nx">{nxt}</p>'
            f'<div class="a7-st">{chip}</div>'
            f'</div></div></article>')


# The headline awards: the outright best on each measure, whoever it is (one player may win several).
# key: (what it is for, how the value reads, colour)
MAJOR = [
    ('pots', 'Highest adjusted strength', lambda v: f'{_sg(v)} a game', '#FFD23F'),
    ('mvp', 'Most daily MVP awards', lambda v: f'{v} MVP days', '#C6FF00'),
    ('attack', 'Highest points contribution', lambda v: f'{_f(v)} a match', '#FF6B4A'),
    ('steady', 'Lowest performance variation', lambda v: f'±{_f(v)} points a day', '#7EB6FF'),
    ('finish', 'Best knockout performance', lambda v: _pct(v), '#FF4D9A'),
    ('pair', 'Strongest qualifying pair', lambda v: f'{_pct(v, 0)} low-end win rate', '#B57BFF'),
]


def _major_html(A, col, slug):
    """Six trophy tiles: each award to whoever is best on its measure this season, worked out again on every rebuild."""
    by = {a['key']: a for a in A}
    tiles = []
    for k, crit, fmt, hue in MAJOR:
        a = by.get(k)
        if not a or not a['winners']:
            continue
        w = a['winners']
        who = [p for r in w for p in r['who']]
        who = list(dict.fromkeys(who))
        names = ' + '.join(who) if k == 'pair' else _names(who)
        av = ''.join(f'<img class="mj-av" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">' for p in who[:3])
        val = fmt(w[0][a['metric']])
        if k == 'pair':
            val = f'{w[0]["rec"]} together'
        ru = a['runner']
        nxt = (f'Next: <b>{escape(" + ".join(ru["who"]) if k == "pair" else _names(ru["who"]))}</b> ({escape(ru["rec"] + " together" if k == "pair" else fmt(ru[a["metric"]]))})' if ru else 'Nobody else qualifies')
        chips = ''.join(f'<span><small>{escape(str(x))}</small><b>{escape(str(y))}</b></span>' for x, y in a['stats'][:3])
        tiles.append(f'<button type="button" class="mj" data-goto-player="{slug[who[0]]}" style="--mc:{hue}">'
                     f'<span class="mj-top"><span class="mj-ic">{ic(a["icon"], "mj-i")}</span><span class="mj-t">{escape(a["title"])}</span></span>'
                     f'<span class="mj-c">{escape(crit)}</span>'
                     f'<span class="mj-w"><span class="mj-avs">{av}</span><span class="mj-n">{escape(names)}</span></span>'
                     f'<span class="mj-v">{escape(val)}</span>'
                     f'<span class="mj-st">{chips}</span>'
                     f'<span class="mj-why">{escape(a["why"])}</span>'
                     f'<span class="mj-nx">{nxt}{" · lead " + escape(a["gap"]) if a["gap"] and ru else ""}</span></button>')
    return (f'<div class="mj-wrap"><div class="aw-sum-h">{ic("trophy")}<h3>Major awards</h3><span class="a7-roll-k">best on each measure</span></div>'
            '<p class="aw-lede">Each award goes to whoever is best on its measure this season, so one player can win several. '
            'They are worked out again from the matches on every rebuild, so a winner changes as soon as someone else does better.</p>'
            f'<div class="mj-grid">{"".join(tiles)}</div></div>')


def awards_html(T, P, slug, col):
    """The season awards, as the Awards section of the Arena overview (#awards): one award for every player."""
    A = compute(T, P)
    EV = every_player(T, P, A)
    bios = SD.bios(P)
    PL = {x['player']: x for x in T['players']}
    E = {x['player']: x for x in T['estimates']}
    D = SD.days(T)
    # Player of the Season first, then the rest in the order the awards are handed out
    keys = list(STORY)
    EV = sorted(EV, key=lambda e: (e['key'] != 'pots', keys.index(e['key']) if e['key'] in keys else 99))
    n = len(EV)
    cards = ''.join(_aw_card(e, i + 1, n, PL, E, col, slug, bios, hero=(i == 0)) for i, e in enumerate(EV))
    roll = ''.join(
        f'<button type="button" class="a7-r" data-goto-player="{slug[e["player"]]}" style="--pc:{col(e["player"])}">'
        f'<img class="aw-av" data-ph-avatar="{escape(e["player"])}" alt=""><span><b>{escape(e["player"])}</b>'
        f'<em>{escape(STORY.get(e["key"], (e["title"],))[0])}</em></span></button>' for e in EV)
    order = ''.join(f'<li><b>{escape(STORY[k][0])}</b> — {escape(STORY[k][2])}</li>' for k in keys if k in STORY)
    return ('<section class="ar-block aw" id="awards"><div class="ar-head"><p class="ar-eyebrow">Achievements unlocked</p>'
            '<h2 class="ar-h">Season awards</h2></div>'
            + _major_html(A, col, slug) +
            f'<div class="aw-sum-h aw-every-h">{ic("medal")}<h3>One award for every player</h3><span class="a7-roll-k">{n} players · {n} awards</span></div>'
            f'<p class="aw-lede">Every player takes home one award for the thing they did best this season, up to {escape(SD.day_name(D[-1]))}. '
            'No player wins two here and no award is given twice.</p>'
            f'<div class="a7-grid">{cards}</div>'
            f'<div class="a7-roll"><div class="aw-sum-h">{ic("medal")}<h3>Award roll</h3><span class="a7-roll-k">{n} players · {n} awards</span></div>'
            f'<div class="a7-rolls">{roll}</div>'
            f'<details class="aw-rule"><summary>{ic("info")}How the awards are decided</summary>'
            '<p>Every award is a whole-season measure of performance, and each player needs a minimum amount of play to be eligible. The awards are handed out in the order below: '
            'first to every table’s leader, then to the runners-up, and so on. Each player can win only one award and each award goes to only one player, '
            'so when a table’s leader already holds an award, the next player in that table takes it (the card says so).</p>'
            f'<ol class="a7-order">{order}</ol></details></div>'
            '</section>')


AW_CSS = r"""
/* ================= season awards ceremony ================= */
.aw { --aw-gold: #f5c542; --aw-silver: #c9d3e0; --aw-bronze: #d08a4e; }
/* on the Arena overview: the season awards are the #awards section */
.ar-block.aw .aw-lede { margin: -4px 0 20px; max-width: 72ch; font-size: 13px; line-height: 1.55; color: var(--ar-mut); }
.ar-block.aw .a7-roll { margin-top: 18px; }
/* major awards: six trophy tiles, the outright best on each measure */
.mj-wrap { margin-bottom: 30px; }
.mj-wrap > .aw-sum-h, .aw-every-h { margin-bottom: 8px; }
.mj-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.mj { position: relative; display: grid; align-content: start; gap: 8px; min-width: 0; margin: 0; padding: 16px 16px 14px; text-align: left; cursor: pointer;
  font: inherit; color: var(--ar-fg); border-radius: 18px; border: 1px solid color-mix(in srgb, var(--mc) 35%, var(--ar-line));
  background: radial-gradient(120% 80% at 100% 0%, color-mix(in srgb, var(--mc) 14%, transparent), transparent 60%), linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .9));
  transition: transform .25s, border-color .25s, box-shadow .25s; }
.mj::before { content: ""; position: absolute; left: 16px; right: 16px; top: 0; height: 2px; border-radius: 2px; background: var(--mc); box-shadow: 0 0 14px var(--mc); }
.mj:hover { transform: translateY(-3px); border-color: var(--mc); box-shadow: 0 22px 44px -26px var(--mc); }
.mj:focus-visible { outline: 2px solid var(--mc); outline-offset: 3px; }
.mj-top { display: flex; align-items: center; gap: 10px; }
.mj-ic { display: grid; place-items: center; width: 34px; height: 34px; flex: none; border-radius: 10px; color: #0a0d14; background: var(--mc); }
.mj-i { width: 18px; height: 18px; }
.mj-t { font: 800 15px/1.15 var(--ar-h); letter-spacing: .04em; text-transform: uppercase; }
.mj-c { font-size: 11px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--mc); }
.mj-w { display: flex; align-items: center; gap: 10px; min-width: 0; margin-top: 2px; }
.mj-avs { display: flex; flex: none; }
.mj-av { width: 40px; height: 40px; border-radius: 50%; object-fit: cover; object-position: 50% 22%; background: #0D121B; border: 2px solid var(--pc, var(--mc)); }
.mj-av + .mj-av { margin-left: -12px; }
.mj-n { font: 800 18px/1.15 var(--ar-h); overflow-wrap: anywhere; }
.mj-v { font: 900 24px/1 var(--ar-h); color: var(--mc); font-variant-numeric: tabular-nums; }
.mj-st { display: flex; flex-wrap: wrap; gap: 6px; }
.mj-st span { display: grid; gap: 2px; padding: 5px 9px; border-radius: 10px; border: 1px solid var(--ar-line); background: rgba(255, 255, 255, .03); }
.mj-st small { font-size: 9px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.mj-st b { font: 800 12.5px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.mj-why { font-size: 12px; line-height: 1.5; color: var(--ar-mut); }
.mj-nx { font-size: 11px; color: var(--ar-mut); padding-top: 8px; border-top: 1px solid var(--ar-line); }
.mj-nx b { color: var(--ar-fg); }
@media (max-width: 1000px) { .mj-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) {
  .mj-grid { grid-template-columns: 1fr; gap: 10px; }
  .mj { padding: 14px 14px 12px; }
  .mj-v { font-size: 21px; }
}

.aw-ic { width: 16px; height: 16px; flex: none; }
.aw-tro { width: 26px; height: 26px; flex: none; color: var(--aw-gold); filter: drop-shadow(0 0 8px rgba(245, 197, 66, .45)); }
.aw-av { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc, var(--ar-line2)); flex: none; }
.aw-av.sm { width: 24px; height: 24px; }
.aw-season { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }
.aw-season div { display: grid; gap: 3px; padding: 12px 14px; border-radius: 14px; border: 1px solid var(--ar-line); background: linear-gradient(160deg, rgba(20, 30, 54, .7), rgba(7, 12, 24, .85)); }
.aw-season b { font: 900 22px/1 var(--ar-h); color: var(--ar-fg); font-variant-numeric: tabular-nums; }
.aw-season small { font-size: 10.5px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }

.aw-hero, .aw-card { position: relative; display: grid; align-content: start; gap: 14px; padding: 20px; border-radius: 22px; overflow: hidden; min-width: 0;
  border: 1px solid rgba(245, 197, 66, .28); background: radial-gradient(90% 60% at 100% 0%, rgba(245, 197, 66, .10), transparent 60%),
  linear-gradient(165deg, rgba(22, 31, 54, .82), rgba(7, 11, 22, .94)); box-shadow: var(--ar-shadow); transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease; }
.aw-card:hover { transform: translateY(-3px); border-color: rgba(245, 197, 66, .55); box-shadow: 0 18px 44px rgba(0, 0, 0, .5), 0 0 0 1px rgba(245, 197, 66, .15); }
.aw-card::before, .aw-hero::before { content: ""; position: absolute; inset: 0 0 auto; height: 3px; background: linear-gradient(90deg, transparent, var(--aw-gold), transparent); }
.aw-top { display: flex; align-items: center; gap: 12px; }
.aw-top h3 { margin: 0; font: 900 17px/1.15 var(--ar-h); letter-spacing: .06em; text-transform: uppercase; color: var(--ar-fg); }
.aw-kind { margin: 0 0 3px; font-size: 10.5px; font-weight: 700; letter-spacing: .16em; text-transform: uppercase; color: var(--aw-gold); }
.aw-win { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 16px; align-items: center; }
.aw-phs { display: flex; gap: 8px; }
.aw-ph { width: 86px; aspect-ratio: 3 / 4; border-radius: 14px; overflow: hidden; background: #0D121B; border: 2px solid var(--aw-gold);
  box-shadow: 0 0 22px rgba(245, 197, 66, .25); }
.aw-card.pair .aw-ph { width: 70px; }
.aw-ph img { width: 100%; height: 100%; object-fit: cover; display: block; }
.aw-who { display: grid; gap: 8px; min-width: 0; }
.aw-name { justify-self: start; padding: 0; border: 0; background: none; cursor: pointer; text-align: left; font: 900 clamp(18px, 1.8vw, 22px)/1.1 var(--ar-h); letter-spacing: .03em; color: var(--ar-fg); }
.aw-name:hover, .aw-name:focus-visible { color: var(--aw-gold); }
.aw-nick { display: block; margin-top: 3px; font: italic 600 12.5px/1.2 inherit; letter-spacing: 0; color: var(--ar-mut); }
.aw-stats { display: flex; flex-wrap: wrap; gap: 6px 16px; }
.aw-stats span { display: grid; gap: 2px; }
.aw-stats small { font-size: 10px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.aw-stats b { font: 800 15px/1 var(--ar-h); color: var(--aw-gold); font-variant-numeric: tabular-nums; }
.aw-why { margin: 0; font-size: 13.5px; line-height: 1.55; color: var(--ar-fg); opacity: .92; }
.aw-gap { display: flex; align-items: center; gap: 8px; margin: 0; padding: 8px 12px; border-radius: 12px; background: rgba(245, 197, 66, .08); font-size: 12.5px; color: var(--ar-mut); }
.aw-gap .aw-ic { color: var(--aw-gold); }
.aw-gap b { color: var(--ar-fg); }
.aw-shared { margin: 0; font-size: 12px; font-weight: 700; color: var(--ar-lime); }
.aw-pod { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.aw-pl { display: grid; grid-template-columns: auto auto minmax(0, 1fr) auto; align-items: center; gap: 10px; padding: 6px 10px; border-radius: 11px; background: rgba(255, 255, 255, .03); font-size: 13px; }
.aw-medal { width: 22px; height: 22px; display: grid; place-items: center; border-radius: 50%; font: 900 11px/1 var(--ar-h); color: #0b0f18; }
.aw-pl.silver .aw-medal { background: linear-gradient(145deg, #eef2f7, var(--aw-silver)); }
.aw-pl.bronze .aw-medal { background: linear-gradient(145deg, #f0b27a, var(--aw-bronze)); }
.aw-avs { display: inline-flex; }
.aw-avs .aw-av + .aw-av { margin-left: -8px; }
.aw-pl-n { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.aw-pl b { font: 800 13px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.aw-rule summary { display: flex; align-items: center; gap: 6px; cursor: pointer; font-size: 12px; font-weight: 700; color: var(--ar-cyan); list-style: none; }
.aw-rule summary::-webkit-details-marker { display: none; }
.aw-rule p { margin: 8px 0 0; font-size: 12.5px; line-height: 1.5; color: var(--ar-mut); }
.aw-none { border-style: dashed; opacity: .8; }

/* hero */
.aw-hero { padding: 26px; border-color: rgba(245, 197, 66, .5); background: radial-gradient(70% 90% at 0% 0%, rgba(245, 197, 66, .18), transparent 60%),
  radial-gradient(60% 80% at 100% 100%, color-mix(in srgb, var(--pc) 16%, transparent), transparent 60%), linear-gradient(165deg, rgba(24, 33, 58, .9), rgba(6, 10, 20, .96)); }
.aw-hero .aw-top h3 { font-size: clamp(20px, 2.4vw, 28px); background: linear-gradient(90deg, #fff, var(--aw-gold)); -webkit-background-clip: text; background-clip: text; color: transparent; }
.aw-hero .aw-tro { width: 34px; height: 34px; }
.aw-hero .aw-ph { width: clamp(130px, 16vw, 190px); border-width: 3px; box-shadow: 0 0 40px rgba(245, 197, 66, .35); }
.aw-hero .aw-name { font-size: clamp(28px, 3.6vw, 44px); }
.aw-hero .aw-stats b { font-size: 20px; }
.aw-hero .aw-why { font-size: 15px; max-width: 70ch; }
.aw-hero .aw-pod { grid-template-columns: repeat(2, minmax(0, 1fr)); }

.aw-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.aw-grid > .aw-sum { grid-column: span 2; align-content: start; }

/* summary */
.aw-sum { display: grid; gap: 14px; padding: 20px; border-radius: 22px; border: 1px solid var(--ar-line); background: linear-gradient(165deg, rgba(22, 31, 54, .7), rgba(7, 11, 22, .9)); }
.aw-sum-h { display: flex; align-items: center; gap: 10px; color: var(--aw-gold); }
.aw-sum-h h3 { margin: 0; font: 900 16px/1 var(--ar-h); letter-spacing: .08em; text-transform: uppercase; color: var(--ar-fg); }
.aw-tallies { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
.aw-tally { display: grid; justify-items: center; gap: 4px; padding: 12px 6px; border-radius: 14px; border: 1px solid color-mix(in srgb, var(--pc) 40%, var(--ar-line));
  background: rgba(255, 255, 255, .03); font: inherit; color: var(--ar-fg); cursor: pointer; transition: transform .2s ease; }
.aw-tally:hover { transform: translateY(-2px); }
.aw-tally .aw-av { width: 42px; height: 42px; }
.aw-tally span { font: 700 12.5px/1.1 var(--ar-h); text-align: center; }
.aw-tally b { font: 900 24px/1 var(--ar-h); color: var(--aw-gold); }
.aw-tally small { font-size: 10px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.aw-tally.zero { opacity: .55; }
.aw-tally.zero b { color: var(--ar-mut); }
.aw-list { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px 20px; }
.aw-list li { display: flex; justify-content: space-between; gap: 12px; padding: 7px 0; border-bottom: 1px dashed var(--ar-line); font-size: 13px; color: var(--ar-mut); }
.aw-list b { color: var(--ar-fg); text-align: right; }

/* one award for every player */
.aw-every { display: grid; gap: 14px; padding: 20px; border-radius: 22px; border: 1px solid rgba(245, 197, 66, .3);
  background: radial-gradient(80% 60% at 50% 0%, rgba(245, 197, 66, .08), transparent 65%), linear-gradient(165deg, rgba(22, 31, 54, .75), rgba(7, 11, 22, .92)); }
.aw-every-p { margin: -4px 0 0; font-size: 13px; line-height: 1.5; color: var(--ar-mut); max-width: 90ch; }
.aw-ep-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
@media (max-width: 1100px) { .aw-ep-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.aw-ep { display: grid; grid-template-columns: 78px minmax(0, 1fr); gap: 14px; align-items: start; padding: 14px; border-radius: 16px; text-align: left; font: inherit; color: var(--ar-fg); cursor: pointer;
  border: 1px solid color-mix(in srgb, var(--pc) 35%, var(--ar-line)); background: radial-gradient(100% 80% at 0% 0%, color-mix(in srgb, var(--pc) 14%, transparent), transparent 65%), rgba(7, 12, 24, .6);
  transition: transform .2s ease, border-color .2s ease; }
.aw-ep:hover, .aw-ep:focus-visible { transform: translateY(-2px); border-color: var(--aw-gold); }
.aw-ep-ph { aspect-ratio: 3 / 4; border-radius: 12px; overflow: hidden; background: #0D121B; border: 2px solid var(--pc); }
.aw-ep.first .aw-ep-ph { border-color: var(--aw-gold); box-shadow: 0 0 18px rgba(245, 197, 66, .3); }
.aw-ep-ph img { width: 100%; height: 100%; object-fit: cover; display: block; }
.aw-ep-tx { display: grid; gap: 5px; min-width: 0; }
.aw-ep-t { display: flex; align-items: center; gap: 6px; font: 800 12px/1.2 var(--ar-h); letter-spacing: .08em; text-transform: uppercase; color: var(--aw-gold); }
.aw-ep-ic { width: 15px; height: 15px; flex: none; }
.aw-ep-n { font: 900 18px/1.1 var(--ar-h); letter-spacing: .03em; }
.aw-ep-v { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 8px; }
.aw-ep-v b { font: 900 17px/1 var(--ar-h); color: var(--pc); font-variant-numeric: tabular-nums; }
.aw-ep-v small { font-size: 10.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.aw-ep-w { font-size: 12.5px; line-height: 1.45; color: var(--ar-mut); }
.aw-tally em { font-style: normal; font-size: 10.5px; font-weight: 700; line-height: 1.2; text-align: center; color: var(--ar-lime); }
@media (max-width: 1100px) {
  .aw-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .aw-grid > article:last-of-type { grid-column: span 2; }
}
@media (max-width: 900px) {
  .aw-season { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .aw-tallies { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .aw-list { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 600px) {
  .aw-season { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .aw-grid { grid-template-columns: minmax(0, 1fr); }
  .aw-grid > .aw-sum, .aw-grid > article:last-of-type { grid-column: auto; }
  .aw-hero, .aw-card { padding: 16px; border-radius: 18px; }
  .aw-win { grid-template-columns: minmax(0, 1fr); }
  .aw-hero .aw-win { grid-template-columns: 110px minmax(0, 1fr); align-items: start; }
  .aw-hero .aw-ph { width: 110px; }
  .aw-hero .aw-pod { grid-template-columns: minmax(0, 1fr); }
  .aw-phs { justify-content: flex-start; }
  .aw-tallies { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .aw-every { padding: 14px; border-radius: 18px; }
  .aw-ep-grid { grid-template-columns: minmax(0, 1fr); }
  .aw-ep { grid-template-columns: 70px minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) { .aw-card, .aw-tally { transition: none; } }

/* ================= seven players, seven awards ================= */
.a7-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; perspective: 1400px; }
.a7 { position: relative; min-width: 0; border-radius: 22px; padding: 1.5px; transform-style: preserve-3d;
  background: linear-gradient(150deg, var(--pc), rgba(245, 197, 66, .55) 45%, rgba(255, 255, 255, .06) 70%, color-mix(in srgb, var(--pc) 60%, transparent));
  box-shadow: 0 24px 50px -28px #000, 0 0 0 1px rgba(255, 255, 255, .04); transition: transform .35s cubic-bezier(.2, .8, .2, 1), box-shadow .35s ease; }
.a7-in { position: relative; display: grid; grid-template-columns: 112px minmax(0, 1fr); gap: 16px; height: 100%; padding: 16px; border-radius: 20.5px; overflow: hidden;
  background: radial-gradient(90% 70% at 0% 0%, color-mix(in srgb, var(--pc) 22%, transparent), transparent 62%), radial-gradient(70% 60% at 100% 100%, rgba(245, 197, 66, .10), transparent 60%),
  linear-gradient(165deg, #141c2e, #070b15 85%); }
.a7-in::before { content: ""; position: absolute; inset: 0; pointer-events: none; opacity: .35;
  background: repeating-linear-gradient(0deg, rgba(255, 255, 255, .035) 0 1px, transparent 1px 4px); }
.a7-ph { position: relative; align-self: start; aspect-ratio: 3 / 4; border-radius: 14px; overflow: hidden; background: #0D121B; border: 2px solid var(--pc);
  box-shadow: 0 0 26px color-mix(in srgb, var(--pc) 35%, transparent); transform: translateZ(30px); }
.a7-ph img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: 50% 25%; }
.a7-sheen { position: absolute; inset: -20% auto -20% -60%; width: 50%; pointer-events: none; transform: skewX(-14deg);
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .28), transparent); animation: a7-sheen 6s ease-in-out infinite; }
@keyframes a7-sheen { 0%, 70% { left: -60%; } 100% { left: 130%; } }
.a7-no { position: absolute; left: 6px; top: 6px; padding: 4px 6px 3px; border-radius: 7px; font: 900 12px/1 var(--ar-h); color: #05080e; background: linear-gradient(135deg, #FFE27A, #f5c542); }
.a7-no small { font-size: 9px; opacity: .7; }
.a7-tx { position: relative; display: grid; align-content: start; gap: 6px; min-width: 0; transform: translateZ(18px); }
.a7-kick { display: flex; align-items: center; gap: 6px; margin: 0; font: 800 10.5px/1.2 var(--ar-h); letter-spacing: .16em; text-transform: uppercase; color: var(--pc); }
.a7-ic { width: 15px; height: 15px; flex: none; color: #f5c542; filter: drop-shadow(0 0 6px rgba(245, 197, 66, .6)); }
.a7-t { margin: 0; font: 900 clamp(17px, 1.6vw, 21px)/1.1 var(--ar-h); letter-spacing: .05em; text-transform: uppercase;
  background: linear-gradient(90deg, #fff, #FFE27A 60%, #f5c542); -webkit-background-clip: text; background-clip: text; color: transparent; }
.a7-n { justify-self: start; padding: 0; border: 0; background: none; cursor: pointer; font: 800 16px/1.1 var(--ar-b, inherit); color: var(--ar-fg); text-align: left; }
.a7-n:hover, .a7-n:focus-visible { color: var(--pc); }
.a7 .aw-nick { margin-top: -4px; }
.a7-v { display: flex; align-items: baseline; flex-wrap: wrap; gap: 2px 8px; margin: 2px 0 0; }
.a7-v b { font: 900 22px/1 var(--ar-h); color: var(--pc); font-variant-numeric: tabular-nums; text-shadow: 0 0 18px color-mix(in srgb, var(--pc) 45%, transparent); }
.a7-v small { font-size: 11px; line-height: 1.3; color: var(--ar-mut); }
.a7-w { margin: 2px 0 0; font-size: 13px; line-height: 1.5; color: var(--ar-fg); opacity: .92; }
.a7-nx { margin: 0; padding: 7px 10px; border-radius: 10px; background: rgba(255, 255, 255, .04); border: 1px solid rgba(255, 255, 255, .06); font-size: 12px; line-height: 1.45; color: var(--ar-mut); }
.a7-nx b { color: var(--ar-fg); }
.a7-st { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; margin-top: 2px; }
.a7-st span { display: grid; gap: 3px; padding: 6px 4px; border-radius: 9px; text-align: center; background: rgba(0, 0, 0, .25); }
.a7-st small { font-size: 9px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.a7-st b { font: 800 12.5px/1 var(--ar-h); color: var(--ar-fg); font-variant-numeric: tabular-nums; white-space: nowrap; }
/* Player of the Season: the full width */
.a7-hero { grid-column: 1 / -1; }
.a7-hero .a7-in { grid-template-columns: clamp(150px, 20vw, 230px) minmax(0, 1fr); gap: 24px; padding: 24px; }
.a7-hero .a7-t { font-size: clamp(24px, 3.4vw, 40px); }
.a7-hero .a7-n { font-size: clamp(20px, 2.4vw, 28px); font-family: var(--ar-h); letter-spacing: .04em; }
.a7-hero .a7-v b { font-size: clamp(26px, 3vw, 36px); }
.a7-hero .a7-w { font-size: 15px; max-width: 64ch; }
.a7-hero .a7-st { max-width: 520px; }
.a7-hero .a7-st b { font-size: 16px; }
.a7-hero::after { content: ""; position: absolute; inset: -40px -10% auto; height: 120px; pointer-events: none; z-index: -1;
  background: radial-gradient(50% 60% at 50% 100%, rgba(245, 197, 66, .25), transparent 70%); filter: blur(6px); }
@media (hover: hover) and (pointer: fine) {
  .a7:hover { box-shadow: 0 30px 60px -26px #000, 0 0 30px -6px color-mix(in srgb, var(--pc) 50%, transparent); }
}
/* roll */
.a7-roll { display: grid; gap: 14px; margin-top: 18px; padding: 18px; border-radius: 22px; border: 1px solid var(--ar-line); background: linear-gradient(165deg, rgba(22, 31, 54, .7), rgba(7, 11, 22, .9)); }
.a7-roll .aw-sum-h { flex-wrap: wrap; }
.a7-roll-k { margin-left: auto; font: 800 11px/1 var(--ar-h); letter-spacing: .14em; text-transform: uppercase; color: var(--ar-lime); }
.a7-rolls { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
.a7-r { display: grid; justify-items: center; gap: 6px; padding: 12px 6px; border-radius: 14px; border: 1px solid color-mix(in srgb, var(--pc) 45%, var(--ar-line));
  background: radial-gradient(90% 70% at 50% 0%, color-mix(in srgb, var(--pc) 16%, transparent), transparent 70%), rgba(255, 255, 255, .02); font: inherit; color: var(--ar-fg); cursor: pointer; text-align: center; transition: transform .2s ease; }
.a7-r:hover { transform: translateY(-3px); }
.a7-r .aw-av { width: 44px; height: 44px; }
.a7-r span { display: grid; gap: 3px; min-width: 0; }
.a7-r b { font: 800 12.5px/1.1 var(--ar-h); }
.a7-r em { font-style: normal; font-size: 11px; font-weight: 700; line-height: 1.2; color: #FFE27A; }
.a7-order { margin: 10px 0 0; padding-left: 20px; display: grid; gap: 5px; font-size: 12.5px; line-height: 1.45; color: var(--ar-mut); }
.a7-order b { color: var(--ar-fg); }
@media (max-width: 1100px) {
  .a7-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .a7-rolls { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (max-width: 640px) {
  .a7-grid { grid-template-columns: minmax(0, 1fr); gap: 12px; }
  .a7-in, .a7-hero .a7-in { grid-template-columns: 96px minmax(0, 1fr); gap: 12px; padding: 13px; }
  .a7-hero .a7-in { grid-template-columns: 116px minmax(0, 1fr); }
  .a7-t { font-size: 16px; }
  .a7-hero .a7-t { font-size: 21px; }
  .a7-hero .a7-n { font-size: 18px; }
  .a7-hero .a7-v b { font-size: 24px; }
  .a7-hero .a7-w { font-size: 13.5px; }
  .a7-v b { font-size: 19px; }
  /* the story and stats use the card's full width under the photo */
  .a7-w, .a7-nx, .a7-st { grid-column: 1 / -1; }
  .a7-tx { display: contents; }
  .a7-tx > .a7-kick, .a7-tx > .a7-t, .a7-tx > .a7-n, .a7-tx > .aw-nick, .a7-tx > .a7-v { grid-column: 2; }
  .a7-ph { grid-row: 1 / span 4; }
  .a7-in { row-gap: 4px; align-content: start; }
  .a7-w { margin-top: 8px; }
  .a7-nx { margin-top: 4px; }
  .a7-st { margin-top: 4px; }
  .a7-st { gap: 4px; }
  .a7-st span { padding: 6px 2px; min-width: 0; }
  .a7-st small { font-size: 8.5px; letter-spacing: .04em; }
  .a7-st b { font-size: 11.5px; letter-spacing: 0; }
  .a7-hero .a7-st b { font-size: 13px; }
  .aw-season > div:nth-last-child(1 of :not(sr-fx)):nth-child(odd) { grid-column: 1 / -1; }
  .a7-roll { padding: 14px; border-radius: 18px; }
  .a7-rolls { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .a7-r { grid-template-columns: 38px minmax(0, 1fr); justify-items: start; align-items: center; text-align: left; padding: 9px 10px; }
  .a7-r .aw-av { width: 38px; height: 38px; }
  .a7-roll-k { margin-left: 0; width: 100%; }
}
@media (prefers-reduced-motion: reduce) { .a7-sheen { animation: none; display: none; } .a7, .a7-r { transition: none; } }
"""


if __name__ == '__main__':
    T = SD.load()
    P = ['Anto', 'Jothi Sai', 'John', 'Pawan', 'Dinesh', 'Pratap', 'Bhanu']
    for a in compute(T, P):
        print(f'\n== {a["title"]} ({a["measure"]}; eligible: {a["eligible"]})')
        print('   winner:', ' & '.join(_names(r['who']) for r in a['winners']), '| runner-up:', _names(a['runner']['who']) if a['runner'] else '-',
              '| third:', _names(a['third']['who']) if a['third'] else '-', '| gap:', a['gap'])
        for r in a['order'][:7]:
            print(f'   {r["place"]}. {_names(r["who"]):18}', ' '.join(f'{f}={r[f]:.3f}' for f, _ in a['keys']))
        for r in a['excluded'][:7]:
            print('   not eligible:', _names(r['who']), r.get('why_out') or '')
        print('   why:', a['why'])
    print()
    print('== One award for every player')
    for e in every_player(T, P):
        print(f'   {e["player"]:10} {e["title"]:22} {e["value"]:16} place {e["place"]} | {e["why"]}')
=======
"""Season awards ceremony: its own "Awards" page in the Arena nav.

Every award is worked out from tables.json (the processed match records) on each rebuild. Nothing is assigned by hand,
no existing calculation is changed: the awards only read measures the site already computes (adjusted strength, Elo,
daily adjusted scores, knockout records, pair records) plus plain counts from the match list.

Rules shared by every award:
- Eligibility: a minimum amount of play (stated on each card), so a short lucky run cannot win.
- Order: the award's measure, then the stated tie-breaks. Players still level after every tie-break share the award.
- Runner-up and third come from the same order; the gap shown is winner minus runner-up on the award's measure.
- If nobody is eligible the card says the award is not given, rather than picking someone.

Run `python -P ceremony.py` for the validation report (every award's full order, eligibility and tie-breaks).
"""
import os
import sys
from collections import Counter
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import season_data as SD  # noqa: E402
import streaks as SK  # noqa: E402
MINUS = '−'
MIN_SHARE = 0.5          # must have played at least half as much as the most active player (matches or days)
KO_MIN = 20              # knockout matches before a player can be Best Finisher
PAIR_MIN = SD.PARTNER_MIN  # matches together before a pair counts (same rule as the History page)
RECENT_DAYS, RECENT_MIN = 5, 3   # Rising Star: must have played 3 of the last 5 match days
SLUMP_DAYS = 3           # Comeback: a slump is the worst run of 3 played days in a row...
SLUMP_BELOW = 2.0        # ...at least 2 points a game below the player's own season level...
AFTER_MIN = 5            # ...followed by at least 5 more played days


def _sg(x, d=2):
    return f'{x:+.{d}f}'.replace('-', MINUS)


def _f(x, d=2):
    return f'{x:.{d}f}'.replace('-', MINUS)


def _pct(x, d=1):
    return f'{x * 100:.{d}f}%'


def _order(rows, keys):
    """rows: dicts with 'who'; keys: [(field, higher_is_better)]. Sorted, with standard competition places (1, 1, 3)."""
    kf = lambda r: tuple(r[f] if hi else -r[f] for f, hi in keys)
    rows = sorted(rows, key=kf, reverse=True)
    for i, r in enumerate(rows):
        r['place'] = rows[i - 1]['place'] if i and kf(r) == kf(rows[i - 1]) else i + 1
    return rows


def compute(T, P):
    PL = {x['player']: x for x in T['players']}
    E = {x['player']: x for x in T['estimates']}
    M = SD.matches(T)
    D = SD.days(T)
    played = {p: [r for r in T['daily'] if r['player'] == p and r['played']] for p in P}
    for p in P:
        played[p].sort(key=lambda r: r['day_index'])
    min_matches = MIN_SHARE * max(PL[p]['P'] for p in P)
    min_days = MIN_SHARE * max(len(played[p]) for p in P)
    H = SK.day_honours(T, P)
    A = []

    def award(key, title, icon, measure, unit, rule, rows, keys, metric, gapfmt, why, stats, eligible_note):
        el = [r for r in rows if r['ok']]
        out = _order(el, keys)
        win = [r for r in out if r['place'] == 1]
        rest = [r for r in out if r['place'] > 1]
        ru = rest[0] if rest else None
        A.append(dict(key=key, title=title, icon=icon, measure=measure, unit=unit, rule=rule, eligible=eligible_note,
                      order=out, excluded=[r for r in rows if not r['ok']], winners=win, runner=ru,
                      third=next((r for r in rest if r['place'] > (ru['place'] if ru else 0)), None) if ru else None,
                      gap=(gapfmt(abs(win[0][metric] - ru[metric])) if win and ru else None),
                      why=why(win, ru) if win else '', stats=stats(win[0]) if win else [], metric=metric, keys=keys))

    # 1. Player of the season: highest adjusted strength
    rows = [dict(who=[p], ok=PL[p]['P'] >= min_matches, adj=E[p]['adj'], lo=E[p]['adj_lo'], hi=E[p]['adj_hi'], elo=E[p]['elo'],
                 P=PL[p]['P'], rec=PL[p]['record'], win=PL[p]['win_pct'], titles=PL[p]['titles']) for p in P]

    def why_pots(w, ru):
        a = w[0]
        s = (f'{_names(a["who"])} is the strongest player in the league: their side gains {_sg(a["adj"])} points a game on an average player, '
             f'after allowing for who they played with and against. That is {_f(a["adj"] - ru["adj"])} more than {_names(ru["who"])} ({_sg(ru["adj"])}).')
        s += (' The gap is too big to be luck of the draw.' if a['lo'] > ru['hi']
              else ' The two are close enough that the order could still change.')
        return s
    award('pots', 'Player of the Season', 'crown', 'Adjusted strength', 'points a game', 'Highest adjusted strength over the whole season: '
          'the points a game a player adds to their side, after allowing for the partners and opponents they were drawn with. Tie-break: Elo rating.', rows, [('adj', True), ('elo', True)], 'adj', lambda v: f'{_f(v)} points a game',
          why_pots, lambda a: [('Adjusted', _sg(a['adj'])), ('Record', a['rec']), ('Win %', _pct(a['win'])), ('Elo', f'{a["elo"]:,}'), ('Titles', a['titles'])],
          f'{min_matches:.0f}+ matches')

    # 2. Most valuable player: most daily MVP awards
    rows = [dict(who=[p], ok=len(played[p]) >= min_days, mvp=len(H[p]['mvp']), days=len(played[p]), rate=len(H[p]['mvp']) / max(1, len(played[p])),
                 adj=E[p]['adj'], best=max(H[p]['mvp'], key=lambda t: t[1]) if H[p]['mvp'] else None) for p in P]

    def why_mvp(w, ru):
        a = w[0]
        return (f'{_names(a["who"])} was the best player on court on {a["mvp"]} of {a["days"]} match days ({_pct(a["rate"], 0)}), '
                f'{a["mvp"] - ru["mvp"]} more days than {_names(ru["who"])} ({ru["mvp"]} of {ru["days"]}). The day\u2019s best is judged after allowing for partners and opponents, so a lucky draw does not win it.'
                + (f' Best single day: {_sg(a["best"][1])} points a game on {a["best"][0]}.' if a['best'] else ''))
    award('mvp', 'Most Valuable Player', 'star', 'Daily MVP awards', 'MVP days', 'Most days as the best player on court (the MVP on the '
          'Final streaks board: the best adjusted score of the day). Tie-break: share of days as MVP, then adjusted strength.', rows, [('mvp', True), ('rate', True), ('adj', True)], 'mvp',
          lambda v: f'{v:.0f} MVP day{"s" if v != 1 else ""}', why_mvp,
          lambda a: [('MVP days', a['mvp']), ('Days played', a['days']), ('MVP rate', _pct(a['rate'], 0))], f'{min_days:.0f}+ match days')

    # 3. Best attacker: points scored per match
    rows = [dict(who=[p], ok=PL[p]['P'] >= min_matches, ppm=PL[p]['PF'] / PL[p]['P'], PF=PL[p]['PF'], P=PL[p]['P'],
                 share=PL[p]['PF'] / (PL[p]['PF'] + PL[p]['PA'])) for p in P]

    def why_att(w, ru):
        a = w[0]
        return (f'{_names(a["who"])}’s side scored {_f(a["ppm"])} points a match with them on court ({a["PF"]:,} in {a["P"]} matches, '
                f'{_pct(a["share"])} of all points played), {_f(a["ppm"] - ru["ppm"])} a match more than {_names(ru["who"])} ({_f(ru["ppm"])}). '
                f'Doubles scores are not split between partners, so this is the side’s total while the player was on court.')
    award('attack', 'Best Attacker', 'bolt', 'Points scored per match', 'points a match', 'Most points scored per match by the player’s side '
          'over the season. Tie-break: total points.', rows, [('ppm', True), ('PF', True)], 'ppm', lambda v: f'{_f(v)} points a match', why_att,
          lambda a: [('Per match', _f(a['ppm'])), ('Points', f'{a["PF"]:,}'), ('Share won', _pct(a['share']))], f'{min_matches:.0f}+ matches')

    # 4. Most consistent: lowest day-to-day spread of the daily adjusted score
    rows = [dict(who=[p], ok=len(played[p]) >= min_days, sd=E[p]['daily_sd'], wsd=E[p]['weekly_sd'], days=len(played[p]), adj=E[p]['adj']) for p in P]

    def why_con(w, ru):
        a = w[0]
        tie = ' Level on the daily figure; the steadier week-to-week figure decides it.' if a['sd'] == ru['sd'] else ''
        return (f'{_names(a["who"])} is the steadiest player: their level moves by only about {_f(a["sd"])} points a game from one match day to the next '
                f'({a["days"]} days), against {_f(ru["sd"])} for {_names(ru["who"])}. Week to week it moves by just {_f(a["wsd"])}. A smaller number means fewer bad days.{tie}')
    award('steady', 'Most Consistent Player', 'shield', 'Day-to-day spread', 'points', 'Smallest change in the daily adjusted score from one match day to the next '
          '(the standard deviation; partners and opponents allowed for). Tie-break: the same measure week to week.', rows, [('sd', False), ('wsd', False)], 'sd', lambda v: f'{_f(v)} points steadier',
          why_con, lambda a: [('Daily spread', _f(a['sd'])), ('Weekly spread', _f(a['wsd'])), ('Days', a['days'])], f'{min_days:.0f}+ match days')

    # 5. Best finisher: knockout win rate
    rows = [dict(who=[p], ok=PL[p]['ko_P'] >= KO_MIN, ko=PL[p]['ko_pct'], koP=PL[p]['ko_P'], korec=PL[p]['ko_record'], fin=PL[p]['fin_pct'],
                 finrec=PL[p]['fin_record'], kodpm=PL[p]['ko_dpm'], titles=PL[p]['titles']) for p in P]

    def why_fin(w, ru):
        a = w[0]
        return (f'{_names(a["who"])} won {_pct(a["ko"])} of knockout matches ({a["korec"]} in eliminators and finals), '
                f'{_f((a["ko"] - ru["ko"]) * 100, 1)} points ahead of {_names(ru["who"])} ({_pct(ru["ko"])}, {ru["korec"]}). '
                f'In finals alone: {a["finrec"]}, {a["titles"]} titles.')
    award('finish', 'Best Finisher', 'target', 'Knockout win rate', '', f'Highest win rate in eliminators and finals. Tie-break: finals win rate, '
          f'then knockout points difference per match.', rows, [('ko', True), ('fin', True), ('kodpm', True)], 'ko', lambda v: f'{v * 100:.1f} points of win rate',
          why_fin, lambda a: [('Knockouts', a['korec']), ('Win rate', _pct(a['ko'])), ('Finals', a['finrec'])], f'{KO_MIN}+ knockout matches')

    # 6. Best partnership: strongest pair, judged on the bottom of its 95% range so few matches cannot flatter it
    qual = Counter(); qualw = Counter(); fins = Counter(); finw = Counter()
    for m in M:
        for side, won in ((m['A'], m['sa'] > m['sb']), (m['B'], m['sb'] > m['sa'])):
            k = ' + '.join(sorted(side, key=P.index))
            if m['stage'] == 'Qualifier':
                qual[k] += 1; qualw[k] += won
            if m['stage'] == 'Final':
                fins[k] += 1; finw[k] += won
    rows = []
    for r in T['pairs']:
        k = ' + '.join(sorted((r['a'], r['b']), key=P.index))
        rows.append(dict(who=sorted((r['a'], r['b']), key=P.index), ok=r['P'] >= PAIR_MIN, lo=r['ci_lo'], win=r['win_pct'], dpm=r['dpm'], P=r['P'],
                         rec=r['record'], q=f'{qualw[k]}–{qual[k] - qualw[k]}', f=f'{finw[k]}–{fins[k] - finw[k]}', titles=finw[k]))

    def why_pair(w, ru):
        a = w[0]
        return (f'{_names(a["who"])} are {a["rec"]} together ({_pct(a["win"], 0)}, {_sg(a["dpm"])} points a match; qualifier rounds {a["q"]}, '
                f'finals {a["f"]}). Even on a cautious estimate that allows for the number of matches, the pair wins {_pct(a["lo"], 0)} of the time, against {_pct(ru["lo"], 0)} for '
                f'{_names(ru["who"])} ({ru["rec"]}).')
    award('pair', 'Best Partnership', 'hand', 'Pair win rate, low end of its 95% range', '', f'Pairs with {PAIR_MIN}+ matches together, ranked on '
          f'the low end of the win-rate range so a short perfect run does not beat a long strong one by default. Tie-break: win rate, then points '
          f'difference per match.', rows, [('lo', True), ('win', True), ('dpm', True)], 'lo', lambda v: f'{v * 100:.1f} points of win rate (low end)',
          why_pair, lambda a: [('Together', a['rec']), ('Per match', _sg(a['dpm'])), ('Titles together', a['titles'])], f'{PAIR_MIN}+ matches together')

    # 7. Rising star: recent (recency-weighted) adjusted strength against the season figure
    last = set(D[-RECENT_DAYS:])
    rows = [dict(who=[p], ok=sum(r['day'] in last for r in played[p]) >= RECENT_MIN, rise=E[p]['recent_adj'] - E[p]['adj'], rec=E[p]['recent_adj'],
                 adj=E[p]['adj'], r20=PL[p]['recent_dpm'] - PL[p]['dpm'], rrec=PL[p]['recent_record'],
                 recent_days=sum(r['day'] in last for r in played[p]), half=(E[p]['recent_hi'] - E[p]['recent_lo']) / 2) for p in P]

    def why_rise(w, ru):
        a = w[0]
        return (f'{_names(a["who"])} is playing {_f(a["rise"])} points a game above their season level: {_sg(a["rec"])} lately (recent days count most) '
                f'against {_sg(a["adj"])} for the whole season, the biggest rise in the league; '
                f'{_names(ru["who"])} is next at {_sg(ru["rise"])}. Last 20 matches: {a["rrec"]}.'
                + (f' Recent form rests on fewer matches (it could be about {_f(a["half"])} either way), so it is a good sign rather than a sure thing.'
                   if a['rise'] < a['half'] else ''))
    award('rise', 'Rising Star', 'up', 'Recent v season adjusted strength', 'points a game', f'Biggest rise of the recency-weighted adjusted '
          f'strength over the season figure. Tie-break: last-20 points difference against the season. Must have played {RECENT_MIN} of the last '
          f'{RECENT_DAYS} match days.', rows, [('rise', True), ('r20', True)], 'rise', lambda v: f'{_f(v)} points a game', why_rise,
          lambda a: [('Recent', _sg(a['rec'])), ('Season', _sg(a['adj'])), ('Rise', _sg(a['rise']))], f'{RECENT_MIN} of the last {RECENT_DAYS} days')

    # 8. Comeback player: recovery after the worst run of days
    rows = []
    for p in P:
        d = played[p]
        best = None
        for i in range(len(d) - SLUMP_DAYS - AFTER_MIN + 1):
            s = sum(r['adj'] for r in d[i:i + SLUMP_DAYS]) / SLUMP_DAYS
            if best is None or s < best[0]:
                best = (s, i)
        if best is None:
            rows.append(dict(who=[p], ok=False, why_out='not enough days played', back=0, since=0, slump=0))
            continue
        s, i = best
        after = d[i + SLUMP_DAYS:]
        since = sum(r['adj'] for r in after) / len(after)
        deep = E[p]['adj'] - s
        rows.append(dict(who=[p], ok=deep >= SLUMP_BELOW, why_out=None if deep >= SLUMP_BELOW else f'worst run only {_f(deep)} below season level',
                         slump=s, since=since, back=since - s, start=d[i]['day'], end=d[i + SLUMP_DAYS - 1]['day'], after=len(after), season=E[p]['adj'],
                         deep=deep))

    def why_back(w, ru):
        a = w[0]
        return (f'{_names(a["who"])}’s worst run was {_sg(a["slump"])} a game over {a["start"]} – {a["end"]}, '
                f'{_f(a["deep"])} below their season level. In the {a["after"]} days since they have averaged {_sg(a["since"])}, a recovery of '
                f'{_f(a["back"])} points a game, against {_f(ru["back"])} for {_names(ru["who"])}.')
    award('back', 'Comeback Player', 'fire', 'Recovery after the worst run', 'points a game', f'Worst run of {SLUMP_DAYS} played days in a row '
          f'(daily adjusted score), at least {_f(SLUMP_BELOW, 0)} points a game below the player’s season level, then the average over every day '
          f'played since ({AFTER_MIN}+ days). The award goes to the biggest climb. Tie-break: level since the slump.', rows,
          [('back', True), ('since', True)], 'back', lambda v: f'{_f(v)} points a game', why_back,
          lambda a: [('Slump', _sg(a['slump'])), ('Since', _sg(a['since'])), ('Climb', _sg(a['back']))],
          f'a slump {_f(SLUMP_BELOW, 0)}+ below form, {AFTER_MIN}+ days after')
    return A


def _names(ps):
    return ' + '.join(ps)


# ================================================================== drawing
_I = {
    'crown': '<path d="m2 18 2-11 5 5 3-7 3 7 5-5 2 11z"/><path d="M4 21h16"/>',
    'star': '<path d="m12 2 3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>',
    'bolt': '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    'shield': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    'target': '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    'hand': '<path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.2L21 4"/><path d="m21 3 1 11h-2"/><path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3"/><path d="M3 4h8"/>',
    'up': '<path d="m22 7-8.5 8.5-5-5L2 17"/><path d="M16 7h6v6"/>',
    'fire': '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    'trophy': '<path d="M8 21h8"/><path d="M12 17v4"/><path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3"/><path d="M7 5H4v2a3 3 0 0 0 3 3"/>',
    'info': '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    'medal': '<circle cx="12" cy="15" r="6"/><path d="M8.5 9.5 6 2h4l2 5"/><path d="M15.5 9.5 18 2h-4l-2 5"/>',
    'swords': '<path d="m14.5 17.5 6-6V4h-7.5l-6 6"/><path d="m13 19 6-6"/><path d="M16 16l4 4"/><path d="M9.5 17.5 3.5 11.5V4H11l6 6"/><path d="m11 19-6-6"/><path d="m8 16-4 4"/>',
}


def ic(n, cls='aw-ic'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{_I[n]}</svg>')


def _val(a, r):
    """The award's measure for one row, formatted for the podium list."""
    k, v = a['metric'], r[a['metric']]
    return {'adj': _sg(v), 'mvp': f'{v} MVP', 'ppm': _f(v), 'sd': _f(v), 'ko': _pct(v), 'lo': _pct(v, 0), 'rise': _sg(v), 'back': _sg(v)}[k]


def _place_row(a, r, medal, col, slug):
    p = r['who'][0]
    avs = ''.join(f'<img class="aw-av sm" data-ph-avatar="{escape(q)}" alt="" style="--pc:{col(q)}">' for q in r['who'])
    return (f'<li class="aw-pl {medal}"><span class="aw-medal">{r["place"]}</span><span class="aw-avs">{avs}</span>'
            f'<span class="aw-pl-n">{escape(_names(r["who"]))}</span><b>{_val(a, r)}</b></li>')


def _nick(p, bios):
    n = bios.get(p, {}).get('nickname', '')
    return f'<span class="aw-nick">“{escape(n)}”</span>' if n else ''


def _card(a, col, slug, bios, hero=False):
    if not a['winners']:
        return (f'<article class="aw-card aw-none"><div class="aw-top">{ic(a["icon"], "aw-tro")}<h3>{a["title"]}</h3></div>'
                f'<p class="aw-why">Not awarded: no player meets the minimum ({escape(a["eligible"])}), so there is no reliable winner.</p></article>')
    w = a['winners']
    shared = len(w) > 1
    who = [p for r in w for p in r['who']]
    p0 = who[0]
    stats = ''.join(f'<span><small>{escape(str(k))}</small><b>{escape(str(v))}</b></span>' for k, v in a['stats'])
    ph = ''.join(f'<span class="aw-ph"><img data-ph-portrait="{escape(q)}" alt="" style="--pc:{col(q)}"></span>' for q in who)
    names = ''.join(f'<button type="button" class="aw-name" data-goto-player="{slug[q]}">{escape(q)}{_nick(q, bios)}</button>' for q in who)
    podium = [r for r in a['order'] if r['place'] > 1][:2]
    plist = ''.join(_place_row(a, r, 'silver' if r['place'] == podium[0]['place'] else 'bronze', col, slug) for r in podium)
    gap = (f'<p class="aw-gap">{ic("trophy")}<span>Margin over {escape(_names(a["runner"]["who"]))}: <b>{escape(a["gap"])}</b></span></p>'
           if a['runner'] and not shared else '')
    sh = f'<p class="aw-shared">Shared award: level on every tie-break.</p>' if shared else ''
    cls = 'aw-hero' if hero else 'aw-card'
    return (f'<article class="{cls}{" pair" if a["key"] == "pair" else ""}" style="--pc:{col(p0)}">'
            f'<div class="aw-top">{ic(a["icon"], "aw-tro")}<div><p class="aw-kind">{escape(a["measure"])}</p><h3>{a["title"]}</h3></div></div>'
            f'<div class="aw-win"><div class="aw-phs">{ph}</div><div class="aw-who">{names}{sh}<div class="aw-stats">{stats}</div></div></div>'
            f'<p class="aw-why">{escape(a["why"])}</p>{gap}'
            + (f'<ol class="aw-pod" aria-label="Next places">{plist}</ol>' if plist else '')
            + f'<details class="aw-rule"><summary>{ic("info")}How it is decided</summary><p>{escape(a["rule"])} Eligibility: {escape(a["eligible"])}.'
            + (f' Not eligible: {escape(", ".join(_names(r["who"]) for r in a["excluded"]))}.' if a['excluded'] and a['key'] != 'pair' else '')
            + '</p></details></article>')


# ================================================================== one award for every player
def _ordinal(n):
    return f'{n}{"th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")}'


def every_player(T, P, A=None):
    """One season award for each player, from whole-season measures the site already computes.

    Measures are listed in a fixed priority order. Going through the places (all firsts, then all seconds, ...) and, within a
    place, the priority order, each measure is given to the player in that place if neither the measure nor the player has an
    award yet. So every player gets exactly one award, each award goes to one player, and where the leader of a table already
    holds another award the next player in that table takes it (the card says so).
    """
    A = A or compute(T, P)
    by = {a['key']: a for a in A}
    PL = {x['player']: x for x in T['players']}
    E = {x['player']: x for x in T['estimates']}
    PR = {x['player']: x for x in T['pressure']}
    BD = {x['key']: x for x in T['bands']}
    min_matches = MIN_SHARE * max(PL[p]['P'] for p in P)

    def from_award(k, fmt):
        a = by[k]
        return [(r['who'][0], r[a['metric']], r['place']) for r in a['order'] if len(r['who']) == 1], fmt

    def table(get, fmt, higher=True, tie=None, positive=False):
        # positive: an 'above expectation' or 'improvement' award needs a value above zero to be an achievement at all
        rows = [dict(who=[p], v=get(p), t=(tie(p) if tie else 0)) for p in P if PL[p]['P'] >= min_matches and (not positive or round(get(p), 1) > 0)]
        out = _order(rows, [('v', higher), ('t', True)])
        return [(r['who'][0], r['v'], r['place']) for r in out], fmt

    M = [  # key, title, icon, what it measures, (order, value format)
        ('pots', 'Player of the Season', 'crown', 'highest adjusted strength', from_award('pots', lambda v: f'{_sg(v)} a game')),
        ('mvp', 'Most Valuable Player', 'star', 'most days as the day’s best player', from_award('mvp', lambda v: f'{v} MVP days')),
        ('finish', 'Best Finisher', 'target', 'best knockout win rate', from_award('finish', _pct)),
        ('steady', 'Mr Consistent', 'shield', 'smallest change from day to day', from_award('steady', lambda v: f'±{_f(v)} a day')),
        ('attack', 'Best Attacker', 'bolt', 'most points scored per match', from_award('attack', lambda v: f'{_f(v)} a match')),
        ('rise', 'Rising Star', 'up', 'biggest rise of recent form over the season level', from_award('rise', lambda v: f'{_sg(v)} a game')),
        ('back', 'Comeback Player', 'fire', 'biggest climb after the worst run of days', from_award('back', lambda v: f'{_sg(v)} a game')),
        ('improved', 'Most Improved', 'up', 'biggest rise from the first half of the season to the second',
         table(lambda p: E[p]['change'], lambda v: f'{_sg(v)} a game', tie=lambda p: E[p]['trend21'], positive=True)),
        ('bigmatch', 'Big-Match Player', 'trophy', 'most knockout wins above what the pairings predicted',
         table(lambda p: PR[p]['ko_vs'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: PL[p]['ko_pct'], positive=True)),
        ('clutch', 'Clutch Player', 'target', 'most close-match wins (3 points or fewer) above expectation',
         table(lambda p: PR[p]['c3_vs'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: PR[p]['c3_pct'], positive=True)),
        ('over', 'Overachiever', 'star', 'most wins above what partners and opponents predicted',
         table(lambda p: E[p]['wins_vs_exp'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: PL[p]['win_pct'], positive=True)),
        ('reliable', 'Mr Reliable', 'shield', 'most wins above expectation against lower-rated pairs',
         table(lambda p: BD[p + '|weak']['vs_exp'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: BD[p + '|weak']['win_pct'], positive=True)),
        ('giant', 'Giant Killer', 'swords', 'most wins above expectation against strong pairs',
         table(lambda p: BD[p + '|strong']['vs_exp'], lambda v: f'{_sg(v, 1)} wins', tie=lambda p: BD[p + '|strong']['win_pct'], positive=True)),
        ('work', 'Workhorse', 'shield', 'most matches played', table(lambda p: PL[p]['P'], lambda v: f'{v} matches', tie=lambda p: PL[p]['W'])),
        ('wins', 'Win Machine', 'trophy', 'most matches won', table(lambda p: PL[p]['W'], lambda v: f'{v} wins', tie=lambda p: PL[p]['win_pct'])),
    ]
    got, used, out = {}, set(), {}
    places = sorted({pl for *_, (rows, _f2) in M for _p, _v, pl in rows})
    for place in places:
        for key, title, icon, what, (rows, fmt) in M:
            if key in used:
                continue
            for p, v, pl in rows:
                if pl == place and p not in got:
                    got[p] = key; used.add(key)
                    ahead = [(q, w) for q, w, ql in rows if ql < pl]
                    after = next(((q, w) for q, w, ql in rows if ql > pl), None)
                    if pl == 1:
                        how = (f'Best in the league for {what}: {fmt(v)}' + (f', ahead of {after[0]} ({fmt(after[1])}).' if after else '.'))
                    else:
                        how = (f'{_ordinal(pl)} in the league for {what}: {fmt(v)}. '
                               + f'{_names([q for q, _ in ahead])} {"is" if len(ahead) == 1 else "are"} ahead ({", ".join(fmt(w) for _, w in ahead)}) '
                               + f'but already {"holds" if len(ahead) == 1 else "hold"} another award, so this one passes to {p}.')
                    out[p] = dict(player=p, key=key, title=title, icon=icon, what=what, value=fmt(v), place=pl, why=how,
                                  ahead=[(q, fmt(w)) for q, w in ahead], after=(after[0], fmt(after[1])) if after else None)
                    break
    return [out[p] for p in P if p in out]


def _every_html(EV, col, slug, bios):
    cards = ''.join(
        f'<button type="button" class="aw-ep{" first" if e["place"] == 1 else ""}" data-goto-player="{slug[e["player"]]}" style="--pc:{col(e["player"])}">'
        f'<span class="aw-ep-ph"><img data-ph-portrait="{escape(e["player"])}" alt=""></span>'
        f'<span class="aw-ep-tx"><span class="aw-ep-t">{ic(e["icon"], "aw-ep-ic")}{escape(e["title"])}</span>'
        f'<b class="aw-ep-n">{escape(e["player"])}</b>{_nick(e["player"], bios)}'
        f'<span class="aw-ep-v"><b>{escape(e["value"])}</b><small>{"1st in the league" if e["place"] == 1 else _ordinal(e["place"]) + " in the league"}</small></span>'
        f'<span class="aw-ep-w">{escape(e["why"])}</span></span></button>'
        for e in EV)
    return (f'<div class="aw-every"><div class="aw-sum-h">{ic("medal")}<h3>One award for every player</h3></div>'
            '<p class="aw-every-p">Each player’s best showing of the whole season. Every player gets one award and no award is given twice: '
            'awards go out place by place (every table’s leader first, then the runners-up), in the order listed under “How it is decided”, '
            'and when a table’s leader already holds an award the next player in that table takes it.</p>'
            f'<div class="aw-ep-grid">{cards}</div></div>')


# Award names and lines for the page: (name on the card, tagline, what the player did, in plain words).
# The measure behind each award is in every_player(); these only say it the way a trophy would.
STORY = {
    'pots': ('Player of the Season', 'The final boss', 'The strongest player in the league, after allowing for who they played with and against.'),
    'mvp': ('Day Dominator', 'Owns the day', 'Best player on court on more match days than anyone.'),
    'finish': ('Knockout King', 'Closes it out', 'The best win rate in the league once the knockout starts.'),
    'steady': ('Mr Consistent', 'Same level, every day', 'Varies least from one match day to the next.'),
    'attack': ('Point Machine', 'Points on demand', 'The side scores more points a match with this player on court than with anyone else.'),
    'rise': ('Rising Star', 'Hottest form right now', 'Recent form is further above the season level than anyone else’s.'),
    'back': ('Comeback King', 'Back from the brink', 'The biggest climb after the worst run of days of the season.'),
    'improved': ('Most Improved', 'Levelled up', 'The biggest step up from the first half of the season to the second.'),
    'bigmatch': ('Big-Match Player', 'Lives for the knockout', 'Wins more knockout matches than their teams were expected to: most dangerous when it matters.'),
    'clutch': ('Ice Cold', 'Wins the tight ones', 'Wins more of the close ones (3 points or fewer) than expected.'),
    'over': ('Overachiever', 'Beats the odds', 'Wins more often than their partners and opponents would suggest.'),
    'reliable': ('Mr Reliable', 'Never drops the easy ones', 'Wins the matches that should be won, against lower-rated pairs, more often than anyone.'),
    'giant': ('Giant Killer', 'Topples the favourites', 'Beats the strongest pairs more often than anyone expected.'),
    'work': ('Workhorse', 'Always on court', 'More matches played than anyone.'),
    'wins': ('Win Machine', 'Racks up the wins', 'More matches won than anyone.'),
}


def _aw_card(e, k, n, PL, E, col, slug, bios, hero=False):
    p = e['player']
    name, tag, line = STORY.get(e['key'], (e['title'], '', e['why']))
    x, est = PL[p], E[p]
    if e['place'] == 1:
        nxt = (f'Next best: <b>{escape(e["after"][0])}</b> ({escape(e["after"][1])})' if e['after'] else 'Nobody else qualifies.')
    else:
        led = _names([q for q, _ in e['ahead']])
        nxt = (f'<b>{escape(led)}</b> {"led" if len(e["ahead"]) == 1 else "were ahead in"} this table ({escape(", ".join(w for _, w in e["ahead"]))}) '
               f'but already {"has" if len(e["ahead"]) == 1 else "have"} an award, so it goes to {escape(p)}, '
               f'{_ordinal(e["place"])} in the league.')
    chips = [('Record', x['record']), ('Win %', _pct(x['win_pct'], 0)), ('Titles', x['titles']), ('Adjusted', _sg(est['adj']))]
    chip = ''.join(f'<span><small>{escape(str(a))}</small><b>{escape(str(b))}</b></span>' for a, b in chips)
    return (f'<article class="a7{" a7-hero" if hero else ""}" style="--pc:{col(p)}" data-tilt>'
            f'<div class="a7-in">'
            f'<div class="a7-ph"><img data-ph-portrait="{escape(p)}" alt=""><i class="a7-sheen"></i>'
            f'<span class="a7-no">{k}<small>/{n}</small></span></div>'
            f'<div class="a7-tx">'
            f'<p class="a7-kick">{ic(e["icon"], "a7-ic")}<span>{escape(tag)}</span></p>'
            f'<h3 class="a7-t">{escape(name)}</h3>'
            f'<button type="button" class="a7-n" data-goto-player="{slug[p]}">{escape(p)}</button>{_nick(p, bios)}'
            f'<p class="a7-v"><b>{escape(e["value"])}</b><small>{escape(e["what"])}</small></p>'
            f'<p class="a7-w">{escape(line)}</p>'
            f'<p class="a7-nx">{nxt}</p>'
            f'<div class="a7-st">{chip}</div>'
            f'</div></div></article>')


# The headline awards: the outright best on each measure, whoever it is (one player may win several).
# key: (what it is for, how the value reads, colour)
MAJOR = [
    ('pots', 'Highest adjusted strength', lambda v: f'{_sg(v)} a game', '#FFD23F'),
    ('mvp', 'Most daily MVP awards', lambda v: f'{v} MVP days', '#C6FF00'),
    ('attack', 'Highest points contribution', lambda v: f'{_f(v)} a match', '#FF6B4A'),
    ('steady', 'Lowest performance variation', lambda v: f'±{_f(v)} points a day', '#7EB6FF'),
    ('finish', 'Best knockout performance', lambda v: _pct(v), '#FF4D9A'),
    ('pair', 'Strongest qualifying pair', lambda v: f'{_pct(v, 0)} low-end win rate', '#B57BFF'),
]


def _major_html(A, col, slug):
    """Six trophy tiles: each award to whoever is best on its measure this season, worked out again on every rebuild."""
    by = {a['key']: a for a in A}
    tiles = []
    for k, crit, fmt, hue in MAJOR:
        a = by.get(k)
        if not a or not a['winners']:
            continue
        w = a['winners']
        who = [p for r in w for p in r['who']]
        who = list(dict.fromkeys(who))
        names = ' + '.join(who) if k == 'pair' else _names(who)
        av = ''.join(f'<img class="mj-av" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">' for p in who[:3])
        val = fmt(w[0][a['metric']])
        if k == 'pair':
            val = f'{w[0]["rec"]} together'
        ru = a['runner']
        nxt = (f'Next: <b>{escape(" + ".join(ru["who"]) if k == "pair" else _names(ru["who"]))}</b> ({escape(ru["rec"] + " together" if k == "pair" else fmt(ru[a["metric"]]))})' if ru else 'Nobody else qualifies')
        chips = ''.join(f'<span><small>{escape(str(x))}</small><b>{escape(str(y))}</b></span>' for x, y in a['stats'][:3])
        tiles.append(f'<button type="button" class="mj" data-goto-player="{slug[who[0]]}" style="--mc:{hue}">'
                     f'<span class="mj-top"><span class="mj-ic">{ic(a["icon"], "mj-i")}</span><span class="mj-t">{escape(a["title"])}</span></span>'
                     f'<span class="mj-c">{escape(crit)}</span>'
                     f'<span class="mj-w"><span class="mj-avs">{av}</span><span class="mj-n">{escape(names)}</span></span>'
                     f'<span class="mj-v">{escape(val)}</span>'
                     f'<span class="mj-st">{chips}</span>'
                     f'<span class="mj-why">{escape(a["why"])}</span>'
                     f'<span class="mj-nx">{nxt}{" · lead " + escape(a["gap"]) if a["gap"] and ru else ""}</span></button>')
    return (f'<div class="mj-wrap"><div class="aw-sum-h">{ic("trophy")}<h3>Major awards</h3><span class="a7-roll-k">best on each measure</span></div>'
            '<p class="aw-lede">Each award goes to whoever is best on its measure this season, so one player can win several. '
            'They are worked out again from the matches on every rebuild, so a winner changes as soon as someone else does better.</p>'
            f'<div class="mj-grid">{"".join(tiles)}</div></div>')


def awards_html(T, P, slug, col):
    """The season awards, as the Awards section of the Arena overview (#awards): one award for every player."""
    A = compute(T, P)
    EV = every_player(T, P, A)
    bios = SD.bios(P)
    PL = {x['player']: x for x in T['players']}
    E = {x['player']: x for x in T['estimates']}
    D = SD.days(T)
    # Player of the Season first, then the rest in the order the awards are handed out
    keys = list(STORY)
    EV = sorted(EV, key=lambda e: (e['key'] != 'pots', keys.index(e['key']) if e['key'] in keys else 99))
    n = len(EV)
    cards = ''.join(_aw_card(e, i + 1, n, PL, E, col, slug, bios, hero=(i == 0)) for i, e in enumerate(EV))
    roll = ''.join(
        f'<button type="button" class="a7-r" data-goto-player="{slug[e["player"]]}" style="--pc:{col(e["player"])}">'
        f'<img class="aw-av" data-ph-avatar="{escape(e["player"])}" alt=""><span><b>{escape(e["player"])}</b>'
        f'<em>{escape(STORY.get(e["key"], (e["title"],))[0])}</em></span></button>' for e in EV)
    order = ''.join(f'<li><b>{escape(STORY[k][0])}</b> — {escape(STORY[k][2])}</li>' for k in keys if k in STORY)
    return ('<section class="ar-block aw" id="awards"><div class="ar-head"><p class="ar-eyebrow">Achievements unlocked</p>'
            '<h2 class="ar-h">Season awards</h2></div>'
            + _major_html(A, col, slug) +
            f'<div class="aw-sum-h aw-every-h">{ic("medal")}<h3>One award for every player</h3><span class="a7-roll-k">{n} players · {n} awards</span></div>'
            f'<p class="aw-lede">Every player takes home one award for the thing they did best this season, up to {escape(SD.day_name(D[-1]))}. '
            'No player wins two here and no award is given twice.</p>'
            f'<div class="a7-grid">{cards}</div>'
            f'<div class="a7-roll"><div class="aw-sum-h">{ic("medal")}<h3>Award roll</h3><span class="a7-roll-k">{n} players · {n} awards</span></div>'
            f'<div class="a7-rolls">{roll}</div>'
            f'<details class="aw-rule"><summary>{ic("info")}How the awards are decided</summary>'
            '<p>Every award is a whole-season measure of performance, and each player needs a minimum amount of play to be eligible. The awards are handed out in the order below: '
            'first to every table’s leader, then to the runners-up, and so on. Each player can win only one award and each award goes to only one player, '
            'so when a table’s leader already holds an award, the next player in that table takes it (the card says so).</p>'
            f'<ol class="a7-order">{order}</ol></details></div>'
            '</section>')


AW_CSS = r"""
/* ================= season awards ceremony ================= */
.aw { --aw-gold: #f5c542; --aw-silver: #c9d3e0; --aw-bronze: #d08a4e; }
/* on the Arena overview: the season awards are the #awards section */
.ar-block.aw .aw-lede { margin: -4px 0 20px; max-width: 72ch; font-size: 13px; line-height: 1.55; color: var(--ar-mut); }
.ar-block.aw .a7-roll { margin-top: 18px; }
/* major awards: six trophy tiles, the outright best on each measure */
.mj-wrap { margin-bottom: 30px; }
.mj-wrap > .aw-sum-h, .aw-every-h { margin-bottom: 8px; }
.mj-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.mj { position: relative; display: grid; align-content: start; gap: 8px; min-width: 0; margin: 0; padding: 16px 16px 14px; text-align: left; cursor: pointer;
  font: inherit; color: var(--ar-fg); border-radius: 18px; border: 1px solid color-mix(in srgb, var(--mc) 35%, var(--ar-line));
  background: radial-gradient(120% 80% at 100% 0%, color-mix(in srgb, var(--mc) 14%, transparent), transparent 60%), linear-gradient(160deg, rgba(20, 30, 54, .72), rgba(7, 12, 24, .9));
  transition: transform .25s, border-color .25s, box-shadow .25s; }
.mj::before { content: ""; position: absolute; left: 16px; right: 16px; top: 0; height: 2px; border-radius: 2px; background: var(--mc); box-shadow: 0 0 14px var(--mc); }
.mj:hover { transform: translateY(-3px); border-color: var(--mc); box-shadow: 0 22px 44px -26px var(--mc); }
.mj:focus-visible { outline: 2px solid var(--mc); outline-offset: 3px; }
.mj-top { display: flex; align-items: center; gap: 10px; }
.mj-ic { display: grid; place-items: center; width: 34px; height: 34px; flex: none; border-radius: 10px; color: #0a0d14; background: var(--mc); }
.mj-i { width: 18px; height: 18px; }
.mj-t { font: 800 15px/1.15 var(--ar-h); letter-spacing: .04em; text-transform: uppercase; }
.mj-c { font-size: 11px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--mc); }
.mj-w { display: flex; align-items: center; gap: 10px; min-width: 0; margin-top: 2px; }
.mj-avs { display: flex; flex: none; }
.mj-av { width: 40px; height: 40px; border-radius: 50%; object-fit: cover; object-position: 50% 22%; background: #0D121B; border: 2px solid var(--pc, var(--mc)); }
.mj-av + .mj-av { margin-left: -12px; }
.mj-n { font: 800 18px/1.15 var(--ar-h); overflow-wrap: anywhere; }
.mj-v { font: 900 24px/1 var(--ar-h); color: var(--mc); font-variant-numeric: tabular-nums; }
.mj-st { display: flex; flex-wrap: wrap; gap: 6px; }
.mj-st span { display: grid; gap: 2px; padding: 5px 9px; border-radius: 10px; border: 1px solid var(--ar-line); background: rgba(255, 255, 255, .03); }
.mj-st small { font-size: 9px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.mj-st b { font: 800 12.5px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.mj-why { font-size: 12px; line-height: 1.5; color: var(--ar-mut); }
.mj-nx { font-size: 11px; color: var(--ar-mut); padding-top: 8px; border-top: 1px solid var(--ar-line); }
.mj-nx b { color: var(--ar-fg); }
@media (max-width: 1000px) { .mj-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) {
  .mj-grid { grid-template-columns: 1fr; gap: 10px; }
  .mj { padding: 14px 14px 12px; }
  .mj-v { font-size: 21px; }
}

.aw-ic { width: 16px; height: 16px; flex: none; }
.aw-tro { width: 26px; height: 26px; flex: none; color: var(--aw-gold); filter: drop-shadow(0 0 8px rgba(245, 197, 66, .45)); }
.aw-av { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc, var(--ar-line2)); flex: none; }
.aw-av.sm { width: 24px; height: 24px; }
.aw-season { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }
.aw-season div { display: grid; gap: 3px; padding: 12px 14px; border-radius: 14px; border: 1px solid var(--ar-line); background: linear-gradient(160deg, rgba(20, 30, 54, .7), rgba(7, 12, 24, .85)); }
.aw-season b { font: 900 22px/1 var(--ar-h); color: var(--ar-fg); font-variant-numeric: tabular-nums; }
.aw-season small { font-size: 10.5px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }

.aw-hero, .aw-card { position: relative; display: grid; align-content: start; gap: 14px; padding: 20px; border-radius: 22px; overflow: hidden; min-width: 0;
  border: 1px solid rgba(245, 197, 66, .28); background: radial-gradient(90% 60% at 100% 0%, rgba(245, 197, 66, .10), transparent 60%),
  linear-gradient(165deg, rgba(22, 31, 54, .82), rgba(7, 11, 22, .94)); box-shadow: var(--ar-shadow); transition: transform .25s ease, border-color .25s ease, box-shadow .25s ease; }
.aw-card:hover { transform: translateY(-3px); border-color: rgba(245, 197, 66, .55); box-shadow: 0 18px 44px rgba(0, 0, 0, .5), 0 0 0 1px rgba(245, 197, 66, .15); }
.aw-card::before, .aw-hero::before { content: ""; position: absolute; inset: 0 0 auto; height: 3px; background: linear-gradient(90deg, transparent, var(--aw-gold), transparent); }
.aw-top { display: flex; align-items: center; gap: 12px; }
.aw-top h3 { margin: 0; font: 900 17px/1.15 var(--ar-h); letter-spacing: .06em; text-transform: uppercase; color: var(--ar-fg); }
.aw-kind { margin: 0 0 3px; font-size: 10.5px; font-weight: 700; letter-spacing: .16em; text-transform: uppercase; color: var(--aw-gold); }
.aw-win { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 16px; align-items: center; }
.aw-phs { display: flex; gap: 8px; }
.aw-ph { width: 86px; aspect-ratio: 3 / 4; border-radius: 14px; overflow: hidden; background: #0D121B; border: 2px solid var(--aw-gold);
  box-shadow: 0 0 22px rgba(245, 197, 66, .25); }
.aw-card.pair .aw-ph { width: 70px; }
.aw-ph img { width: 100%; height: 100%; object-fit: cover; display: block; }
.aw-who { display: grid; gap: 8px; min-width: 0; }
.aw-name { justify-self: start; padding: 0; border: 0; background: none; cursor: pointer; text-align: left; font: 900 clamp(18px, 1.8vw, 22px)/1.1 var(--ar-h); letter-spacing: .03em; color: var(--ar-fg); }
.aw-name:hover, .aw-name:focus-visible { color: var(--aw-gold); }
.aw-nick { display: block; margin-top: 3px; font: italic 600 12.5px/1.2 inherit; letter-spacing: 0; color: var(--ar-mut); }
.aw-stats { display: flex; flex-wrap: wrap; gap: 6px 16px; }
.aw-stats span { display: grid; gap: 2px; }
.aw-stats small { font-size: 10px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.aw-stats b { font: 800 15px/1 var(--ar-h); color: var(--aw-gold); font-variant-numeric: tabular-nums; }
.aw-why { margin: 0; font-size: 13.5px; line-height: 1.55; color: var(--ar-fg); opacity: .92; }
.aw-gap { display: flex; align-items: center; gap: 8px; margin: 0; padding: 8px 12px; border-radius: 12px; background: rgba(245, 197, 66, .08); font-size: 12.5px; color: var(--ar-mut); }
.aw-gap .aw-ic { color: var(--aw-gold); }
.aw-gap b { color: var(--ar-fg); }
.aw-shared { margin: 0; font-size: 12px; font-weight: 700; color: var(--ar-lime); }
.aw-pod { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.aw-pl { display: grid; grid-template-columns: auto auto minmax(0, 1fr) auto; align-items: center; gap: 10px; padding: 6px 10px; border-radius: 11px; background: rgba(255, 255, 255, .03); font-size: 13px; }
.aw-medal { width: 22px; height: 22px; display: grid; place-items: center; border-radius: 50%; font: 900 11px/1 var(--ar-h); color: #0b0f18; }
.aw-pl.silver .aw-medal { background: linear-gradient(145deg, #eef2f7, var(--aw-silver)); }
.aw-pl.bronze .aw-medal { background: linear-gradient(145deg, #f0b27a, var(--aw-bronze)); }
.aw-avs { display: inline-flex; }
.aw-avs .aw-av + .aw-av { margin-left: -8px; }
.aw-pl-n { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.aw-pl b { font: 800 13px/1 var(--ar-h); font-variant-numeric: tabular-nums; }
.aw-rule summary { display: flex; align-items: center; gap: 6px; cursor: pointer; font-size: 12px; font-weight: 700; color: var(--ar-cyan); list-style: none; }
.aw-rule summary::-webkit-details-marker { display: none; }
.aw-rule p { margin: 8px 0 0; font-size: 12.5px; line-height: 1.5; color: var(--ar-mut); }
.aw-none { border-style: dashed; opacity: .8; }

/* hero */
.aw-hero { padding: 26px; border-color: rgba(245, 197, 66, .5); background: radial-gradient(70% 90% at 0% 0%, rgba(245, 197, 66, .18), transparent 60%),
  radial-gradient(60% 80% at 100% 100%, color-mix(in srgb, var(--pc) 16%, transparent), transparent 60%), linear-gradient(165deg, rgba(24, 33, 58, .9), rgba(6, 10, 20, .96)); }
.aw-hero .aw-top h3 { font-size: clamp(20px, 2.4vw, 28px); background: linear-gradient(90deg, #fff, var(--aw-gold)); -webkit-background-clip: text; background-clip: text; color: transparent; }
.aw-hero .aw-tro { width: 34px; height: 34px; }
.aw-hero .aw-ph { width: clamp(130px, 16vw, 190px); border-width: 3px; box-shadow: 0 0 40px rgba(245, 197, 66, .35); }
.aw-hero .aw-name { font-size: clamp(28px, 3.6vw, 44px); }
.aw-hero .aw-stats b { font-size: 20px; }
.aw-hero .aw-why { font-size: 15px; max-width: 70ch; }
.aw-hero .aw-pod { grid-template-columns: repeat(2, minmax(0, 1fr)); }

.aw-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.aw-grid > .aw-sum { grid-column: span 2; align-content: start; }

/* summary */
.aw-sum { display: grid; gap: 14px; padding: 20px; border-radius: 22px; border: 1px solid var(--ar-line); background: linear-gradient(165deg, rgba(22, 31, 54, .7), rgba(7, 11, 22, .9)); }
.aw-sum-h { display: flex; align-items: center; gap: 10px; color: var(--aw-gold); }
.aw-sum-h h3 { margin: 0; font: 900 16px/1 var(--ar-h); letter-spacing: .08em; text-transform: uppercase; color: var(--ar-fg); }
.aw-tallies { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
.aw-tally { display: grid; justify-items: center; gap: 4px; padding: 12px 6px; border-radius: 14px; border: 1px solid color-mix(in srgb, var(--pc) 40%, var(--ar-line));
  background: rgba(255, 255, 255, .03); font: inherit; color: var(--ar-fg); cursor: pointer; transition: transform .2s ease; }
.aw-tally:hover { transform: translateY(-2px); }
.aw-tally .aw-av { width: 42px; height: 42px; }
.aw-tally span { font: 700 12.5px/1.1 var(--ar-h); text-align: center; }
.aw-tally b { font: 900 24px/1 var(--ar-h); color: var(--aw-gold); }
.aw-tally small { font-size: 10px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.aw-tally.zero { opacity: .55; }
.aw-tally.zero b { color: var(--ar-mut); }
.aw-list { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px 20px; }
.aw-list li { display: flex; justify-content: space-between; gap: 12px; padding: 7px 0; border-bottom: 1px dashed var(--ar-line); font-size: 13px; color: var(--ar-mut); }
.aw-list b { color: var(--ar-fg); text-align: right; }

/* one award for every player */
.aw-every { display: grid; gap: 14px; padding: 20px; border-radius: 22px; border: 1px solid rgba(245, 197, 66, .3);
  background: radial-gradient(80% 60% at 50% 0%, rgba(245, 197, 66, .08), transparent 65%), linear-gradient(165deg, rgba(22, 31, 54, .75), rgba(7, 11, 22, .92)); }
.aw-every-p { margin: -4px 0 0; font-size: 13px; line-height: 1.5; color: var(--ar-mut); max-width: 90ch; }
.aw-ep-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
@media (max-width: 1100px) { .aw-ep-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.aw-ep { display: grid; grid-template-columns: 78px minmax(0, 1fr); gap: 14px; align-items: start; padding: 14px; border-radius: 16px; text-align: left; font: inherit; color: var(--ar-fg); cursor: pointer;
  border: 1px solid color-mix(in srgb, var(--pc) 35%, var(--ar-line)); background: radial-gradient(100% 80% at 0% 0%, color-mix(in srgb, var(--pc) 14%, transparent), transparent 65%), rgba(7, 12, 24, .6);
  transition: transform .2s ease, border-color .2s ease; }
.aw-ep:hover, .aw-ep:focus-visible { transform: translateY(-2px); border-color: var(--aw-gold); }
.aw-ep-ph { aspect-ratio: 3 / 4; border-radius: 12px; overflow: hidden; background: #0D121B; border: 2px solid var(--pc); }
.aw-ep.first .aw-ep-ph { border-color: var(--aw-gold); box-shadow: 0 0 18px rgba(245, 197, 66, .3); }
.aw-ep-ph img { width: 100%; height: 100%; object-fit: cover; display: block; }
.aw-ep-tx { display: grid; gap: 5px; min-width: 0; }
.aw-ep-t { display: flex; align-items: center; gap: 6px; font: 800 12px/1.2 var(--ar-h); letter-spacing: .08em; text-transform: uppercase; color: var(--aw-gold); }
.aw-ep-ic { width: 15px; height: 15px; flex: none; }
.aw-ep-n { font: 900 18px/1.1 var(--ar-h); letter-spacing: .03em; }
.aw-ep-v { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 8px; }
.aw-ep-v b { font: 900 17px/1 var(--ar-h); color: var(--pc); font-variant-numeric: tabular-nums; }
.aw-ep-v small { font-size: 10.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.aw-ep-w { font-size: 12.5px; line-height: 1.45; color: var(--ar-mut); }
.aw-tally em { font-style: normal; font-size: 10.5px; font-weight: 700; line-height: 1.2; text-align: center; color: var(--ar-lime); }
@media (max-width: 1100px) {
  .aw-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .aw-grid > article:last-of-type { grid-column: span 2; }
}
@media (max-width: 900px) {
  .aw-season { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .aw-tallies { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .aw-list { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 600px) {
  .aw-season { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .aw-grid { grid-template-columns: minmax(0, 1fr); }
  .aw-grid > .aw-sum, .aw-grid > article:last-of-type { grid-column: auto; }
  .aw-hero, .aw-card { padding: 16px; border-radius: 18px; }
  .aw-win { grid-template-columns: minmax(0, 1fr); }
  .aw-hero .aw-win { grid-template-columns: 110px minmax(0, 1fr); align-items: start; }
  .aw-hero .aw-ph { width: 110px; }
  .aw-hero .aw-pod { grid-template-columns: minmax(0, 1fr); }
  .aw-phs { justify-content: flex-start; }
  .aw-tallies { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .aw-every { padding: 14px; border-radius: 18px; }
  .aw-ep-grid { grid-template-columns: minmax(0, 1fr); }
  .aw-ep { grid-template-columns: 70px minmax(0, 1fr); }
}
@media (prefers-reduced-motion: reduce) { .aw-card, .aw-tally { transition: none; } }

/* ================= seven players, seven awards ================= */
.a7-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; perspective: 1400px; }
.a7 { position: relative; min-width: 0; border-radius: 22px; padding: 1.5px; transform-style: preserve-3d;
  background: linear-gradient(150deg, var(--pc), rgba(245, 197, 66, .55) 45%, rgba(255, 255, 255, .06) 70%, color-mix(in srgb, var(--pc) 60%, transparent));
  box-shadow: 0 24px 50px -28px #000, 0 0 0 1px rgba(255, 255, 255, .04); transition: transform .35s cubic-bezier(.2, .8, .2, 1), box-shadow .35s ease; }
.a7-in { position: relative; display: grid; grid-template-columns: 112px minmax(0, 1fr); gap: 16px; height: 100%; padding: 16px; border-radius: 20.5px; overflow: hidden;
  background: radial-gradient(90% 70% at 0% 0%, color-mix(in srgb, var(--pc) 22%, transparent), transparent 62%), radial-gradient(70% 60% at 100% 100%, rgba(245, 197, 66, .10), transparent 60%),
  linear-gradient(165deg, #141c2e, #070b15 85%); }
.a7-in::before { content: ""; position: absolute; inset: 0; pointer-events: none; opacity: .35;
  background: repeating-linear-gradient(0deg, rgba(255, 255, 255, .035) 0 1px, transparent 1px 4px); }
.a7-ph { position: relative; align-self: start; aspect-ratio: 3 / 4; border-radius: 14px; overflow: hidden; background: #0D121B; border: 2px solid var(--pc);
  box-shadow: 0 0 26px color-mix(in srgb, var(--pc) 35%, transparent); transform: translateZ(30px); }
.a7-ph img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: 50% 25%; }
.a7-sheen { position: absolute; inset: -20% auto -20% -60%; width: 50%; pointer-events: none; transform: skewX(-14deg);
  background: linear-gradient(90deg, transparent, rgba(255, 255, 255, .28), transparent); animation: a7-sheen 6s ease-in-out infinite; }
@keyframes a7-sheen { 0%, 70% { left: -60%; } 100% { left: 130%; } }
.a7-no { position: absolute; left: 6px; top: 6px; padding: 4px 6px 3px; border-radius: 7px; font: 900 12px/1 var(--ar-h); color: #05080e; background: linear-gradient(135deg, #FFE27A, #f5c542); }
.a7-no small { font-size: 9px; opacity: .7; }
.a7-tx { position: relative; display: grid; align-content: start; gap: 6px; min-width: 0; transform: translateZ(18px); }
.a7-kick { display: flex; align-items: center; gap: 6px; margin: 0; font: 800 10.5px/1.2 var(--ar-h); letter-spacing: .16em; text-transform: uppercase; color: var(--pc); }
.a7-ic { width: 15px; height: 15px; flex: none; color: #f5c542; filter: drop-shadow(0 0 6px rgba(245, 197, 66, .6)); }
.a7-t { margin: 0; font: 900 clamp(17px, 1.6vw, 21px)/1.1 var(--ar-h); letter-spacing: .05em; text-transform: uppercase;
  background: linear-gradient(90deg, #fff, #FFE27A 60%, #f5c542); -webkit-background-clip: text; background-clip: text; color: transparent; }
.a7-n { justify-self: start; padding: 0; border: 0; background: none; cursor: pointer; font: 800 16px/1.1 var(--ar-b, inherit); color: var(--ar-fg); text-align: left; }
.a7-n:hover, .a7-n:focus-visible { color: var(--pc); }
.a7 .aw-nick { margin-top: -4px; }
.a7-v { display: flex; align-items: baseline; flex-wrap: wrap; gap: 2px 8px; margin: 2px 0 0; }
.a7-v b { font: 900 22px/1 var(--ar-h); color: var(--pc); font-variant-numeric: tabular-nums; text-shadow: 0 0 18px color-mix(in srgb, var(--pc) 45%, transparent); }
.a7-v small { font-size: 11px; line-height: 1.3; color: var(--ar-mut); }
.a7-w { margin: 2px 0 0; font-size: 13px; line-height: 1.5; color: var(--ar-fg); opacity: .92; }
.a7-nx { margin: 0; padding: 7px 10px; border-radius: 10px; background: rgba(255, 255, 255, .04); border: 1px solid rgba(255, 255, 255, .06); font-size: 12px; line-height: 1.45; color: var(--ar-mut); }
.a7-nx b { color: var(--ar-fg); }
.a7-st { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; margin-top: 2px; }
.a7-st span { display: grid; gap: 3px; padding: 6px 4px; border-radius: 9px; text-align: center; background: rgba(0, 0, 0, .25); }
.a7-st small { font-size: 9px; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-mut); }
.a7-st b { font: 800 12.5px/1 var(--ar-h); color: var(--ar-fg); font-variant-numeric: tabular-nums; white-space: nowrap; }
/* Player of the Season: the full width */
.a7-hero { grid-column: 1 / -1; }
.a7-hero .a7-in { grid-template-columns: clamp(150px, 20vw, 230px) minmax(0, 1fr); gap: 24px; padding: 24px; }
.a7-hero .a7-t { font-size: clamp(24px, 3.4vw, 40px); }
.a7-hero .a7-n { font-size: clamp(20px, 2.4vw, 28px); font-family: var(--ar-h); letter-spacing: .04em; }
.a7-hero .a7-v b { font-size: clamp(26px, 3vw, 36px); }
.a7-hero .a7-w { font-size: 15px; max-width: 64ch; }
.a7-hero .a7-st { max-width: 520px; }
.a7-hero .a7-st b { font-size: 16px; }
.a7-hero::after { content: ""; position: absolute; inset: -40px -10% auto; height: 120px; pointer-events: none; z-index: -1;
  background: radial-gradient(50% 60% at 50% 100%, rgba(245, 197, 66, .25), transparent 70%); filter: blur(6px); }
@media (hover: hover) and (pointer: fine) {
  .a7:hover { box-shadow: 0 30px 60px -26px #000, 0 0 30px -6px color-mix(in srgb, var(--pc) 50%, transparent); }
}
/* roll */
.a7-roll { display: grid; gap: 14px; margin-top: 18px; padding: 18px; border-radius: 22px; border: 1px solid var(--ar-line); background: linear-gradient(165deg, rgba(22, 31, 54, .7), rgba(7, 11, 22, .9)); }
.a7-roll .aw-sum-h { flex-wrap: wrap; }
.a7-roll-k { margin-left: auto; font: 800 11px/1 var(--ar-h); letter-spacing: .14em; text-transform: uppercase; color: var(--ar-lime); }
.a7-rolls { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
.a7-r { display: grid; justify-items: center; gap: 6px; padding: 12px 6px; border-radius: 14px; border: 1px solid color-mix(in srgb, var(--pc) 45%, var(--ar-line));
  background: radial-gradient(90% 70% at 50% 0%, color-mix(in srgb, var(--pc) 16%, transparent), transparent 70%), rgba(255, 255, 255, .02); font: inherit; color: var(--ar-fg); cursor: pointer; text-align: center; transition: transform .2s ease; }
.a7-r:hover { transform: translateY(-3px); }
.a7-r .aw-av { width: 44px; height: 44px; }
.a7-r span { display: grid; gap: 3px; min-width: 0; }
.a7-r b { font: 800 12.5px/1.1 var(--ar-h); }
.a7-r em { font-style: normal; font-size: 11px; font-weight: 700; line-height: 1.2; color: #FFE27A; }
.a7-order { margin: 10px 0 0; padding-left: 20px; display: grid; gap: 5px; font-size: 12.5px; line-height: 1.45; color: var(--ar-mut); }
.a7-order b { color: var(--ar-fg); }
@media (max-width: 1100px) {
  .a7-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .a7-rolls { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
@media (max-width: 640px) {
  .a7-grid { grid-template-columns: minmax(0, 1fr); gap: 12px; }
  .a7-in, .a7-hero .a7-in { grid-template-columns: 96px minmax(0, 1fr); gap: 12px; padding: 13px; }
  .a7-hero .a7-in { grid-template-columns: 116px minmax(0, 1fr); }
  .a7-t { font-size: 16px; }
  .a7-hero .a7-t { font-size: 21px; }
  .a7-hero .a7-n { font-size: 18px; }
  .a7-hero .a7-v b { font-size: 24px; }
  .a7-hero .a7-w { font-size: 13.5px; }
  .a7-v b { font-size: 19px; }
  /* the story and stats use the card's full width under the photo */
  .a7-w, .a7-nx, .a7-st { grid-column: 1 / -1; }
  .a7-tx { display: contents; }
  .a7-tx > .a7-kick, .a7-tx > .a7-t, .a7-tx > .a7-n, .a7-tx > .aw-nick, .a7-tx > .a7-v { grid-column: 2; }
  .a7-ph { grid-row: 1 / span 4; }
  .a7-in { row-gap: 4px; align-content: start; }
  .a7-w { margin-top: 8px; }
  .a7-nx { margin-top: 4px; }
  .a7-st { margin-top: 4px; }
  .a7-st { gap: 4px; }
  .a7-st span { padding: 6px 2px; min-width: 0; }
  .a7-st small { font-size: 8.5px; letter-spacing: .04em; }
  .a7-st b { font-size: 11.5px; letter-spacing: 0; }
  .a7-hero .a7-st b { font-size: 13px; }
  .aw-season > div:nth-last-child(1 of :not(sr-fx)):nth-child(odd) { grid-column: 1 / -1; }
  .a7-roll { padding: 14px; border-radius: 18px; }
  .a7-rolls { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .a7-r { grid-template-columns: 38px minmax(0, 1fr); justify-items: start; align-items: center; text-align: left; padding: 9px 10px; }
  .a7-r .aw-av { width: 38px; height: 38px; }
  .a7-roll-k { margin-left: 0; width: 100%; }
}
@media (prefers-reduced-motion: reduce) { .a7-sheen { animation: none; display: none; } .a7, .a7-r { transition: none; } }
"""


if __name__ == '__main__':
    T = SD.load()
    P = ['Anto', 'Jothi Sai', 'John', 'Pawan', 'Dinesh', 'Pratap', 'Bhanu']
    for a in compute(T, P):
        print(f'\n== {a["title"]} ({a["measure"]}; eligible: {a["eligible"]})')
        print('   winner:', ' & '.join(_names(r['who']) for r in a['winners']), '| runner-up:', _names(a['runner']['who']) if a['runner'] else '-',
              '| third:', _names(a['third']['who']) if a['third'] else '-', '| gap:', a['gap'])
        for r in a['order'][:7]:
            print(f'   {r["place"]}. {_names(r["who"]):18}', ' '.join(f'{f}={r[f]:.3f}' for f, _ in a['keys']))
        for r in a['excluded'][:7]:
            print('   not eligible:', _names(r['who']), r.get('why_out') or '')
        print('   why:', a['why'])
    print()
    print('== One award for every player')
    for e in every_player(T, P):
        print(f'   {e["player"]:10} {e["title"]:22} {e["value"]:16} place {e["place"]} | {e["why"]}')
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
