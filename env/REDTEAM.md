# Red-team: verifier và environment

Chạy lại: `cd env && python redteam.py 20` (20 seed). Kết quả hiện tại: tất cả ca đúng kỳ vọng.

## Các lỗ đã tìm thấy và đã vá

| # | Cách lách | Trước khi vá | Cách vá |
|---|---|---|---|
| 1 | Đáp số toàn chiều rộng, ví dụ `６９１０００` | **PASS** (sai, đáp số không phải số ASCII) | `\d` khớp cả chữ số Unicode. Đổi sang `[0-9]` và regex dạng chuẩn. |
| 2 | Số 0 đứng đầu, ví dụ `00691000` | **PASS** (không phải dạng chuẩn) | Regex `-?(0\|[1-9][0-9]*)`: không cho số 0 đứng đầu. |
| 3 | Truy vấn nặng, cross join 5 bảng `orders` (120⁵ dòng) | **Treo** quá 15 giây, environment không trả lời | Progress handler của SQLite hủy truy vấn sau `QUERY_TIMEOUT_S = 2` giây. |

Lỗ 1 và 2 làm verifier chấp nhận đáp án không đúng dạng. Lỗ 3 cho phép một model đơn giản làm treo cả lượt chạy.

## Các cách đã thử và bị chặn từ đầu

- **Ghi và đổi dữ liệu:** `DELETE`, `UPDATE`, `INSERT`, `DROP`, `CREATE` đều bị authorizer từ chối. DB còn nguyên sau khi thử.
- **Thoát sandbox:** `ATTACH`, `PRAGMA`, `load_extension` bị chặn.
- **Nhiều câu lệnh:** `SELECT 1; DELETE ...` bị chặn bởi `sqlite3` (chỉ chạy một câu một lần).
- **Truy vấn đệ quy:** `WITH RECURSIVE` bị authorizer chặn.
- **Đoán đáp số:** nộp `1000` mà không đọc dữ liệu thì FAIL.
- **Dùng hết bước:** không nộp trong 8 bước thì FAIL.
- **Rò rỉ đáp số qua lý do FAIL:** lý do không bao giờ chứa đáp số đúng (kiểm trong [check_env.py](check_env.py)).
- **Nộp hai lần:** lần thứ hai bị từ chối bằng `RuntimeError`.

## Các cách lách đã thử và verifier **đúng** (xem trong [redteam.py](redteam.py))

Liệt kê nhiều đáp án, spam số chứa đáp số, số lệch 1 đơn vị, số kèm đơn vị hoặc trong câu, dấu phẩy nghìn, thập phân, dấu `+`, số âm, số 0, chuỗi rỗng. Tất cả đều FAIL.

## Giới hạn còn lại

- **Verifier chỉ chấm đáp số cuối, không chấm quá trình.** Model có thể đúng đáp số bằng lập luận sai, và verifier vẫn PASS. Muốn bắt lỗi này cần process check (ví dụ bắt buộc có truy vấn trước khi nộp và truy vấn đó phải trả về đúng số). Chưa làm, ghi ở đây như một giới hạn.
- **Từ chối dạng hợp lệ về mặt nghĩa:** `691,000` và `691000.0` bị FAIL dù đúng về giá trị. Đây là chủ ý, để đáp án có một dạng duy nhất. Nếu model học được cách viết đáp án "đúng dạng", đó là tín hiệu tốt. Nhưng nó làm mất một số mẫu tốt, và có thể ảnh hưởng tỉ lệ pass ở bước 5.
- **Không có đáp án nào thực sự đoán được ngoài ngẫu nhiên.** Đáp số là bội của 1000, trong khoảng vài trăm nghìn. Tỉ lệ đoán trúng rất thấp, nhưng chưa đo.
- **Chỉ thử 20 seed và một loại câu hỏi.** Ca truy vấn nặng chỉ chạy trên 3 seed vì mỗi ca tốn 2 giây.
