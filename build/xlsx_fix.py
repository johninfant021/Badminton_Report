"""Tidy badminton-scores.xlsx the way Excel itself would store it, before the build reads it.

Some apps (LibreOffice, some phone spreadsheet apps) save the workbook so that the build cannot read it:
  - a formula's number result is kept as text ("21" instead of 21), so the 'All matches' scores look empty;
  - whole numbers are kept with a decimal (21.0), so scores turn into fractions.
This rewrites only those cell values inside the file (sheets, styles and everything else are copied as they
are), and only when something needs it, so a workbook saved by Excel is left untouched.

Run on its own:  python build/xlsx_fix.py [path/to/badminton-scores.xlsx]
"""
import os, re, shutil, sys, tempfile, zipfile

NUM = re.compile(r'^-?\d+(\.\d+)?([eE][-+]?\d+)?$')
# a formula cell marked as a text result: <c r="F6" s="12" t="str"><f>...</f><v>21</v></c>
STR_CELL = re.compile(r'<c ([^>]*?)t="str"([^>]*)>(<f[^>]*?(?:/>|>.*?</f>))<v>([^<]*)</v></c>', re.S)
WHOLE = re.compile(r'<v>(-?\d+)\.0</v>')


def _tidy(xml):
    n = 0

    def num_result(m):
        nonlocal n
        if not NUM.match(m.group(4)):
            return m.group(0)
        n += 1
        rest = m.group(2).strip()
        return f'<c {m.group(1).rstrip()}{" " + rest if rest else ""}>{m.group(3)}<v>{m.group(4)}</v></c>'

    xml = STR_CELL.sub(num_result, xml)
    xml, k = WHOLE.subn(r'<v>\1</v>', xml)
    return xml, n + k


def fix(path):
    """Fix the workbook in place; returns the number of cells changed (0: the file was not touched)."""
    with zipfile.ZipFile(path) as zin:
        items = [(i, zin.read(i.filename)) for i in zin.infolist()]
    out, changed = [], 0
    for info, data in items:
        if info.filename.startswith('xl/worksheets/sheet') and info.filename.endswith('.xml'):
            xml, n = _tidy(data.decode('utf-8'))
            if n:
                changed += n
                data = xml.encode('utf-8')
        out.append((info, data))
    if not changed:
        return 0
    fd, tmp = tempfile.mkstemp(suffix='.xlsx', dir=os.path.dirname(os.path.abspath(path)))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, 'w') as zout:
            for info, data in out:
                zout.writestr(info, data, compress_type=info.compress_type)
        shutil.move(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return changed


if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, '..', 'badminton-scores.xlsx')
    n = fix(p)
    print(f'xlsx_fix: {n} cell values stored as numbers' if n else 'xlsx_fix: workbook already in Excel form')
