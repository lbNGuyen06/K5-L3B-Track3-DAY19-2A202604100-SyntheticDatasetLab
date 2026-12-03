"""Lọc dataset từ file thô của run_model.py.

Luật lọc (theo thứ tự):
  1. FAIL của verifier              -> loại, lý do = lý do của verifier
  2. PASS trùng lặp trong cùng task -> loại, lý do = "trùng: cùng chuỗi QUERY với một lượt đã giữ"
  3. còn lại                        -> giữ

Đầu ra (ghi vào thư mục dataset/):
  kept.jsonl      mỗi dòng là một lượt PASS: câu hỏi, trajectory, đáp số
  rejected.jsonl  mọi lượt bị loại, kèm lý do
  stats.txt       số liệu để README

Chạy (từ env/):  python build_dataset.py ../runs/raw_20x4.jsonl ../dataset
"""

import json
import os
import sys
from collections import Counter, defaultdict

from sql_env import make_task


def queries_of(rec):
    """Chuỗi các QUERY đã chạy, dùng làm khoá khử trùng."""
    return tuple(a.strip() for a, _ in rec["trajectory"] if a.upper().startswith("QUERY"))


def main():
    if len(sys.argv) != 3:
        sys.exit("cách dùng: python build_dataset.py <raw.jsonl> <out_dir>")
    raw_path, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)

    with open(raw_path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]

    kept, rejected = [], []
    seen = defaultdict(set)  # seed -> khoá truy vấn đã giữ
    for r in rows:
        if r["verdict"] != "PASS":
            rejected.append({**r, "rule": "verifier", "why": r["reason"]})
            continue
        key = queries_of(r)
        if key in seen[r["seed"]]:
            rejected.append({**r, "rule": "trùng", "why": "trùng: cùng chuỗi QUERY với một lượt đã giữ"})
            continue
        seen[r["seed"]].add(key)
        kept.append(r)

    # Mỗi lượt giữ kèm câu hỏi, để dataset đọc được không cần chạy lại.
    kept_out = []
    for r in kept:
        task = make_task(r["seed"])
        kept_out.append({
            "task_seed": r["seed"],
            "sample": r["k"],
            "model": r["model"],
            "prompt": r.get("prompt"),
            "question": task["question"],
            "expected": task["expected"],
            "steps": r["steps"],
            "trajectory": r["trajectory"],
            "raw": r["raw"],
        })

    with open(os.path.join(out_dir, "kept.jsonl"), "w", encoding="utf-8") as f:
        for r in kept_out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(out_dir, "rejected.jsonl"), "w", encoding="utf-8") as f:
        for r in rejected:
            f.write(json.dumps({
                "task_seed": r["seed"],
                "sample": r["k"],
                "rule": r["rule"],
                "why": r["why"],
                "steps": r["steps"],
                "trajectory": r["trajectory"],
            }, ensure_ascii=False) + "\n")

    # Số liệu
    by_task = defaultdict(lambda: [0, 0])  # seed -> [sinh, giữ]
    for r in rows:
        by_task[r["seed"]][0] += 1
    for r in kept_out:
        by_task[r["task_seed"]][1] += 1
    reasons = Counter(r["why"] for r in rejected)
    mixed = sum(1 for s, (n, g) in by_task.items() if 0 < g and g < n)
    any_pass = sum(1 for s, (n, g) in by_task.items() if g > 0)

    lines = [
        f"file thô: {raw_path}",
        f"lượt sinh: {len(rows)}",
        f"lượt giữ (PASS, không trùng): {len(kept_out)}",
        f"lượt loại: {len(rejected)}",
        f"task: {len(by_task)}",
        f"task có ≥1 lượt giữ: {any_pass}",
        f"task có cả PASS lẫn FAIL: {mixed}",
        "",
        "lý do loại:",
    ]
    for why, c in reasons.most_common():
        lines.append(f"  {c:>4}  {why}")
    lines += ["", "theo task (sinh / giữ):"]
    for s in sorted(by_task):
        n, g = by_task[s]
        lines.append(f"  seed {s:>3}: {n} / {g}")
    text = "\n".join(lines) + "\n"
    with open(os.path.join(out_dir, "stats.txt"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
