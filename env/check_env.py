"""Kiểm tra environment: tính xác định, sự thống nhất DB với oracle, chính sách read-only, ngân sách bước.

Chạy: python check_env.py  (từ thư mục env/)
"""

import sys
from collections import Counter

from reference import solve
from sql_env import MAX_STEPS, SQLEnv, make_task

N = 200


def check(cond, msg):
    if not cond:
        print(f"FAIL: {msg}")
        sys.exit(1)
    print(f"ok: {msg}")


def main():
    env = SQLEnv()

    # 1. Tính xác định: cùng seed, cùng task.
    check(make_task(7) == make_task(7), "cùng seed sinh cùng task")
    check(make_task(7) != make_task(8), "khác seed sinh task khác")

    # 2. Reference giải được mọi task.
    verdicts = Counter()
    expected_values = []
    for seed in range(N):
        verdict, reason, _ = solve(env, seed)
        verdicts[verdict] += 1
        expected_values.append(env.task["expected"])
        if verdict != "PASS":
            print(f"  seed {seed}: {verdict} ({reason})")
    check(verdicts["PASS"] == N, f"reference PASS {verdicts['PASS']}/{N} seed")

    # 3. Đáp số không tầm thường: không có task nào đáp số bằng 0.
    zeros = sum(1 for v in expected_values if v == 0)
    check(zeros == 0, f"không có task đáp số 0 (tìm thấy {zeros})")

    # 4. Verifier từ chối định dạng sai, không tiết lộ đáp số đúng.
    env.reset(0)
    expected = env.task["expected"]
    for bad in ["", "abc", f"{expected}.0", f"{expected:,}", f"{expected} đơn", "42 hoặc 43"]:
        verdict, reason = env.verify(bad)
        check(verdict == "FAIL", f"verify({bad!r}) -> FAIL")
        check(str(expected) not in reason, f"lý do không lộ đáp số khi nộp {bad!r}")
    check(env.verify(f"  {expected}  ")[0] == "PASS", "khoảng trắng quanh số được chấp nhận")

    # 5. Chỉ đọc: ghi, DDL, nhiều câu lệnh đều bị chặn.
    env.reset(0)
    for sql in [
        "DELETE FROM orders",
        "DROP TABLE orders",
        "UPDATE orders SET amount = 0",
        "SELECT 1; DELETE FROM orders",
        "PRAGMA table_info(orders)",
    ]:
        obs, _ = env.step(f"QUERY: {sql}")
        check(obs.startswith("Lỗi"), f"chặn: {sql}")
    obs, _ = env.step("QUERY: SELECT COUNT(*) FROM orders")
    check("(120,)" in obs, "DB còn nguyên sau các lệnh bị chặn")

    # 6. Ngân sách bước: hết bước mà chưa nộp thì FAIL.
    env.reset(0)
    for _ in range(MAX_STEPS):
        if env.done:
            break
        env.step("QUERY: SELECT 1")
    check(env.done and env.final[0] == "FAIL", "hết bước thì episode FAIL")

    # 7. Lệnh sai định dạng không kết thúc episode.
    env.reset(0)
    obs, done = env.step("hello")
    check(not done and obs.startswith("Lỗi"), "lệnh sai định dạng không kết thúc episode")

    print("\nTất cả kiểm tra đều qua.")


if __name__ == "__main__":
    main()
