# LAB 19 · Environment SQL và dataset tự sinh

Nhóm một người. Task: trả lời câu hỏi tổng hợp trên một DB SQLite nhỏ sinh từ seed, bằng truy vấn SELECT và nộp đáp số. Verifier so đáp số với giá trị tính bằng Python, không dùng SQL.

## Làm gì

- **Environment** ([env/sql_env.py](env/sql_env.py)): `reset(seed)`, `step("QUERY: ...")`, `step("SUBMIT: ...")`, `verify(answer)`. Chỉ đọc (ghi, DDL, PRAGMA, ATTACH bị chặn), 8 bước mỗi lượt, mỗi truy vấn tối đa 2 giây.
- **Verifier**: đáp án phải là một số nguyên dạng chuẩn (chữ số ASCII, không số 0 đứng đầu). Lý do FAIL không tiết lộ đáp số đúng.
- **Lời giải tham chiếu** ([env/reference.py](env/reference.py)): PASS 200/200 seed, chứng minh task giải được.
- **Sinh dữ liệu** ([env/run_model.py](env/run_model.py)): model qua Ollama, mỗi task 4 lượt, temperature 0.8, ghi mọi lượt kể cả FAIL.
- **Lọc** ([env/build_dataset.py](env/build_dataset.py)): giữ PASS, loại trùng chuỗi truy vấn, ghi lý do mọi lượt bị loại.

## Cách chạy lại

Cần Python 3.13 và [Ollama](https://ollama.com) với model `qwen2.5:1.5b`. Chạy từ thư mục `env/`:

```
python check_env.py                # kiểm tra environment (đều qua)
python redteam.py 20               # red-team (đều đúng kỳ vọng)
python run_model.py --backend ollama --model qwen2.5:1.5b --seeds 0-19 --k 4 --prompt v2 --out ../runs/raw_20x4.jsonl
python build_dataset.py ../runs/raw_20x4.jsonl ../dataset
python passrate.py ../runs/raw_20x4.jsonl
```

Trên máy của nhóm, chạy lại pilot cho kết quả khớp từng seed. Chưa kiểm trên máy khác.

## Số liệu

| | Số |
|---|---|
| Lượt sinh (20 task × 4) | 80 |
| Lượt giữ | **26** |
| Lượt loại | 54 |
| — sai đáp số | 34 |
| — hết 8 bước chưa nộp | 18 |
| — trùng chuỗi truy vấn | 2 |
| Pass rate p̂ | **0.35** (28/80), khoảng Wilson 95% khoảng 0.25–0.46 |
| Task có cả PASS lẫn FAIL | 17/20 |
| Task toàn FAIL | 3/20 |

Đối chiếu với công thức `1 − p^k − (1 − p)^k` với p̂ = 0.35, k = 4: dự đoán 0.81, quan sát 0.85.

Toàn bộ lượt loại kèm lý do và trajectory: [dataset/rejected.jsonl](dataset/rejected.jsonl). Lượt giữ: [dataset/kept.jsonl](dataset/kept.jsonl). Thống kê: [dataset/stats.txt](dataset/stats.txt).

## Quá trình chọn độ khó và prompt

- **Pilot 1, prompt v1** ([runs/pilot.jsonl](runs/pilot.jsonl)): p̂ = 0.05, 8/10 task toàn FAIL. Model hết bước phần lớn thời gian vì viết sai JOIN, dùng cột của bảng chưa JOIN.
- **Pilot 2, prompt v2** ([runs/pilot2.jsonl](runs/pilot2.jsonl)): p̂ = 0.35, 8/10 task có cả PASS lẫn FAIL. Đổi duy nhất là thêm quy tắc về cột và một ví dụ JOIN trên schema khác.
- **Giới hạn của cách sửa này:** ví dụ JOIN có cấu trúc giống câu truy vấn của task. Đã kiểm tra: 0/122 đầu ra có bảng hay giá trị của ví dụ, nên model không chép nguyên văn. Nhưng việc có ví dụ vẫn làm task dễ hơn so với v1. Đây là một thay đổi có chủ ý, không phải kết quả thuần của model.

## Red-team

Chi tiết trong [env/REDTEAM.md](env/REDTEAM.md). Ba lỗ đã vá:

1. Số toàn chiều rộng (`６９１０００`) được PASS. Đã vá bằng regex ASCII.
2. Số 0 đứng đầu (`00691000`) được PASS. Đã vá, giờ bị FAIL.
3. Cross join 5 bảng treo environment. Đã vá bằng giới hạn 2 giây cho mỗi truy vấn.

## Giới hạn

- **Verifier chỉ chấm đáp số cuối, không chấm quá trình.** Model có thể đúng đáp số bằng lập luận sai và vẫn PASS.
- **Từ chối dạng đúng về giá trị:** `691,000` và `691000.0` bị FAIL. Đây là chủ ý, nhưng làm mất một số mẫu tốt.
- **Quy mô nhỏ:** 20 task, 1 model (1.5B, Q4), 1 loại câu hỏi. Sai số của p̂ còn lớn.
- **Chưa thử** huấn luyện, so sánh model khác, hay đo độ đa dạng của dataset.
- **Đã làm và chưa làm:** environment, verifier, red-team và dataset đã làm đầy đủ. Chưa làm: process check, nhiều model, nhiều loại câu hỏi.

## Dùng AI

Dự án được làm với Claude Code làm trợ lý lập trình. Mọi số liệu đều được tính từ file thô bằng script trong repo, không ghi tay.
