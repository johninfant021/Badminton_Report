"""The day's MVP, in one place for every part of the site (champions popup, latest session, MVP counts and awards).

The rule: the best adjusted score of everyone who played that day (partners and opponents taken out), then the
points difference, then wins. PICKS overrides the rule for a day when the organiser names the MVP.
"""

# day -> (player, why), chosen by the organiser instead of the rule
PICKS = {
    'W13 D1': ('Bhanu', 'best record of the day'),   # user, 2026-12-15: Bhanu won 4-1 (all four qualifier matches) and was seed 1
    'W14 D1': ('Pawan', 'top of the qualifier table'),   # user, 2026-12-23: Pawan led the qualifier 3-1 on +17
}


def by_rule(rows):
    """rows: the day's played rows from tables.json 'daily' (player, adj, diff, W). Returns the player or None."""
    rows = list(rows)
    return max(rows, key=lambda r: (r['adj'], r['diff'], r['W']))['player'] if rows else None


def day_mvp(day, rows):
    """The MVP of `day` ('W13 D1'): the organiser's pick if there is one and that player played, else the rule."""
    rows = list(rows)
    pick = PICKS.get(day)
    if pick and any(r['player'] == pick[0] for r in rows):
        return pick[0]
    return by_rule(rows)


def why(day):
    """The reason shown next to a picked MVP, or None when the rule chose."""
    pick = PICKS.get(day)
    return pick[1] if pick else None


def picks_js():
    """{day: player} for the pages' own JavaScript (the popup can show any chosen day)."""
    return {d: p for d, (p, _) in PICKS.items()}
