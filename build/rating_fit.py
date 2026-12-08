<<<<<<< HEAD
"""Next-day ratings (1-5), set the way the workbook's Season tab describes them ("How ratings are set").

1. Strength: every recorded match margin, qualifier and knockout alike, is split between the four players
   (team margin = sum of the two players' strengths minus the other two), fitted by weighted least squares.
   Recent days count most: a match's weight halves every HALF_LIFE session days, so the latest day decides
   most of it. Strengths are centred on the group average. This reproduces the Season tab's published
   figures (after W10 D2 Anto +4.70 and Bhanu -6.07; after W11 D1 Anto +3.13 and Bhanu -4.82; after W11 D2
   Jothi Sai +3.45 and Anto +3.27; prediction error 4.6 and 5.0 points per game).
   (W11 D4: Anto +4.69, Jothi Sai +4.06, John +1.01/+1.02.)
2. Bands: a rating level is 3 + strength / BAND, rounded, kept within 1-5. So 3 is the group average
   within +-0.78 points a game, 4 and 2 the next 1.56 either side, 5 and 1 beyond +-2.34.
3. Step: a rating moves one step a day at most, towards its band; it moves even for a player who did not
   play, because the field moves.
   BAND was inferred from the ratings the workbook actually used: 1.543-1.584 reproduces every day from
   W8 D2 to W11 D4 and the published ratings for the day after W11 D4 (W10 D1 is the one exception).
"""
import json, os
import numpy as np

HALF_LIFE = 2.05
BAND = 1.56
HERE = os.path.dirname(os.path.abspath(__file__))


def strengths(upto=None):
    """({player: points per game above the group average}, weighted mean abs error, matches) after day upto."""
    pz = json.load(open(os.path.join(HERE, 'parsed.json'), encoding='utf-8'))
    days = pz['days']; di = {d: i for i, d in enumerate(days)}
    last = di[upto] if upto else len(days) - 1
    rows = [m for m in pz['matches'] if m['sa'] is not None and m['sb'] is not None and di[m['day']] <= last]
    P = sorted({p for m in rows for p in (m['a1'], m['a2'], m['b1'], m['b2'])}); ix = {p: i for i, p in enumerate(P)}
    X = np.zeros((len(rows), len(P))); y = np.zeros(len(rows)); w = np.zeros(len(rows))
    for k, m in enumerate(rows):
        for p in (m['a1'], m['a2']): X[k, ix[p]] += 1
        for p in (m['b1'], m['b2']): X[k, ix[p]] -= 1
        y[k] = m['sa'] - m['sb']
        w[k] = 0.5 ** ((last - di[m['day']]) / HALF_LIFE)
    s = np.linalg.lstsq(X.T @ (w[:, None] * X), X.T @ (w * y), rcond=None)[0]
    s -= s.mean()
    err = float(np.sum(w * np.abs(X @ s - y)) / np.sum(w))
    return {p: float(s[ix[p]]) for p in P}, err, len(rows)


def last_used(upto=None):
    """Each player's rating on the last day they played (up to day upto)."""
    pz = json.load(open(os.path.join(HERE, 'parsed.json'), encoding='utf-8'))
    out = {}
    for d in pz['days']:
        out.update(pz['ratings'].get(d) or {})
        if d == upto:
            break
    return out


def next_ratings(upto=None):
    """(ratings for the next day, last ratings used, strengths, error, matches)."""
    s, err, n = strengths(upto)
    prev = last_used(upto)
    out = {}
    for p, v in s.items():
        band = int(min(5, max(1, np.floor(3 + v / BAND + 0.5))))
        r = prev.get(p, band)
        r += (band > r) - (band < r)
        out[p] = int(min(5, max(1, r)))
    return out, prev, s, err, n


if __name__ == '__main__':
    pz = json.load(open(os.path.join(HERE, 'parsed.json'), encoding='utf-8'))
    days = pz['days']
    # check against the ratings the workbook actually used after the method was introduced
    for d, nx in zip(days[-12:-1], days[-11:]):
        got = next_ratings(d)[0]; used = pz['ratings'][nx]
        print(nx, 'reproduced' if all(got[p] == used[p] for p in used) else f'differs: {got} vs {used}')
    r, prev, s, err, n = next_ratings()
    print('next day:', r)
    print('strength:', {p: round(v, 2) for p, v in sorted(s.items(), key=lambda x: -x[1])}, f'error {err:.2f} on {n} matches')
