---
name: plan-tracker
description: Lập và duy trì PLAN.md theo giai đoạn, task lớn và task nhỏ (chạy song song hoặc nối tiếp), mỗi task nhỏ có tiêu chí xong đo được và kết quả PASS/FAIL kèm bằng chứng kiểm được; PLAN.md lớn thì thành chỉ mục, mỗi task lớn một file trong plans/. Dùng khi việc cần từ khoảng 5 bước trở lên, kéo dài qua nhiều phiên, khi hook nhắc chưa có PLAN.md, hoặc khi tiếp tục việc dở dang có sẵn PLAN.md. Không dùng cho việc ngắn, một bước.
---

# plan-tracker

`PLAN.md` ở gốc thư mục làm việc là nguồn sự thật về tiến độ. Hook của plugin đọc `PLAN.md` và mọi `plans/*.md`:

- `SessionStart`: nạp lại `PLAN.md` và các mục còn mở của từng file trong `plans/` khi mở, resume hoặc sau khi nén ngữ cảnh.
- `Stop`: chặn kết thúc lượt khi còn mục chưa đạt, hoặc khi mục mã `T` ghi PASS mà không có bằng chứng kiểm được.
- `PreToolUse`/`PostToolUse`: ghi phiên nào sửa mục nào, để các phiên song song không chặn nhau; nhắc lập `PLAN.md` khi phiên đã gọi nhiều công cụ.

## Cấu trúc: giai đoạn, task lớn, task nhỏ

Theo cách chia của spec-kit (`templates/tasks-template.md` của github/spec-kit): giai đoạn là mốc, việc có mã, việc chạy song song có dấu `[P]`, phụ thuộc ghi rõ.

| Cấp | Cách viết | Bắt buộc có |
| --- | --- | --- |
| Giai đoạn | `## GĐ<n>: <tên> · Mốc xong: <đo được>` | Mốc xong của cả giai đoạn |
| Task lớn | `### T<n> <tên> · Phụ thuộc: <T.. hoặc —> · Song song với: <T.. hoặc —>` | Phụ thuộc |
| Task nhỏ | `- [ ] T<n>.<m> [P] <việc>` rồi 3 dòng `Tiêu chí xong`, `Kết quả`, `Kiểm bởi` | Tiêu chí xong đo được |

- Mã task duy nhất trong toàn kế hoạch: `T3.2` là task nhỏ thứ 2 của task lớn T3. Không đánh lại mã khi thêm hay xóa mục.
- `[P]`: task nhỏ chạy song song được (khác file, không chờ kết quả của mục khác). Không có `[P]` là nối tiếp theo thứ tự viết. Phụ thuộc khác thứ tự thì ghi `(phụ thuộc T1.1)` cuối dòng.
- Song song giữa task lớn ghi ở dòng `###`; giữa giai đoạn ghi ở bảng tổng quan.
- Chỉ có một task lớn: bỏ cấp giai đoạn, giữ `### T1`.
- Mục cũ dạng `- [ ] 1. <việc>` vẫn được hook đọc theo luật cũ (không kiểm bằng chứng). Kế hoạch mới dùng mã `T`.

## Lập kế hoạch

1. Copy `PLAN.template.md` (cùng thư mục skill này) thành `PLAN.md` ở gốc thư mục làm việc.
2. Điền mục tiêu, phạm vi, bảng tổng quan (giai đoạn, task lớn, phụ thuộc, trạng thái). Chia task nhỏ đủ nhỏ để một lần giao việc (một agent hoặc một lượt) làm xong.
3. Tiêu chí xong đo được: lệnh chạy ra gì, số khớp nguồn nào, người dùng duyệt gì. Không viết kiểu "làm tốt".
4. Trình kế hoạch cho người dùng duyệt trước khi làm nếu có quyết định lớn (§3 CLAUDE.md).

## Tách file

Tách khi `PLAN.md` chạm 32.000 ký tự (ngưỡng "Báo" cho tài liệu của sefx-layout) hoặc có từ 2 giai đoạn:

- Mỗi task lớn một file `plans/T<n>-<tên-ngắn>.md` (tên tiếng Anh, kebab-case), giữ nguyên các task nhỏ, đầu file một dòng trỏ về `PLAN.md`.
- `PLAN.md` còn lại là chỉ mục: mục tiêu, phạm vi, bảng tổng quan với cột `File` liên kết tới từng file trong `plans/`.
- Hook chỉ chạy khi có `PLAN.md`; file trong `plans/` mà chỉ mục không trỏ tới vẫn bị hook đọc, nên đừng để file cũ ở đó.
- Task lớn xong hết: chuyển nguyên văn file của nó sang `refs/plan-archive/<YYYY-MM>.md`, xóa dòng trong bảng hoặc ghi "đã lưu trữ".

## Cập nhật

- Làm xong một task nhỏ: kiểm theo `Tiêu chí xong`, ghi `Kết quả: PASS: <bằng chứng>` rồi đổi `[ ]` thành `[x]`.
- Bằng chứng của mục mã `T` phải kiểm được, hook đòi ít nhất một trong hai:
  - đường dẫn file có thật, tính từ gốc thư mục làm việc hoặc tuyệt đối, có thể kèm `:dòng` (báo cáo test, ảnh chụp, bản ghi đo trong `refs/evidence/`, file đã sửa);
  - mã commit có trong repo git của thư mục làm việc.
  Kết quả chỉ có trong chat (số test đạt, người dùng duyệt) thì ghi ra file trong `refs/evidence/` rồi trỏ tới. Hook chỉ biết bằng chứng có tồn tại, không biết nó đúng: không ghi PASS khi chưa kiểm.
- Thất bại: ghi `Kết quả: FAIL: <lý do>`, giữ `[ ]`, xử lý rồi kiểm lại.
- Cần người dùng quyết (xác nhận theo §1 và §4, chọn hướng, thiếu thông tin): ghi `Kết quả: CHỜ NGƯỜI DÙNG: <câu hỏi>`, giữ `[ ]` và hỏi họ.
- Đang chờ agent hoặc lệnh chạy nền mà mục cần kết quả của nó: ghi `Kết quả: CHỜ AGENT NỀN: <việc đang chạy>`, giữ `[ ]`; có thông báo kết quả thì kiểm và đổi sang PASS hoặc FAIL. Không dùng khi không có việc nào thật sự đang chạy nền.
- Hai dấu chờ trên là cách duy nhất để dừng khi còn mục mở mà không bị hook chặn.
- Cập nhật cột trạng thái của bảng tổng quan khi một task lớn hoặc giai đoạn đổi trạng thái.
- Việc phát sinh người dùng yêu cầu: thêm thành task nhỏ mới (mã kế tiếp), không bỏ ngang mục đang làm trừ khi nó ảnh hưởng trực tiếp tới kết quả.

## Mục hậu quả cao

Với mục có hậu quả lớn (số liệu trình ra ngoài, sửa hàng loạt, gửi đi), ghi `Kiểm bởi: subagent` và giao subagent chỉ đọc đối chiếu độc lập trước khi ghi PASS. Agent chính kiểm kết luận trọng yếu rồi mới ghi. Plugin khác có thể đặt giá trị riêng cho `Kiểm bởi` và kiểm thêm (ví dụ coding-claude: `Kiểm bởi: verifier` phải trỏ tới báo cáo `run-verify`).

## Tắt tạm

Hook bỏ qua khi không có `PLAN.md`. Muốn tắt khi vẫn giữ file: đặt biến môi trường `CLAUDE_PLAN_OFF=1`.
