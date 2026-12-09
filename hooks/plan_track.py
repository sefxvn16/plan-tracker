"""Pre/PostToolUse hook: record which session last added or changed each plan item.

Lets plan_gate.py skip items another session is working on, so parallel sessions in the same
folder do not block each other's Stop.

  python -I plan_track.py pre    (PreToolUse:  snapshot plan items if the tool may write a plan file)
  python -I plan_track.py post   (PostToolUse: items that changed since the snapshot -> owner = this session)

Plan files: <cwd>/PLAN.md and <cwd>/plans/*.md. Item ids: `T1.2` (phase format) or `1.` (legacy).
A tool "may write a plan file" when it is Edit/Write/MultiEdit on one of them, or Bash whose command
mentions PLAN.md or plans/. Owners live in <STATE_DIR>/plan-owners-<hash of the file path>.json as
{item id: {"sid": ..., "title": ...}}. Errors fail open (no output, no state change).

Env: PLAN_STATE_DIR (tests), CLAUDE_PLUGIN_DATA (plugin state), CLAUDE_PLAN_OFF=1 (disable).
"""
import hashlib
import json
import os
import re
import sys


def state_dir():
    if os.environ.get("PLAN_STATE_DIR"):
        return os.environ["PLAN_STATE_DIR"]
    if os.environ.get("CLAUDE_PLUGIN_DATA"):
        return os.path.join(os.environ["CLAUDE_PLUGIN_DATA"], "state")
    return os.path.join(os.path.expanduser("~"), ".claude", "state")


STATE_DIR = state_dir()
ITEM = re.compile(r"^\s*[-*]\s+\[( |x|X)\]\s*(T\d+(?:\.\d+)*\b|\d+\.)\s*(.*)$")
HEADING = re.compile(r"^\s*#")


def safe(s):
    return re.sub(r"[^A-Za-z0-9_-]", "_", s)


def plan_files(cwd):
    """PLAN.md (the index) first, then plans/*.md sorted. Empty when PLAN.md is absent."""
    main = os.path.join(cwd, "PLAN.md")
    if not os.path.isfile(main):
        return []
    out = [main]
    d = os.path.join(cwd, "plans")
    if os.path.isdir(d):
        out += [os.path.join(d, f) for f in sorted(os.listdir(d))
                if f.lower().endswith(".md") and os.path.isfile(os.path.join(d, f))]
    return out


def owners_path(plan_path):
    key = hashlib.sha1(os.path.normcase(os.path.abspath(plan_path)).encode("utf-8")).hexdigest()[:16]
    return os.path.join(STATE_DIR, "plan-owners-%s.json" % key)


def snapshot_path(sid):
    return os.path.join(STATE_DIR, "plan-snap-%s.json" % safe(sid))


def item_id(raw):
    return raw.rstrip(".")


def items(text):
    """{item id: (title, sha1 of the item's block)} for every checkbox item with an id."""
    out, cur, buf = {}, None, []

    def flush():
        if cur is not None:
            out[cur[0]] = (cur[1], hashlib.sha1("\n".join(buf).encode("utf-8")).hexdigest())

    for line in text.splitlines():
        m = ITEM.match(line)
        if m:
            flush()
            cur, buf = (item_id(m.group(2)), m.group(3).strip()), [line]
            continue
        if HEADING.match(line):
            flush()
            cur, buf = None, []
            continue
        if cur is not None:
            buf.append(line)
    flush()
    return out


def read_items(path):
    try:
        with open(path, "rb") as f:
            return items(f.read().decode("utf-8", errors="replace"))
    except OSError:
        return {}


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_json(path, data):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = path + ".tmp%d" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)


def is_plan_path(fp, cwd):
    a = os.path.normcase(os.path.abspath(os.path.join(cwd, fp)))
    if a == os.path.normcase(os.path.abspath(os.path.join(cwd, "PLAN.md"))):
        return True
    d = os.path.normcase(os.path.abspath(os.path.join(cwd, "plans")))
    return os.path.dirname(a) == d and a.endswith(".md")


def touches_plan(d, cwd):
    name = d.get("tool_name") or ""
    ti = d.get("tool_input") or {}
    if name in ("Edit", "Write", "MultiEdit"):
        fp = ti.get("file_path") or ""
        return bool(fp) and is_plan_path(fp, cwd)
    if name == "Bash":
        cmd = ti.get("command") or ""
        return "PLAN.md" in cmd or "plans/" in cmd or "plans\\" in cmd
    return False


def main():
    if os.environ.get("CLAUDE_PLAN_OFF") == "1":
        return
    try:
        mode = sys.argv[1] if len(sys.argv) > 1 else ""
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        sid, cwd = d.get("session_id"), d.get("cwd")
        if not sid or not cwd or not touches_plan(d, cwd):
            return
        if mode == "pre":
            snap = {}
            main_plan = os.path.join(cwd, "PLAN.md")
            files = plan_files(cwd) or [main_plan]
            ti = d.get("tool_input") or {}
            if ti.get("file_path"):
                files = list(dict.fromkeys(files + [os.path.abspath(os.path.join(cwd, ti["file_path"]))]))
            for p in files:
                snap[p] = {k: v[1] for k, v in read_items(p).items()}
            save_json(snapshot_path(sid), {"cwd": cwd, "files": snap})
        elif mode == "post":
            snap = load_json(snapshot_path(sid))
            if snap.get("cwd") != cwd:
                return
            before = snap.get("files", {})
            for p in list(dict.fromkeys(list(before) + plan_files(cwd))):
                old = before.get(p, {})
                changed = {k: v[0] for k, v in read_items(p).items() if old.get(k) != v[1]}
                if changed:
                    op = owners_path(p)
                    owners = load_json(op)
                    for k, title in changed.items():
                        owners[k] = {"sid": sid, "title": title}
                    save_json(op, owners)
            try:
                os.remove(snapshot_path(sid))
            except OSError:
                pass
    except Exception:
        return


if __name__ == "__main__":
    main()
