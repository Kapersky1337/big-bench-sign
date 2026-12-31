"""Independent rational replay and optional external score comparison.

Zeel Patel, a researcher. Python 3.10+. Reads the same publisher archive,
without importing audit.py, replay.py or the scoring function.
"""
import argparse
import csv
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import tarfile

TAR_HASH = "49c9d2eb981dcca785b881d313dd404675f643d383290d37f6bffb54387336b4"
METRIC = "numeric_match_with_0_1_relative_error"


def parse(s):
    try:
        # Reuse the documented input grammar only. Decimal accepts extra syntax.
        float(s)
        n = Decimal(s)
    except (InvalidOperation, ValueError):
        return None
    if not n.is_finite():
        return None
    return Fraction(n)


def check_archive(tar_path, output, public):
    if not __debug__:
        raise RuntimeError("Run without -O")
    h = hashlib.sha256()
    with tar_path.open("rb") as source:
        for block in iter(lambda: source.read(1048576), b""):
            h.update(block)
    assert h.hexdigest() == TAR_HASH
    totals = Counter()
    cohorts = defaultdict(set)
    with (output/"credits.csv").open() as table:
        audit = {(item["config"], int(item["shots"]), item["subtask"]): item
                 for item in csv.DictReader(table)}
    assert len(audit) == 408
    with (output/"aggregate.csv").open() as table:
        aggregates = {(item["config"], int(item["shots"])): item
                      for item in csv.DictReader(table)}
    assert len(aggregates) == 136
    with tarfile.open(tar_path, "r:") as contents:
        assert len(contents.getmembers()) == 34
        for mem in contents:
            results = json.load(contents.extractfile(mem))
            if public:
                score_name = Path(mem.name).name.replace("full-log_", "scores_")
                published = json.loads((public/score_name).read_bytes())
                assert published["scores"] == results["scores"]
                assert published["model"] == results["model"]
                totals["public score files"] += 1
            scores = {(r["subtask_description"], r["number_of_shots"]): r["score_dict"]
                      for r in results["scores"]}
            shifts = Counter()
            for query in results["queries"]:
                if query["function"] != "generate_text":
                    continue
                task = query["task"]
                s = query["shots"]
                n = len(query["samples"])
                assert n == 128
                old = new = removed = 0
                questions = set()
                for case in query["samples"]:
                    goal, = case["targets"].keys()
                    target = parse(goal)
                    response = parse(case["output"])
                    questions.add((case["input"].split("\n")[-1], goal))
                    assert target is not None
                    if response is None:
                        continue
                    tolerance = (abs(target) if target else 1) / Fraction(10)
                    within = target - tolerance <= response <= target + tolerance
                    new += within
                    old += within or target < 0
                    removed += not within and target < 0
                assert len(questions) == n
                cohorts[task].add(frozenset(questions))
                name = Path(mem.name).stem
                ref = audit.pop((name, s, task.split(":")[-1]))
                assert old == int(ref["original_hits"])
                assert new == int(ref["corrected_hits"])
                assert removed == int(ref["removed_hits"])
                assert scores[(task, s)][METRIC] == old / n
                shifts[s] += removed
                totals.update({"rows": n, "before": old, "after": new, "removed": removed})
            for shots in range(4):
                published_total = scores[("unit_conversion", shots)]["normalized_aggregate_score"]
                expected = published_total - 100 * shifts[shots] / (128*8)
                row = aggregates.pop((Path(mem.name).stem, shots))
                assert abs(expected - float(row["corrected"])) < 1e-10
    assert not audit and not aggregates
    print("Unique question sets per subtask", {k: len(v) for k,v in cohorts.items()})
    print("Direct rational intervals", dict(totals))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, default=Path("."))
    parser.add_argument("--public", type=Path)
    options = parser.parse_args()
    check_archive(options.archive, options.output, options.public)
