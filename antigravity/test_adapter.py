"""Test adapter Antigravity: python antigravity/test_adapter.py (chạy từ bất kỳ đâu)."""
import json, os, shutil, subprocess, sys, tempfile

sys.stdout.reconfigure(encoding="utf-8")  # pipe trên Windows mặc định cp1252, không in được tiếng Việt

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # gốc plan-tracker (có hooks/)
state = tempfile.mkdtemp()
env = dict(os.environ, PLUGIN_DATA=state)
w = tempfile.mkdtemp()


def run(event, script, payload, args=""):
    cmd = f"python -I hooks/agy_adapter.py {event} {script} {args}"
    p = subprocess.run(cmd, shell=True, cwd=P, input=json.dumps(payload).encode(), capture_output=True, env=env)
    return p.stdout.decode().strip(), p.stderr.decode().strip()


base = {"conversationId": "c1", "cwd": w, "workspacePaths": [w]}
res = []


def check(name, cond, out):
    res.append(bool(cond))
    print(("PASS" if cond else "FAIL"), name, "|", out[:120])


o, e = run("Stop", "plan_gate.py", {**base, "terminationReason": "NO_TOOL_CALL"})
check("stop không có PLAN.md -> {}", o == "{}", o)

open(os.path.join(w, "PLAN.md"), "w", encoding="utf-8").write("# Plan\n- [ ] T1.1 làm thử\n  - Tieu chi xong: x\n")
o, e = run("SessionStart", "plan_resume.py", base)
check("sessionstart nạp plan", "injectSteps" in o and "T1.1" in o, o)
o, e = run("Stop", "plan_gate.py", {**base, "terminationReason": "NO_TOOL_CALL"})
check("stop chặn mục mở", json.loads(o).get("decision") == "continue", o)
o, e = run("Stop", "plan_gate.py", {**base, "terminationReason": "USER_CANCELED"})
check("stop bỏ qua khi user hủy", o == "{}", o)

tc = {"name": "write_file", "args": {"Path": os.path.join(w, "PLAN.md")}}
o, e = run("PreToolUse", "plan_track.py", {**base, "toolCall": tc}, "pre")
check("pretooluse ok", o == "{}" and not e, o + e)
open(os.path.join(w, "PLAN.md"), "a", encoding="utf-8").write("- [ ] T1.2 thêm\n")
run("PostToolUse", "plan_track.py", {**base, "toolCall": tc}, "post")
sd = os.path.join(state, "state")
check("posttooluse ghi owner", os.path.isdir(sd) and any("owners" in f for f in os.listdir(sd)), str(os.listdir(state)))

w2 = tempfile.mkdtemp()
out = [run("PreInvocation", "plan_nudge.py", {"conversationId": "c2", "cwd": w2})[0] for _ in range(12)]
check("nudge ở lần 12", out[11] != "{}" and all(x == "{}" for x in out[:11]), out[11])

for d in (state, w, w2):
    shutil.rmtree(d, True)
print("ALL PASS" if all(res) else "SOME FAIL")
raise SystemExit(0 if all(res) else 1)
