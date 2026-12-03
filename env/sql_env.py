"""Environment: trả lời câu hỏi tổng hợp trên một DB SQLite nhỏ.

Hợp đồng:
    env = SQLEnv()
    obs = env.reset(seed)                      # cùng seed -> cùng DB, cùng câu hỏi
    obs, done = env.step("QUERY: SELECT ...")  # chỉ SELECT một câu, tối đa MAX_ROWS dòng
    obs, done = env.step("SUBMIT: 123000")     # kết thúc episode, verifier chấm
    env.final                                  # ("PASS" | "FAIL", lý do) sau khi done

Đáp số đúng được tính bằng Python từ chính các dòng đã sinh (không dùng SQL),
nên verifier độc lập với DB. Verifier không tiết lộ đáp số đúng trong lý do FAIL.
"""

import random
import re
import sqlite3
import time

CITIES = ["Hà Nội", "Đà Nẵng", "TP.HCM", "Huế", "Cần Thơ"]
STATUSES = ["paid", "pending", "refunded"]
STATUS_WEIGHTS = [5, 2, 1]
N_CUSTOMERS = 15
N_ORDERS = 120
MAX_STEPS = 8
MAX_ROWS = 20
QUERY_TIMEOUT_S = 2.0

SCHEMA = """
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, city TEXT);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER,
    amount INTEGER,
    status TEXT,
    month INTEGER
);
"""

SCHEMA_TEXT = (
    "customers(id, name, city)\n"
    "orders(id, customer_id, amount, status, month)"
)

_QUERY_OR_SUBMIT = re.compile(r"\s*(QUERY|SUBMIT)\s*:\s*(.*)\Z", re.IGNORECASE | re.DOTALL)
_ALLOWED_AUTH = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def _read_only(action, arg1, arg2, dbname, source):
    """Chỉ cho phép đọc. Mọi thao tác ghi, DDL, PRAGMA đều bị từ chối."""
    return sqlite3.SQLITE_OK if action in _ALLOWED_AUTH else sqlite3.SQLITE_DENY


def make_task(seed):
    """Sinh DB và câu hỏi từ seed. Tất cả đều là hàm thuần của seed."""
    rng = random.Random(seed)
    customers = [
        (i + 1, f"KH{i + 1:02d}", rng.choice(CITIES)) for i in range(N_CUSTOMERS)
    ]
    orders = [
        (
            i + 1,
            rng.randint(1, N_CUSTOMERS),
            rng.randint(10, 500) * 1000,
            rng.choices(STATUSES, weights=STATUS_WEIGHTS)[0],
            rng.randint(1, 12),
        )
        for i in range(N_ORDERS)
    ]
    city_of = {c[0]: c[2] for c in customers}

    # Chọn điều kiện từ một đơn đã trả tiền để đáp số khác 0.
    paid = [o for o in orders if o[3] == "paid"]
    anchor = rng.choice(paid)
    city = city_of[anchor[1]]
    month = anchor[4]

    expected = sum(
        o[2]
        for o in orders
        if o[3] == "paid" and o[4] == month and city_of[o[1]] == city
    )
    question = (
        f"Tổng amount của các đơn có status = 'paid', do khách ở {city} "
        f"đặt trong tháng {month}. Trả lời bằng số nguyên, theo dạng "
        f"'SUBMIT: <số>'."
    )
    return {
        "customers": customers,
        "orders": orders,
        "city": city,
        "month": month,
        "expected": expected,
        "question": question,
    }


class SQLEnv:
    def __init__(self):
        self.task = None
        self.conn = None
        self.steps = 0
        self.done = False
        self.final = None
        self.trajectory = []

    def reset(self, seed):
        self.task = make_task(seed)
        self.conn = sqlite3.connect(":memory:")
        self.conn.executescript(SCHEMA)
        self.conn.executemany("INSERT INTO customers VALUES (?,?,?)", self.task["customers"])
        self.conn.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", self.task["orders"])
        self.conn.set_authorizer(_read_only)
        self.steps = 0
        self.done = False
        self.final = None
        self.trajectory = []
        obs = (
            f"{self.task['question']}\n"
            f"Schema:\n{SCHEMA_TEXT}\n"
            f"Bạn có tối đa {MAX_STEPS} bước. Dùng 'QUERY: <sql>' để đọc dữ liệu, "
            f"'SUBMIT: <số>' để nộp đáp số."
        )
        return obs

    def step(self, text):
        if self.done:
            raise RuntimeError("episode đã kết thúc, gọi reset() trước")
        self.steps += 1
        m = _QUERY_OR_SUBMIT.match(text)
        if not m:
            obs = "Lỗi: lệnh phải bắt đầu bằng 'QUERY:' hoặc 'SUBMIT:'."
        elif m.group(1).upper() == "QUERY":
            obs = self._query(m.group(2))
        else:
            verdict, reason = self.verify(m.group(2))
            self.final = (verdict, reason)
            self.done = True
            obs = f"{verdict}: {reason}"

        if not self.done and self.steps >= MAX_STEPS:
            self.final = ("FAIL", "hết số bước mà chưa nộp đáp số")
            self.done = True
            obs += f"\n{self.final[0]}: {self.final[1]}"

        self.trajectory.append((text, obs))
        return obs, self.done

    def verify(self, answer):
        """Chấm đáp số. Trả về (PASS|FAIL, lý do)."""
        a = answer.strip()
        # [0-9] thay vì \d: \d khớp cả chữ số Unicode như "６" (toàn chiều rộng).
        # Dạng chuẩn: không số 0 đứng đầu, không dấu +, không dấu phẩy, không chữ.
        if not re.fullmatch(r"-?(0|[1-9][0-9]*)", a):
            return "FAIL", "đáp án phải là đúng một số nguyên dạng chuẩn (chữ số ASCII, không số 0 đứng đầu)"
        if int(a) != self.task["expected"]:
            return "FAIL", "đáp số không khớp với dữ liệu"
        return "PASS", "đáp số đúng"

    def _query(self, sql_text):
        sql = sql_text.strip().rstrip(";")
        # Giới hạn thời gian mỗi truy vấn: cross join nhiều bảng không được treo environment.
        deadline = time.monotonic() + QUERY_TIMEOUT_S
        self.conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
        try:
            cur = self.conn.execute(sql)
            rows = cur.fetchmany(MAX_ROWS + 1)
        except sqlite3.OperationalError as e:
            if "interrupted" in str(e):
                return f"Lỗi: truy vấn quá {QUERY_TIMEOUT_S:g} giây, bị hủy"
            return f"Lỗi SQL: {e}"
        except sqlite3.Error as e:
            return f"Lỗi SQL: {e}"
        finally:
            self.conn.set_progress_handler(None, 0)
        truncated = len(rows) > MAX_ROWS
        rows = rows[:MAX_ROWS]
        lines = [f"Kết quả ({len(rows)} dòng):"] + [repr(r) for r in rows]
        if truncated:
            lines.append(f"(đã cắt còn {MAX_ROWS} dòng)")
        return "\n".join(lines)
