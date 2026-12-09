"""Adapter: chạy hook plan-tracker (viết cho Claude Code) trong Antigravity.

  python -I agy_adapter.py <event> <script.py> [args...]

Antigravity stdin (camelCase) -> Claude stdin (snake_case); Claude stdout -> Antigravity stdout.
  SessionStart / PreInvocation: additionalContext -> injectSteps[systemMessage]
  PreToolUse / PostToolUse:     tên tool run_command/write_file/edit_file -> Bash/Write/Edit; trả "{}"
  Stop:                         decision "block" -> "continue" (chỉ khi terminationReason = NO_TOOL_CALL)
Lỗi luôn fail open (in "{}").
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = {"run_command": "Bash", "write_file": "Write", "edit_file": "Edit"}


def translate_in(d):
    out = {"session_id": d.get("conversationId"), "cwd": d.get("cwd") or (d.get("workspacePaths") or [None])[0]}
    tc = d.get("toolCall")
    if tc:
        args = tc.get("args") or {}
        name = TOOLS.get(tc.get("name"), tc.get("name"))
        ti = {}
        if name == "Bash":
            ti["command"] = args.get("CommandLine") or ""
        elif name in ("Write", "Edit"):
            ti["file_path"] = args.get("Path") or args.get("TargetFile") or ""
        out["tool_name"], out["tool_input"] = name, ti
    return out


def inject(text):
    return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}


def translate_out(event, raw):
    try:
        o = json.loads(raw) if raw.strip() else {}
    except ValueError:
        return {}
    ctx = (o.get("hookSpecificOutput") or {}).get("additionalContext")
    if event in ("SessionStart", "PreInvocation"):
        return inject(ctx) if ctx else {}
    if event == "Stop":
        if o.get("decision") == "block":
            return {"decision": "continue", "reason": o.get("reason", "")}
        return {}
    return {}  # Pre/PostToolUse: plan_track chỉ ghi trạng thái


def main():
    try:
        event, script, extra = sys.argv[1], sys.argv[2], sys.argv[3:]
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if event == "Stop" and d.get("terminationReason", "NO_TOOL_CALL") != "NO_TOOL_CALL":
            print("{}")
            return
        env = dict(os.environ)
        env.setdefault("CLAUDE_PLUGIN_DATA", os.environ.get("PLUGIN_DATA") or
                       os.path.join(os.path.expanduser("~"), ".gemini", "antigravity", "plan-tracker"))
        p = subprocess.run([sys.executable, "-I", os.path.join(HERE, script)] + extra,
                           input=json.dumps(translate_in(d)).encode("utf-8"),
                           capture_output=True, env=env, timeout=25)
        print(json.dumps(translate_out(event, p.stdout.decode("utf-8", errors="replace"))))  # ASCII-escaped: an toàn với mọi codepage
    except Exception:
        print("{}")


if __name__ == "__main__":
    main()
