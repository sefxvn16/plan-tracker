import shutil
import json, os, subprocess, sys, tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # hooks/ (tests/ is one level down)
NUDGE, GATE, RESUME = (os.path.join(HERE, n) for n in ("plan_nudge.py", "plan_gate.py", "plan_resume.py"))
root = tempfile.mkdtemp(prefix="hooktest-")
STATE = os.path.join(root, "state")
BASE = dict(os.environ, PLAN_STATE_DIR=STATE)
BASE.pop("CLAUDE_PLAN_OFF", None)
fails = []
_n = [0]


def run(script, data, env=None, raw=None):
    payload = raw if raw is not None else json.dumps(data, ensure_ascii=False).encode("utf-8")
    return subprocess.run([sys.executable, "-I", script], input=payload, capture_output=True,
                          env=env or BASE)


def out(r):
    s = r.stdout.decode("utf-8", errors="replace")
    try:  # hooks emit ASCII-escaped JSON; decode so tests can match Vietnamese text
        return json.dumps(json.loads(s), ensure_ascii=False)
    except ValueError:
        return s


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + extra))
    if not cond:
        fails.append(name)


def mkdir(name=None):
    _n[0] += 1
    d = os.path.join(root, name or "w%d" % _n[0])
    os.makedirs(d, exist_ok=True)
    return d


def plan(d, text):
    with open(os.path.join(d, "PLAN.md"), "w", encoding="utf-8") as f:
        f.write(text)


def blocked(r):
    return r.returncode == 0 and '"decision": "block"' in out(r)


# ---------- nudge ----------
d = mkdir()
msgs = []
for i in range(1, 100):
    r = run(NUDGE, {"session_id": "n1", "cwd": d})
    if out(r).strip():
        msgs.append(i)
check("nudge fires at call 12, then 37, 62, max 3", msgs == [12, 37, 62], str(msgs))
d2 = mkdir()
plan(d2, "# P\n")
ok = all(not out(run(NUDGE, {"session_id": "n3", "cwd": d2})).strip() for _ in range(20))
check("nudge silent when PLAN.md exists", ok)
ok = all(not out(run(NUDGE, {"session_id": "n4", "cwd": d, "agent_id": "a1"})).strip() for _ in range(20))
check("nudge ignores subagents", ok)
off = dict(BASE, CLAUDE_PLAN_OFF="1")
ok = all(not out(run(NUDGE, {"session_id": "n5", "cwd": d}, env=off)).strip() for _ in range(20))
check("nudge off switch", ok)
check("nudge garbage stdin", out(run(NUDGE, None, raw=b"not json")) == "")
r = None
for i in range(12):
    r = run(NUDGE, {"session_id": "n6", "cwd": d})
j = json.loads(out(r))
check("nudge JSON shape", j["hookSpecificOutput"]["hookEventName"] == "PostToolUse" and "PLAN.md" in j["hookSpecificOutput"]["additionalContext"])

# ---------- gate ----------
def gate(d, sid="g", **kw):
    return run(GATE, dict({"session_id": sid, "cwd": d}, **kw))

d = mkdir()
check("gate: no PLAN.md -> allow", out(gate(d)) == "")

plan(d, "# P\n- [ ] 1. Viec A\n  - Tiêu chí xong: x\n  - Kết quả: (trống)\n")
r = gate(d, "g1")
check("gate: open item -> block", blocked(r), out(r))
check("gate: reason names item", "Mục 1" in out(r) and "chặn 1/3" in out(r))

plan(d, "- [x] 1. A\n  - Kết quả: PASS: chạy test 12/12 đạt\n- [x] 2. B\n  - Kết quả: PASS: số khớp nguồn\n")
check("gate: all PASS -> allow", out(gate(d, "g2")) == "")

