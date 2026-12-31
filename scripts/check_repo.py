"""Check tracked source syntax, JSON, and static repository-relative links."""
import ast
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
files = set(subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")) - {""}
errors = []
for rel in sorted(files):
    p = ROOT / rel
    try:
        if p.suffix == ".py":
            ast.parse(p.read_text(), filename=rel)
        elif p.suffix == ".json":
            json.loads(p.read_text())
        elif p.suffix in (".md", ".html"):
            content = p.read_text()
            if p.suffix == ".md":
                links = re.findall(r"!?\[[^\]\n]+\]\(([^\s)]+)\)", content)
            else:
                links = re.findall(r'\b(?:href|src)=["\']([^"\']+)["\']', content)
            for link in links:
                u = urlsplit(link)
                if u.scheme or u.netloc or not u.path or u.path.startswith(("/", "${")):
                    continue
                target = (p.parent / unquote(u.path)).resolve()
                if not target.is_relative_to(ROOT):
                    continue
                if not target.exists():
                    errors.append(f"{rel}: missing {link}")
    except (OSError, UnicodeError, ValueError, SyntaxError) as e:
        errors.append(f"{rel}: {e}")
if errors:
    print("\n".join(errors))
    raise SystemExit(1)
print(f"Checked {len(files)} tracked paths; static links and Python/JSON syntax passed.")
