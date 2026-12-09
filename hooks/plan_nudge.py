"""PostToolUse hook: nudge to create PLAN.md once a session has made many tool calls.

Counts tool calls per session (main agent only). When cwd has no PLAN.md and the count
reaches THRESH, injects a reminder via additionalContext; repeats every REPEAT calls, at most
MAX_NUDGES times per session. Errors fail open (no output).

Env: PLAN_STATE_DIR (tests), CLAUDE_PLUGIN_DATA (plugin state), CLAUDE_PLAN_OFF=1 (disable).
"""
import json
import os
import re
import sys

STATE_DIR = (os.environ.get("PLAN_STATE_DIR")
             or (os.path.join(os.environ["CLAUDE_PLUGIN_DATA"], "state") if os.environ.get("CLAUDE_PLUGIN_DATA") else None)
             or os.path.join(os.path.expanduser("~"), ".claude", "state"))
THRESH = 12
REPEAT = 25
MAX_NUDGES = 3

MESSAGE = (
    "Phiên này đã qua %d lần gọi công cụ mà thư mục làm việc chưa có PLAN.md. "
    "Nếu đây là việc nhiều bước hoặc nhiều phiên: lập PLAN.md ở gốc thư mục (skill plan-tracker), "
    "mỗi mục có 'Tiêu chí xong' đo được và 'Kết quả' (PASS/FAIL kèm bằng chứng), "
    "rồi báo người dùng duyệt. Nếu việc thật sự ngắn thì bỏ qua nhắc này."
)


def state_path(sid):
    return os.path.join(STATE_DIR, "plan-%s.json" % re.sub(r"[^A-Za-z0-9_-]", "_", sid))


def load(sid):
    try:
        with open(state_path(sid), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(sid, st):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(state_path(sid), "w", encoding="utf-8") as f:
        json.dump(st, f)


def main():
    if os.environ.get("CLAUDE_PLAN_OFF") == "1":
        return
    try:
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        sid, cwd = d.get("session_id"), d.get("cwd")
        if d.get("agent_id") or not sid or not cwd:
            return
        if os.path.isfile(os.path.join(cwd, "PLAN.md")):
            return
        st = load(sid)
        calls = st.get("calls", 0) + 1
        st["calls"] = calls
        n = st.get("nudges", 0)
        due = (n == 0 and calls >= THRESH) or \
              (0 < n < MAX_NUDGES and calls - st.get("last_nudge_at", 0) >= REPEAT)
        if due:
            st["nudges"] = n + 1
            st["last_nudge_at"] = calls
        save(sid, st)
        if due:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": MESSAGE % calls}}))
    except Exception:
        return


if __name__ == "__main__":
    main()