plan(d, "- [x] 1. A\n  - Kết quả: (trống)\n")
check("gate: [x] without PASS -> block", blocked(gate(d, "g3")))
plan(d, "- [x] 1. A\n  - Kết quả: PASS: <bằng chứng>\n")
check("gate: PASS with placeholder -> block", blocked(gate(d, "g3b")))
plan(d, "- [x] 1. A\n  - Kết quả: PASS:\n")
check("gate: PASS with empty -> block", blocked(gate(d, "g3c")))
plan(d, "- [x] 1. A\n  - Kết quả: FAIL: sai số\n")
check("gate: [x] with FAIL -> block", blocked(gate(d, "g4")))
plan(d, "- [ ] 1. A\n  - Kết quả: FAIL: sai số\n")
check("gate: [ ] with FAIL -> block", blocked(gate(d, "g4b")))
plan(d, "- [ ] 1. A\n  - Kết quả: CHỜ NGƯỜI DÙNG: chọn A hay B?\n")
check("gate: CHỜ NGƯỜI DÙNG -> allow", out(gate(d, "g5")) == "")
plan(d, "- [ ] 1. A\n  - Kết quả: CHO NGUOI DUNG: chon A hay B?\n")
check("gate: unaccented wait marker -> allow", out(gate(d, "g5b")) == "")
plan(d, "- [ ] 1. A\n  - Kết quả: CHỜ AGENT NỀN: subagent rà soát đang chạy\n")
check("gate: CHỜ AGENT NỀN with task -> allow", out(gate(d, "g5d")) == "")
plan(d, "- [ ] 1. A\n  - Kết quả: CHỜ AGENT NỀN: <việc>\n")
check("gate: CHỜ AGENT NỀN without task -> block", blocked(gate(d, "g5e")))
plan(d, "- [ ] 1. A\n  - Kết quả: (trống) | PASS: <x> | CHỜ NGƯỜI DÙNG: <q>\n")
check("gate: template-like line is not a marker -> block", blocked(gate(d, "g5c")))
plan(d, "- [x] 1. A\n  - Kết quả: PASS: ok\n- [ ] 2. B\n  - Kết quả: (trống)\n")
r = gate(d, "g6")
check("gate: mixed -> block, lists only item 2", blocked(r) and "Mục 2" in out(r) and "Mục 1" not in out(r))
plan(d, "# Kế hoạch\nChỉ có văn bản, không có mục.\n")
check("gate: no items -> allow", out(gate(d, "g7")) == "")
with open(os.path.join(d, "PLAN.md"), "wb") as f:
    f.write(b"\xff\xfe\x00bad")
check("gate: binary garbage -> allow", out(gate(d, "g8")) == "")
plan(d, "- [ ] 1. A\n  - Kết quả: (trống)\n")
check("gate: subagent -> allow", out(gate(d, "g9", agent_id="a")) == "")
check("gate: off switch", out(run(GATE, {"session_id": "g10", "cwd": d}, env=off)) == "")
check("gate: garbage stdin", out(run(GATE, None, raw=b"{")) == "")

# anti-loop: 3 blocks, 4th released
plan(d, "- [ ] 1. A\n  - Kết quả: (trống)\n")
seq = [("block" if blocked(gate(d, "loop")) else out(gate(d, "loop"))[:40]) for _ in range(1)]
res = [blocked(gate(d, "loop")) for _ in range(2)]
r4 = gate(d, "loop")
check("gate anti-loop: blocks 1-3", seq == ["block"] and res == [True, True])
check("gate anti-loop: 4th released with systemMessage", not blocked(r4) and "systemMessage" in out(r4), out(r4))
check("gate anti-loop: counter resets after release", blocked(gate(d, "loop")))
# file change resets counter
plan(d, "- [ ] 1. A\n  - Kết quả: (trống)\n")
for _ in range(3):
    gate(d, "chg")
plan(d, "- [ ] 1. A\n- [ ] 2. B\n")
r = gate(d, "chg")
check("gate anti-loop: edited file resets count", blocked(r) and "chặn 1/3" in out(r), out(r))
# fixing clears the state
plan(d, "- [x] 1. A\n  - Kết quả: PASS: xong\n")
check("gate: fixed -> allow", out(gate(d, "chg")) == "")

# many items cap
plan(d, "".join("- [ ] %d. Viec so %d\n" % (i, i) for i in range(1, 15)))
r = gate(d, "many")
check("gate: caps listing at 8", blocked(r) and "và 6 mục khác" in out(r), out(r))

# path with spaces + Vietnamese
dv = mkdir("Thư mục tiếng Việt 1")
plan(dv, "- [ ] 1. A\n")
check("gate: vietnamese/space path", blocked(gate(dv, "vn")))
# heading terminates item block (result under another section isn't attributed)
plan(d, "- [ ] 1. A\n## Ghi chú\n  - Kết quả: PASS: nhầm chỗ\n")
check("gate: result after heading not attributed", blocked(gate(d, "hd")))

# ---------- resume ----------
d = mkdir()
check("resume: no PLAN.md -> silent", out(run(RESUME, {"cwd": d, "source": "startup"})) == "")
plan(d, "# P\n- [ ] 1. Việc tiếng Việt\n")
j = json.loads(out(run(RESUME, {"cwd": d, "source": "compact"})))
ctx = j["hookSpecificOutput"]["additionalContext"]
check("resume: injects content", j["hookSpecificOutput"]["hookEventName"] == "SessionStart" and "Việc tiếng Việt" in ctx)
plan(d, "\n".join("dong %d" % i for i in range(300)))
ctx = json.loads(out(run(RESUME, {"cwd": d, "source": "resume"})))["hookSpecificOutput"]["additionalContext"]
check("resume: truncates at 200 lines", "dong 199" in ctx and "dong 200" not in ctx and "còn 100 dòng" in ctx)
check("resume: off switch", out(run(RESUME, {"cwd": d}, env=off)) == "")
check("resume: garbage stdin", out(run(RESUME, None, raw=b"x")) == "")

shutil.rmtree(root, ignore_errors=True)
print("\nFAILED: %s" % fails if fails else "\nALL PASS")
sys.exit(1 if fails else 0)
