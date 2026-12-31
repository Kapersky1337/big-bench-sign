"""Replay a constant answer on the numeric questions only, at the scorer input."""
import argparse
import csv
import hashlib
import json
import tarfile
from collections import Counter, defaultdict
from pathlib import Path
from audit import METRIC, SUBTASKS, corrected, read_source, upstream
from replay import write_csv


def run(archive, raw):
    digest = hashlib.sha256()
    with archive.open("rb") as src:
        for block in iter(lambda: src.read(1048576), b""):
            digest.update(block)
    if digest.hexdigest() != "49c9d2eb981dcca785b881d313dd404675f643d383290d37f6bffb54387336b4":
        raise ValueError("Expected the original BIG-G unit conversion tar file")
    match, score = upstream(read_source("task_metrics", raw))
    with Path(__file__).with_name("credits.csv").open() as src:
        hits = {(r["config"], int(r["shots"]), r["subtask"]):
                (int(r["original_hits"]), int(r["corrected_hits"])) for r in csv.DictReader(src)}
    assert len(hits) == 408
    panels, control, rows = {}, {}, []
    with tarfile.open(archive, "r:") as logs:
        for member in logs:
            if not member.isfile() or not member.name.endswith(".json"):
                continue
            data = json.load(logs.extractfile(member))
            if "queries" not in data:
                continue
            model = Path(member.name).stem
            samples = defaultdict(list)
            for q in data["queries"]:
                if q["function"] == "generate_text":
                    samples[q["shots"], q["task"].split(":")[-1]].extend(q["samples"])
            for shots in range(4):
                original = revised = 0
                for task in SUBTASKS:
                    items = samples[shots, task]
                    panel = tuple((x["input"].split("\n")[-1], tuple(x["targets"])) for x in items)
                    assert len(set(panel)) == len(panel) == 128
                    assert panels.setdefault(task, panel) == panel
                    targets = [list(x["targets"]) for x in items]
                    assert all(len(t) == 1 for t in targets)
                    old = sum(match("0", t, 0.1) for t in targets)
                    new = sum(corrected("0", t) for t in targets)
                    assert score(targets, ["0"] * 128)[METRIC] == old / 128
                    assert old == sum(float(t[0]) <= 0 for t in targets)
                    assert new == sum(float(t[0]) == 0 for t in targets)
                    assert control.setdefault(task, (old, new)) == (old, new)
                    before, after = hits.pop((model, shots, task))
                    assert before == sum(match(x["output"], list(x["targets"]), 0.1) for x in items)
                    assert after == sum(corrected(x["output"], list(x["targets"])) for x in items)
                    original += before
                    revised += after
                baseline, fixed = map(sum, zip(*control.values()))
                rows.append([model, shots, original, baseline, revised, fixed])
    assert not hits and len(rows) == 136
    print("Zero credits by subtask before and after", control)
    figure = [r for r in rows if r[0].endswith("_T=0") and r[1] == 1]
    assert len(figure) == 12
    for label, subset in [("Figure 7(a) numeric parts", figure), ("All numeric runs", rows)]:
        for i, rule in [(2, "original"), (4, "corrected")]:
            outcomes = Counter("win" if r[i+1] > r[i] else "tie" if r[i+1] == r[i] else "loss" for r in subset)
            print(label, rule, "zero as control", dict(outcomes))
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    rows = run(args.archive, args.raw)
    if args.out:
        write_csv(args.out, ("config", "shots", "model_original", "zero_original",
                             "model_corrected", "zero_corrected"), rows)
