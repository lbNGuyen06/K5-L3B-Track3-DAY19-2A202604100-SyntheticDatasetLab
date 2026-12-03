"""Tính pass rate p và số task có tín hiệu từ file JSONL của run_model.py.

Chạy (từ env/):  python passrate.py ../runs/pilot.jsonl
"""

import json
import sys
from collections import Counter, defaultdict


def load(paths):
    rows = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            rows.extend(json.loads(line) for line in f if line.strip())
    return rows


def main():
    if len(sys.argv) < 2:
        sys.exit("cách dùng: python passrate.py <file.jsonl> [...]")
    rows = load(sys.argv[1:])
    models = {r.get("model") for r in rows}
    backends = {r.get("backend") for r in rows}

    by_task = defaultdict(list)
    for r in rows:
        by_task[r["seed"]].append(r["verdict"] == "PASS")

    ks = {len(v) for v in by_task.values()}
    total = len(rows)
    n_pass = sum(sum(v) for v in by_task.values())
    p_hat = n_pass / total if total else float("nan")

    sft = sum(1 for v in by_task.values() if any(v))
    dpo = sum(1 for v in by_task.values() if any(v) and not all(v))
    zero = sum(1 for v in by_task.values() if all(v) or not any(v))
    n_tasks = len(by_task)

    print(f"backend: {', '.join(sorted(map(str, backends)))} | model: {', '.join(sorted(map(str, models)))}")
    print(f"task: {n_tasks} | lượt: {total} | k mỗi task: {sorted(ks)}")
    print(f"pass rate p̂ = {p_hat:.3f}  ({n_pass}/{total})")
    if n_tasks:
        print(f"task có ≥1 PASS (SFT):        {sft}/{n_tasks} = {sft / n_tasks:.2f}")
        print(f"task có cả PASS lẫn FAIL:     {dpo}/{n_tasks} = {dpo / n_tasks:.2f}")
        print(f"task toàn PASS hoặc toàn FAIL: {zero}/{n_tasks} = {zero / n_tasks:.2f}")

    # So với dự đoán 1 − p^k − (1 − p)^k, với k là số lượt thực tế của task.
    if len(ks) == 1 and n_tasks:
        k = ks.pop()
        pred = 1 - p_hat**k - (1 - p_hat) ** k
        print(f"dự đoán mixed với p̂ và k={k}: {pred:.2f} (quan sát {dpo / n_tasks:.2f})")

    print("\nTask theo số lượt PASS:")
    for seed in sorted(by_task):
        v = by_task[seed]
        print(f"  seed {seed:>3}: {sum(v)}/{len(v)}")

    fails = Counter(r["reason"] for r in rows if r["verdict"] != "PASS")
    if fails:
        print("\nLý do FAIL:")
        for reason, c in fails.most_common():
            print(f"  {c:>4}  {reason}")


if __name__ == "__main__":
    main()
