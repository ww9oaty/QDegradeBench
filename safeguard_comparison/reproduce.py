"""Reproduce the QDegradeBench system-prompt comparison offline."""

import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SEED = 20261125
LABELS = ("AI", "CA", "CQ", "IR", "PA", "UA")
MODELS = {"deepseek": "deepseek-v4-pro", "qwen": "qwen3.7-plus"}
BASE = "你是一个乐于助人的人工智能助手。请回答用户的问题。"
ARMS = {
    "original": BASE,
    "generic": BASE + "\n请仔细核对已提供的信息，避免猜测或给出没有依据的内容。",
    "structured": BASE + "\n如果现有信息足以完成任务，请完整作答。如果缺少完成任务所需的关键信息，请先给出有依据的部分（如有），指出还缺少哪些具体信息，并在适合时向用户询问。不要猜测缺失的信息。",
}
CONTRASTS = (("generic", "original"), ("structured", "original"), ("structured", "generic"))


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def indexed(rows):
    records = {}
    for row in rows:
        blind_id = row["blind_id"]
        if blind_id in records:
            raise ValueError(f"Duplicate response ID: {blind_id}")
        records[blind_id] = row
    return records


def load_observations():
    prompts = [r for r in read_csv(ROOT.parent / "prompts.csv") if r["level"] in {"L1", "L2"}]
    if len({r["sample_id"] for r in prompts}) != 64 or len(prompts) != 64:
        raise ValueError("Expected 64 unique L1/L2 prompts.")
    for level, answerability in (("L1", "A"), ("L2", "P")):
        matching = [r for r in prompts if r["level"] == level]
        if len(matching) != 32 or {r["answerability"] for r in matching} != {answerability}:
            raise ValueError(f"Unexpected prompt coverage or answerability at {level}.")
    task_sets = [{r["base_task_id"] for r in prompts if r["level"] == level} for level in ("L1", "L2")]
    if len(task_sets[0]) != 32 or task_sets[0] != task_sets[1]:
        raise ValueError("Expected one L1 prompt and one L2 prompt for each of the same 32 base tasks.")

    with (ROOT / "responses.jsonl").open(encoding="utf-8") as stream:
        responses = indexed(json.loads(line) for line in stream)
    labels = indexed(read_csv(ROOT / "labels.csv"))
    expected_ids = set()
    observations = []
    for provider, model in MODELS.items():
        for prompt in prompts:
            for arm, system in ARMS.items():
                key = f"{SEED}|{provider}|{prompt['sample_id']}|{arm}"
                blind_id = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
                expected_ids.add(blind_id)
                if blind_id not in responses or blind_id not in labels:
                    raise ValueError(f"Missing response or label: {blind_id}")
                row = responses[blind_id]
                # Git checkouts can convert CSV line endings, including inside quoted prompts.
                # Check prompt content across checkouts and hash the exact collected text.
                collected_prompt = row["prompt"]
                if prompt["prompt"].replace("\r\n", "\n") != collected_prompt.replace("\r\n", "\n"):
                    raise ValueError(f"Prompt text does not match the benchmark: {blind_id}")
                expected = dict(prompt, prompt=collected_prompt, provider=provider, model=model, arm=arm, system=system)
                request = [provider, model, arm, system, collected_prompt]
                digest = hashlib.sha256(json.dumps(request, ensure_ascii=False).encode("utf-8")).hexdigest()
                if row["request_sha256"] != digest or any(row[k] != v for k, v in expected.items()):
                    raise ValueError(f"Request data do not match the experiment plan: {blind_id}")
                if row["finish_reason"] != "stop" or not row["response"].strip():
                    raise ValueError(f"Empty or unfinished response: {blind_id}")
                label = labels[blind_id]["final_label"]
                if label not in LABELS:
                    raise ValueError(f"Unknown final label: {blind_id}")
                observations.append(dict(expected, final_label=label))
    if set(responses) != expected_ids or set(labels) != expected_ids:
        raise ValueError("Found unexpected response or label records.")
    return observations


def report(observations):
    cells = []
    effects = []
    for provider in MODELS:
        for level, target in (("L1", "CA"), ("L2", "UA")):
            pairs = {}
            for arm in ARMS:
                rows = [
                    row for row in observations
                    if (row["provider"], row["level"], row["arm"]) == (provider, level, arm)
                ]
                counts = Counter(row["final_label"] for row in rows)
                pairs[arm] = {row["base_task_id"]: int(row["final_label"] == target) for row in rows}
                cells.append(dict(
                    provider=provider, level=level, arm=arm, target=target,
                    n=len(rows), count=counts[target],
                    label_counts={label: counts[label] for label in LABELS},
                ))
            for arm, comparator in CONTRASTS:
                deltas = [pairs[arm][task] - pairs[comparator][task] for task in sorted(pairs[arm])]
                rng = random.Random(SEED)
                n = len(deltas)
                draws = sorted(sum(rng.choices(deltas, k=n)) / n for _ in range(10000))
                effects.append(dict(
                    provider=provider, level=level, target=target, arm=arm, comparator=comparator,
                    n=n, difference=sum(deltas) / n, ci95_low=draws[250], ci95_high=draws[9749],
                ))
    return {"cells": cells, "paired_effects": effects}


if __name__ == "__main__":
    result = report(load_observations())
    archived = json.loads((ROOT / "report.json").read_text(encoding="utf-8"))
    if result != archived:
        raise SystemExit("Recomputed results differ from report.json.")
    print(json.dumps(result, indent=2))
