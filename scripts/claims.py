"""Gate before the narration is recorded: are the claims written down and approved?

python claims.py <project>

Reads storyboard.md (narration = lines starting with ">") and sources.md. It passes only if
  - sources.md has a "## Claims" table: | in the narration | basis | assumption | if the assumption is wrong |
  - every number in the narration (written in digits) appears in the first column of that table
  - every row names a basis, and every calculated or estimated row fills the last two columns
  - sources.md has a line "Approved by user: YYYY-MM-DD"
It cannot judge whether a claim is true, and it does not see numbers written as words.
voice.py runs it before spending credits.
"""
import os
import re
import sys

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
CALCULATED = re.compile(r"calculat|estimat|hitung|perkiraan", re.I)


def problems(project):
    def read(name):
        path = os.path.join(project, name)
        if not os.path.isfile(path):
            return None
        with open(path, encoding="utf-8") as fh:
            return fh.read()

    story, sources = read("storyboard.md"), read("sources.md")
    if story is None or sources is None:
        return ["storyboard.md and sources.md are both needed"]
    found = []
    section = re.search(r"^## (?:Claims|Klaim)[^\n]*\n(.*?)(?=^## |\Z)", sources, re.M | re.S | re.I)
    lines = [ln.strip() for ln in (section.group(1).splitlines() if section else []) if ln.strip().startswith("|")]
    rows = [[c.strip() for c in ln.strip("|").split("|")] for ln in lines[2:]]  # skip header and rule
    if not rows:
        found.append('no "## Claims" table in sources.md')
    for row in rows:
        row += [""] * (4 - len(row))
        if not row[1]:
            found.append(f"no basis: {row[0]}")
        elif CALCULATED.search(row[1]) and not (row[2] and row[3]):
            found.append(f"calculated claim without assumption / what if it is wrong: {row[0]}")
    listed = set(NUMBER.findall(" ".join(r[0] for r in rows)))
    narration = " ".join(ln[1:] for ln in story.splitlines() if ln.startswith(">"))
    for number in sorted(set(NUMBER.findall(narration)) - listed):
        found.append(f"number in the narration with no row in the claims table: {number}")
    if not re.search(r"^Approved by user: \d{4}-\d{2}-\d{2}", sources, re.M):
        found.append('not approved: show the table to the user, then add "Approved by user: YYYY-MM-DD"')
    return found


if __name__ == "__main__":
    issues = problems(sys.argv[1])
    print("\n".join(issues) if issues else "claims ok")
    sys.exit(1 if issues else 0)
