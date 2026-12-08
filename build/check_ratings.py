"""After a build: the ratings the site and Match Day use must be the Excel's own last-day ratings.

The Season tab's "Rating now" column (each player's rating on the last day they played) is the source.
Exits with an error, and names the player, if Match Day or the report disagrees with it, so an automatic
rebuild never publishes ratings the workbook does not show.

Run from anywhere:  python -P build/check_ratings.py
"""
import json, os, re, sys
import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')


def excel_ratings():
    wb = openpyxl.load_workbook(os.path.join(ROOT, 'badminton-scores.xlsx'), read_only=True, data_only=True)
    rows = list(wb['Season'].iter_rows(values_only=True))
    for i, r in enumerate(rows):
        if r and r[0] == 'Player' and len(r) > 1 and r[1] == 'Rating now':
            out = {}
            for r2 in rows[i + 1:]:
                if not r2 or not r2[0] or r2[0] == 'Total':
                    break
                if isinstance(r2[1], (int, float)):
                    out[r2[0]] = int(r2[1])
            return out
    sys.exit('check_ratings: no "Player / Rating now" table on the Season tab')


def main():
    xl = excel_ratings()
    md = open(os.path.join(ROOT, 'matchday.html'), encoding='utf-8').read()
    site = {n: int(r) for n, r in re.findall(r'"n": "([^"]+)", "adj": [-0-9.]+, "r": (\d)', md)}
    T = json.load(open(os.path.join(HERE, 'tables.json'), encoding='utf-8'))
    report = {p['player']: p.get('wb_now') for p in T['players']}
    bad = []
    for n, v in xl.items():
        if site.get(n) != v:
            bad.append(f'{n}: Excel {v}, Match Day {site.get(n)}')
        if report.get(n) != v:
            bad.append(f'{n}: Excel {v}, site {report.get(n)}')
    print('Excel "Rating now":', ', '.join(f'{n} {v}' for n, v in xl.items()))
    if bad:
        sys.exit('Ratings differ from the Excel:\n  ' + '\n  '.join(bad))
    print('Site and Match Day ratings match the Excel.')


if __name__ == '__main__':
    main()
