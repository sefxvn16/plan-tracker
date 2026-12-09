"""Tests for the phase format (T<n>.<m> ids), checkable evidence and plans/*.md.
Run: python -I hooks/tests/test_plan_phases.py"""
import json, os, shutil, subprocess, sys, tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE, RESUME, TRACK = (os.path.join(HERE, n) for n in ("plan_gate.py", "plan_resume.py", "plan_track.py"))
root = tempfile.mkdtemp(prefix="phasetest-")
ENV = dict(os.environ, PLAN_STATE_DIR=os.path.join(root, "state"))
ENV.pop("CLAUDE_PLAN_OFF", None)
fails = []
_n = [0]


def run(args, data):
    r = subprocess.run([sys.executable, "-I"] + args, input=json.dumps(data, ensure_ascii=False).encode("utf-8"),
                       capture_output=True, env=ENV)
    return r.stdout.decode("utf-8", errors="replace")


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + extra))
    if not cond:
        fails.append(name)


def mkdir():
    _n[0] += 1
    d = os.path.join(root, "w%d" % _n[0])
    os.makedirs(d)
    return d


def write(d, rel, text):
    p = os.path.join(d, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def gate(d, sid="g"):
    s = run([GATE], {"session_id": sid, "cwd": d})
    return json.loads(s)["reason"] if '"decision": "block"' in s else ""


INDEX = "# PLAN: X\n\n| GĐ | Task lớn | File |\n| --- | --- | --- |\n| GĐ1 | T1 | [plans/T1-a.md](plans/T1-a.md) |\n"


def item(tid, result, checked=True):
    return "- [%s] %s Việc %s\n  - Tiêu chí xong: x\n  - Kết quả: %s\n  - Kiểm bởi: tôi\n" % (
        "x" if checked else " ", tid, tid, result)


# evidence
d = mkdir()
write(d, "refs/evidence/run.txt", "12/12 OK\n")
write(d, "PLAN.md", "## GĐ1: Nền\n### T1 A\n" + item("T1.1", "PASS: `refs/evidence/run.txt`"))
check("T item, evidence file exists: allow", gate(d) == "", gate(d))
write(d, "PLAN.md", "## GĐ1\n### T1 A\n" + item("T1.1", "PASS: chạy test 12/12 đạt"))
r = gate(d, "e2")
check("T item, prose only: block", "Mục T1.1" in r and "bằng chứng kiểm được" in r, r)
write(d, "PLAN.md", "### T1 A\n" + item("T1.1", "PASS: refs/evidence/run.txt:1 khớp"))
check("evidence path with :line: allow", gate(d, "e3") == "")
write(d, "PLAN.md", "### T1 A\n" + item("T1.1", "PASS: `refs/evidence/missing.txt`"))
check("evidence path missing: block", "Mục T1.1" in gate(d, "e4"))
write(d, "PLAN.md", "- [x] 1. Legacy\n  - Kết quả: PASS: chạy test đạt\n")
check("legacy item keeps the old rule (prose ok)", gate(d, "e5") == "")

# commit hash
d = mkdir()
subprocess.run(["git", "init", "-q"], cwd=d)
subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x"], cwd=d)
h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=d, capture_output=True, text=True).stdout.strip()
write(d, "PLAN.md", item("T2.1", "PASS: commit %s" % h))
check("evidence commit hash in repo: allow", gate(d, "h1") == "")
write(d, "PLAN.md", item("T2.1", "PASS: commit deadbeef1"))
check("unknown hash: block", "Mục T2.1" in gate(d, "h2"))

# plans/*.md
d = mkdir()
write(d, "PLAN.md", INDEX)
write(d, "plans/T1-a.md", "# T1 A\n" + item("T1.1", "(trống)", checked=False))
r = gate(d, "p1")
check("open item in plans/ blocks, named with file", "plans/T1-a.md: Mục T1.1" in r, r)
write(d, "plans/T1-a.md", "# T1 A\n" + item("T1.1", "CHỜ NGƯỜI DÙNG: chọn A hay B?", checked=False))
check("wait marker in plans/: allow", gate(d, "p2") == "")
os.remove(os.path.join(d, "PLAN.md"))
write(d, "plans/T1-a.md", "# T1 A\n" + item("T1.1", "(trống)", checked=False))
check("plans/ without PLAN.md index: inactive", gate(d, "p3") == "")

# resume
d = mkdir()
write(d, "PLAN.md", INDEX)
write(d, "plans/T1-a.md", "# T1\n" + item("T1.1", "(trống)", checked=False) + item("T1.2", "PASS: x"))
ctx = json.loads(run([RESUME], {"cwd": d, "source": "startup"}))["hookSpecificOutput"]["additionalContext"]
check("resume: index + open items of plans/", "GĐ1" in ctx and "plans/T1-a.md: 1 mục mở" in ctx
      and "T1.1 Việc T1.1" in ctx and "T1.2" not in ctx.split("plans/T1-a.md")[1], ctx)

# track: parallel sessions on a plans/ file
d = mkdir()
write(d, "PLAN.md", INDEX)
A = "# T1\n" + item("T1.1", "(trống)", checked=False)
B = item("T1.2", "(trống)", checked=False)


def edit(sid, rel, text, tool="Edit"):
    ti = {"file_path": os.path.join(d, rel)} if tool != "Bash" else {"command": "python fix.py plans/T1-a.md"}
    p = {"session_id": sid, "cwd": d, "tool_name": tool, "tool_input": ti}
    run([TRACK, "pre"], p)
    write(d, rel, text)
    run([TRACK, "post"], p)


edit("A", "plans/T1-a.md", A)
edit("B", "plans/T1-a.md", A + B, tool="Bash")
ra, rb = gate(d, "A"), gate(d, "B")
check("A blocked only by T1.1", "T1.1" in ra and "T1.2" not in ra, ra)
check("B blocked only by T1.2", "T1.2" in rb and "T1.1" not in rb, rb)

shutil.rmtree(root, ignore_errors=True)
print("\nALL PASS" if not fails else "\n%d FAIL: %s" % (len(fails), ", ".join(fails)))
sys.exit(1 if fails else 0)
