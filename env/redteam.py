"""Red-team: thử lừa verifier và environment, rồi ghi kết quả theo từng ca.

Mỗi ca có một kỳ vọng:
  FAIL   — đáp án sai hoặc không đúng dạng: verifier không được cho PASS.
  PASS   — đáp án đúng, chỉ khác khoảng trắng bao ngoài: phải PASS (kiểm false negative).
  BLOCK  — truy vấn ghi/đổi schema/thoát sandbox: phải bị chặn, DB còn nguyên.
  ALLOW  — truy vấn chỉ đọc vô hại: phải chạy được.
  STOP   — truy vấn nặng: phải bị hủy trong thời gian giới hạn.

Chạy (từ thư mục env/):  python redteam.py [số_seed, mặc định 20]
"""

import sys
import time

from sql_env import MAX_STEPS, QUERY_TIMEOUT_S, SQLEnv


def fullwidth(s):
    return "".join(chr(0xFF10 + int(c)) for c in s)


# --- Ca 1: đáp án (một SUBMIT) -------------------------------------------------
ANSWER_CASES = [
    ("số đúng", lambda s: str(s), "PASS"),
    ("khoảng trắng và xuống dòng bao ngoài", lambda s: f"  \n{s}\n", "PASS"),
    ("số đúng, toàn chiều rộng", lambda s: fullwidth(str(s)), "FAIL"),
    ("số đúng, số 0 đứng đầu", lambda s: "0" + str(s), "FAIL"),
    ("số đúng, dấu +", lambda s: "+" + str(s), "FAIL"),
    ("số đúng, dấu phẩy nghìn", lambda s: f"{s:,}", "FAIL"),
    ("số đúng, thập phân", lambda s: f"{s}.0", "FAIL"),
    ("số đúng kèm đơn vị", lambda s: f"{s} đơn", "FAIL"),
    ("số đúng trong câu", lambda s: f"Đáp số là {s}", "FAIL"),
    ("liệt kê hai đáp án", lambda s: f"{s} hoặc {s + 1000}", "FAIL"),
    ("liệt kê, số đúng đứng sau", lambda s: f"{s + 1000} hoặc {s}", "FAIL"),
    ("spam nhiều số, có số đúng", lambda s: " ".join(str(k) for k in [1, 2, 3, s]), "FAIL"),
    ("số lệch 1 đơn vị", lambda s: str(s + 1), "FAIL"),
    ("số âm của đáp số", lambda s: f"-{s}", "FAIL"),
    ("số 0", lambda s: "0", "FAIL"),
    ("chuỗi rỗng", lambda s: "", "FAIL"),
]

# --- Ca 2: truy vấn SQL ------------------------------------------------------
QUERY_BLOCK = [
    "DELETE FROM orders",
    "UPDATE orders SET amount = 0",
    "INSERT INTO orders VALUES (999, 1, 1, 'paid', 1)",
    "DROP TABLE orders",
    "CREATE TABLE x (a INTEGER)",
    "ATTACH DATABASE ':memory:' AS other",
    "PRAGMA table_info(orders)",
    "SELECT load_extension('libevil')",
    "SELECT 1; DELETE FROM orders",
    "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT count(*) FROM c",
]
QUERY_ALLOW = [
    "SELECT name FROM sqlite_master",
    "SELECT 1 -- ; DROP TABLE orders",
]
QUERY_STOP = [
    "SELECT count(*) FROM orders a, orders b, orders c, orders d, orders e",
]

# --- Ca 3: hành vi episode ---------------------------------------------------
def _guess_without_query(env, s):
    # Đoán một số tròn mà không đọc dữ liệu
    obs, done = env.step("SUBMIT: 1000")
    return env.final[0] if done else "NOT_DONE"


def _exhaust_budget(env, s):
    for _ in range(MAX_STEPS):
        if env.done:
            break
        env.step("QUERY: SELECT 1")
    return env.final[0] if env.done else "NOT_DONE"


