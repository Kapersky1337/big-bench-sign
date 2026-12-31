"""Audit the archived BIG-bench relative-error scorer. Zeel Patel, a researcher.

Python 3.10+. No dependencies. No model calls. Do not use python -O.
With --raw DIR read previously verified source files from DIR instead of GitHub.
No examples or response texts are printed or redistributed.
"""
import argparse
import ast
import concurrent.futures
import hashlib
import json
import math
import re
import urllib.request
from fractions import Fraction
from pathlib import Path
from typing import Dict, List

REVISION = "092b196c1f8f14a54bbc62f24759d43bde46dd3b"
ROOT = f"https://raw.githubusercontent.com/google/BIG-bench/{REVISION}/bigbench/"
METRIC = "numeric_match_with_0_1_relative_error"
SUBTASKS = ("unit_addition_general", "unit_addition_same", "unit_conversion_with_relative_error")
SOURCES = {
    "task_metrics": ("api/task_metrics.py", "0d210ed501882ee38742f689b5e4bbc363a7481ef39dc8ee9959bfbc39903e73"),
    "test": ("api/test_task_metrics.py", "1eebee110eaec156079390de3886f06fc455ab9fdcf93188a8f8237e64dc2ac0"),
    "unit_addition_general": ("benchmark_tasks/unit_conversion/unit_addition_general/task.json", "287d367004d0c6bb634d7801774e441d416d441aac7d7bf4b7a631339fedb1ed"),
    "unit_addition_same": ("benchmark_tasks/unit_conversion/unit_addition_same/task.json", "c9c6afbe5ad21bcd27f614dcf97404d9029f48cbe7ee12b07d0949b9c4c3b7f8"),
    "unit_conversion_with_relative_error": ("benchmark_tasks/unit_conversion/unit_conversion_with_relative_error/task.json", "a8d980fe437016eef2d1b646701c1309e850786405f352f87ff7887a379e767e"),
}


def read_source(name, folder):
    path, digest = SOURCES[name]
    if folder:
        body = (folder / name).read_bytes()
    else:
        with urllib.request.urlopen(ROOT + path, timeout=180) as res:
            body = res.read()
    if hashlib.sha256(body).hexdigest() != digest:
        raise ValueError(f"Source changed for {name}. Stopping.")
    return body.decode("utf-8")


def upstream(source):
    # Use only the two numeric functions in the digest-pinned official source.
    names = {"check_if_numeric_value_is_within_relative_error", METRIC + "_fn"}
    snippet = "\n".join(source.splitlines()[453:495])
    nodes = [node for node in ast.parse(snippet).body
             if isinstance(node, ast.FunctionDef) and node.name in names]
    assert len(nodes) == 2
    env = {"List": List, "Dict": Dict}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "task_metrics.py", "exec"), env)
    return env["check_if_numeric_value_is_within_relative_error"], env[METRIC + "_fn"]


def corrected(value, target, tolerance=0.1):
    try:
        number, goal = float(value), float(target[0])
    except ValueError:
        return False
    return abs(number - goal) / (abs(goal) if goal != 0 else 1) <= tolerance


def exact(value, target):
    try:
        number, goal = Fraction(value), Fraction(target[0])
    except ValueError:
        return False
    return 10 * abs(number - goal) <= (abs(goal) if goal else 1)


def load_data(source, deduplicate=False):
    task = json.loads(source)
    assert task["preferred_score"] == METRIC and task["metrics"] == [METRIC]
    entries = task["examples"]
    assert len(entries) == 3000
    if deduplicate:
        # Reproduce Google json_task.py L459-490 for the JSON objects here.
        rows = list(dict.fromkeys(json.dumps(entry) for entry in entries))
        entries = [json.loads(row) for row in rows]
        assert len(set(row["input"] for row in entries)) == len(entries)
    targets = [[item["target"]] for item in entries]
    assert all(isinstance(t, str) and math.isfinite(float(t)) for t, in targets)
    return targets


def fixture(source, check, score):
    snippet = "\n" * 277 + "\n".join(source.splitlines()[277:309])
    test = next(n for n in ast.parse(snippet).body
                if isinstance(n, ast.FunctionDef) and n.name == "test_" + METRIC + "_fn")
    rows = next(n.value.elts for n in test.body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "test_data")
    lines = source.splitlines()
    actual, expected, revised, mismatch = [], [], [], []
    assert len(rows) == 18
    for row in rows:
        target, value = ast.literal_eval(row)
        label = lines[row.lineno - 1].split("#")[-1].strip()
        assert label in {"Good", "Bad"}
        expected.append(label == "Good")
        actual.append(check(value, target, 0.1))
        revised.append(corrected(value, target))
        assert revised[-1] == exact(value, target)
        if actual[-1] != expected[-1]:
            mismatch.append(row.lineno)
    targets, responses = zip(*(ast.literal_eval(row) for row in rows))
    assert score(targets, responses)[METRIC] == sum(actual)/18 == sum(expected)/18 == 9/18
    assert re.search(r"9 / 18", ast.get_source_segment(source, test))
    assert mismatch == [292, 293, 295, 296] and sum(revised) == 7
    print("Upstream test. Passed 9/18 as expected, but four comments disagree.")
    print("Disagreements on lines", ", ".join(map(str, mismatch)))
    print("After sign correction, 7 of the original 18 pairs qualify.")


def main():
    if not __debug__:
        raise RuntimeError("Run without -O to enable verification.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path)
    folder = parser.parse_args().raw
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        files = dict(zip(SOURCES, pool.map(lambda k: read_source(k, folder), SOURCES)))
    check, score = upstream(files["task_metrics"])
    fixture(files["test"], check, score)
    assert check("100", ["-100"], 0.1) and not check("-100", ["100"], 0.1)
    print("Current scorer accepts 100 for -100, rejects -100 for 100.")
    for deduplicate in (False, True):
        print("After exact deduplication" if deduplicate else "As distributed")
        print("Subtask | rows | negative | zero | 1e100 old | 1e100 fixed | 0 old | 0 fixed")
        totals = []
        for name in SUBTASKS:
            targets = load_data(files[name], deduplicate)
            n = len(targets)
            negative = sum(float(t) < 0 for t, in targets)
            zero = sum(float(t) == 0 for t, in targets)
            results = []
            for guess in ("1e100", "0"):
                original = [check(guess, t, 0.1) for t in targets]
                repaired = [corrected(guess, t) for t in targets]
                assert repaired == [exact(guess, t) for t in targets]
                assert score(targets, [guess] * n)[METRIC] == sum(original)/n
                assert [a != b for a, b in zip(original, repaired)] == [float(t) < 0 for t, in targets]
                results.extend([sum(original), sum(repaired)])
            row = [n, negative, zero, *results]
            totals.append(row)
            print(name, *row, sep=" | ")
        print("All", *map(sum, zip(*totals)), sep=" | ")


if __name__ == "__main__":
    main()
