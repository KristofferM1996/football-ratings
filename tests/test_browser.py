"""Exercise the shipped page in an isolated browser profile, without a server."""

import json
import os
import re
import shutil
import subprocess
from html import unescape

import pytest

from football.data import ROOT

CHROME = (
    shutil.which("google-chrome")
    or shutil.which("chromium")
    or shutil.which(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
)

CHECKS = """
<script>
const checks = {};
function search(value) {
  const field = document.getElementById('team');
  field.value = value;
  field.dispatchEvent(new Event('input'));
}
const totals = () => [...document.querySelectorAll('#tabs strong')]
  .map(e => Number(e.textContent.replaceAll(',', '')));
const total = () => totals().reduce((a,b) => a+b, 0);
const net = () => [...document.querySelectorAll('#years button')]
  .map(b => Number(b.lastElementChild.textContent));
search('Guinea');
checks.guinea = total();
search('Norway');
checks.norway = total();
checks.net = net();
document.querySelector('[data-year="2022"]').click();
checks.selected = total();
document.querySelector('#all').click();
search('no team with this name');
checks.empty = !document.querySelector('#empty').hidden &&
               document.querySelector('#next').disabled;
search('');
checks.all = totals();
location.hash = '#match-48968';
window.dispatchEvent(new Event('hashchange'));
checks.fixture = document.querySelector('#game').textContent;
location.hash = '#misses';
window.dispatchEvent(new Event('hashchange'));
checks.misses = document.querySelector('#position').textContent;
// The same link must work again after you have looked at other matches.
location.hash = '#match-48968';
window.dispatchEvent(new Event('hashchange'));
document.querySelector('#next').click();
checks.moved = location.hash !== '#match-48968';
document.querySelector('.prior a').click();
window.dispatchEvent(new Event('hashchange'));
document.querySelector('.prior a').click();
checks.again = document.querySelector('#game').textContent;
// Taking the link must not clear the team and year.
search('Norway');
document.querySelector('[data-year="2022"]').click();
document.querySelector('#permalink').click();
checks.kept = [document.querySelector('#team').value, year];
checks.dots = document.querySelectorAll('#calibration .dot').length;
document.body.textContent = 'REPORT_CHECK' + JSON.stringify(checks) + 'END_CHECK';
</script>
"""


ARCHIVE = """
<script>
const checks = {};
const set = (id, value) => { $(id).value = value; $(id).dispatchEvent(new Event('input')); };
const press = name => [...$('presets').children].find(b => b.textContent === name).click();
const number = () => Number($('count').textContent.replace(/[^0-9]/g, ''));
checks.presets = [...$('presets').children].map(b => { b.click(); return number(); });
press('All matches');
set('team', 'Norway'); set('opponent', 'Brazil');
checks.rivals = number();
checks.address = location.hash;
press('World Cup');
location.hash = checks.address;
window.dispatchEvent(new Event('hashchange'));
checks.reopened = [number(), $('team').value, $('opponent').value];
set('opponent', ''); set('start', ''); set('end', '1800');
checks.range = $('hero').querySelector('strong').textContent;
$('clear').click();
checks.cleared = number();
set('sort', 'new');
checks.newest = $('list').querySelector('.date').textContent;
$('next').click();
checks.second = $('page').textContent;
$('shuffle').click();
checks.escaped = esc('<"\\'&');
$('guide').click();
checks.dialog = $('method').open;
checks.divs = document.querySelectorAll('summary div').length;
checks.wide = document.documentElement.scrollWidth > innerWidth;
document.body.textContent = 'REPORT_CHECK' + JSON.stringify(checks) + 'END_CHECK';
</script>
"""

TEAMS = """
<script>
const checks = {start: $('team').value, lines: lines.length};
$('other').value = 'italy'; $('other').oninput();
checks.both = lines.map(l => l.name);
checks.address = location.hash;
checks.tables = $('years').querySelectorAll('tbody tr').length > 100;
$('chart').onkeydown({key: 'End', preventDefault() {}});
checks.tip = $('tip').textContent.includes('Norway') && !$('tip').hidden;
$('since').value = '2020'; $('since').oninput();
checks.years = $('years').querySelectorAll('tbody tr').length;
$('team').value = 'Nowhere'; $('team').oninput();
checks.unknown = $('result').hidden && $('message').textContent.includes('Nowhere');
checks.wide = document.documentElement.scrollWidth > innerWidth;
document.body.textContent = 'REPORT_CHECK' + JSON.stringify(checks) + 'END_CHECK';
</script>
"""


def run_page(tmp_path, name, script, width=1200):
    if not CHROME:
        # Locally this is a skip. On GitHub a missing browser must be noticed.
        assert not os.getenv("CI"), "Chrome is missing, so the pages were not tested"
        pytest.skip("Chrome or Chromium is required for the browser check")
    html = (ROOT / f"docs/{name}.html").read_text(encoding="utf8")
    page = tmp_path / "report.html"
    page.write_text(html.replace("</html>", script + "</html>"), encoding="utf8")
    result = subprocess.run(
        [
            CHROME,
            "--headless",
            "--disable-background-networking",
            "--disable-sync",
            "--no-first-run",
            "--disable-extensions",
            f"--window-size={width},900",
            f"--user-data-dir={tmp_path / 'profile'}",
            "--dump-dom",
            page.as_uri(),
        ],
        capture_output=True,
        check=True,
        timeout=45,
    )
    match = re.search(rb"REPORT_CHECK(\{.+?\})END_CHECK", result.stdout)
    assert match, "Browser did not finish the report checks"
    return json.loads(unescape(match[1].decode()))


def test_team_filters_and_match_links(db, tmp_path):
    checks = run_page(tmp_path, "results", CHECKS)
    annual = db.execute("""select substr(date,1,4), count(*), sum(e.hit-b.hit)
        from matches join scores e using(line) join scores b using(line)
        where e.model='Elo' and b.model='Last ten' and (home='Norway' or away='Norway')
        group by 1 order by 1""").fetchall()
    assert checks == {
        "guinea": 66,
        "norway": sum(n for _, n, _ in annual),
        "net": [gain for _, _, gain in annual],
        "selected": next(n for year, n, _ in annual if year == "2022"),
        "empty": True,
        "all": [905, 399, 3164, 2249],
        "fixture": "Italy1–4Norway",
        "misses": "1 / 399",
        "again": "Italy1–4Norway",
        "moved": True,
        "kept": ["Norway", "2022"],
        "dots": 7,
    }


@pytest.mark.parametrize("width", [1200, 500])
def test_archive_page(db, tmp_path, width):
    checks = run_page(tmp_path, "index", ARCHIVE, width)

    def count(where):
        return db.execute(f"select count(*) from archive where {where}").fetchone()[0]

    cup = "tournament='FIFA World Cup'"
    rivals = count("(home,away) in (values ('Norway','Brazil'),('Brazil','Norway'))")
    assert checks == {
        "presets": [
            9678,
            count(f"kind='Upset' and {cup}"),
            13,
            count("kind='Upset' and tournament='UEFA Euro'"),
            count("kind='Upset' and winner='Norway'"),
            count("kind='Draw'"),
            count("hg<>ag"),
            50091,
        ],
        "rivals": rivals,
        "address": "#kind=&team=Norway&opponent=Brazil",
        "reopened": [rivals, "Norway", "Brazil"],
        "range": "Start year must be earlier than or equal to end year.",
        "cleared": 50091,
        "newest": "2026-11-17",
        "second": "21–40 of 50,091",
        "escaped": "&lt;&quot;&#39;&amp;",
        "dialog": True,
        "divs": 0,
        "wide": False,
    }


@pytest.mark.parametrize("width", [1200, 500])
def test_teams_page(tmp_path, width):
    assert run_page(tmp_path, "teams", TEAMS, width) == {
        "start": "Norway",
        "lines": 1,
        "both": ["Norway", "Italy"],
        "address": "#team=Norway&other=Italy",
        "tables": True,
        "tip": True,
        "years": 7,
        "unknown": True,
        "wide": False,
    }
