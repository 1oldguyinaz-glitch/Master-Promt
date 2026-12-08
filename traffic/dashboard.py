#!/usr/bin/env python3
"""Owner-only local traffic dashboard. GitHub CLI handles authentication."""
import argparse
import html
import json
import os
from pathlib import Path
import subprocess
import tempfile
import webbrowser
from datetime import datetime, timezone

REPO = "1oldguyinaz-glitch/Master-Promt"
OWNER = REPO.split("/")[0]
HOME = Path.home() / ".master-promt-traffic"

def gh(*args):
    p = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if p.returncode:
        raise RuntimeError("GitHub command failed. Verify GitHub login and repository traffic permissions.")
    return json.loads(p.stdout)

def authenticate():
    try:
        account = gh("api", "--hostname", "github.com", "user")
    except RuntimeError:
        subprocess.run(["gh", "auth", "login", "--hostname", "github.com", "--web"], check=True)
        account = gh("api", "--hostname", "github.com", "user")
    if account.get("login", "").lower() != OWNER.lower():
        raise RuntimeError("Sign in as the repository owner using gh auth switch or gh auth login.")
    return account["login"]

def merge(history, kind, response):
    days = history.setdefault(kind, {})
    for row in response[kind]:
        date = row["timestamp"][:10]
        count, uniques = row["count"], row["uniques"]
        if not isinstance(count, int) or not isinstance(uniques, int) or not 0 <= uniques <= count:
            raise ValueError("Invalid traffic data")
        days[date] = {"count": count, "uniques": uniques}

def save(path, value):
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(value)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def render(history, owner):
    esc = html.escape
    snap = history["latest"]
    cards = "".join(f'<div class="card"><small>{label}</small><strong>{snap[k][field]:,}</strong></div>'
                    for k, field, label in [("views","count","Views"),("views","uniques","Unique visitors"),("clones","count","Clones"),("clones","uniques","Unique cloners")])
    dates = sorted(set(history.get("views", {})) | set(history.get("clones", {})), reverse=True)
    rows = []
    for date in dates:
        cells = []
        for kind in ("views", "clones"):
            row = history.get(kind, {}).get(date)
            cells += [str(row[key]) if row is not None else "—" for key in ("count", "uniques")]
        rows.append("<tr><td>"+esc(date)+"</td>"+"".join("<td>"+v+"</td>" for v in cells)+"</tr>")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Master-Promt Traffic</title><style>
    *{{box-sizing:border-box}}body{{margin:0;background:#101513;color:#edf4ee;font:16px system-ui;padding:24px}}main{{max-width:1000px;margin:auto}}h1{{font-size:clamp(32px,6vw,58px);margin:12px 0}}.muted,small{{color:#b2c1b6}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:24px 0}}.card{{padding:20px;border:1px solid #496056;border-radius:12px;background:#19241e}}strong{{display:block;font-size:36px;color:#a4edb7}}table{{width:100%;border-collapse:collapse}}th,td{{padding:12px;text-align:right;border-bottom:1px solid #496056}}th:first-child,td:first-child{{text-align:left}}.scroll{{overflow:auto}}a{{color:#a4edb7}}</style><main>
    <small>AXIS OMNI / OWNER ANALYTICS</small><h1>Master-Promt Traffic</h1><p class="muted">Verified GitHub account: {esc(owner)} · Last successful refresh: {esc(history["updated_at"])}</p><h2>GitHub rolling 14-day totals</h2><div class="cards">{cards}</div>
    <p>Unique counts are GitHub's aggregate counts, not sums of daily uniques. Views and clones do not prove active use or identify individuals.</p><h2>Archived daily history</h2><div class="scroll"><table><thead><tr><th>UTC date</th><th>Views</th><th>Unique viewers</th><th>Clones</th><th>Unique cloners</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div><p class="muted">Missing days are unknown. Run the collector again to refresh. Data is stored locally, not published to GitHub.</p><p><a href="https://github.com/{REPO}/graphs/traffic">GitHub native traffic</a></p></main></html>"""

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    owner = authenticate()
    results = {kind: gh("api", "--hostname", "github.com", f"repos/{REPO}/traffic/{kind}?per=day") for kind in ("views", "clones")}
    HOME.mkdir(mode=0o700, exist_ok=True)
    path = HOME / "history.json"
    history = json.loads(path.read_text()) if path.exists() else {}
    for kind, response in results.items():
        merge(history, kind, response)
    history["latest"] = {kind: {key: response[key] for key in ("count", "uniques")} for kind, response in results.items()}
    history["updated_at"] = datetime.now(timezone.utc).isoformat()
    save(path, json.dumps(history, indent=2))
    report = HOME / "dashboard.html"
    save(report, render(history, owner))
    print("Updated private local dashboard:", report)
    if not args.no_open:
        webbrowser.open(report.as_uri())

if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, FileNotFoundError, subprocess.CalledProcessError, ValueError, KeyError) as exc:
        raise SystemExit("Traffic refresh failed; no new figures recorded. " + str(exc))
