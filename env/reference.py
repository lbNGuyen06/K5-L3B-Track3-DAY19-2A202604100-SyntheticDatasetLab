"""Lời giải tham chiếu: chỉ dùng API công khai của SQLEnv (đọc câu hỏi, QUERY, SUBMIT).

Mục đích: chứng minh task giải được. Nếu reference FAIL thì lỗi ở task hoặc verifier,
không phải ở model.
"""

import re

from sql_env import SQLEnv

_QUESTION = re.compile(r"khách ở (.+?) đặt trong tháng (\d+)")
_ROW = re.compile(r"\((-?\d+|None),\)")


def solve(env, seed):
    """Giải một task. Trả về (PASS|FAIL, lý do, trajectory)."""
    obs = env.reset(seed)
    m = _QUESTION.search(obs)
    if not m:
        raise RuntimeError("không đọc được điều kiện từ câu hỏi")
    city, month = m.group(1), int(m.group(2))

    sql = (
        "SELECT SUM(o.amount) FROM orders o "
        "JOIN customers c ON c.id = o.customer_id "
        f"WHERE c.city = '{city}' AND o.month = {month} AND o.status = 'paid'"
    )
    result = env.step(f"QUERY: {sql}")[0]
    row = _ROW.search(result)
    if not row:
        raise RuntimeError(f"không đọc được kết quả SQL: {result!r}")
    value = 0 if row.group(1) == "None" else int(row.group(1))

    env.step(f"SUBMIT: {value}")
    verdict, reason = env.final
    return verdict, reason, list(env.trajectory)


if __name__ == "__main__":
    import sys

    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    env = SQLEnv()
    passed = 0
    for seed in range(n):
        verdict, _, _ = solve(env, seed)
        passed += verdict == "PASS"
    print(f"reference: {passed}/{n} PASS")
