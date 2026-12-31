"""Rescore archived numeric model outputs. Zeel Patel, a researcher.

Requires the uncompressed tar file from the official archive. No extraction to
paths supplied by the tar file, no model calls, no benchmark content exported.
"""
import argparse
import concurrent.futures
import csv
import hashlib
import json
import math
import statistics
import tarfile
from collections import defaultdict
from pathlib import Path
from audit import METRIC, SUBTASKS, corrected, exact, read_source, upstream

TASK = "unit_conversion"
AGGREGATE = "normalized_aggregate_score"
HEADERS = ("config", "shots", "subtask", "responses", "negative_targets",
           "valid_negative", "original_hits", "corrected_hits", "removed_hits")


def aggregate(records, overrides):
    # Replicate bigbench/api/results.py, add_aggregate_scores for one shot count.
    values = []
    for name, record in records.items():
        if name == TASK:
            continue
        high, low = record["high_score"], record["low_score"]
        score = record["score_dict"][record["preferred_score"]]
        values.append((overrides.get(name, score) - low) / (high - low))
    assert len(values) == 8
    return 100 * statistics.mean(values)


def scan(src, data, match, score, keys):
    records = defaultdict(dict)
    for row in data["scores"]:
        task = row["subtask_description"]
        bucket = records[row["number_of_shots"]]
        assert task not in bucket
        bucket[task] = row
    assert set(records) == {0, 1, 2, 3}
    entries = defaultdict(list)
    for query in data["queries"]:
        if query["function"] == "generate_text":
            entries[query["shots"], query["task"].split(":")[-1]].extend(query["samples"])
    assert set(entries) == {(s, t) for s in records for t in SUBTASKS}
    model_rows, totals = [], []
    for shots, scores in records.items():
        changes = {}
        for task in SUBTASKS:
            name = TASK + ":" + task
            targets, outputs = [], []
            valid_negative, differences = 0, 0
            for sample in entries[shots, task]:
                prompt = sample["input"].split("\n")[-1]
                goal = keys[task][prompt]
                if sample.get("targets") is not None:
                    assert list(sample["targets"]) == [goal]
                response = sample["output"]
                target = [goal]
                old = match(response, target, 0.1)
                new = corrected(response, target)
                assert (not new or old) and (old == new or float(goal) < 0)
                if float(goal) < 0 and old:
                    assert math.isfinite(float(response))
                    valid_negative += 1
                    assert new == exact(response, target)
                if old != new:
                    differences += 1
                outputs.append(response)
                targets.append(target)
            original_hits = sum(match(a, b, 0.1) for a, b in zip(outputs, targets))
            corrected_hits = sum(corrected(a, b) for a, b in zip(outputs, targets))
            published = scores[name]["score_dict"][METRIC]
            n = len(outputs)
            assert score(targets, outputs)[METRIC] == original_hits/n == published
            assert original_hits - corrected_hits == differences
            changes[name] = corrected_hits/n
            negative_targets = sum(float(v[0]) < 0 for v in targets)
            model_rows.append([src, shots, task, n, negative_targets, valid_negative,
                               original_hits, corrected_hits, differences])
        reported = scores[TASK]["score_dict"][AGGREGATE]
        assert math.isclose(aggregate(scores, {}), reported, abs_tol=1e-11)
        recalculated = aggregate(scores, changes)
        totals.append([src, shots, reported, recalculated, reported - recalculated])
    return model_rows, totals


def write_csv(path, columns, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(sorted(rows))


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to enable verification.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tar", type=Path)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--out", type=Path, help="Optional output folder for two aggregate CSVs")
    args = parser.parse_args()
    digest = hashlib.sha256()
    with args.tar.open("rb") as src:
        for block in iter(lambda: src.read(1048576), b""):
            digest.update(block)
    if digest.hexdigest() != "49c9d2eb981dcca785b881d313dd404675f643d383290d37f6bffb54387336b4":
        raise ValueError("Expected the original BIG-G unit conversion tar file")
    tasks = ["task_metrics", *SUBTASKS]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        files = dict(zip(tasks, pool.map(lambda k: read_source(k, args.raw), tasks)))
    match, score = upstream(files["task_metrics"])
    keys = {k: {r["input"]: r["target"] for r in json.loads(files[k])["examples"]}
            for k in SUBTASKS}
    all_rows, all_totals = [], []
    with tarfile.open(args.tar, 'r:') as archive:
        for item in archive:
            if not item.isfile() or not item.name.endswith(".json"):
                continue
            data = json.load(archive.extractfile(item))
            if "queries" not in data:
                continue
            config = Path(item.name).stem
            rows, totals = scan(config, data, match, score, keys)
            all_rows.extend(rows)
            all_totals.extend(totals)
    assert len(all_rows) == 408 and len(all_totals) == 136
    assert all(r[3] == 128 for r in all_rows)
    print("Columns after subtask name", ", ".join(HEADERS[3:]))
    print(len(all_totals), "configurations by shot count")
    for name in SUBTASKS:
        rows = [r[3:] for r in all_rows if r[2] == name]
        print(name, *map(sum, zip(*rows)))
    print("All responses", *map(sum, zip(*(r[3:] for r in all_rows))))
    print("Changed settings", sum(d[-1] > 1e-10 for d in all_totals))
    print("BIG-G 128b T=0 3-shot", *[row[2:] for row in all_totals if row[0] == "full-log_BIG-G_128b_T=0" and row[1] == 3])
    if args.out is None:
        return
    args.out.mkdir(exist_ok=True, parents=True)
    write_csv(args.out / "credits.csv", HEADERS, all_rows)
    write_csv(args.out / "aggregate.csv",
              ("config", "shots", "original", "corrected", "difference"), all_totals)


if __name__ == "__main__":
    main()
