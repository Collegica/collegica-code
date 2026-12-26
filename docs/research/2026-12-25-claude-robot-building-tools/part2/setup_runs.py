"""Make one folder per run. Usage: python setup_runs.py RUNS_DIR BAG_DIR"""
import json, re, shutil, sys
from pathlib import Path
H, T = Path(__file__).parent, Path("/home/you/tools"); runs, bag = Path(sys.argv[1]), Path(sys.argv[2]); P = H/"prompts"
SKILLS = {"t2c": T/"t2c/skills", "ras": T/"ras/skills", "orp": T/"orp/skills"}
JOBS = [("6-bar", "plain", ""), ("6-bar", "tool", "t2c"), ("7-blocks", "plain", ""), ("7-blocks", "tool", "ras"), ("7-blocks", "tool", "orp"), ("8-recording", "plain", ""), ("8-recording", "tool", "bagel")]
def script(p, body): p.write_text("#!/bin/sh\n" + body); p.chmod(0o755)
def index(d):
    out = ["Each skill is a folder with a SKILL.md. What each is for, in its own words:", ""]
    for s in sorted(d.glob("*/SKILL.md")):
        head = s.read_text().split("---")[1]; m = re.search(r"description:\s*[>|]?-?\s*(.*?)(?=\n\S|\Z)", head, re.S); out.append(f"- {s.parent.name}: {' '.join(m[1].split()) if m else ''}")
    (d/"INDEX.md").write_text("\n".join(out) + "\n")
for job, have, kit in JOBS:
    for n in (1, 2, 3):
        d = runs/f"{job}-{kit or 'plain'}-{n}"; d.mkdir(parents=True)
        (d/"JOB.md").write_text("\n".join((P/f).read_text() for f in ("0-common.md", f"{job}.md", f"{job[0]}-have-{have}.md")).replace("FOLDER", str(d)))
        if kit in SKILLS: shutil.copytree(SKILLS[kit], d/"skills"); index(d/"skills")
        if kit == "t2c": script(d/"cad", f'export DO_NOT_TRACK=1 CAD_TELEMETRY=0 CAD_UPDATE_CHECK=0\nexec {T}/cad/bin/cad "$@"\n')
        if kit == "bagel": script(d/"bagel", f'exec {T}/bagel/bin/python {T}/bagel_call.py "$@"\n')
        if job == "8-recording": shutil.copytree(bag, d/"recording")
        if job == "7-blocks":
            shutil.copy(H/"api.md", d); shutil.copy(H/"task-blocks.json", d/"practice-task.json")
            script(d/"practice", f'''cd {d} || exit 1
n=$(cat runs/ledger.jsonl 2>/dev/null | wc -l)
[ "$n" -ge 10 ] && echo "You have used your ten practice runs." && exit 1
export MUJOCO_GL=osmesa RAH_MUJOCO_PYTHON={T}/mj4.1.0/bin/python
exec {T}/rah/bin/rah run policy.py --rig mujoco-panda-cameras --task {d}/practice-task.json --jobs 2 --note "${{1:-}}"
''')
print(len(list(runs.iterdir())), "folders")
