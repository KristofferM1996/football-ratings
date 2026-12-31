"""Exercise the shipped page in an isolated browser profile, without a server."""

import json
import re
import shutil
import subprocess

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
document.body.textContent = 'REPORT_CHECK' + JSON.stringify(checks) + 'END_CHECK';
</script>
"""


@pytest.mark.skipif(
    not CHROME, reason="Chrome or Chromium is required for the browser check"
)
def test_team_filters_and_match_links(db, tmp_path):
    report = (ROOT / "docs/results.html").read_text(encoding="utf8")
    page = tmp_path / "report.html"
    page.write_text(report.replace("</html>", CHECKS + "</html>"), encoding="utf8")
    result = subprocess.run(
        [
            CHROME,
            "--headless",
            "--disable-background-networking",
            "--disable-sync",
            "--no-first-run",
            "--disable-extensions",
            f"--user-data-dir={tmp_path / 'profile'}",
            "--dump-dom",
            page.as_uri(),
        ],
        capture_output=True,
        check=True,
        timeout=45,
    )
    match = re.search(rb"REPORT_CHECK(\{[^<]+?\})END_CHECK", result.stdout)
    assert match, "Browser did not finish the report checks"
    checks = json.loads(match[1])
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
    }
