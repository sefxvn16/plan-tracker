"""SessionStart hook: reload the plan into context (startup, resume, clear, compact).

Injects <cwd>/PLAN.md (the index, up to MAX_LINES lines) and, for each plans/*.md, its open items
(up to MAX_OPEN per file), so a fresh session knows what is left without reading every file.

Env: CLAUDE_PLAN_OFF=1 (disable). Errors fail open.
"""
import json
import os
import re
import sys

MAX_LINES = 200
MAX_OPEN = 15
OPEN = re.compile(r"^\s*[-*]\s+\[ \]\s*(.*)$")


def read_lines(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8", errors="replace").splitlines()


def main():
    if os.environ.get("CLAUDE_PLAN_OFF") == "1":
        return
    try:
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        cwd = d.get("cwd")
        if not cwd:
            return
        path = os.path.join(cwd, "PLAN.md")
        if not os.path.isfile(path):
            return
        lines = read_lines(path)
        cut = len(lines) > MAX_LINES
        body = "\n".join(lines[:MAX_LINES])
        ctx = ("PLAN.md hiện có trong thư mục làm việc (nguồn sự thật về tiến độ; cập nhật 'Kết quả' sau mỗi mục):\n"
               "-----\n%s\n-----%s" % (body, "\n(Đã cắt, còn %d dòng; đọc file để xem đầy đủ.)" % (len(lines) - MAX_LINES) if cut else ""))
        pd = os.path.join(cwd, "plans")
        if os.path.isdir(pd):
            parts = []
            for name in sorted(os.listdir(pd)):
                p = os.path.join(pd, name)
                if not (name.lower().endswith(".md") and os.path.isfile(p)):
                    continue
                opened = [m.group(1).strip() for m in map(OPEN.match, read_lines(p)) if m]
                more = " (và %d mục khác)" % (len(opened) - MAX_OPEN) if len(opened) > MAX_OPEN else ""
                parts.append("plans/%s: %d mục mở%s\n%s" % (
                    name, len(opened), more, "\n".join("- " + t for t in opened[:MAX_OPEN])))
            if parts:
                ctx += "\nKế hoạch tách theo task lớn (chỉ liệt kê mục còn mở; đọc file khi làm tới):\n" + "\n".join(parts)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}}))
    except Exception:
        return


if __name__ == "__main__":
    main()
