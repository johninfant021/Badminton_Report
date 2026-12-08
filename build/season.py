<<<<<<< HEAD
"""Season history sections for the Arena site, drawn from season_data.py (which reads tables.json).

- milestones_html: "Coming up" milestone cards for the home page.
- history_html:    the History page: roll of honour, rivalries, records book, season story, how it works, player bios.
- profile_html:    a small rivalry strip (and the bio, if one is filled in) for each player's profile.
Nothing here holds a number of its own: every figure is computed from the match list on each rebuild.
"""
import math
from html import escape
import season_data as SD
import ranking as RK
import rating_fit as RF

MINUS = '−'


def _sg(x, d=0):
    return (f'{x:+.{d}f}' if d else f'{x:+d}').replace('-', MINUS)


def _av(p, col, cls='ss-av'):
    return f'<img class="{cls}" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">'


def _pair(ps, col, cls='ss-av'):
    return f'<span class="ss-pair">{"".join(_av(p, col, cls) for p in ps)}</span>'


def _names(ps):
    return ' + '.join(escape(p) for p in ps)


_I = {
    'trophy': '<path d="M8 21h8"/><path d="M12 17v4"/><path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3"/><path d="M7 5H4v2a3 3 0 0 0 3 3"/>',
    'flag': '<path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/>',
    'swords': '<path d="m14.5 17.5 6-6V4h-7.5l-6 6"/><path d="m13 19 6-6"/><path d="M16 16l4 4"/><path d="M9.5 17.5 3.5 11.5V4H11l6 6"/><path d="m11 19-6-6"/><path d="m8 16-4 4"/>',
    'handshake': '<path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.25L21 4"/><path d="m21 3 1 11h-2"/><path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3"/><path d="M3 4h8"/>',
    'skull': '<circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><path d="M8 20v2h8v-2"/><path d="m12.5 17-.5-1-.5 1h1z"/><path d="M16 20a2 2 0 0 0 1.56-3.25 8 8 0 1 0-11.12 0A2 2 0 0 0 8 20"/>',
    'ghost': '<path d="M9 10h.01"/><path d="M15 10h.01"/><path d="M12 2a8 8 0 0 0-8 8v12l3-3 2.5 2.5L12 19l2.5 2.5L17 19l3 3V10a8 8 0 0 0-8-8z"/>',
    'gap': '<path d="M3 12h4"/><path d="M17 12h4"/><path d="m7 8 4 4-4 4"/><path d="m17 8-4 4 4 4"/>',
    'up': '<path d="m18 15-6-6-6 6"/>',
    'down': '<path d="m6 9 6 6 6-6"/>',
    'fire': '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    'bolt': '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    'target': '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    'shield': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    'clock': '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    'star': '<path d="m12 2 3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>',
    'book': '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
    'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    'medal': '<circle cx="12" cy="15" r="6"/><path d="M8.5 9.5 6 2h4l2 5"/><path d="M15.5 9.5 18 2h-4l-2 5"/>',
}


