"""Chạy model trên environment, ghi mọi lượt (kể cả FAIL) ra JSONL để chấm lại được.

Backend:
  ollama  gọi Ollama local (http://localhost:11434). Cần cài Ollama và kéo model trước:
          ollama pull qwen2.5:1.5b
  stub    không gọi model. Đi theo lời giải tham chiếu và làm hỏng ngẫu nhiên một nửa đáp số.
          Chỉ để kiểm tra đường ống, số liệu của stub KHÔNG phải là số đo model thật.

Chạy (từ thư mục env/):
  python run_model.py --backend ollama --model qwen2.5:1.5b --seeds 0-9 --k 4 --out ../runs/pilot.jsonl
  python run_model.py --backend stub  --seeds 0-9 --k 4 --out ../runs/stub.jsonl
"""

import argparse
import json
import os
import random
import re
import urllib.request

from sql_env import MAX_STEPS, SQLEnv

SYSTEM_V1 = (
    "Bạn trả lời câu hỏi bằng SQL trên một DB SQLite. Mỗi lượt chỉ viết đúng MỘT dòng, "
    "một trong hai dạng:\n"
    "QUERY: <một câu SELECT>\n"
    "SUBMIT: <số nguyên>\n"
    "Không giải thích. Chỉ nộp khi đã có đáp số từ truy vấn."
)

# v2: thêm một ví dụ JOIN trên schema KHÁC (học sinh, điểm), và nhắc cột thuộc bảng nào.
# Không đưa câu truy vấn của task thật, để không làm task dễ đi một cách giả tạo.
SYSTEM_V2 = (
    "Bạn trả lời câu hỏi bằng SQL trên một DB SQLite. Mỗi lượt chỉ viết đúng MỘT dòng, "
    "một trong hai dạng:\n"
    "QUERY: <một câu SELECT>\n"
    "SUBMIT: <số nguyên>\n"
    "Không giải thích. Chỉ nộp khi đã có đáp số từ truy vấn.\n\n"
    "Quy tắc:\n"
    "- Mỗi cột chỉ nằm trong bảng đã ghi ở schema. Cột của bảng nào thì phải truy cập qua bảng đó.\n"
    "- Nếu điều kiện dùng cột của bảng thứ hai, phải JOIN bảng đó trước.\n"
    "- Dùng đúng tên cột trong schema, không tự thêm cột.\n\n"
    "Ví dụ (DB khác, không liên quan câu hỏi của bạn):\n"
    "Schema: students(id, name, class); scores(student_id, subject, point)\n"
    "Câu hỏi: Tổng điểm môn Toán của học sinh lớp 10A.\n"
    "QUERY: SELECT SUM(s.point) FROM scores s JOIN students t ON t.id = s.student_id "
    "WHERE t.class = '10A' AND s.subject = 'Toán'\n"
    "Kết quả (1 dòng):\n(27,)\n"
    "SUBMIT: 27"
)

PROMPTS = {"v1": SYSTEM_V1, "v2": SYSTEM_V2}

_ACTION = re.compile(r"(QUERY|SUBMIT)\s*:\s*(.+)", re.IGNORECASE)


def parse_action(text):
    """Lấy dòng hành động đầu tiên. Nếu không có, trả nguyên văn để env báo lỗi định dạng."""
    for line in text.splitlines():
        m = _ACTION.search(line)
        if m:
            return f"{m.group(1).upper()}: {m.group(2).strip().strip('`').strip()}"
    return text.strip()


def ollama_backend(url, model, temperature):
    def call(messages, seed):
        body = json.dumps({
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "seed": seed, "num_predict": 200},
        }).encode("utf-8")
        req = urllib.request.Request(
            url.rstrip("/") + "/api/chat",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.load(r)["message"]["content"]
    return call


def stub_backend(corrupt_prob=0.5):
    """Đi theo lời giải tham chiếu, thỉnh thoảng nộp số sai. Chỉ dùng để thử đường ống."""
    from reference import _QUESTION

    def call(messages, seed):
        rng = random.Random(seed)
        last_user = messages[-1]["content"]
        if "Kết quả" not in last_user and "Lỗi" not in last_user and "Schema" in last_user:
            m = _QUESTION.search(last_user)
            city, month = m.group(1), int(m.group(2))
            return (
                "QUERY: SELECT SUM(o.amount) FROM orders o "
                "JOIN customers c ON c.id = o.customer_id "
                f"WHERE c.city = '{city}' AND o.month = {month} AND o.status = 'paid'"
            )
        m = re.search(r"\((-?\d+|None),\)", last_user)
        value = 0 if (not m or m.group(1) == "None") else int(m.group(1))
        if rng.random() < corrupt_prob:
            value += rng.choice([-1000, 1000, 5000])
        return f"SUBMIT: {value}"
    return call


def run_episode(env, backend, seed, k_index, system=SYSTEM_V1):
    obs = env.reset(seed)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": obs}]
    raw = []
    while not env.done:
        sample_seed = (seed * 1000 + k_index) * 100 + env.steps
        text = backend(messages, sample_seed)
        raw.append(text)
        obs, _ = env.step(parse_action(text))
        messages.append({"role": "assistant", "content": text})
        messages.append({"role": "user", "content": obs})
    verdict, reason = env.final
    return {
        "seed": seed,
        "k": k_index,
        "verdict": verdict,
        "reason": reason,
        "steps": env.steps,
        "trajectory": env.trajectory,
        "raw": raw,
    }


def parse_range(s):
    a, _, b = s.partition("-")
    return list(range(int(a), int(b or a) + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["ollama", "stub"], required=True)
    ap.add_argument("--model", default=os.environ.get("OLLAMA_MODEL", ""))
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--seeds", default="0-9", help="ví dụ 0-9 hoặc 5")
    ap.add_argument("--k", type=int, default=4, help="số lượt mỗi task")
    ap.add_argument("--prompt", choices=sorted(PROMPTS), default="v1")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    system = PROMPTS[args.prompt]

    if args.backend == "ollama":
        if not args.model:
            ap.error("--model là bắt buộc với backend ollama")
        backend = ollama_backend(args.url, args.model, args.temperature)
    else:
        backend = stub_backend()

    env = SQLEnv()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    seeds = parse_range(args.seeds)
    with open(args.out, "w", encoding="utf-8") as f:
        for seed in seeds:
            n_pass = 0
            for k in range(args.k):
                rec = run_episode(env, backend, seed, k, system=system)
                rec["backend"] = args.backend
                rec["model"] = args.model if args.backend == "ollama" else "stub"
                rec["prompt"] = args.prompt
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_pass += rec["verdict"] == "PASS"
            print(f"seed {seed}: {n_pass}/{args.k} PASS")
    print(f"ghi {len(seeds) * args.k} lượt vào {args.out} (tối đa {MAX_STEPS} bước mỗi lượt)")


if __name__ == "__main__":
    main()
