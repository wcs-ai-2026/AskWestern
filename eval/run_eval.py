"""Score AskWestern against the benchmark and save a dated results file.

Scores two metrics from ``eval/README.md`` on answerable questions:

- Hit rate: a hit if ``expected_source_url`` is the ``source_url`` of one of the
  top 5 chunks ``search()`` returns.
- Correctness: an LLM judge (``eval/judge.py``) compares ``answer()`` with
  ``expected_answer``. A refusal fails.

Unanswerable questions are recorded but not scored.

Run ``python eval/run_eval.py`` from the repo root. It writes
``eval/results/YYYY-MM-DD.csv`` (overwriting a same-day run) and prints both
scores. Correctness needs ``ANTHROPIC_API_KEY`` in ``.env``; without it every
answerable row records a judge error instead of a score.
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))

# Swap for askwestern.retrieve.search and askwestern.generate.answer once the
# real versions land.
from askwestern.stubs import answer, search  # noqa: E402

from judge import ERROR_PREFIX, judge_correctness, judge_model  # noqa: E402


BENCHMARK = ROOT / "eval" / "benchmark.jsonl"
RESULTS_DIR = ROOT / "eval" / "results"
K = 5

COLUMNS = [
    "id",
    "type",
    "category",
    "difficulty",
    "question",
    "expected_source_url",
    "retrieved_urls",
    "hit",
    "answer",
    "correct",
    "judge_reason",
]

# returns a list of questions from benchmark.jsonl - reads one line at a time
def load_benchmark(path: Path) -> List[Dict[str, Any]]:
    """Read one benchmark item (contract 4) per non-blank line."""
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def score(item: Dict[str, Any]) -> Dict[str, Any]:
    """Retrieve for one question and return its results row."""
    urls = [chunk["source_url"] for chunk in search(item["question"], k=K)]
    hit = ""
    reply = ""
    correct = ""
    judge_reason = ""
    if item["type"] == "answerable":
        hit = int(item["expected_source_url"] in urls)
        result = answer(item["question"])
        verdict = judge_correctness(item["question"], item["expected_answer"], result)
        reply = result["answer"]
        correct = verdict["correct"]
        judge_reason = verdict["reason"]
    return {
        "id": item["id"],
        "type": item["type"],
        "category": item["category"],
        "difficulty": item["difficulty"],
        "question": item["question"],
        "expected_source_url": item.get("expected_source_url") or "",
        "retrieved_urls": " | ".join(urls),
        "hit": hit,
        "answer": reply,
        "correct": correct,
        "judge_reason": judge_reason,
    }

#scores each question, save the CSV and prints dated result to results folder
def main() -> None:
    rows = [score(item) for item in load_benchmark(BENCHMARK)]

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = RESULTS_DIR / f"{date.today().isoformat()}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    scored = [row["hit"] for row in rows if row["hit"] != ""]
    hits = sum(scored)
    pct = 100 * hits / len(scored) if scored else 0.0
    print(f"Hit rate: {hits}/{len(scored)} = {pct:.0f}%")

    judged = [row["correct"] for row in rows if row["correct"] != ""]
    right = sum(judged)
    cpct = 100 * right / len(judged) if judged else 0.0
    print(f"Correctness: {right}/{len(judged)} = {cpct:.0f}% (judge: {judge_model()})")
    errors = sum(row["judge_reason"].startswith(ERROR_PREFIX) for row in rows)
    if errors:
        print(f"WARNING: {errors} judge errors; correctness is not reliable. See judge_reason.")
    print(f"Results saved to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
