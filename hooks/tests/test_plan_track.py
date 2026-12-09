"""Tests for plan_track.py and the parallel-session filter in plan_gate.py. Run: python -I tests/test_plan_track.py"""
import json, os, shutil, subprocess, sys, tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACK, GATE = os.path.join(HERE, "plan_track.py"), os.path.join(HERE, "plan_gate.py")
root = tempfile.mkdtemp(prefix="tracktest-")
ENV = dict(os.environ, PLAN_STATE_DIR=os.path.join(root, "state"))
ENV.pop("CLAUDE_PLAN_OFF", None)
fails = []


def run(args, data, env=None):
    return subprocess.run([sys.executable, "-I"] + args, input=json.dumps(data).encode("utf-8"),
                          capture_output=True, env=env or ENV)


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + extra))
    if not cond:
        fails.append(name)


def write_plan(d, text):
    with open(os.path.join(d, "PLAN.md"), "w", encoding="utf-8") as f:
        f.write(text)


def edit_plan(d, sid, text, tool="Edit"):
    """Simulate one tool call by session sid that rewrites PLAN.md."""
    ti = {"file_path": os.path.join(d, "PLAN.md")} if tool != "Bash" else {"command": "python fix.py PLAN.md"}
    payload = {"session_id": sid, "cwd": d, "tool_name": tool, "tool_input": ti}
    run([TRACK, "pre"], payload)
    write_plan(d, text)
    run([TRACK, "post"], payload)


def blocked_on(d, sid):
    r = run([GATE], {"session_id": sid, "cwd": d})
    s = r.stdout.decode("utf-8", errors="replace")
    return s if '"decision": "block"' in s else ""


A1 = "- [ ] 1. Viec cua A\n  - Kết quả: (trống)\n"
B2 = "- [ ] 2. Viec cua B\n  - Kết quả: CHƯA XONG: dang lam\n"
DONE1 = "- [x] 1. Viec cua A\n  - Kết quả: PASS: test 3/3\n"

# 1. Parallel: A owns item 1 (open), B adds item 2 (open). Each is blocked only by its own item.
d = os.path.join(root, "w1"); os.makedirs(d)
edit_plan(d, "A", A1)
edit_plan(d, "B", A1 + B2)
ra, rb = blocked_on(d, "A"), blocked_on(d, "B")
check("A blocked by its own item 1", "Viec cua A" in json.loads(ra)["reason"] if ra else False, ra)
check("A not blocked by B's item 2", "Viec cua B" not in (json.loads(ra)["reason"] if ra else ""), ra)
check("B blocked by its own item 2 only", rb and "Viec cua B" in json.loads(rb)["reason"]
      and "Viec cua A" not in json.loads(rb)["reason"], rb)

# 2. A finishes item 1 -> A no longer blocked; B still blocked by item 2.
edit_plan(d, "A", DONE1 + B2)
check("A allowed after finishing its item", blocked_on(d, "A") == "")
check("B still blocked by item 2", "Viec cua B" in blocked_on(d, "B"))

# 3. A third session that never touched PLAN.md is not blocked by tracked items of others.
check("C not blocked by items owned by A/B", blocked_on(d, "C") == "" or "Viec cua B" not in blocked_on(d, "C"))

# 4. Untracked items still block every session (old behaviour preserved).
d = os.path.join(root, "w2"); os.makedirs(d)
write_plan(d, A1)
check("untracked open item blocks", "Viec cua A" in blocked_on(d, "Z"))

# 5. Bash command mentioning PLAN.md is tracked.
d = os.path.join(root, "w3"); os.makedirs(d)
edit_plan(d, "A", A1)
edit_plan(d, "B", A1 + B2, tool="Bash")
check("Bash edit tracked as B's item", "Viec cua B" not in blocked_on(d, "A"))

# 6. Same number reused with a different title -> ownership no longer applies.
write_plan(d, A1 + "- [ ] 2. Viec khac hoan toan\n  - Kết quả: (trống)\n")
check("renamed item not skipped", "Viec khac" in blocked_on(d, "A"))

# 7. A tool that does not touch PLAN.md records nothing.
d = os.path.join(root, "w4"); os.makedirs(d)
write_plan(d, A1)
p = {"session_id": "B", "cwd": d, "tool_name": "Read", "tool_input": {"file_path": os.path.join(d, "PLAN.md")}}
run([TRACK, "pre"], p); run([TRACK, "post"], p)
check("Read does not claim ownership", "Viec cua A" in blocked_on(d, "A"))

# 8. Fail open on garbage stdin and off switch.
r = subprocess.run([sys.executable, "-I", TRACK, "pre"], input=b"{", capture_output=True, env=ENV)
check("garbage stdin -> no output", r.stdout == b"" and r.returncode == 0)
off = dict(ENV, CLAUDE_PLAN_OFF="1")
r = run([TRACK, "post"], {"session_id": "A", "cwd": d, "tool_name": "Edit", "tool_input": {"file_path": os.path.join(d, "PLAN.md")}}, env=off)
check("off switch -> no output", r.stdout == b"")

shutil.rmtree(root, ignore_errors=True)
print("\nALL PASS" if not fails else "\n%d FAIL: %s" % (len(fails), ", ".join(fails)))
sys.exit(1 if fails else 0)
