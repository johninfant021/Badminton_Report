"""Smart Fixture Generator 2.0 for Match Day: the numbers it needs (Python) and the search itself (fixtures.js, runs on the
organiser's phone). It only reads what the site already has: no rating, score, match or workbook value is changed.

strength_parts()  a player's five strength inputs, each on the 1-5 rating scale: last session's rating, Elo, adjusted
                  strength, win % and the last 10 matches. fixtures.js averages them.
pair_history()    counted from the match log: partners, opponents and team-against-team meetings.

Why 20% each: tested on every match from the tenth day on, using only what was known before each day (288 matches). The plain
average follows the real margins as well as any hand-picked split (correlation .60; the best of 1,001 splits reached .61,
no more than chance), and better than the first version's blend (.59). One point of strength is about two on the scoreboard.
"""
import itertools

PARTS = (('r', 20), ('e', 20), ('a', 20), ('w', 20), ('f', 20))   # rating, Elo, adjusted, win %, last-10 form
FORM_N = 10


def strength_parts(e, rating, stats=None):
    """The five inputs on the 1-5 scale; None where the site has no number (the draw then uses the others).
    Elo, adjusted and win % use the leaderboard's own 0-100 group scale."""
    five = lambda k: None if e.get(k) is None else round(1 + 4 * float(e[k]) / 100, 2)
    n = int(e.get('form10_n') or 0)
    # 0 = played as expected = 3; two points a match = one step. With fewer than ten matches it counts for less.
    form = round(max(1.0, min(5.0, 3 + float(e['form10']) / 2 * min(n, FORM_N) / FORM_N)), 2) if n and e.get('form10') is not None else None
    return dict(r=rating, e=five('ov_elo'), a=five('ov_adj'), w=five('ov_win_pct'), f=form,
                elo=e.get('elo'), win=(stats or {}).get('win_pct'), l10=e.get('form10_record') if n else None, ln=n)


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
    # [times partners, times opponents, days both played, last day as partners, last day as opponents]
    pairs = {k: [part.get(k, 0), opp.get(k, 0), len(there.get(x, set()) & there.get(y, set())), last.get(k, ''), last_opp.get(k, '')]
             for x, y in itertools.combinations(sorted(players), 2) for k in (key(x, y),)}
    assert sum(v[0] for v in pairs.values()) == 2 * len(matches) and sum(v[1] for v in pairs.values()) == 4 * len(matches), 'pair history does not add up'
    return dict(pairs=pairs, clash=clash, day=days[-1] if days else '', n=len(matches))


FIX_JS = open(__file__.replace('fixtures.py', 'fixtures.js'), encoding='utf-8').read()
