# plan-tracker

Skill và plugin Claude Code giữ kế hoạch nhiều bước trong `PLAN.md`: giai đoạn, task lớn, task nhỏ (song song hoặc nối tiếp), mỗi task nhỏ có tiêu chí xong và kết quả PASS/FAIL kèm bằng chứng. Hook nạp lại kế hoạch khi mở phiên và chặn kết thúc lượt khi còn mục chưa đạt. Cách viết kế hoạch: [SKILL.md](SKILL.md).

Yêu cầu: Claude Code, Python 3 có trong `PATH` dưới tên `python` (máy chỉ có `python3`: sửa lệnh trong `hooks/hooks.json`), git nếu muốn dùng mã commit làm bằng chứng.

## Cài

Hook của skill phải chạy cả trước khi skill được gọi (nạp kế hoạch lúc mở phiên, nhắc lập kế hoạch), nên plan-tracker được cài như plugin. Hook khai trong frontmatter của `SKILL.md` chỉ đăng ký sau khi skill được gọi, và claude.ai cùng Skills API từ chối frontmatter có `hooks` (tài liệu Claude Code, trang Hooks và Skills).

```bash
claude plugin marketplace add <owner>/plan-tracker
claude plugin install plan-tracker@plan-tracker
```

Từ thư mục máy: `claude plugin marketplace add "<đường dẫn tới thư mục này>"`. Thư mục vẫn dùng được như skill thường (copy vào `~/.claude/skills/plan-tracker`), nhưng khi đó không có hook.

Đang dùng bản hook cũ khai trong `~/.claude/settings.json` (`plan_gate.py`, `plan_resume.py`, `plan_nudge.py`, `plan_track.py`): gỡ các khai báo đó sau khi cài plugin, nếu không mỗi hook chạy hai lần.

## Antigravity (cấp user)

Thư mục gốc này là nguồn duy nhất. Hook Claude chạy qua adapter `hooks/agy_adapter.py`; cấu hình riêng nằm ở `antigravity/` (`hooks.json`, `plugin.json`). Không sửa script `hooks/plan_*.py` cho riêng Antigravity.

```powershell
.\antigravity\install.ps1          # đồng bộ sang ~\.gemini\config\plugins\plan-tracker (chạy lại sau mỗi lần sửa)
python antigravity\test_adapter.py # test adapter
```

Khác biệt: nhắc lập `PLAN.md` chạy ở `PreInvocation` (đếm lần gọi model, không phải lần gọi công cụ); `Stop` chỉ chặn khi lượt kết thúc bình thường. Chi tiết ánh xạ: docstring của `hooks/agy_adapter.py`.

## Hook

| Sự kiện | Script | Việc |
| --- | --- | --- |
| `SessionStart` | `hooks/plan_resume.py` | Nạp `PLAN.md` (200 dòng đầu) và mục còn mở của từng `plans/*.md` |
| `PreToolUse`, `PostToolUse` (Edit, Write, MultiEdit, Bash) | `hooks/plan_track.py` | Ghi phiên nào thêm hoặc sửa mục nào, để phiên song song không chặn nhau |
| `PostToolUse` | `hooks/plan_nudge.py` | Nhắc lập `PLAN.md` sau 12 lần gọi công cụ, tối đa 3 lần mỗi phiên |
| `Stop` | `hooks/plan_gate.py` | Chặn khi còn mục mở không có dấu chờ, `[x]` thiếu PASS, FAIL chưa xử lý, hoặc mục mã `T` có PASS mà không có bằng chứng kiểm được; nhả sau 3 lần chặn liên tiếp mà file không đổi |

Trạng thái lưu ở `${CLAUDE_PLUGIN_DATA}/state`. Lỗi bất kỳ trong hook: cho qua (không chặn nhầm). Tắt: `CLAUDE_PLAN_OFF=1`.

Giới hạn: hook kiểm bằng chứng có tồn tại, không kiểm nội dung của nó.

## Test

```bash
python -I hooks/tests/test_plan_hooks.py
python -I hooks/tests/test_plan_track.py
python -I hooks/tests/test_plan_phases.py
```

## Giấy phép

MIT.
