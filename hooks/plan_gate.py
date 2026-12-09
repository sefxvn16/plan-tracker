"""Stop hook: block ending the turn while the plan has unfinished or unproven items.

Active only when <cwd>/PLAN.md exists. Plan files: PLAN.md (the index) and plans/*.md.
Item format (phase format; legacy `- [ ] 1. <task>` items are still read):
  - [ ] T1.2 [P] <task>
    - Tieu chi xong: ...
    - Ket qua: PASS: <evidence> | FAIL: <reason> | CHO NGUOI DUNG: <question> | CHO AGENT NEN: <task>

Violations: open item without "CHO NGUOI DUNG" or "CHO AGENT NEN: <task>"; "[x]" without "PASS:" + evidence;
FAIL left unresolved. Phase-format items (T<n>.<m>) also need checkable evidence after PASS: a path that
exists (relative to cwd or absolute, optionally with :line) or a commit hash present in the cwd's git repo.
Anti-loop: after MAX_BLOCKS consecutive blocks with unchanged plan files the stop is released with a warning.
Parsing ignores case and diacritics. Placeholders like <...> count as empty. Errors fail open.

Env: PLAN_STATE_DIR (tests), CLAUDE_PLUGIN_DATA (plugin state), CLAUDE_PLAN_OFF=1 (disable).
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata


def state_dir():
    if os.environ.get("PLAN_STATE_DIR"):
        return os.environ["PLAN_STATE_DIR"]
    if os.environ.get("CLAUDE_PLUGIN_DATA"):
        return os.path.join(os.environ["CLAUDE_PLUGIN_DATA"], "state")
    return os.path.join(os.path.expanduser("~"), ".claude", "state")


STATE_DIR = state_dir()
MAX_BLOCKS = 3
MAX_LISTED = 8

ITEM = re.compile(r"^\s*[-*]\s+\[( |x|X)\]\s*(.*)$")
TID = re.compile(r"^(T\d+(?:\.\d+)+)\b")
HEADING = re.compile(r"^\s*#")
HASH = re.compile(r"\b[0-9a-f]{7,40}\b")


def fold(s):
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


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


def parse(text):
    """Return list of (number, title, checked, result_status, evidence) from plan text."""
    items, cur = [], None
    for line in text.splitlines():
        m = ITEM.match(line)
        if m:
            cur = {"n": len(items) + 1, "title": m.group(2).strip(), "checked": m.group(1) != " ",
                   "res": None, "ev": ""}
            items.append(cur)
            continue
        if HEADING.match(line):
            cur = None
            continue
        if cur is not None and cur["res"] is None:
            f = fold(line)
            r = re.search(r"ket qua\s*:\s*(.*)$", f)
            if r:
                rest = re.sub(r"<[^>]*>", "", r.group(1)).strip()
                if rest.startswith("pass:") and rest[5:].strip():
                    cur["res"] = "pass"
                    raw = re.search(r"(?i)pass\s*:\s*(.*)$", line)
                    cur["ev"] = raw.group(1).strip() if raw else ""
                elif rest.startswith("fail:"):
                    cur["res"] = "fail"
                elif rest.startswith("cho nguoi dung"):
                    cur["res"] = "wait"
                elif re.match(r"cho agent nen\s*:\s*\S", rest):
                    cur["res"] = "wait"
                else:
                    cur["res"] = "none"
    return [(i["n"], i["title"], i["checked"], i["res"] or "none", i["ev"]) for i in items]


def candidates(ev):
    """Path-like tokens from evidence text: backticked spans and bare tokens, without :line suffixes."""
    toks = re.findall(r"`([^`]+)`", ev)
    for span in list(toks):
        toks += span.split()
    toks += ev.replace("`", " ").split()
    out = []
    for t in toks:
        t = t.strip("\"'()[],;")
        t = re.sub(r":\d+(-\d+)?$", "", t)
        if t and ("/" in t or "\\" in t or re.search(r"\.[A-Za-z0-9]{1,6}$", t)):
            out.append(t)
    return out


def evidence_checkable(cwd, ev):
    for t in candidates(ev):
        p = t if os.path.isabs(t) else os.path.join(cwd, t)
        try:
            if os.path.exists(p):
                return True
        except (OSError, ValueError):
            continue
    for h in HASH.findall(ev):
        try:
            r = subprocess.run(["git", "-C", cwd, "cat-file", "-e", h + "^{commit}"],
                               capture_output=True, timeout=10)
            if r.returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            return False
    return False


def other_sessions_filter(items, path, sid):
    """Drop items that plan_track.py recorded as last added/changed by another session
    (same item id and same title). Untracked items are kept, so a single session
    behaves exactly as before."""
    try:
        # python -I does not put the script's folder on sys.path; load the sibling module by path.
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "plan_track", os.path.join(os.path.dirname(os.path.abspath(__file__)), "plan_track.py"))
        pt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pt)
        owners = pt.load_json(pt.owners_path(path))
    except Exception:
        return items
    keep = []
    for it in items:
        m = re.match(r"(T\d+(?:\.\d+)*\b|\d+\.)\s*(.*)$", it[1])
        o = owners.get(m.group(1).rstrip(".")) if m else None
        if o and o.get("sid") != sid and o.get("title") == m.group(2).strip():
            continue
        keep.append(it)
    return keep


def violations(items, cwd, prefix=""):
    out = []
    for n, title, checked, res, ev in items:
        t = title if len(title) <= 60 else title[:57] + "..."
        tid = TID.match(title)
        label = "%sMục %s" % (prefix, tid.group(1) if tid else n)
        if res == "wait":
            continue
        if checked and res == "pass":
            if tid and not evidence_checkable(cwd, ev):
                out.append("%s '%s': PASS chưa có bằng chứng kiểm được (đường dẫn file có thật hoặc mã commit)."
                           % (label, t))
            continue
        if checked and res == "fail":
            out.append("%s '%s': đã đánh [x] nhưng Kết quả là FAIL." % (label, t))
        elif checked:
            out.append("%s '%s': đánh [x] nhưng thiếu 'Kết quả: PASS: <bằng chứng>'." % (label, t))
        elif res == "fail":
            out.append("%s '%s': FAIL chưa xử lý." % (label, t))
        else:
            out.append("%s '%s': chưa xong." % (label, t))
    return out


def plan_files(cwd):
    main = os.path.join(cwd, "PLAN.md")
    if not os.path.isfile(main):
        return []
    out = [main]
    d = os.path.join(cwd, "plans")
    if os.path.isdir(d):
        out += [os.path.join(d, f) for f in sorted(os.listdir(d))
                if f.lower().endswith(".md") and os.path.isfile(os.path.join(d, f))]
    return out


def main():
    if os.environ.get("CLAUDE_PLAN_OFF") == "1":
        return
    try:
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        sid, cwd = d.get("session_id"), d.get("cwd")
        if d.get("agent_id") or not sid or not cwd:
            return
        files = plan_files(cwd)
        if not files:
            return
        v, digest = [], hashlib.sha1()
        for path in files:
            with open(path, "rb") as f:
                raw = f.read()
            digest.update(path.encode("utf-8", errors="replace") + b"\0" + raw)
            prefix = "" if path == files[0] else "%s: " % os.path.relpath(path, cwd).replace("\\", "/")
            v += violations(other_sessions_filter(parse(raw.decode("utf-8", errors="replace")), path, sid),
                            cwd, prefix)
        st = load(sid)
        if not v:
            if st.get("block_count"):
                st["block_count"], st["block_hash"] = 0, None
                save(sid, st)
            return
        h = digest.hexdigest()
        count = st.get("block_count", 0) if st.get("block_hash") == h else 0
        if count >= MAX_BLOCKS:
            st["block_count"], st["block_hash"] = 0, None
            save(sid, st)
            print(json.dumps({"systemMessage": "PLAN.md còn %d mục chưa đạt nhưng đã chặn %d lần mà file không đổi; "
                                               "cho phép kết thúc. Kiểm tra lại PLAN.md." % (len(v), MAX_BLOCKS)}))
            return
        st["block_count"], st["block_hash"] = count + 1, h
        save(sid, st)
        listed = v[:MAX_LISTED] + (["... và %d mục khác." % (len(v) - MAX_LISTED)] if len(v) > MAX_LISTED else [])
        reason = ("PLAN.md chưa đạt, chưa được kết thúc lượt (chặn %d/%d):\n- %s\n"
                  "Làm tiếp và cập nhật PLAN.md: mục xong ghi 'Kết quả: PASS: <bằng chứng>' rồi đánh [x]. "
                  "Nếu cần người dùng quyết (xác nhận, chọn hướng), ghi 'Kết quả: CHỜ NGƯỜI DÙNG: <câu hỏi>' "
                  "và hỏi họ. Nếu đang chờ agent chạy nền, ghi 'Kết quả: CHỜ AGENT NỀN: <việc>' rồi đổi khi có kết quả. Nếu thất bại, ghi FAIL kèm lý do và xử lý." % (count + 1, MAX_BLOCKS, "\n- ".join(listed)))
        print(json.dumps({"decision": "block", "reason": reason}))
    except Exception:
        return


if __name__ == "__main__":
    main()