def ic(n, cls='ss-ic'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{_I[n]}</svg>')


def _head(eyebrow, title, sid, lead=''):
    return (f'<div class="ar-head"><p class="ar-eyebrow">{eyebrow}</p><h2 class="ar-h" id="{sid}-h">{title}</h2></div>'
            + (f'<p class="ar-story">{lead}</p>' if lead else ''))


# ================================================================== milestones (home page)
def milestones_html(T, P, slug, col):
    rows = SD.milestones_each(T, P)
    if not rows:
        return ''
    cards = []
    for r in rows:
        p = r['player']
        soon = r['eta'] < 1
        when = 'could come next match day' if soon else f'about {math.ceil(r["eta"])} match days at the usual pace'
        cards.append(
            f'<button type="button" class="ms-card ar-reveal{" soon" if soon else ""}" data-goto-player="{slug[p]}" style="--pc:{col(p)}" '
            f'aria-label="{escape(p)}: {r["cur"]:,} {escape(r["label"].lower())}, {r["left"]:,} to go to {r["target"]:,}. Open profile">'
            f'<span class="ms-top">{_av(p, col, "ms-av")}<span class="ms-who"><b>{escape(p)}</b><small>{escape(r["label"])}</small></span>'
            f'<span class="ms-goal"><small>Target</small><b>{r["target"]:,}</b></span></span>'
            f'<span class="ms-num"><b>{r["cur"]:,}</b><span>{r["left"]:,} {escape(r["unit"])} to go</span></span>'
            f'<span class="ms-bar" role="progressbar" aria-valuemin="{r["prev"]}" aria-valuemax="{r["target"]}" aria-valuenow="{r["cur"]}">'
            f'<i style="--w:{r["pct"] * 100:.1f}%"></i></span>'
            f'<span class="ms-eta">{ic("clock")}{"Next milestone " if soon else ""}{when}</span></button>')
    return (f'<section class="ar-block ms" id="milestones">'
            + _head('Coming up', 'Player milestones', 'milestones',
                    'The next round number for every player, worked out from every recorded match. The bar runs from the last milestone to the next; '
                    '“usual pace” is the player’s season average per match day. Nearest first.')
            + f'<div class="ms-grid ms-all">{"".join(cards)}</div></section>')


# ================================================================== roll of honour
def _honours(T, P, slug, col):
    H = SD.honours(T, P)
    roll = H['roll']
    order = sorted(P, key=lambda p: (-H['titles'][p], -H['runner_up'][p], P.index(p)))
    podium = []
    for i, p in enumerate(order):
        t = H['titles'][p]
        cups = ''.join(ic('trophy', 'hn-cup') for _ in range(min(t, 12))) + (f'<em>+{t - 12}</em>' if t > 12 else '')
        podium.append(
            f'<button type="button" class="hn-p ar-reveal{" top" if i == 0 else ""}" data-goto-player="{slug[p]}" style="--pc:{col(p)}">'
            f'<span class="hn-rank">{i + 1}</span>{_av(p, col, "hn-av")}'
            f'<span class="hn-pn"><b>{escape(p)}</b><small>{H["runner_up"][p]} runner-up finish{"es" if H["runner_up"][p] != 1 else ""}'
            f'{f" · first title {escape(H["first"][p])}" if p in H["first"] else ""}</small></span>'
            f'<span class="hn-t"><b>{t}</b><small>title{"s" if t != 1 else ""}</small></span>'
            f'<span class="hn-cups" aria-hidden="true">{cups}</span></button>')
    pairs = ''.join(f'<li><span>{escape(k)}</span><b>{n}</b></li>' for k, n in H['pairs'][:5])
    weeks = {}
    for r in roll:
        weeks.setdefault(r['week'], []).append(r)
    blocks = []
    for w in sorted(weeks, reverse=True):
        rows = []
        for r in reversed(weeks[w]):
            latest = r is roll[-1]
            rows.append(
                f'<li class="hn-row{" latest" if latest else ""}">'
                f'<span class="hn-day"><b>Day {escape(r["day"].split()[1][1:])}</b>{"<em>Latest</em>" if latest else ""}</span>'
                f'<span class="hn-ch">{_pair(r["champs"], col)}<span><b>{_names(r["champs"])}</b>'
                f'<small>beat {_names(r["runners"])}</small></span></span>'
                f'<span class="hn-sc">{escape(r["score"])}</span>'
                + (f'<span class="hn-note">{escape(r["note"])}</span>' if r['note'] else '') + '</li>')
        blocks.append(f'<div class="hn-wk ar-reveal"><h3><span>Week {w}</span><small>{len(weeks[w])} final{"s" if len(weeks[w]) != 1 else ""}</small></h3>'
                      f'<ol>{"".join(rows)}</ol></div>')
    return (f'<div class="ar-block hn" id="hs-honours">'
            + _head('Champions roll of honour', 'Every final, every champion', 'hs-honours',
                    f'{len(roll)} match days, {len(roll)} finals. A title goes to both players of the pair that wins the day’s final. '
                    'Match dates are not recorded in the workbook, so each final is listed by week and day.')
            + f'<div class="hn-top"><div class="hn-podium">{"".join(podium)}</div>'
            f'<div class="hn-pairs ar-reveal"><h3>{ic("handshake")}Most titles as a pair</h3><ol>{pairs}</ol></div></div>'
            f'<div class="hn-roll">{"".join(blocks)}</div></div>')


# ================================================================== rivalries
def _rivals(T, P, slug, col):
    R = SD.rivalries(T, P)
    c = R['closest'][0]
    bp = R['best_pair']
    hero = (f'<div class="rv-hero ar-reveal">'
            f'<p class="rv-k">{ic("swords")}Rivalry of the season</p>'
            f'<div class="rv-vs"><span class="rv-side" style="--pc:{col(c["a"])}">{_av(c["a"], col, "rv-av")}<b>{escape(c["a"])}</b><em>{c["W"]}</em></span>'
            f'<span class="rv-mid">VS<small>{c["P"]} matches</small></span>'
            f'<span class="rv-side" style="--pc:{col(c["b"])}"><em>{c["L"]}</em><b>{escape(c["b"])}</b>{_av(c["b"], col, "rv-av")}</span></div>'
            f'<p class="rv-why">The closest record between two players who have met at least {SD.OPP_MIN} times on opposite sides: '
            f'{c["W"]}–{c["L"]}, and {_sg(c["dpm"], 2)} points a match for {escape(c["a"])}.'
            + (' Next closest: ' + ', '.join(f'{escape(x["a"])} v {escape(x["b"])} {x["W"]}–{x["L"]}' for x in R['closest'][1:]) + '.' if len(R['closest']) > 1 else '')
            + '</p></div>')
    pair = ''
    if bp:
        a, b = bp['a'], bp['b']
        pair = (f'<div class="rv-pairc ar-reveal"><p class="rv-k">{ic("handshake")}Best winning partnership</p>'
                f'<div class="rv-pp">{_pair([a, b], col, "rv-av")}<span><b>{escape(a)} + {escape(b)}</b>'
                f'<small>{bp["record"]} together · {_sg(bp["dpm"], 1)} points a match</small></span></div>'
                f'<p class="rv-why">Best win rate of any pair with at least {SD.PARTNER_MIN} matches together.</p></div>')
    cards = []
    for p in P:
        x = R['per'][p]
        lines = []
        if x['best']:
            b = x['best']
            lines.append(f'<li class="g">{ic("handshake")}<span><small>Best partner</small><b>{escape(b["partner"])}</b></span><em>{b["record"]}</em></li>')
        if x['nemesis']:
            n = x['nemesis']
            lines.append(f'<li class="r">{ic("skull")}<span><small>Toughest opponent</small><b>{escape(n["opponent"])}</b></span><em>{n["record"]}</em></li>')
        if x['favourite']:
            f = x['favourite']
            lines.append(f'<li class="c">{ic("target")}<span><small>Best record against</small><b>{escape(f["opponent"])}</b></span><em>{f["record"]}</em></li>')
        if x['bogey']:
            g = x['bogey']
            lines.append(f'<li class="a">{ic("ghost")}<span><small>Bogey opponent</small><b>{escape(g["opponent"])}</b></span>'
                         f'<em title="Wins below what partners and ratings predict">{_sg(g["vs_exp"], 1)} wins</em></li>')
        cards.append(f'<button type="button" class="rv-card ar-reveal" data-goto-player="{slug[p]}" style="--pc:{col(p)}">'
                     f'<span class="rv-ch">{_av(p, col)}<b>{escape(p)}</b></span><ul>{"".join(lines)}</ul></button>')
    return (f'<div class="ar-block rv" id="hs-rivals">'
            + _head('Rivalries & nemesis', 'Who wins with whom, and against whom', 'hs-rivals',
                    f'Records are match wins and losses. A partner counts after {SD.PARTNER_MIN} matches together, an opponent after {SD.OPP_MIN} matches against. '
                    'The bogey opponent is the one a player wins least against compared with what partners and ratings predict (shown when it is 2 wins or more).')
            + f'<div class="rv-top">{hero}{pair}</div><div class="rv-grid">{"".join(cards)}</div></div>')


# ================================================================== records book
def _where(m):
    return f'{escape(SD.day_name(m["day"]))} · {escape(m["label"])}'


def _records(T, P, slug, col):
    R = SD.records(T, P)
    tiles = []

    def tile(icn, title, value, unit, who, where, extra=''):
        tiles.append(f'<div class="rb-t ar-reveal"><p class="rb-k">{ic(icn)}{title}</p><p class="rb-v"><b>{value}</b>{unit}</p>'
                     f'<p class="rb-who">{who}</p><p class="rb-w">{where}</p>{extra}</div>')

    def more(items):
        return f'<p class="rb-x">Shared by {len(items)} matches.</p>' if len(items) > 1 else ''

    m = R['margin']['items'][0]
    tile('bolt', 'Biggest winning margin', R['margin']['value'], ' points', f'{_pair(m["win"], col)}{_names(m["win"])}',
         f'{m["ws"]}–{m["ls"]} v {_names(m["lose"])} · {_where(m)}', more(R['margin']['items']))
    m = R['lose_high']['items'][0]
    tile('shield', 'Highest score in a defeat', R['lose_high']['value'], ' points', f'{_pair(m["lose"], col)}{_names(m["lose"])}',
         f'lost {m["ws"]}–{m["ls"]} to {_names(m["win"])} · {_where(m)}', more(R['lose_high']['items']))
    if 'deuce' in R:
        m = R['deuce']['items'][0]
        tile('clock', 'Longest deuce', f'{m["ws"]}–{m["ls"]}', '', f'{_pair(m["win"], col)}{_names(m["win"])} won it',
             f'v {_names(m["lose"])} · {_where(m)}',
             f'<p class="rb-x">{R["deuce"]["value"]} points in one game. {R["deuce"]["count"]} games this season went past 20–20.</p>')
    st = R['streak']
    who = ', '.join(f'{_av(x["player"], col)}{escape(x["player"])}' for x in st['items'])
    where = '; '.join(f'{escape(x["start"])} to {escape(x["end"])}' if x['start'] != x['end'] else escape(x['start']) for x in st['items'])
    tile('fire', 'Longest winning streak', st['value'], ' wins in a row', who, where)
    dp = R['day_points']
    tile('target', 'Most points in one day', dp['value'], ' points', ', '.join(f'{_av(x["player"], col)}{escape(x["player"])}' for x in dp['items']),
         '; '.join(escape(SD.day_name(x['day'])) for x in dp['items']))
    dw = R['day_wins']
    tile('star', 'Most wins in one day', dw['value'], ' wins', ', '.join(f'{_av(x["player"], col)}{escape(x["player"])}' for x in dw['items']),
         '; '.join(escape(SD.day_name(x['day'])) for x in dw['items']) if len(dw['items']) <= 3 else f'{len(dw["items"])} times')
    tt = R['titles']
    tile('trophy', 'Most titles', tt['value'], ' titles', ', '.join(f'{_av(p, col)}{escape(p)}' for p in tt['items']), 'whole season')
    return (f'<div class="ar-block rb" id="hs-records">'
            + _head('Records book', 'Season records', 'hs-records', 'Worked out again from every match on each rebuild, so a new record shows up the day it is set.')
            + f'<div class="rb-grid">{"".join(tiles)}</div></div>')


# ================================================================== season story
def _story(T, P, slug, col):
    S = SD.story(T, P)
    seed = {(r['player'], r['day']): (r['seed'], r['field']) for r in T['daily'] if r['played']}
    items, prev_top = [], None
    for s in S:
        champs = ''.join(f'<li>{_pair(ps, col)}<span><small>{escape(d)}</small><b>{_names(ps)}</b></span><em>{escape(sc)}</em></li>'
                         for d, ps, sc in s['champs'])
        won = {p: sum(p in ps for _, ps, _ in s['champs']) for p in P}
        most, nf = max(won.values()), len(s['champs'])
        kings = [p for p in P if won[p] == most]
        bits = []
        if most >= 2 and nf > 1:
            how = f'both finals' if most == nf == 2 else f'all {nf} finals' if most == nf else f'{most} of the {nf} finals'
            bits.append(f'{" and ".join(escape(p) for p in kings)} won {how}.')
        t, t2 = s['top'], s['second']
        if t:
            stat = f'{t["W"]}–{t["L"]}, {_sg(t["diff"])} points'
            if prev_top == t['player'] and t2:
                bits.append(f'{escape(t["player"])} topped the week again ({stat}); best of the rest: {escape(t2["player"])} '
                            f'({t2["W"]}–{t2["L"]}, {_sg(t2["diff"])}).')
            else:
                bits.append(f'{escape(t["player"])} was the week’s best ({stat}).')
            prev_top = t['player']
        u = s['upset']
        # comeback: a champion from the lowest seed of the week
        low = None
        for d, ps, _ in s['champs']:
            for p in ps:
                sd = seed.get((p, d))
                if sd and sd[0] and sd[0] >= 4 and (not low or sd[0] > low[1]):
                    low = (p, sd[0], d, ps)
        if u and (u['rl'] - u['rw'] >= 3 or not low):
            m = u['m']
            bits.append(f'Upset of the week: {_names(m["win"])} (ratings {u["rw"]} combined) beat {_names(m["lose"])} ({u["rl"]}) '
                        f'{m["ws"]}–{m["ls"]} in {escape(m["day"])}.')
        elif low:
            mate = next(q for q in low[3] if q != low[0])
            bits.append(f'Comeback: {escape(low[0])} won {escape(low[2])} from seed {low[1]}, with {escape(mate)}.')
        if s['lead_was'] and s['leader'] != s['lead_was']:
            bits.append(f'{escape(s["leader"])} took over #1 in the overall ranking from {escape(s["lead_was"])}.')
        elif s['moves']:
            p, a, b = max(s['moves'], key=lambda x: (abs(x[1] - x[2]), x[1] > x[2]))
            bits.append(f'{escape(p)} {"climbed" if b < a else "dropped"} from #{a} to #{b} in the overall ranking.')
        latest = s is S[-1]
        items.append(
            f'<li class="sy-w ar-reveal{" latest" if latest else ""}"><span class="sy-dot" aria-hidden="true"></span>'
            f'<div class="sy-c"><h3>Week {s["week"]}<small>{len(s["days"])} day{"s" if len(s["days"]) != 1 else ""}{" · latest" if latest else ""}</small></h3>'
            f'<ul class="sy-ch">{champs}</ul><p>{" ".join(bits)}</p></div></li>')
    return (f'<div class="ar-block sy" id="hs-story">'
            + _head('Season story', 'Week by week', 'hs-story',
                    'Written from the results each week: the champions, the best player by points difference, the biggest upset on the day’s 1–5 ratings '
                    '(or the lowest seed to win a title), and the biggest move in the overall ranking.')
            + f'<ol class="sy-list">{"".join(items)}</ol></div>')


# ================================================================== how it works
def _how():
    w = ', '.join(f'{label} {int(wt * 100)}%' for _, label, wt, _ in RK.WEIGHTS)
    band = RF.BAND
    q = [
        ('star', 'Player ratings (1–5)',
         f'Before each match day every player gets a rating from 1 to 5, used to draw fair teams. It comes from recent results: every match margin is shared out '
         f'between the four players on court to find how many points a game each player is above or below the group average. Recent days count most: a day’s '
         f'weight halves every {RF.HALF_LIFE:g} match days. Within {band / 2:.2f} points of the average is a 3; every further {band:.2f} points is one level up or '
         f'down (4 or 2, then 5 or 1). A rating moves at most one step from one day to the next.'),
        ('medal', 'Overall ranking',
         f'One score out of 100 for each player: {w}. Recent form uses the last {RK.FORM_N} matches; the rest use the whole season. Each measure is first '
         f'scaled across the group (lowest 0, highest 100), then weighted and added up. Every ranking on the site uses this one calculation.'),
        ('bolt', 'Elo rating',
         'Everyone starts at 1500. Before each match the two teams’ average Elo says who should win; afterwards the winners take points from the losers, more for '
         'a surprise win and a little more for a big margin (a 5-point win counts normally). Both partners move by the same amount. Elo is updated match by match, '
         'in the order they were played.'),
        ('target', 'Adjusted strength',
         'How many points a game a player adds to a team, after allowing for partners and opponents. A fair answer to “was it the player or the partner?”: playing with '
         'strong partners or against weak opponents is accounted for, using every match of the season. +2 means about 2 points a game better than an average player; 0 is average.'),
        ('flag', 'Knockout seeding',
         'After the qualifier rounds the players are seeded by points difference, ties split by points scored. In the usual format seeds 1 and 2 go straight to '
         'the final; the next seeds play the eliminator, its points are added to their qualifier totals, and the best of them join the final. With fewer players '
         'the format is shorter; Match Day shows the exact rule for each day.'),
        ('trophy', 'Titles and awards',
         'A title is winning the day’s final, and both players of the winning pair get one. Season awards on the home page come from season numbers; the player '
         'tags come from the last match day only and change every day. Milestones and records on this page are counted straight from the matches.'),
    ]
    items = ''.join(f'<details class="hw-i ar-reveal"{" open" if i == 0 else ""}><summary>{ic(n)}<b>{t}</b></summary><p>{x}</p></details>'
                    for i, (n, t, x) in enumerate(q))
    return (f'<div class="ar-block hw" id="hs-how">'
            + _head('How it works', 'The numbers, in plain words', 'hs-how', 'New to the group? Start here. Tap a topic to open it.')
            + f'<div class="hw-list">{items}</div></div>')


# ================================================================== player bios
def _bios(P, slug, col):
    B = SD.bios(P)
    cards = []
    for p in P:
        b = B[p]
        filled = [(k, lab) for k, lab in SD.BIO_FIELDS if b[k]]
        if filled:
            nick = f'<span class="bo-nick">“{escape(b["nickname"])}”</span>' if b['nickname'] else ''
            rows = ''.join(f'<li><small>{lab}</small><span>{escape(b[k])}</span></li>' for k, lab in SD.BIO_FIELDS if b[k] and k not in ('nickname', 'intro'))
            intro = f'<p class="bo-in">{escape(b["intro"])}</p>' if b['intro'] else ''
            body = f'{nick}<ul>{rows}</ul>{intro}'
        else:
            body = '<p class="bo-empty">No bio yet. Nickname, playing style, favourite shot and a line about yourself can be added any time.</p>'
        cards.append(f'<button type="button" class="bo-card ar-reveal{"" if filled else " empty"}" data-goto-player="{slug[p]}" style="--pc:{col(p)}">'
                     f'<img class="bo-ph" data-ph-portrait="{escape(p)}" alt=""><span class="bo-b"><b class="bo-n">{escape(p)}</b>{body}</span></button>')
    return (f'<div class="ar-block bo" id="hs-bios">'
            + _head('Player bios', 'Meet the players', 'hs-bios',
                    'In the players’ own words. Bios are added by hand by the organiser (player-bios.json in the project folder); nothing here is made up.')
            + f'<div class="bo-grid">{"".join(cards)}</div></div>')


# ================================================================== the History page
def history_html(T, P, slug, col):
    jumps = [('hs-honours', 'Roll of honour'), ('hs-rivals', 'Rivalries'), ('hs-records', 'Records'), ('hs-story', 'Season story'),
             ('hs-how', 'How it works'), ('hs-bios', 'Bios')]
    nav = '<nav class="hs-jump" aria-label="On this page">' + ''.join(f'<a href="#{i}" data-hs-jump="{i}">{t}</a>' for i, t in jumps) + '</nav>'
    return ('<section class="bx-sec hs" id="history" data-panel="history" hidden>\n'
            '<h2>Season history</h2>\n'
            '<p class="bx-prose">Champions, rivalries, records and the story of the season, all worked out from the recorded matches and updated with every new match day.</p>\n'
            + nav + _honours(T, P, slug, col) + _rivals(T, P, slug, col) + _records(T, P, slug, col) + _story(T, P, slug, col)
            + _how() + _bios(P, slug, col) + '</section>\n')


HS_JS = r"""
(() => {
  // History page: the "on this page" links scroll inside the page without changing the view in the address bar
  document.addEventListener('click', (e) => {
    const a = e.target.closest('[data-hs-jump]'); if (!a) return;
    const t = document.getElementById(a.dataset.hsJump); if (!t) return;
    e.preventDefault(); t.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
})();
"""


# ================================================================== profile strip
def profile_html(T, P, p, col):
    R = SD.rivalries(T, P)['per'][p]
    H = SD.honours(T, P)
    b = SD.bios(P)[p]
    bits = []
    if R['best']:
        bits.append(f'<span class="pf-r g">{ic("handshake")}<small>Best partner</small><b>{escape(R["best"]["partner"])}</b><em>{R["best"]["record"]}</em></span>')
    if R['nemesis']:
        bits.append(f'<span class="pf-r r">{ic("skull")}<small>Toughest opponent</small><b>{escape(R["nemesis"]["opponent"])}</b><em>{R["nemesis"]["record"]}</em></span>')
    bits.append(f'<span class="pf-r c">{ic("trophy")}<small>Titles · runner-up</small><b>{H["titles"][p]} · {H["runner_up"][p]}</b>'
                f'<em>{"first title " + escape(H["first"][p]) if p in H["first"] else "no title yet"}</em></span>')
    bio = ''
    if any(b.values()):
        rows = ''.join(f'<span><small>{lab}</small>{escape(b[k])}</span>' for k, lab in SD.BIO_FIELDS if b[k] and k != 'intro')
        intro = f'<p>{escape(b["intro"])}</p>' if b['intro'] else ''
        bio = f'<div class="pf-bio">{rows}{intro}</div>'
    return f'<div class="pf-strip">{"".join(bits)}</div>{bio}'


# ================================================================== styles
SEASON_CSS = r"""
/* ================= season history: milestones, honours, rivalries, records, story, how-to, bios ================= */
.ss-ic { width: 16px; height: 16px; flex: none; }
.ss-av { width: 30px; height: 30px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc, var(--ar-line2)); flex: none; }
.ss-pair { display: inline-flex; flex: none; }
.ss-pair .ss-av + .ss-av, .ss-pair .rv-av + .rv-av { margin-left: -9px; }
.hs .ar-block { scroll-margin-top: 90px; }
.hs .ar-block + .ar-block { margin-top: 46px; }
.hs h3 { margin: 0; }

/* milestones */
.ms-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(255px, 1fr)); gap: 14px; }
/* one card per player: an even grid with no hole (7 players = a wide first card + 6) */
.ms-grid.ms-all { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.ms-grid.ms-all > .ms-card:first-child:nth-last-child(odd) { grid-column: span 2; }
@media (max-width: 1100px) { .ms-grid.ms-all { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .ms-grid.ms-all { grid-template-columns: 1fr; } .ms-grid.ms-all > .ms-card:first-child:nth-last-child(odd) { grid-column: auto; } }
.ms-card { position: relative; display: grid; gap: 12px; padding: 16px 16px 14px; text-align: left; color: var(--ar-fg); font: inherit; cursor: pointer; overflow: hidden;
  border-radius: 20px; background: radial-gradient(120% 90% at 100% 0%, color-mix(in srgb, var(--pc) 16%, transparent), transparent 62%), var(--ar-glass);
  border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); transition: transform .2s ease, border-color .2s ease; }
.ms-card:hover, .ms-card:focus-visible { transform: translateY(-2px); border-color: color-mix(in srgb, var(--pc) 55%, transparent); }
.ms-card.soon { border-color: color-mix(in srgb, var(--ar-lime) 45%, transparent); }
.ms-card.soon::after { content: "SOON"; position: absolute; top: 0; right: 0; padding: 5px 10px 5px 14px; font: 900 9.5px/1 var(--ar-h); letter-spacing: .16em;
  color: #0a0f00; background: var(--ar-lime); clip-path: polygon(8px 0, 100% 0, 100% 100%, 0 100%); }
.ms-top { display: flex; align-items: center; gap: 10px; }
.ms-av { width: 44px; height: 44px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc); background: #0D121B; box-shadow: 0 0 14px color-mix(in srgb, var(--pc) 40%, transparent); flex: none; }
.ms-who { display: grid; gap: 3px; min-width: 0; }
.ms-who b { font: 800 15px/1.1 var(--ar-h); letter-spacing: .04em; }
.ms-who small { font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.ms-goal { margin-left: auto; display: grid; justify-items: end; gap: 2px; padding-right: 4px; }
.ms-card.soon .ms-goal { padding-right: 40px; }
.ms-goal small { font-size: 10px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.ms-goal b { font: 900 18px/1 var(--ar-h); color: var(--ar-gold); }
.ms-num { display: flex; align-items: baseline; gap: 10px; }
.ms-num b { font: 900 clamp(30px, 3vw, 38px)/1 var(--ar-h); color: var(--pc); text-shadow: 0 0 18px color-mix(in srgb, var(--pc) 45%, transparent); font-variant-numeric: tabular-nums; }
.ms-num span { font-size: 13.5px; font-weight: 700; color: var(--ar-fg); }
.ms-bar { position: relative; height: 9px; border-radius: 99px; background: rgba(255, 255, 255, .07); overflow: hidden; }
.ms-bar i { position: absolute; inset: 0 auto 0 0; width: var(--w); border-radius: 99px; background: linear-gradient(90deg, color-mix(in srgb, var(--pc) 55%, transparent), var(--pc));
  box-shadow: 0 0 12px var(--pc); animation: ms-grow 1.1s var(--ar-ease) backwards; }
@keyframes ms-grow { from { width: 0; } }
.ms-eta { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ar-mut); }
.ms-eta .ss-ic { width: 14px; height: 14px; }

/* history page jump bar */
.hs-jump { display: flex; flex-wrap: wrap; gap: 8px; margin: 6px 0 26px; }
.hs-jump a { padding: 8px 14px; border-radius: 999px; border: 1px solid var(--ar-line2); background: rgba(255, 255, 255, .03); color: var(--ar-fg); text-decoration: none;
  font: 700 12px/1 var(--ar-h); letter-spacing: .1em; text-transform: uppercase; }
.hs-jump a:hover { border-color: var(--ar-cyan); color: var(--ar-cyan); }

/* roll of honour */
.hn-top { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); gap: 16px; align-items: start; }
.hn-podium { display: grid; gap: 8px; }
.hn-p { display: grid; grid-template-columns: 28px 44px minmax(0, 1fr) auto; grid-template-areas: "r a n t" "r a c c"; align-items: center; gap: 2px 12px; padding: 10px 14px;
  border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); color: var(--ar-fg); font: inherit; text-align: left; cursor: pointer; transition: border-color .2s ease; }
.hn-p:hover, .hn-p:focus-visible { border-color: color-mix(in srgb, var(--pc) 55%, transparent); }
.hn-p.top { background: radial-gradient(120% 140% at 0% 0%, rgba(255, 210, 63, .18), transparent 60%), var(--ar-glass); border-color: rgba(255, 210, 63, .45);
  box-shadow: 0 0 30px -10px rgba(255, 210, 63, .5); }
.hn-rank { grid-area: r; font: 900 18px/1 var(--ar-h); color: var(--ar-mut); text-align: center; }
.hn-p.top .hn-rank { color: var(--ar-gold); }
.hn-av { grid-area: a; width: 44px; height: 44px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc); background: #0D121B; }
.hn-pn { grid-area: n; display: grid; gap: 2px; min-width: 0; }
.hn-pn b { font: 800 15px/1.1 var(--ar-h); letter-spacing: .04em; }
.hn-pn small { font-size: 11.5px; color: var(--ar-mut); }
.hn-t { grid-area: t; display: flex; align-items: baseline; gap: 5px; }
.hn-t b { font: 900 26px/1 var(--ar-h); color: var(--ar-gold); }
.hn-t small { font-size: 11px; color: var(--ar-mut); text-transform: uppercase; letter-spacing: .12em; }
.hn-cups { grid-area: c; display: flex; flex-wrap: wrap; gap: 1px; color: var(--ar-gold); opacity: .85; }
.hn-cup { width: 13px; height: 13px; }
.hn-cups em { font: 800 10px/13px var(--ar-h); font-style: normal; margin-left: 3px; }
.hn-pairs { padding: 16px; border-radius: 18px; background: var(--ar-glass); border: 1px solid var(--ar-line); }
.hn-pairs h3, .rv-k { display: flex; align-items: center; gap: 8px; font: 800 12px/1.2 var(--ar-h); letter-spacing: .14em; text-transform: uppercase; color: var(--ar-cyan); margin: 0 0 10px; }
.hn-pairs ol { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; counter-reset: hp; }
.hn-pairs li { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-radius: 10px; background: rgba(255, 255, 255, .03); counter-increment: hp; font-size: 14px; }
.hn-pairs li::before { content: counter(hp); font: 900 12px/1 var(--ar-h); color: var(--ar-mut); width: 14px; }
.hn-pairs li b { margin-left: auto; font: 900 16px/1 var(--ar-h); color: var(--ar-gold); }
.hn-roll { display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 14px; margin-top: 6px; }
.hn-wk { padding: 14px; border-radius: 18px; background: linear-gradient(180deg, rgba(255, 210, 63, .06), transparent 40%), var(--ar-glass); border: 1px solid var(--ar-line); }
.hn-wk h3 { display: flex; align-items: baseline; gap: 10px; margin-bottom: 10px; font: 900 14px/1 var(--ar-h); letter-spacing: .16em; text-transform: uppercase; color: var(--ar-gold); }
.hn-wk h3 small { font: 600 11px/1 var(--b, inherit); letter-spacing: .06em; color: var(--ar-mut); text-transform: none; }
.hn-wk ol { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; }
.hn-row { display: grid; grid-template-columns: 54px minmax(0, 1fr) auto; align-items: center; gap: 4px 10px; padding: 8px 10px; border-radius: 12px; background: rgba(255, 255, 255, .03); }
.hn-row.latest { background: rgba(198, 255, 0, .07); box-shadow: inset 0 0 0 1px rgba(198, 255, 0, .35); }
.hn-day { display: grid; gap: 3px; }
.hn-day b { font: 800 11.5px/1 var(--ar-h); letter-spacing: .08em; text-transform: uppercase; color: var(--ar-mut); }
.hn-day em { font: 800 9px/1 var(--ar-h); font-style: normal; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-lime); }
.hn-ch { display: flex; align-items: center; gap: 9px; min-width: 0; }
.hn-ch > span:nth-last-child(1 of :not(sr-fx)) { display: grid; gap: 2px; min-width: 0; }
.hn-ch b { font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hn-ch small { font-size: 11.5px; color: var(--ar-mut); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hn-sc { font: 900 15px/1 var(--ar-h); color: var(--ar-gold); font-variant-numeric: tabular-nums; }
.hn-note { grid-column: 1 / -1; font-size: 11.5px; color: #FFB020; }

/* rivalries */
.rv-top { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 16px; }
.rv-hero, .rv-pairc { padding: 18px; border-radius: 20px; background: var(--ar-glass); border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); }
.rv-hero { background: radial-gradient(90% 120% at 50% 0%, rgba(255, 79, 163, .14), transparent 60%), var(--ar-glass); border-color: rgba(255, 79, 163, .35); }
.rv-vs { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 12px; margin: 6px 0 12px; }
.rv-side { display: flex; align-items: center; gap: 10px; min-width: 0; }
.rv-side:nth-last-child(1 of :not(sr-fx)) { justify-content: flex-end; }
.rv-side b { font: 800 clamp(14px, 1.6vw, 18px)/1.1 var(--ar-h); letter-spacing: .04em; }
.rv-side em { font: 900 clamp(30px, 4vw, 44px)/1 var(--ar-h); font-style: normal; color: var(--pc); text-shadow: 0 0 18px color-mix(in srgb, var(--pc) 50%, transparent); }
.rv-av { width: 52px; height: 52px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc, var(--ar-line2)); box-shadow: 0 0 16px color-mix(in srgb, var(--pc, #fff) 40%, transparent); flex: none; }
.rv-mid { display: grid; justify-items: center; gap: 4px; padding: 6px 10px; font: 900 15px/1 var(--ar-h); letter-spacing: .14em; color: #05080e;
  background: linear-gradient(90deg, var(--ar-cyan), #FF4FA3); border-radius: 10px; transform: skewX(-10deg); }
.rv-mid small { font: 700 9.5px/1 var(--ar-h); letter-spacing: .06em; }
.rv-why { margin: 0; font-size: 13px; line-height: 1.55; color: var(--ar-mut); }
.rv-pp { display: flex; align-items: center; gap: 12px; margin: 6px 0 12px; }
.rv-pp b { display: block; font: 800 17px/1.2 var(--ar-h); letter-spacing: .03em; }
.rv-pp small { font-size: 13px; color: var(--ar-lime); font-weight: 700; }
.rv-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.rv-card { display: grid; gap: 10px; padding: 14px; text-align: left; color: var(--ar-fg); font: inherit; cursor: pointer; border-radius: 18px;
  background: var(--ar-glass); border: 1px solid var(--ar-line); border-top: 3px solid var(--pc); transition: transform .2s ease; }
.rv-card:hover, .rv-card:focus-visible { transform: translateY(-2px); }
.rv-ch { display: flex; align-items: center; gap: 10px; }
.rv-ch b { font: 800 15px/1 var(--ar-h); letter-spacing: .04em; }
.rv-card ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; }
.rv-card li { display: grid; grid-template-columns: 18px minmax(0, 1fr) auto; align-items: center; gap: 8px; padding: 7px 9px; border-radius: 10px; background: rgba(255, 255, 255, .03); }
.rv-card li span { display: grid; gap: 1px; min-width: 0; }
.rv-card li small { font-size: 10.5px; letter-spacing: .08em; text-transform: uppercase; color: var(--ar-mut); }
.rv-card li b { font-size: 14px; }
.rv-card li em { font: 800 13px/1 var(--ar-h); font-style: normal; font-variant-numeric: tabular-nums; }
.rv-card li.g svg, .rv-card li.g em { color: var(--ar-lime); }
.rv-card li.r svg, .rv-card li.r em { color: #FF6B6B; }
.rv-card li.c svg, .rv-card li.c em { color: var(--ar-cyan); }
.rv-card li.a svg, .rv-card li.a em { color: #FFB020; }

/* records */
.rb-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; }
.rb-t { position: relative; display: grid; gap: 8px; align-content: start; padding: 16px; border-radius: 18px; overflow: hidden;
  background: linear-gradient(160deg, rgba(0, 217, 255, .08), transparent 45%), var(--ar-glass); border: 1px solid var(--ar-line); }
.rb-t::after { content: ""; position: absolute; top: 0; right: 0; width: 26px; height: 26px; background: linear-gradient(225deg, var(--ar-cyan) 0 50%, transparent 50%); opacity: .5; }
.rb-k { display: flex; align-items: center; gap: 8px; margin: 0; font: 800 11.5px/1.2 var(--ar-h); letter-spacing: .14em; text-transform: uppercase; color: var(--ar-cyan); }
.rb-v { margin: 0; font-size: 13px; color: var(--ar-mut); }
.rb-v b { font: 900 clamp(30px, 3.2vw, 40px)/1 var(--ar-h); color: var(--ar-fg); margin-right: 4px; }
.rb-who { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 0; font-weight: 700; font-size: 14px; }
.rb-who .ss-av { width: 26px; height: 26px; }
.rb-w { margin: 0; font-size: 12.5px; color: var(--ar-mut); line-height: 1.45; }
.rb-x { margin: 0; font-size: 12px; color: #9fb0c6; }

/* season story */
.sy-list { position: relative; margin: 0; padding: 0 0 0 30px; list-style: none; display: grid; gap: 14px; }
.sy-list::before { content: ""; position: absolute; left: 9px; top: 6px; bottom: 6px; width: 2px; background: linear-gradient(180deg, var(--ar-cyan), var(--ar-lime)); opacity: .5; }
.sy-w { position: relative; }
.sy-dot { position: absolute; left: -27px; top: 16px; width: 14px; height: 14px; border-radius: 50%; background: #0D121B; border: 2px solid var(--ar-cyan); }
.sy-w.latest .sy-dot { border-color: var(--ar-lime); background: var(--ar-lime); box-shadow: 0 0 12px var(--ar-lime); }
.sy-c { padding: 14px 16px; border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); }
.sy-w.latest .sy-c { border-color: rgba(198, 255, 0, .4); }
.sy-c h3 { display: flex; align-items: baseline; gap: 10px; font: 900 15px/1 var(--ar-h); letter-spacing: .14em; text-transform: uppercase; }
.sy-c h3 small { font: 600 11.5px/1 var(--b, inherit); letter-spacing: .04em; text-transform: none; color: var(--ar-mut); }
.sy-ch { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0; padding: 0; list-style: none; }
.sy-ch li { display: flex; align-items: center; gap: 7px; padding: 5px 10px 5px 6px; border-radius: 999px; background: rgba(255, 210, 63, .07); border: 1px solid rgba(255, 210, 63, .25); }
.sy-ch .ss-av { width: 24px; height: 24px; }
.sy-ch span { display: grid; gap: 1px; }
.sy-ch small { font-size: 9.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.sy-ch b { font-size: 12.5px; }
.sy-ch em { font: 800 11.5px/1 var(--ar-h); font-style: normal; color: var(--ar-gold); }
.sy-c p { margin: 0; font-size: 14px; line-height: 1.6; color: #C9D1DD; }

/* how it works */
.hw-list { display: grid; gap: 10px; max-width: 980px; }
.hw-i { border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); overflow: hidden; }
.hw-i summary { display: flex; align-items: center; gap: 10px; padding: 14px 16px; cursor: pointer; list-style: none; font: 800 14px/1.2 var(--ar-h); letter-spacing: .06em; }
.hw-i summary::-webkit-details-marker { display: none; }
.hw-i summary::after { content: "+"; margin-left: auto; font: 900 18px/1 var(--ar-h); color: var(--ar-cyan); transition: transform .2s ease; }
.hw-i[open] summary::after { transform: rotate(45deg); }
.hw-i summary .ss-ic { color: var(--ar-cyan); width: 18px; height: 18px; }
.hw-i[open] { border-color: rgba(0, 217, 255, .35); }
.hw-i p { margin: 0; padding: 0 16px 16px 44px; font-size: 14.5px; line-height: 1.65; color: #C9D1DD; }

/* bios */
.bo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
.bo-card { display: grid; grid-template-columns: 86px minmax(0, 1fr); gap: 14px; padding: 12px; text-align: left; color: var(--ar-fg); font: inherit; cursor: pointer;
  border-radius: 18px; background: var(--ar-glass); border: 1px solid var(--ar-line); transition: border-color .2s ease; }
.bo-card:hover, .bo-card:focus-visible { border-color: color-mix(in srgb, var(--pc) 55%, transparent); }
.bo-ph { width: 86px; aspect-ratio: 3 / 4; height: auto; border-radius: 12px; object-fit: cover; background: #0D121B; border: 1px solid color-mix(in srgb, var(--pc) 50%, transparent); }
.bo-b { display: grid; gap: 6px; align-content: start; min-width: 0; }
.bo-n { font: 800 16px/1.1 var(--ar-h); letter-spacing: .04em; }
.bo-nick { font: 700 13px/1.2 var(--ar-h); color: var(--pc); }
.bo-b ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 4px; }
.bo-b li { display: grid; gap: 1px; font-size: 13px; }
.bo-b li small { font-size: 10px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.bo-in { margin: 0; font-size: 13px; line-height: 1.5; color: #C9D1DD; }
.bo-empty { margin: 0; font-size: 12.5px; line-height: 1.5; color: var(--ar-mut); }
.bo-card.empty { border-style: dashed; }

/* profile strip */
.pf-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px; margin: 12px 0 4px; }
.pf-r { display: grid; grid-template-columns: 18px minmax(0, 1fr); grid-template-areas: "i k" "i b" "i e"; column-gap: 8px; align-items: center; padding: 9px 11px; border-radius: 12px;
  background: rgba(255, 255, 255, .03); border: 1px solid var(--ar-line); }
.pf-r .ss-ic { grid-area: i; }
.pf-r small { grid-area: k; font-size: 10px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.pf-r b { grid-area: b; font-size: 14.5px; }
.pf-r em { grid-area: e; font-style: normal; font-size: 12px; color: var(--ar-mut); }
.pf-r.g .ss-ic { color: var(--ar-lime); } .pf-r.r .ss-ic { color: #FF6B6B; } .pf-r.c .ss-ic { color: var(--ar-gold); }
.pf-bio { display: flex; flex-wrap: wrap; gap: 8px 18px; margin: 8px 0 4px; padding: 10px 12px; border-radius: 12px; border: 1px dashed var(--ar-line2); font-size: 13.5px; }
.pf-bio span { display: grid; gap: 1px; }
.pf-bio small { font-size: 10px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.pf-bio p { flex-basis: 100%; margin: 0; color: #C9D1DD; }

@media (max-width: 760px) {
  .hn-top, .rv-top { grid-template-columns: 1fr; }
  .hn-roll { grid-template-columns: 1fr; }
  .hn-row { grid-template-columns: 46px minmax(0, 1fr) auto; padding: 8px; }
  .rv-av { width: 42px; height: 42px; }
  .rv-side { gap: 7px; }
  .rv-side b { font-size: 12.5px; }
  .hw-i p { padding-left: 16px; }
  .sy-list { padding-left: 24px; }
  .sy-dot { left: -21px; }
  .sy-list::before { left: 6px; }
}
@media (max-width: 420px) {
  .rv-side { flex-direction: column; }
  .rv-side:nth-last-child(1 of :not(sr-fx)) { flex-direction: column-reverse; }
  .ms-grid, .rb-grid, .rv-grid, .bo-grid { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) { .ms-bar i { animation: none; } }
"""
=======
"""Season history sections for the Arena site, drawn from season_data.py (which reads tables.json).

- milestones_html: "Coming up" milestone cards for the home page.
- history_html:    the History page: roll of honour, rivalries, records book, season story, how it works, player bios.
- profile_html:    a small rivalry strip (and the bio, if one is filled in) for each player's profile.
Nothing here holds a number of its own: every figure is computed from the match list on each rebuild.
"""
import math
from html import escape
import season_data as SD
import ranking as RK
import rating_fit as RF

MINUS = '−'


def _sg(x, d=0):
    return (f'{x:+.{d}f}' if d else f'{x:+d}').replace('-', MINUS)


def _av(p, col, cls='ss-av'):
    return f'<img class="{cls}" data-ph-avatar="{escape(p)}" alt="" style="--pc:{col(p)}">'


def _pair(ps, col, cls='ss-av'):
    return f'<span class="ss-pair">{"".join(_av(p, col, cls) for p in ps)}</span>'


def _names(ps):
    return ' + '.join(escape(p) for p in ps)


_I = {
    'trophy': '<path d="M8 21h8"/><path d="M12 17v4"/><path d="M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3"/><path d="M7 5H4v2a3 3 0 0 0 3 3"/>',
    'flag': '<path d="M5 21V4"/><path d="M5 4h11l-2 4 2 4H5"/>',
    'swords': '<path d="m14.5 17.5 6-6V4h-7.5l-6 6"/><path d="m13 19 6-6"/><path d="M16 16l4 4"/><path d="M9.5 17.5 3.5 11.5V4H11l6 6"/><path d="m11 19-6-6"/><path d="m8 16-4 4"/>',
    'handshake': '<path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.25L21 4"/><path d="m21 3 1 11h-2"/><path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3"/><path d="M3 4h8"/>',
    'skull': '<circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><path d="M8 20v2h8v-2"/><path d="m12.5 17-.5-1-.5 1h1z"/><path d="M16 20a2 2 0 0 0 1.56-3.25 8 8 0 1 0-11.12 0A2 2 0 0 0 8 20"/>',
    'ghost': '<path d="M9 10h.01"/><path d="M15 10h.01"/><path d="M12 2a8 8 0 0 0-8 8v12l3-3 2.5 2.5L12 19l2.5 2.5L17 19l3 3V10a8 8 0 0 0-8-8z"/>',
    'gap': '<path d="M3 12h4"/><path d="M17 12h4"/><path d="m7 8 4 4-4 4"/><path d="m17 8-4 4 4 4"/>',
    'up': '<path d="m18 15-6-6-6 6"/>',
    'down': '<path d="m6 9 6 6 6-6"/>',
    'fire': '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.07-2.14-.22-4.05 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.15.43-2.29 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    'bolt': '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    'target': '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    'shield': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    'clock': '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    'star': '<path d="m12 2 3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>',
    'book': '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
    'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    'medal': '<circle cx="12" cy="15" r="6"/><path d="M8.5 9.5 6 2h4l2 5"/><path d="M15.5 9.5 18 2h-4l-2 5"/>',
}


def ic(n, cls='ss-ic'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{_I[n]}</svg>')


def _head(eyebrow, title, sid, lead=''):
    return (f'<div class="ar-head"><p class="ar-eyebrow">{eyebrow}</p><h2 class="ar-h" id="{sid}-h">{title}</h2></div>'
            + (f'<p class="ar-story">{lead}</p>' if lead else ''))


# ================================================================== milestones (home page)
def milestones_html(T, P, slug, col):
    rows = SD.milestones(T, P)
    if not rows:
        return ''
    cards = []
    for r in rows:
        p = r['player']
        soon = r['eta'] < 1
        when = 'could come next match day' if soon else f'about {math.ceil(r["eta"])} match days at the usual pace'
        cards.append(
            f'<button type="button" class="ms-card ar-reveal{" soon" if soon else ""}" data-goto-player="{slug[p]}" style="--pc:{col(p)}" '
            f'aria-label="{escape(p)}: {r["cur"]:,} {escape(r["label"].lower())}, {r["left"]:,} to go to {r["target"]:,}. Open profile">'
            f'<span class="ms-top">{_av(p, col, "ms-av")}<span class="ms-who"><b>{escape(p)}</b><small>{escape(r["label"])}</small></span>'
            f'<span class="ms-goal"><small>Target</small><b>{r["target"]:,}</b></span></span>'
            f'<span class="ms-num"><b>{r["cur"]:,}</b><span>{r["left"]:,} {escape(r["unit"])} to go</span></span>'
            f'<span class="ms-bar" role="progressbar" aria-valuemin="{r["prev"]}" aria-valuemax="{r["target"]}" aria-valuenow="{r["cur"]}">'
            f'<i style="--w:{r["pct"] * 100:.1f}%"></i></span>'
            f'<span class="ms-eta">{ic("clock")}{"Next milestone " if soon else ""}{when}</span></button>')
    return (f'<section class="ar-block ms" id="milestones">'
            + _head('Coming up', 'Player milestones', 'milestones',
                    'Round numbers within reach, worked out from every recorded match. The bar runs from the last milestone to the next; '
                    '“usual pace” is the player’s season average per match day.')
            + f'<div class="ms-grid">{"".join(cards)}</div></section>')


# ================================================================== roll of honour
def _honours(T, P, slug, col):
    H = SD.honours(T, P)
    roll = H['roll']
    order = sorted(P, key=lambda p: (-H['titles'][p], -H['runner_up'][p], P.index(p)))
    podium = []
    for i, p in enumerate(order):
        t = H['titles'][p]
        cups = ''.join(ic('trophy', 'hn-cup') for _ in range(min(t, 12))) + (f'<em>+{t - 12}</em>' if t > 12 else '')
        podium.append(
            f'<button type="button" class="hn-p ar-reveal{" top" if i == 0 else ""}" data-goto-player="{slug[p]}" style="--pc:{col(p)}">'
            f'<span class="hn-rank">{i + 1}</span>{_av(p, col, "hn-av")}'
            f'<span class="hn-pn"><b>{escape(p)}</b><small>{H["runner_up"][p]} runner-up finish{"es" if H["runner_up"][p] != 1 else ""}'
            f'{f" · first title {escape(H["first"][p])}" if p in H["first"] else ""}</small></span>'
            f'<span class="hn-t"><b>{t}</b><small>title{"s" if t != 1 else ""}</small></span>'
            f'<span class="hn-cups" aria-hidden="true">{cups}</span></button>')
    pairs = ''.join(f'<li><span>{escape(k)}</span><b>{n}</b></li>' for k, n in H['pairs'][:5])
    weeks = {}
    for r in roll:
        weeks.setdefault(r['week'], []).append(r)
    blocks = []
    for w in sorted(weeks, reverse=True):
        rows = []
        for r in reversed(weeks[w]):
            latest = r is roll[-1]
            rows.append(
                f'<li class="hn-row{" latest" if latest else ""}">'
                f'<span class="hn-day"><b>Day {escape(r["day"].split()[1][1:])}</b>{"<em>Latest</em>" if latest else ""}</span>'
                f'<span class="hn-ch">{_pair(r["champs"], col)}<span><b>{_names(r["champs"])}</b>'
                f'<small>beat {_names(r["runners"])}</small></span></span>'
                f'<span class="hn-sc">{escape(r["score"])}</span>'
                + (f'<span class="hn-note">{escape(r["note"])}</span>' if r['note'] else '') + '</li>')
        blocks.append(f'<div class="hn-wk ar-reveal"><h3><span>Week {w}</span><small>{len(weeks[w])} final{"s" if len(weeks[w]) != 1 else ""}</small></h3>'
                      f'<ol>{"".join(rows)}</ol></div>')
    return (f'<div class="ar-block hn" id="hs-honours">'
            + _head('Champions roll of honour', 'Every final, every champion', 'hs-honours',
                    f'{len(roll)} match days, {len(roll)} finals. A title goes to both players of the pair that wins the day’s final. '
                    'Match dates are not recorded in the workbook, so each final is listed by week and day.')
            + f'<div class="hn-top"><div class="hn-podium">{"".join(podium)}</div>'
            f'<div class="hn-pairs ar-reveal"><h3>{ic("handshake")}Most titles as a pair</h3><ol>{pairs}</ol></div></div>'
            f'<div class="hn-roll">{"".join(blocks)}</div></div>')


# ================================================================== rivalries
def _rivals(T, P, slug, col):
    R = SD.rivalries(T, P)
    c = R['closest'][0]
    bp = R['best_pair']
    hero = (f'<div class="rv-hero ar-reveal">'
            f'<p class="rv-k">{ic("swords")}Rivalry of the season</p>'
            f'<div class="rv-vs"><span class="rv-side" style="--pc:{col(c["a"])}">{_av(c["a"], col, "rv-av")}<b>{escape(c["a"])}</b><em>{c["W"]}</em></span>'
            f'<span class="rv-mid">VS<small>{c["P"]} matches</small></span>'
            f'<span class="rv-side" style="--pc:{col(c["b"])}"><em>{c["L"]}</em><b>{escape(c["b"])}</b>{_av(c["b"], col, "rv-av")}</span></div>'
            f'<p class="rv-why">The closest record between two players who have met at least {SD.OPP_MIN} times on opposite sides: '
            f'{c["W"]}–{c["L"]}, and {_sg(c["dpm"], 2)} points a match for {escape(c["a"])}.'
            + (' Next closest: ' + ', '.join(f'{escape(x["a"])} v {escape(x["b"])} {x["W"]}–{x["L"]}' for x in R['closest'][1:]) + '.' if len(R['closest']) > 1 else '')
            + '</p></div>')
    pair = ''
    if bp:
        a, b = bp['a'], bp['b']
        pair = (f'<div class="rv-pairc ar-reveal"><p class="rv-k">{ic("handshake")}Best winning partnership</p>'
                f'<div class="rv-pp">{_pair([a, b], col, "rv-av")}<span><b>{escape(a)} + {escape(b)}</b>'
                f'<small>{bp["record"]} together · {_sg(bp["dpm"], 1)} points a match</small></span></div>'
                f'<p class="rv-why">Best win rate of any pair with at least {SD.PARTNER_MIN} matches together.</p></div>')
    cards = []
    for p in P:
        x = R['per'][p]
        lines = []
        if x['best']:
            b = x['best']
            lines.append(f'<li class="g">{ic("handshake")}<span><small>Best partner</small><b>{escape(b["partner"])}</b></span><em>{b["record"]}</em></li>')
        if x['nemesis']:
            n = x['nemesis']
            lines.append(f'<li class="r">{ic("skull")}<span><small>Toughest opponent</small><b>{escape(n["opponent"])}</b></span><em>{n["record"]}</em></li>')
        if x['favourite']:
            f = x['favourite']
            lines.append(f'<li class="c">{ic("target")}<span><small>Best record against</small><b>{escape(f["opponent"])}</b></span><em>{f["record"]}</em></li>')
        if x['bogey']:
            g = x['bogey']
            lines.append(f'<li class="a">{ic("ghost")}<span><small>Bogey opponent</small><b>{escape(g["opponent"])}</b></span>'
                         f'<em title="Wins below what partners and ratings predict">{_sg(g["vs_exp"], 1)} wins</em></li>')
        cards.append(f'<button type="button" class="rv-card ar-reveal" data-goto-player="{slug[p]}" style="--pc:{col(p)}">'
                     f'<span class="rv-ch">{_av(p, col)}<b>{escape(p)}</b></span><ul>{"".join(lines)}</ul></button>')
    return (f'<div class="ar-block rv" id="hs-rivals">'
            + _head('Rivalries & nemesis', 'Who wins with whom, and against whom', 'hs-rivals',
                    f'Records are match wins and losses. A partner counts after {SD.PARTNER_MIN} matches together, an opponent after {SD.OPP_MIN} matches against. '
                    'The bogey opponent is the one a player wins least against compared with what partners and ratings predict (shown when it is 2 wins or more).')
            + f'<div class="rv-top">{hero}{pair}</div><div class="rv-grid">{"".join(cards)}</div></div>')


# ================================================================== records book
def _where(m):
    return f'{escape(SD.day_name(m["day"]))} · {escape(m["label"])}'


def _records(T, P, slug, col):
    R = SD.records(T, P)
    tiles = []

    def tile(icn, title, value, unit, who, where, extra=''):
        tiles.append(f'<div class="rb-t ar-reveal"><p class="rb-k">{ic(icn)}{title}</p><p class="rb-v"><b>{value}</b>{unit}</p>'
                     f'<p class="rb-who">{who}</p><p class="rb-w">{where}</p>{extra}</div>')

    def more(items):
        return f'<p class="rb-x">Shared by {len(items)} matches.</p>' if len(items) > 1 else ''

    m = R['margin']['items'][0]
    tile('bolt', 'Biggest winning margin', R['margin']['value'], ' points', f'{_pair(m["win"], col)}{_names(m["win"])}',
         f'{m["ws"]}–{m["ls"]} v {_names(m["lose"])} · {_where(m)}', more(R['margin']['items']))
    m = R['lose_high']['items'][0]
    tile('shield', 'Highest score in a defeat', R['lose_high']['value'], ' points', f'{_pair(m["lose"], col)}{_names(m["lose"])}',
         f'lost {m["ws"]}–{m["ls"]} to {_names(m["win"])} · {_where(m)}', more(R['lose_high']['items']))
    if 'deuce' in R:
        m = R['deuce']['items'][0]
        tile('clock', 'Longest deuce', f'{m["ws"]}–{m["ls"]}', '', f'{_pair(m["win"], col)}{_names(m["win"])} won it',
             f'v {_names(m["lose"])} · {_where(m)}',
             f'<p class="rb-x">{R["deuce"]["value"]} points in one game. {R["deuce"]["count"]} games this season went past 20–20.</p>')
    st = R['streak']
    who = ', '.join(f'{_av(x["player"], col)}{escape(x["player"])}' for x in st['items'])
    where = '; '.join(f'{escape(x["start"])} to {escape(x["end"])}' if x['start'] != x['end'] else escape(x['start']) for x in st['items'])
    tile('fire', 'Longest winning streak', st['value'], ' wins in a row', who, where)
    dp = R['day_points']
    tile('target', 'Most points in one day', dp['value'], ' points', ', '.join(f'{_av(x["player"], col)}{escape(x["player"])}' for x in dp['items']),
         '; '.join(escape(SD.day_name(x['day'])) for x in dp['items']))
    dw = R['day_wins']
    tile('star', 'Most wins in one day', dw['value'], ' wins', ', '.join(f'{_av(x["player"], col)}{escape(x["player"])}' for x in dw['items']),
         '; '.join(escape(SD.day_name(x['day'])) for x in dw['items']) if len(dw['items']) <= 3 else f'{len(dw["items"])} times')
    tt = R['titles']
    tile('trophy', 'Most titles', tt['value'], ' titles', ', '.join(f'{_av(p, col)}{escape(p)}' for p in tt['items']), 'whole season')
    return (f'<div class="ar-block rb" id="hs-records">'
            + _head('Records book', 'Season records', 'hs-records', 'Worked out again from every match on each rebuild, so a new record shows up the day it is set.')
            + f'<div class="rb-grid">{"".join(tiles)}</div></div>')


# ================================================================== season story
def _story(T, P, slug, col):
    S = SD.story(T, P)
    seed = {(r['player'], r['day']): (r['seed'], r['field']) for r in T['daily'] if r['played']}
    items, prev_top = [], None
    for s in S:
        champs = ''.join(f'<li>{_pair(ps, col)}<span><small>{escape(d)}</small><b>{_names(ps)}</b></span><em>{escape(sc)}</em></li>'
                         for d, ps, sc in s['champs'])
        won = {p: sum(p in ps for _, ps, _ in s['champs']) for p in P}
        most, nf = max(won.values()), len(s['champs'])
        kings = [p for p in P if won[p] == most]
        bits = []
        if most >= 2 and nf > 1:
            how = f'both finals' if most == nf == 2 else f'all {nf} finals' if most == nf else f'{most} of the {nf} finals'
            bits.append(f'{" and ".join(escape(p) for p in kings)} won {how}.')
        t, t2 = s['top'], s['second']
        if t:
            stat = f'{t["W"]}–{t["L"]}, {_sg(t["diff"])} points'
            if prev_top == t['player'] and t2:
                bits.append(f'{escape(t["player"])} topped the week again ({stat}); best of the rest: {escape(t2["player"])} '
                            f'({t2["W"]}–{t2["L"]}, {_sg(t2["diff"])}).')
            else:
                bits.append(f'{escape(t["player"])} was the week’s best ({stat}).')
            prev_top = t['player']
        u = s['upset']
        # comeback: a champion from the lowest seed of the week
        low = None
        for d, ps, _ in s['champs']:
            for p in ps:
                sd = seed.get((p, d))
                if sd and sd[0] and sd[0] >= 4 and (not low or sd[0] > low[1]):
                    low = (p, sd[0], d, ps)
        if u and (u['rl'] - u['rw'] >= 3 or not low):
            m = u['m']
            bits.append(f'Upset of the week: {_names(m["win"])} (ratings {u["rw"]} combined) beat {_names(m["lose"])} ({u["rl"]}) '
                        f'{m["ws"]}–{m["ls"]} in {escape(m["day"])}.')
        elif low:
            mate = next(q for q in low[3] if q != low[0])
            bits.append(f'Comeback: {escape(low[0])} won {escape(low[2])} from seed {low[1]}, with {escape(mate)}.')
        if s['lead_was'] and s['leader'] != s['lead_was']:
            bits.append(f'{escape(s["leader"])} took over #1 in the overall ranking from {escape(s["lead_was"])}.')
        elif s['moves']:
            p, a, b = max(s['moves'], key=lambda x: (abs(x[1] - x[2]), x[1] > x[2]))
            bits.append(f'{escape(p)} {"climbed" if b < a else "dropped"} from #{a} to #{b} in the overall ranking.')
        latest = s is S[-1]
        items.append(
            f'<li class="sy-w ar-reveal{" latest" if latest else ""}"><span class="sy-dot" aria-hidden="true"></span>'
            f'<div class="sy-c"><h3>Week {s["week"]}<small>{len(s["days"])} day{"s" if len(s["days"]) != 1 else ""}{" · latest" if latest else ""}</small></h3>'
            f'<ul class="sy-ch">{champs}</ul><p>{" ".join(bits)}</p></div></li>')
    return (f'<div class="ar-block sy" id="hs-story">'
            + _head('Season story', 'Week by week', 'hs-story',
                    'Written from the results each week: the champions, the best player by points difference, the biggest upset on the day’s 1–5 ratings '
                    '(or the lowest seed to win a title), and the biggest move in the overall ranking.')
            + f'<ol class="sy-list">{"".join(items)}</ol></div>')


# ================================================================== how it works
def _how():
    w = ', '.join(f'{label} {int(wt * 100)}%' for _, label, wt, _ in RK.WEIGHTS)
    band = RF.BAND
    q = [
        ('star', 'Player ratings (1–5)',
         f'Before each match day every player gets a rating from 1 to 5, used to draw fair teams. It comes from recent results: every match margin is shared out '
         f'between the four players on court to find how many points a game each player is above or below the group average. Recent days count most: a day’s '
         f'weight halves every {RF.HALF_LIFE:g} match days. Within {band / 2:.2f} points of the average is a 3; every further {band:.2f} points is one level up or '
         f'down (4 or 2, then 5 or 1). A rating moves at most one step from one day to the next.'),
        ('medal', 'Overall ranking',
         f'One score out of 100 for each player: {w}. Recent form uses the last {RK.FORM_N} matches; the rest use the whole season. Each measure is first '
         f'scaled across the group (lowest 0, highest 100), then weighted and added up. Every ranking on the site uses this one calculation.'),
        ('bolt', 'Elo rating',
         'Everyone starts at 1500. Before each match the two teams’ average Elo says who should win; afterwards the winners take points from the losers, more for '
         'a surprise win and a little more for a big margin (a 5-point win counts normally). Both partners move by the same amount. Elo is updated match by match, '
         'in the order they were played.'),
        ('target', 'Adjusted strength',
         'How many points a game a player adds to a team, after allowing for partners and opponents. A fair answer to “was it the player or the partner?”: playing with '
         'strong partners or against weak opponents is accounted for, using every match of the season. +2 means about 2 points a game better than an average player; 0 is average.'),
        ('flag', 'Knockout seeding',
         'After the qualifier rounds the players are seeded by points difference, ties split by points scored. In the usual format seeds 1 and 2 go straight to '
         'the final; the next seeds play the eliminator, its points are added to their qualifier totals, and the best of them join the final. With fewer players '
         'the format is shorter; Match Day shows the exact rule for each day.'),
        ('trophy', 'Titles and awards',
         'A title is winning the day’s final, and both players of the winning pair get one. Season awards on the home page come from season numbers; the player '
         'tags come from the last match day only and change every day. Milestones and records on this page are counted straight from the matches.'),
    ]
    items = ''.join(f'<details class="hw-i ar-reveal"{" open" if i == 0 else ""}><summary>{ic(n)}<b>{t}</b></summary><p>{x}</p></details>'
                    for i, (n, t, x) in enumerate(q))
    return (f'<div class="ar-block hw" id="hs-how">'
            + _head('How it works', 'The numbers, in plain words', 'hs-how', 'New to the group? Start here. Tap a topic to open it.')
            + f'<div class="hw-list">{items}</div></div>')


# ================================================================== player bios
def _bios(P, slug, col):
    B = SD.bios(P)
    cards = []
    for p in P:
        b = B[p]
        filled = [(k, lab) for k, lab in SD.BIO_FIELDS if b[k]]
        if filled:
            nick = f'<span class="bo-nick">“{escape(b["nickname"])}”</span>' if b['nickname'] else ''
            rows = ''.join(f'<li><small>{lab}</small><span>{escape(b[k])}</span></li>' for k, lab in SD.BIO_FIELDS if b[k] and k not in ('nickname', 'intro'))
            intro = f'<p class="bo-in">{escape(b["intro"])}</p>' if b['intro'] else ''
            body = f'{nick}<ul>{rows}</ul>{intro}'
        else:
            body = '<p class="bo-empty">No bio yet. Nickname, playing style, favourite shot and a line about yourself can be added any time.</p>'
        cards.append(f'<button type="button" class="bo-card ar-reveal{"" if filled else " empty"}" data-goto-player="{slug[p]}" style="--pc:{col(p)}">'
                     f'<img class="bo-ph" data-ph-portrait="{escape(p)}" alt=""><span class="bo-b"><b class="bo-n">{escape(p)}</b>{body}</span></button>')
    return (f'<div class="ar-block bo" id="hs-bios">'
            + _head('Player bios', 'Meet the players', 'hs-bios',
                    'In the players’ own words. Bios are added by hand by the organiser (player-bios.json in the project folder); nothing here is made up.')
            + f'<div class="bo-grid">{"".join(cards)}</div></div>')


# ================================================================== the History page
def history_html(T, P, slug, col):
    jumps = [('hs-honours', 'Roll of honour'), ('hs-rivals', 'Rivalries'), ('hs-records', 'Records'), ('hs-story', 'Season story'),
             ('hs-how', 'How it works'), ('hs-bios', 'Bios')]
    nav = '<nav class="hs-jump" aria-label="On this page">' + ''.join(f'<a href="#{i}" data-hs-jump="{i}">{t}</a>' for i, t in jumps) + '</nav>'
    return ('<section class="bx-sec hs" id="history" data-panel="history" hidden>\n'
            '<h2>Season history</h2>\n'
            '<p class="bx-prose">Champions, rivalries, records and the story of the season, all worked out from the recorded matches and updated with every new match day.</p>\n'
            + nav + _honours(T, P, slug, col) + _rivals(T, P, slug, col) + _records(T, P, slug, col) + _story(T, P, slug, col)
            + _how() + _bios(P, slug, col) + '</section>\n')


HS_JS = r"""
(() => {
  // History page: the "on this page" links scroll inside the page without changing the view in the address bar
  document.addEventListener('click', (e) => {
    const a = e.target.closest('[data-hs-jump]'); if (!a) return;
    const t = document.getElementById(a.dataset.hsJump); if (!t) return;
    e.preventDefault(); t.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
})();
"""


# ================================================================== profile strip
def profile_html(T, P, p, col):
    R = SD.rivalries(T, P)['per'][p]
    H = SD.honours(T, P)
    b = SD.bios(P)[p]
    bits = []
    if R['best']:
        bits.append(f'<span class="pf-r g">{ic("handshake")}<small>Best partner</small><b>{escape(R["best"]["partner"])}</b><em>{R["best"]["record"]}</em></span>')
    if R['nemesis']:
        bits.append(f'<span class="pf-r r">{ic("skull")}<small>Toughest opponent</small><b>{escape(R["nemesis"]["opponent"])}</b><em>{R["nemesis"]["record"]}</em></span>')
    bits.append(f'<span class="pf-r c">{ic("trophy")}<small>Titles · runner-up</small><b>{H["titles"][p]} · {H["runner_up"][p]}</b>'
                f'<em>{"first title " + escape(H["first"][p]) if p in H["first"] else "no title yet"}</em></span>')
    bio = ''
    if any(b.values()):
        rows = ''.join(f'<span><small>{lab}</small>{escape(b[k])}</span>' for k, lab in SD.BIO_FIELDS if b[k] and k != 'intro')
        intro = f'<p>{escape(b["intro"])}</p>' if b['intro'] else ''
        bio = f'<div class="pf-bio">{rows}{intro}</div>'
    return f'<div class="pf-strip">{"".join(bits)}</div>{bio}'


# ================================================================== styles
SEASON_CSS = r"""
/* ================= season history: milestones, honours, rivalries, records, story, how-to, bios ================= */
.ss-ic { width: 16px; height: 16px; flex: none; }
.ss-av { width: 30px; height: 30px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc, var(--ar-line2)); flex: none; }
.ss-pair { display: inline-flex; flex: none; }
.ss-pair .ss-av + .ss-av, .ss-pair .rv-av + .rv-av { margin-left: -9px; }
.hs .ar-block { scroll-margin-top: 90px; }
.hs .ar-block + .ar-block { margin-top: 46px; }
.hs h3 { margin: 0; }

/* milestones */
.ms-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(255px, 1fr)); gap: 14px; }
.ms-card { position: relative; display: grid; gap: 12px; padding: 16px 16px 14px; text-align: left; color: var(--ar-fg); font: inherit; cursor: pointer; overflow: hidden;
  border-radius: 20px; background: radial-gradient(120% 90% at 100% 0%, color-mix(in srgb, var(--pc) 16%, transparent), transparent 62%), var(--ar-glass);
  border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); transition: transform .2s ease, border-color .2s ease; }
.ms-card:hover, .ms-card:focus-visible { transform: translateY(-2px); border-color: color-mix(in srgb, var(--pc) 55%, transparent); }
.ms-card.soon { border-color: color-mix(in srgb, var(--ar-lime) 45%, transparent); }
.ms-card.soon::after { content: "SOON"; position: absolute; top: 0; right: 0; padding: 5px 10px 5px 14px; font: 900 9.5px/1 var(--ar-h); letter-spacing: .16em;
  color: #0a0f00; background: var(--ar-lime); clip-path: polygon(8px 0, 100% 0, 100% 100%, 0 100%); }
.ms-top { display: flex; align-items: center; gap: 10px; }
.ms-av { width: 44px; height: 44px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc); background: #0D121B; box-shadow: 0 0 14px color-mix(in srgb, var(--pc) 40%, transparent); flex: none; }
.ms-who { display: grid; gap: 3px; min-width: 0; }
.ms-who b { font: 800 15px/1.1 var(--ar-h); letter-spacing: .04em; }
.ms-who small { font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.ms-goal { margin-left: auto; display: grid; justify-items: end; gap: 2px; padding-right: 4px; }
.ms-card.soon .ms-goal { padding-right: 40px; }
.ms-goal small { font-size: 10px; letter-spacing: .14em; text-transform: uppercase; color: var(--ar-mut); }
.ms-goal b { font: 900 18px/1 var(--ar-h); color: var(--ar-gold); }
.ms-num { display: flex; align-items: baseline; gap: 10px; }
.ms-num b { font: 900 clamp(30px, 3vw, 38px)/1 var(--ar-h); color: var(--pc); text-shadow: 0 0 18px color-mix(in srgb, var(--pc) 45%, transparent); font-variant-numeric: tabular-nums; }
.ms-num span { font-size: 13.5px; font-weight: 700; color: var(--ar-fg); }
.ms-bar { position: relative; height: 9px; border-radius: 99px; background: rgba(255, 255, 255, .07); overflow: hidden; }
.ms-bar i { position: absolute; inset: 0 auto 0 0; width: var(--w); border-radius: 99px; background: linear-gradient(90deg, color-mix(in srgb, var(--pc) 55%, transparent), var(--pc));
  box-shadow: 0 0 12px var(--pc); animation: ms-grow 1.1s var(--ar-ease) backwards; }
@keyframes ms-grow { from { width: 0; } }
.ms-eta { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ar-mut); }
.ms-eta .ss-ic { width: 14px; height: 14px; }

/* history page jump bar */
.hs-jump { display: flex; flex-wrap: wrap; gap: 8px; margin: 6px 0 26px; }
.hs-jump a { padding: 8px 14px; border-radius: 999px; border: 1px solid var(--ar-line2); background: rgba(255, 255, 255, .03); color: var(--ar-fg); text-decoration: none;
  font: 700 12px/1 var(--ar-h); letter-spacing: .1em; text-transform: uppercase; }
.hs-jump a:hover { border-color: var(--ar-cyan); color: var(--ar-cyan); }

/* roll of honour */
.hn-top { display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); gap: 16px; align-items: start; }
.hn-podium { display: grid; gap: 8px; }
.hn-p { display: grid; grid-template-columns: 28px 44px minmax(0, 1fr) auto; grid-template-areas: "r a n t" "r a c c"; align-items: center; gap: 2px 12px; padding: 10px 14px;
  border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); color: var(--ar-fg); font: inherit; text-align: left; cursor: pointer; transition: border-color .2s ease; }
.hn-p:hover, .hn-p:focus-visible { border-color: color-mix(in srgb, var(--pc) 55%, transparent); }
.hn-p.top { background: radial-gradient(120% 140% at 0% 0%, rgba(255, 210, 63, .18), transparent 60%), var(--ar-glass); border-color: rgba(255, 210, 63, .45);
  box-shadow: 0 0 30px -10px rgba(255, 210, 63, .5); }
.hn-rank { grid-area: r; font: 900 18px/1 var(--ar-h); color: var(--ar-mut); text-align: center; }
.hn-p.top .hn-rank { color: var(--ar-gold); }
.hn-av { grid-area: a; width: 44px; height: 44px; border-radius: 50%; object-fit: cover; border: 2px solid var(--pc); background: #0D121B; }
.hn-pn { grid-area: n; display: grid; gap: 2px; min-width: 0; }
.hn-pn b { font: 800 15px/1.1 var(--ar-h); letter-spacing: .04em; }
.hn-pn small { font-size: 11.5px; color: var(--ar-mut); }
.hn-t { grid-area: t; display: flex; align-items: baseline; gap: 5px; }
.hn-t b { font: 900 26px/1 var(--ar-h); color: var(--ar-gold); }
.hn-t small { font-size: 11px; color: var(--ar-mut); text-transform: uppercase; letter-spacing: .12em; }
.hn-cups { grid-area: c; display: flex; flex-wrap: wrap; gap: 1px; color: var(--ar-gold); opacity: .85; }
.hn-cup { width: 13px; height: 13px; }
.hn-cups em { font: 800 10px/13px var(--ar-h); font-style: normal; margin-left: 3px; }
.hn-pairs { padding: 16px; border-radius: 18px; background: var(--ar-glass); border: 1px solid var(--ar-line); }
.hn-pairs h3, .rv-k { display: flex; align-items: center; gap: 8px; font: 800 12px/1.2 var(--ar-h); letter-spacing: .14em; text-transform: uppercase; color: var(--ar-cyan); margin: 0 0 10px; }
.hn-pairs ol { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; counter-reset: hp; }
.hn-pairs li { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-radius: 10px; background: rgba(255, 255, 255, .03); counter-increment: hp; font-size: 14px; }
.hn-pairs li::before { content: counter(hp); font: 900 12px/1 var(--ar-h); color: var(--ar-mut); width: 14px; }
.hn-pairs li b { margin-left: auto; font: 900 16px/1 var(--ar-h); color: var(--ar-gold); }
.hn-roll { display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 14px; margin-top: 6px; }
.hn-wk { padding: 14px; border-radius: 18px; background: linear-gradient(180deg, rgba(255, 210, 63, .06), transparent 40%), var(--ar-glass); border: 1px solid var(--ar-line); }
.hn-wk h3 { display: flex; align-items: baseline; gap: 10px; margin-bottom: 10px; font: 900 14px/1 var(--ar-h); letter-spacing: .16em; text-transform: uppercase; color: var(--ar-gold); }
.hn-wk h3 small { font: 600 11px/1 var(--b, inherit); letter-spacing: .06em; color: var(--ar-mut); text-transform: none; }
.hn-wk ol { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; }
.hn-row { display: grid; grid-template-columns: 54px minmax(0, 1fr) auto; align-items: center; gap: 4px 10px; padding: 8px 10px; border-radius: 12px; background: rgba(255, 255, 255, .03); }
.hn-row.latest { background: rgba(198, 255, 0, .07); box-shadow: inset 0 0 0 1px rgba(198, 255, 0, .35); }
.hn-day { display: grid; gap: 3px; }
.hn-day b { font: 800 11.5px/1 var(--ar-h); letter-spacing: .08em; text-transform: uppercase; color: var(--ar-mut); }
.hn-day em { font: 800 9px/1 var(--ar-h); font-style: normal; letter-spacing: .12em; text-transform: uppercase; color: var(--ar-lime); }
.hn-ch { display: flex; align-items: center; gap: 9px; min-width: 0; }
.hn-ch > span:nth-last-child(1 of :not(sr-fx)) { display: grid; gap: 2px; min-width: 0; }
.hn-ch b { font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hn-ch small { font-size: 11.5px; color: var(--ar-mut); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hn-sc { font: 900 15px/1 var(--ar-h); color: var(--ar-gold); font-variant-numeric: tabular-nums; }
.hn-note { grid-column: 1 / -1; font-size: 11.5px; color: #FFB020; }

/* rivalries */
.rv-top { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 16px; }
.rv-hero, .rv-pairc { padding: 18px; border-radius: 20px; background: var(--ar-glass); border: 1px solid var(--ar-line); box-shadow: var(--ar-shadow); }
.rv-hero { background: radial-gradient(90% 120% at 50% 0%, rgba(255, 79, 163, .14), transparent 60%), var(--ar-glass); border-color: rgba(255, 79, 163, .35); }
.rv-vs { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 12px; margin: 6px 0 12px; }
.rv-side { display: flex; align-items: center; gap: 10px; min-width: 0; }
.rv-side:nth-last-child(1 of :not(sr-fx)) { justify-content: flex-end; }
.rv-side b { font: 800 clamp(14px, 1.6vw, 18px)/1.1 var(--ar-h); letter-spacing: .04em; }
.rv-side em { font: 900 clamp(30px, 4vw, 44px)/1 var(--ar-h); font-style: normal; color: var(--pc); text-shadow: 0 0 18px color-mix(in srgb, var(--pc) 50%, transparent); }
.rv-av { width: 52px; height: 52px; border-radius: 50%; object-fit: cover; background: #0D121B; border: 2px solid var(--pc, var(--ar-line2)); box-shadow: 0 0 16px color-mix(in srgb, var(--pc, #fff) 40%, transparent); flex: none; }
.rv-mid { display: grid; justify-items: center; gap: 4px; padding: 6px 10px; font: 900 15px/1 var(--ar-h); letter-spacing: .14em; color: #05080e;
  background: linear-gradient(90deg, var(--ar-cyan), #FF4FA3); border-radius: 10px; transform: skewX(-10deg); }
.rv-mid small { font: 700 9.5px/1 var(--ar-h); letter-spacing: .06em; }
.rv-why { margin: 0; font-size: 13px; line-height: 1.55; color: var(--ar-mut); }
.rv-pp { display: flex; align-items: center; gap: 12px; margin: 6px 0 12px; }
.rv-pp b { display: block; font: 800 17px/1.2 var(--ar-h); letter-spacing: .03em; }
.rv-pp small { font-size: 13px; color: var(--ar-lime); font-weight: 700; }
.rv-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.rv-card { display: grid; gap: 10px; padding: 14px; text-align: left; color: var(--ar-fg); font: inherit; cursor: pointer; border-radius: 18px;
  background: var(--ar-glass); border: 1px solid var(--ar-line); border-top: 3px solid var(--pc); transition: transform .2s ease; }
.rv-card:hover, .rv-card:focus-visible { transform: translateY(-2px); }
.rv-ch { display: flex; align-items: center; gap: 10px; }
.rv-ch b { font: 800 15px/1 var(--ar-h); letter-spacing: .04em; }
.rv-card ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 6px; }
.rv-card li { display: grid; grid-template-columns: 18px minmax(0, 1fr) auto; align-items: center; gap: 8px; padding: 7px 9px; border-radius: 10px; background: rgba(255, 255, 255, .03); }
.rv-card li span { display: grid; gap: 1px; min-width: 0; }
.rv-card li small { font-size: 10.5px; letter-spacing: .08em; text-transform: uppercase; color: var(--ar-mut); }
.rv-card li b { font-size: 14px; }
.rv-card li em { font: 800 13px/1 var(--ar-h); font-style: normal; font-variant-numeric: tabular-nums; }
.rv-card li.g svg, .rv-card li.g em { color: var(--ar-lime); }
.rv-card li.r svg, .rv-card li.r em { color: #FF6B6B; }
.rv-card li.c svg, .rv-card li.c em { color: var(--ar-cyan); }
.rv-card li.a svg, .rv-card li.a em { color: #FFB020; }

/* records */
.rb-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; }
.rb-t { position: relative; display: grid; gap: 8px; align-content: start; padding: 16px; border-radius: 18px; overflow: hidden;
  background: linear-gradient(160deg, rgba(0, 217, 255, .08), transparent 45%), var(--ar-glass); border: 1px solid var(--ar-line); }
.rb-t::after { content: ""; position: absolute; top: 0; right: 0; width: 26px; height: 26px; background: linear-gradient(225deg, var(--ar-cyan) 0 50%, transparent 50%); opacity: .5; }
.rb-k { display: flex; align-items: center; gap: 8px; margin: 0; font: 800 11.5px/1.2 var(--ar-h); letter-spacing: .14em; text-transform: uppercase; color: var(--ar-cyan); }
.rb-v { margin: 0; font-size: 13px; color: var(--ar-mut); }
.rb-v b { font: 900 clamp(30px, 3.2vw, 40px)/1 var(--ar-h); color: var(--ar-fg); margin-right: 4px; }
.rb-who { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 0; font-weight: 700; font-size: 14px; }
.rb-who .ss-av { width: 26px; height: 26px; }
.rb-w { margin: 0; font-size: 12.5px; color: var(--ar-mut); line-height: 1.45; }
.rb-x { margin: 0; font-size: 12px; color: #9fb0c6; }

/* season story */
.sy-list { position: relative; margin: 0; padding: 0 0 0 30px; list-style: none; display: grid; gap: 14px; }
.sy-list::before { content: ""; position: absolute; left: 9px; top: 6px; bottom: 6px; width: 2px; background: linear-gradient(180deg, var(--ar-cyan), var(--ar-lime)); opacity: .5; }
.sy-w { position: relative; }
.sy-dot { position: absolute; left: -27px; top: 16px; width: 14px; height: 14px; border-radius: 50%; background: #0D121B; border: 2px solid var(--ar-cyan); }
.sy-w.latest .sy-dot { border-color: var(--ar-lime); background: var(--ar-lime); box-shadow: 0 0 12px var(--ar-lime); }
.sy-c { padding: 14px 16px; border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); }
.sy-w.latest .sy-c { border-color: rgba(198, 255, 0, .4); }
.sy-c h3 { display: flex; align-items: baseline; gap: 10px; font: 900 15px/1 var(--ar-h); letter-spacing: .14em; text-transform: uppercase; }
.sy-c h3 small { font: 600 11.5px/1 var(--b, inherit); letter-spacing: .04em; text-transform: none; color: var(--ar-mut); }
.sy-ch { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0; padding: 0; list-style: none; }
.sy-ch li { display: flex; align-items: center; gap: 7px; padding: 5px 10px 5px 6px; border-radius: 999px; background: rgba(255, 210, 63, .07); border: 1px solid rgba(255, 210, 63, .25); }
.sy-ch .ss-av { width: 24px; height: 24px; }
.sy-ch span { display: grid; gap: 1px; }
.sy-ch small { font-size: 9.5px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.sy-ch b { font-size: 12.5px; }
.sy-ch em { font: 800 11.5px/1 var(--ar-h); font-style: normal; color: var(--ar-gold); }
.sy-c p { margin: 0; font-size: 14px; line-height: 1.6; color: #C9D1DD; }

/* how it works */
.hw-list { display: grid; gap: 10px; max-width: 980px; }
.hw-i { border-radius: 16px; background: var(--ar-glass); border: 1px solid var(--ar-line); overflow: hidden; }
.hw-i summary { display: flex; align-items: center; gap: 10px; padding: 14px 16px; cursor: pointer; list-style: none; font: 800 14px/1.2 var(--ar-h); letter-spacing: .06em; }
.hw-i summary::-webkit-details-marker { display: none; }
.hw-i summary::after { content: "+"; margin-left: auto; font: 900 18px/1 var(--ar-h); color: var(--ar-cyan); transition: transform .2s ease; }
.hw-i[open] summary::after { transform: rotate(45deg); }
.hw-i summary .ss-ic { color: var(--ar-cyan); width: 18px; height: 18px; }
.hw-i[open] { border-color: rgba(0, 217, 255, .35); }
.hw-i p { margin: 0; padding: 0 16px 16px 44px; font-size: 14.5px; line-height: 1.65; color: #C9D1DD; }

/* bios */
.bo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
.bo-card { display: grid; grid-template-columns: 86px minmax(0, 1fr); gap: 14px; padding: 12px; text-align: left; color: var(--ar-fg); font: inherit; cursor: pointer;
  border-radius: 18px; background: var(--ar-glass); border: 1px solid var(--ar-line); transition: border-color .2s ease; }
.bo-card:hover, .bo-card:focus-visible { border-color: color-mix(in srgb, var(--pc) 55%, transparent); }
.bo-ph { width: 86px; aspect-ratio: 3 / 4; height: auto; border-radius: 12px; object-fit: cover; background: #0D121B; border: 1px solid color-mix(in srgb, var(--pc) 50%, transparent); }
.bo-b { display: grid; gap: 6px; align-content: start; min-width: 0; }
.bo-n { font: 800 16px/1.1 var(--ar-h); letter-spacing: .04em; }
.bo-nick { font: 700 13px/1.2 var(--ar-h); color: var(--pc); }
.bo-b ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 4px; }
.bo-b li { display: grid; gap: 1px; font-size: 13px; }
.bo-b li small { font-size: 10px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.bo-in { margin: 0; font-size: 13px; line-height: 1.5; color: #C9D1DD; }
.bo-empty { margin: 0; font-size: 12.5px; line-height: 1.5; color: var(--ar-mut); }
.bo-card.empty { border-style: dashed; }

/* profile strip */
.pf-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px; margin: 12px 0 4px; }
.pf-r { display: grid; grid-template-columns: 18px minmax(0, 1fr); grid-template-areas: "i k" "i b" "i e"; column-gap: 8px; align-items: center; padding: 9px 11px; border-radius: 12px;
  background: rgba(255, 255, 255, .03); border: 1px solid var(--ar-line); }
.pf-r .ss-ic { grid-area: i; }
.pf-r small { grid-area: k; font-size: 10px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.pf-r b { grid-area: b; font-size: 14.5px; }
.pf-r em { grid-area: e; font-style: normal; font-size: 12px; color: var(--ar-mut); }
.pf-r.g .ss-ic { color: var(--ar-lime); } .pf-r.r .ss-ic { color: #FF6B6B; } .pf-r.c .ss-ic { color: var(--ar-gold); }
.pf-bio { display: flex; flex-wrap: wrap; gap: 8px 18px; margin: 8px 0 4px; padding: 10px 12px; border-radius: 12px; border: 1px dashed var(--ar-line2); font-size: 13.5px; }
.pf-bio span { display: grid; gap: 1px; }
.pf-bio small { font-size: 10px; letter-spacing: .1em; text-transform: uppercase; color: var(--ar-mut); }
.pf-bio p { flex-basis: 100%; margin: 0; color: #C9D1DD; }

@media (max-width: 760px) {
  .hn-top, .rv-top { grid-template-columns: 1fr; }
  .hn-roll { grid-template-columns: 1fr; }
  .hn-row { grid-template-columns: 46px minmax(0, 1fr) auto; padding: 8px; }
  .rv-av { width: 42px; height: 42px; }
  .rv-side { gap: 7px; }
  .rv-side b { font-size: 12.5px; }
  .hw-i p { padding-left: 16px; }
  .sy-list { padding-left: 24px; }
  .sy-dot { left: -21px; }
  .sy-list::before { left: 6px; }
}
@media (max-width: 420px) {
  .rv-side { flex-direction: column; }
  .rv-side:nth-last-child(1 of :not(sr-fx)) { flex-direction: column-reverse; }
  .ms-grid, .rb-grid, .rv-grid, .bo-grid { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) { .ms-bar i { animation: none; } }
"""
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
