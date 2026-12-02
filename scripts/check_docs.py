"""Check this documentation repository using only the Python standard library."""

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
errors = []
counts = {"documents": 0, "local_links": 0, "json_examples": 0, "diagrams": 0}

for path in sorted(ROOT.glob("*.md")):
    counts["documents"] += 1
    content = path.read_text(encoding="utf-8")
    if not content.startswith("# "):
        errors.append(f"{path.name}: missing document title")
    if not content.endswith("\n"):
        errors.append(f"{path.name}: missing final newline")
    if "\ufffd" in content:
        errors.append(f"{path.name}: Unicode replacement character")
    if re.search(r"^(<<<<<<< |=======\s*$|>>>>>>> )", content, re.M):
        errors.append(f"{path.name}: merge conflict marker")

    in_fence = False
    language = ""
    block = []
    prose = []
    for line_number, line in enumerate(content.splitlines(), 1):
        if line.startswith("```"):
            if in_fence:
                if language == "json":
                    try:
                        json.loads("\n".join(block))
                        counts["json_examples"] += 1
                    except ValueError as exc:
                        errors.append(f"{path.name}:{line_number}: invalid JSON: {exc}")
                elif language == "mermaid":
                    counts["diagrams"] += 1
                    if not block or not re.match(
                        r"^(flowchart|sequenceDiagram|stateDiagram-v2|erDiagram)\b", block[0]
                    ):
                        errors.append(f"{path.name}:{line_number}: unexpected diagram header")
                in_fence = False
            else:
                in_fence = True
                language = line[3:].strip()
                block = []
        elif in_fence:
            block.append(line)
        else:
            prose.append(line)
        if line.rstrip() != line:
            errors.append(f"{path.name}:{line_number}: trailing whitespace")
    if in_fence:
        errors.append(f"{path.name}: unclosed code fence")

    # Local links in this repository use simple filenames, optionally with fragments.
    for target in re.findall(r"\[[^\]\n]+\]\(([^\s)]+)\)", "\n".join(prose)):
        if urlsplit(target).scheme or target.startswith("#"):
            continue
        relative = unquote(target.split("#", 1)[0])
        destination = (path.parent / relative).resolve()
        if not destination.is_relative_to(ROOT) or not destination.is_file():
            errors.append(f"{path.name}: broken or external local link: {target}")
        counts["local_links"] += 1

readme = (ROOT / "README.md").read_text(encoding="utf-8")
for path in ROOT.glob("[0-9][0-9]-*.md"):
    if f"]({path.name})" not in readme:
        errors.append(f"README.md: guide missing from index: {path.name}")
if not (ROOT / "LICENSE").is_file():
    errors.append("Missing LICENSE")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("Documentation checks passed: " + ", ".join(f"{v} {k}" for k, v in counts.items()))
print("Mermaid syntax/rendering and remote source accuracy require separate checks.")
