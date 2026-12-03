# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): 2A202604100
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): repo https://github.com/lbNGuyen06/K5-L3B-Track3-DAY19-2A202604100-SyntheticDatasetLab, nhánh `lab19/2A202604100`. README nộp bài: [SUBMISSION_README.md](SUBMISSION_README.md).
- Task nhóm chọn: SQL trên DB nhỏ. Cho một DB SQLite sinh từ seed (khách hàng, đơn hàng), trả lời một câu tổng hợp có 3 điều kiện bằng `QUERY` (chỉ SELECT) rồi nộp `SUBMIT: <số nguyên>`. Verifier so với đáp số tính bằng Python.

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Lê Bá Nguyên | 2A202604100 | Làm một mình: environment, verifier, red-team, sinh và lọc dataset, README |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## LeBaNguyen-2A202604100

### Phần việc phụ trách

Cả hai phần, vì làm một mình: phần 1 (environment, verifier, red-team) gồm [env/sql_env.py](env/sql_env.py), [env/reference.py](env/reference.py), [env/check_env.py](env/check_env.py), [env/redteam.py](env/redteam.py), [env/REDTEAM.md](env/REDTEAM.md). Phần 2 (sinh, chấm, lọc) gồm [env/run_model.py](env/run_model.py), [env/passrate.py](env/passrate.py), [env/build_dataset.py](env/build_dataset.py).

### Đóng góp cụ thể

Task: trả lời câu hỏi tổng hợp 3 điều kiện trên DB SQLite sinh từ seed, bằng truy vấn chỉ đọc và đáp số nguyên. Verifier so đáp số với giá trị tính bằng Python từ dữ liệu sinh ra, và chỉ chấp nhận số nguyên dạng chuẩn.

Ca đã thử lừa: red-team 40 ca, chi tiết trong [env/REDTEAM.md](env/REDTEAM.md). Ba lỗ đã vá: số toàn chiều rộng được PASS (vá bằng regex ASCII), số 0 đứng đầu được PASS (vá bằng dạng chuẩn), và truy vấn cross join 5 bảng treo environment (vá bằng giới hạn 2 giây mỗi truy vấn). Verifier chỉ chấm đáp số cuối, không chấm quá trình; đây là giới hạn chưa vá.

Dataset: sinh 80 lượt (20 task × 4 lượt, model qwen2.5:1.5b qua Ollama, prompt v2), giữ 26 lượt, loại 54 lượt (34 sai đáp số, 18 hết 8 bước, 2 trùng chuỗi truy vấn). Pass rate p̂ = 0.35. Đã đổi prompt từ v1 (p̂ = 0.05) sang v2 để đưa task về vùng độ khó giữa; có ghi rõ trong README là ví dụ JOIN trong prompt làm task dễ hơn.

AI: dùng Claude Code làm trợ lý lập trình và chạy thử. Số liệu đều tính từ file thô bằng script trong repo.

### Bằng chứng

- Dữ liệu thô: [runs/raw_20x4.jsonl](runs/raw_20x4.jsonl). Pilot: [runs/pilot.jsonl](runs/pilot.jsonl) (v1), [runs/pilot2.jsonl](runs/pilot2.jsonl) (v2).
- Dataset đã lọc: [dataset/kept.jsonl](dataset/kept.jsonl) (26 lượt), [dataset/rejected.jsonl](dataset/rejected.jsonl) (54 lượt, kèm lý do), [dataset/stats.txt](dataset/stats.txt).
- Lệnh tái lập: có trong [SUBMISSION_README.md](SUBMISSION_README.md). Đã chạy được trên máy của nhóm. Chưa kiểm trên máy khác.
- Phần chưa làm, ghi đúng như trong README: process check, nhiều model, nhiều loại câu hỏi, huấn luyện thử.