=======
"""Next-day ratings (1-5), set the way the workbook's Season tab describes them ("How ratings are set").

1. Strength: every recorded match margin, qualifier and knockout alike, is split between the four players
   (team margin = sum of the two players' strengths minus the other two), fitted by weighted least squares.
   Recent days count most: a match's weight halves every HALF_LIFE session days, so the latest day decides
   most of it. Strengths are centred on the group average. This reproduces the Season tab's published
   figures (after W10 D2 Anto +4.70 and Bhanu -6.07; after W11 D1 Anto +3.13 and Bhanu -4.82; after W11 D2
   Jothi Sai +3.45 and Anto +3.27; prediction error 4.6 and 5.0 points per game).
   (W11 D4: Anto +4.69, Jothi Sai +4.06, John +1.01/+1.02.)
2. Bands: a rating level is 3 + strength / BAND, rounded, kept within 1-5. So 3 is the group average
   within +-0.78 points a game, 4 and 2 the next 1.56 either side, 5 and 1 beyond +-2.34.
3. Step: a rating moves one step a day at most, towards its band; it moves even for a player who did not
   play, because the field moves.
   BAND was inferred from the ratings the workbook actually used: 1.543-1.584 reproduces every day from
   W8 D2 to W11 D4 and the published ratings for the day after W11 D4 (W10 D1 is the one exception).
"""
import json, os
import numpy as np

HALF_LIFE = 2.05
BAND = 1.56
HERE = os.path.dirname(os.path.abspath(__file__))


def strengths(upto=None):
    """({player: points per game above the group average}, weighted mean abs error, matches) after day upto."""
    pz = json.load(open(os.path.join(HERE, 'parsed.json'), encoding='utf-8'))
    days = pz['days']; di = {d: i for i, d in enumerate(days)}
    last = di[upto] if upto else len(days) - 1
    rows = [m for m in pz['matches'] if m['sa'] is not None and m['sb'] is not None and di[m['day']] <= last]
    P = sorted({p for m in rows for p in (m['a1'], m['a2'], m['b1'], m['b2'])}); ix = {p: i for i, p in enumerate(P)}
    X = np.zeros((len(rows), len(P))); y = np.zeros(len(rows)); w = np.zeros(len(rows))
    for k, m in enumerate(rows):
        for p in (m['a1'], m['a2']): X[k, ix[p]] += 1
        for p in (m['b1'], m['b2']): X[k, ix[p]] -= 1
        y[k] = m['sa'] - m['sb']
        w[k] = 0.5 ** ((last - di[m['day']]) / HALF_LIFE)
    s = np.linalg.lstsq(X.T @ (w[:, None] * X), X.T @ (w * y), rcond=None)[0]
    s -= s.mean()
    err = float(np.sum(w * np.abs(X @ s - y)) / np.sum(w))
    return {p: float(s[ix[p]]) for p in P}, err, len(rows)


def last_used(upto=None):
    """Each player's rating on the last day they played (up to day upto)."""
    pz = json.load(open(os.path.join(HERE, 'parsed.json'), encoding='utf-8'))
    out = {}
    for d in pz['days']:
        out.update(pz['ratings'].get(d) or {})
        if d == upto:
            break
    return out


def next_ratings(upto=None):
    """(ratings for the next day, last ratings used, strengths, error, matches)."""
    s, err, n = strengths(upto)
    prev = last_used(upto)
    out = {}
    for p, v in s.items():
        band = int(min(5, max(1, np.floor(3 + v / BAND + 0.5))))
        r = prev.get(p, band)
        r += (band > r) - (band < r)
        out[p] = int(min(5, max(1, r)))
    return out, prev, s, err, n


if __name__ == '__main__':
    pz = json.load(open(os.path.join(HERE, 'parsed.json'), encoding='utf-8'))
    days = pz['days']
    # check against the ratings the workbook actually used after the method was introduced
    for d, nx in zip(days[-12:-1], days[-11:]):
        got = next_ratings(d)[0]; used = pz['ratings'][nx]
        print(nx, 'reproduced' if all(got[p] == used[p] for p in used) else f'differs: {got} vs {used}')
    r, prev, s, err, n = next_ratings()
    print('next day:', r)
    print('strength:', {p: round(v, 2) for p, v in sorted(s.items(), key=lambda x: -x[1])}, f'error {err:.2f} on {n} matches')
>>>>>>> b8e4f2d55cd180a8699998f5c5288ec8bc085cdf
