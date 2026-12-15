"""Match Day fixture optimizer: the numbers it needs (Python) and the search itself (JS, runs on the organiser's phone).

strength_parts()  each player's strength for the draw, on the 1-5 rating scale, from numbers the site already has.
                  Nothing here is a new rating: it only puts the existing ones on one scale and weighs them.
pair_history()    counted from the match log: partners, opponents and team-against-team meetings.
FIX_JS            the search, the checks and the fixture card; matchday.py puts it inside the Match Day script.

Weights (user's optimizer brief, 2026-12-15): last session's rating 30%, Elo 30%, last-10 form 20%, leaderboard score 20%
(that score already holds win %, Elo, adjusted strength, titles and form in the leaderboard's own proportions).
Tested on every match from the tenth day on, using only what was known before each day (277 matches): this blend follows
the real margins better than the 70% rating + 30% form used before (correlation .59 against .56), and one point of
strength is worth about two points on the scoreboard.
"""
import itertools

PARTS = (('r', 30), ('e', 30), ('f', 20), ('o', 20))   # rating, Elo, last-10 form, overall leaderboard score


def strength_parts(e, rating):
    """The four inputs on the 1-5 scale. Elo and the leaderboard score use the leaderboard's own 0-100 group scale."""
    five = lambda v: round(1 + 4 * float(v) / 100, 2)
    form = round(max(1.0, min(5.0, 3 + float(e['form10']) / 2)), 2)   # 0 = played as expected = 3; two points a match = one step
    return dict(r=rating, e=five(e['ov_elo']), f=form, o=five(e['overall']),
                elo=e['elo'], ov=e['overall'], l10=e['form10_record'])


def pair_history(matches, players):
    """Counts from the match log. Keys are 'A|B' with the names in order; teams as 'A|B#C|D'."""
    key = lambda x, y: '|'.join(sorted((x, y)))
    team = lambda s: s.split(' + ')
    days, there = [], {}
    part, opp, clash, last, last_opp = {}, {}, {}, {}, {}
    for m in matches:
        if m['day'] not in days:
            days.append(m['day'])
        a, b = team(m['team_a']), team(m['team_b'])
        for n in a + b:
            there.setdefault(n, set()).add(m['day'])
        ka, kb = key(*a), key(*b)
        for k in (ka, kb):
            part[k] = part.get(k, 0) + 1
            last[k] = m['day']
        for x in a:
            for y in b:
                opp[key(x, y)] = opp.get(key(x, y), 0) + 1
                last_opp[key(x, y)] = m['day']
        c = '#'.join(sorted((ka, kb)))
        clash[c] = clash.get(c, 0) + 1
    # [times partners, times opponents, days both played, last day as partners]
    pairs = {key(x, y): [part.get(key(x, y), 0), opp.get(key(x, y), 0), len(there.get(x, set()) & there.get(y, set())), last.get(key(x, y), '')]
             for x, y in itertools.combinations(sorted(players), 2)}
    assert sum(v[0] for v in pairs.values()) == 2 * len(matches) and sum(v[1] for v in pairs.values()) == 4 * len(matches), 'pair history does not add up'
    return dict(pairs=pairs, clash=clash, day=days[-1], n=len(matches))


FIX_JS = open(__file__.replace('fixtures.py', 'fixtures.js'), encoding='utf-8').read()
