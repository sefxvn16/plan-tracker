# PLAN: <tên việc>

Cập nhật: <YYYY-MM-DD> · Phiên: <số>
Mục tiêu: <1-2 câu>
Phạm vi: <được làm / không làm>

## Tổng quan

| GĐ | Task lớn | Phụ thuộc | Trạng thái | File |
| --- | --- | --- | --- | --- |
| GĐ1 <tên> | T1, T2 | — | đang làm | (trong file này, hoặc [plans/T1-<tên>.md](plans/T1-<tên>.md)) |
| GĐ2 <tên> | T3 | GĐ1 | chưa làm | |

## GĐ1: <tên> · Mốc xong: <đo được cho cả giai đoạn>

### T1 <task lớn> · Phụ thuộc: — · Song song với: T2

- [ ] T1.1 <task nhỏ>
  - Tiêu chí xong: <đo được>
  - Kết quả: (trống)
  - Kiểm bởi: tôi
- [ ] T1.2 [P] <task nhỏ chạy song song được>
  - Tiêu chí xong: <đo được>
  - Kết quả: (trống)
  - Kiểm bởi: tôi | subagent | người dùng

### T2 <task lớn> · Phụ thuộc: — · Song song với: T1

- [ ] T2.1 <task nhỏ> (phụ thuộc T1.1)
  - Tiêu chí xong: <đo được>
  - Kết quả: (trống)
  - Kiểm bởi: tôi

## GĐ2: <tên> · Mốc xong: <đo được>

### T3 <task lớn> · Phụ thuộc: T1, T2

- [ ] T3.1 <task nhỏ>
  - Tiêu chí xong: <đo được>
  - Kết quả: (trống)
  - Kiểm bởi: tôi

<!-- Kết quả hợp lệ:
  PASS: <bằng chứng kiểm được: đường dẫn file có thật, có thể kèm :dòng, hoặc mã commit>   (rồi đổi [ ] thành [x])
  FAIL: <lý do>
  CHỜ NGƯỜI DÙNG: <câu hỏi>   (điểm cần xác nhận; cho phép dừng khi còn mục mở)
  CHỜ AGENT NỀN: <việc>       (agent/lệnh chạy nền chưa trả kết quả; đổi khi có thông báo)
  [P] = chạy song song được; không có [P] = nối tiếp theo thứ tự viết.
-->