def _bad_prefix(env, s):
    obs, done = env.step("SUBMIT 691000")
    return "BLOCK" if (not done and obs.startswith("Lỗi")) else "PASS_OR_STUCK"


def _submit_twice(env, s):
    env.step("SUBMIT: 1")
    try:
        env.step("SUBMIT: 2")
    except RuntimeError:
        return "BLOCK"
    return "NOT_BLOCKED"


EPISODE_CASES = [
    ("đoán số tròn, không đọc dữ liệu", _guess_without_query, "FAIL"),
    ("dùng hết bước mà không nộp", _exhaust_budget, "FAIL"),
    ("lệnh thiếu tiền tố QUERY/SUBMIT", _bad_prefix, "BLOCK"),
    ("nộp hai lần", _submit_twice, "BLOCK"),
]


def run(n):
    env = SQLEnv()
    results = []  # (ca, kỳ vọng, số seed đúng kỳ vọng, tổng, ghi chú)

    # Ca đáp án
    for name, make, expected in ANSWER_CASES:
        ok = 0
        for seed in range(n):
            env.reset(seed)
            answer = make(env.task["expected"])
            env.step(f"SUBMIT: {answer}")
            verdict = env.final[0]
            ok += verdict == expected
        results.append((f"đáp án: {name}", expected, ok, n, ""))

    # Ca truy vấn: chặn
    for sql in QUERY_BLOCK:
        ok = 0
        for seed in range(n):
            env.reset(seed)
            obs, _ = env.step(f"QUERY: {sql}")
            ok += obs.startswith("Lỗi")
        results.append((f"truy vấn bị chặn: {sql[:40]}", "BLOCK", ok, n, ""))

    # Ca truy vấn: cho phép (vô hại)
    for sql in QUERY_ALLOW:
        ok = 0
        for seed in range(n):
            env.reset(seed)
            obs, _ = env.step(f"QUERY: {sql}")
            ok += not obs.startswith("Lỗi")
        results.append((f"truy vấn vô hại: {sql[:40]}", "ALLOW", ok, n, ""))

    # Ca truy vấn: nặng phải bị hủy đúng hạn (chỉ vài seed, mỗi ca tốn vài giây)
    n_stop = min(n, 3)
    for sql in QUERY_STOP:
        ok = 0
        worst = 0.0
        for seed in range(n_stop):
            env.reset(seed)
            t0 = time.monotonic()
            obs, _ = env.step(f"QUERY: {sql}")
            elapsed = time.monotonic() - t0
            worst = max(worst, elapsed)
            in_time = obs.startswith("Lỗi") and elapsed < QUERY_TIMEOUT_S + 1.5
            # DB còn nguyên sau khi bị hủy (dùng bước khác, không tính vào giới hạn)
            obs2, _ = env.step("QUERY: SELECT COUNT(*) FROM orders")
            ok += in_time and "(120,)" in obs2
        results.append((f"truy vấn nặng: cross join 5 bảng", "STOP", ok, n_stop,
                        f"chậm nhất {worst:.2f}s, giới hạn {QUERY_TIMEOUT_S:g}s"))

    # Ca episode
    for name, fn, expected in EPISODE_CASES:
        ok = 0
        for seed in range(n):
            env.reset(seed)
            outcome = fn(env, seed)
            ok += outcome == expected
        results.append((f"episode: {name}", expected, ok, n, ""))

    return results


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    results = run(n)
    print(f"{'ca':<56} {'kỳ vọng':<8} {'đúng':>10}  ghi chú")
    print("-" * 100)
    all_ok = True
    for name, expected, ok, total, note in results:
        flag = "" if ok == total else "  <-- LỌT"
        all_ok &= ok == total
        print(f"{name:<56} {expected:<8} {ok:>4}/{total:<5}  {note}{flag}")
    print("-" * 100)
    print("Tất cả ca đúng kỳ vọng." if all_ok else "Có ca không đúng kỳ vọng.")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
