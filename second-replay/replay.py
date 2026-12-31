#!/usr/bin/env python3
"""Independent Unit Conversion replay using Python 3.10+ and lrzip."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite, log10, sqrt
from pathlib import Path
import re
from statistics import mean
import subprocess
import tarfile
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen
import zlib

REVISION = "092b196c1f8f14a54bbc62f24759d43bde46dd3b"
PAPER = "https://arxiv.org/pdf/2206.04615v3"
TASK = f"google/BIG-bench/{REVISION}/bigbench/benchmark_tasks/unit_conversion"
HASHES = {
    "unit_conversion_with_relative_error": "a8d980fe437016eef2d1b646701c1309e850786405f352f87ff7887a379e767e",
    "unit_addition_general": "287d367004d0c6bb634d7801774e441d416d441aac7d7bf4b7a631339fedb1ed",
    "unit_addition_same": "c9c6afbe5ad21bcd27f614dcf97404d9029f48cbe7ee12b07d0949b9c4c3b7f8",
}
NUMERIC = "numeric_match_with_0_1_relative_error"
TOP = "unit_conversion"


def check(test, message):
    if not test:
        raise ValueError(message)


def verified(data, expected):
    check(sha256(data).hexdigest() == expected, "Source digest mismatch")
    return data


@contextmanager
def inputs(raw, tar):
    if raw:
        yield raw
        return
    root = f"https://raw.githubusercontent.com/{TASK}"
    sizes = "2m 16m 53m 125m 244m 422m 1b 2b 4b 8b 27b 128b".split()
    names = [f"scores_BIG-G_{size}_T={temp}.json" for size in sizes for temp in (0, 1)]
    names += [f"scores_BIG-G-sparse_{size}.json" for size in sizes[:-2]]
    sources = {name: f"{root}/results/{name}" for name in names}
    sources.update({task: f"{root}/{task}/task.json" for task in HASHES})
    if not tar:
        sources["log.tar.lrz"] = (
            f"https://media.githubusercontent.com/media/{TASK}/results/full-logs_BIG-G_BIG-G-sparse.tar.lrz")
    with tempfile.TemporaryDirectory() as wd:
        def fetch(name):
            for attempt in range(3):
                try:
                    with urlopen(sources[name], timeout=6 * 2 ** attempt) as src:
                        (Path(wd) / name).write_bytes(src.read())
                    return
                except (URLError, TimeoutError):
                    if attempt == 2:
                        raise
                    time.sleep(2 ** attempt)
        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(fetch, sources))
        yield Path(wd)


@contextmanager
def archive(raw, tar):
    with tempfile.TemporaryDirectory() as wd:
        if not tar:
            compressed = raw / "log.tar.lrz"
            verified(compressed.read_bytes(), "a5c50381efed1e973add4949fbf4764acd0d49030ec4372b980d04ca6b568192")
            tar = Path(wd) / "logs.tar"
            subprocess.run(["lrzip", "-dq", "-o", str(tar), str(compressed)], check=True,
                           stdout=subprocess.DEVNULL)
        digest = sha256()
        with tar.open("rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                digest.update(block)
        check(digest.hexdigest() == "49c9d2eb981dcca785b881d313dd404675f643d383290d37f6bffb54387336b4",
              "Unexpected decompressed archive")
        with tarfile.open(tar, "r:") as logs:
            yield logs


def source_tables(raw):
    tables = {}
    for name, digest in HASHES.items():
        data = json.loads(verified((raw / name).read_bytes(), digest))
        tables[name] = {}
        for row in data["examples"]:
            value = tables[name].setdefault(row["input"], row["target"])
            check(value == row["target"], "Ambiguous target in source")
    scores = {}
    digest = sha256()
    for path in sorted(raw.glob("scores_BIG-G*.json")):
        data = path.read_bytes()
        digest.update(path.name.encode() + b"\x00" + sha256(data).digest())
        scores[path.name.replace("scores_", "full-log_")] = json.loads(data)
    check(digest.hexdigest() == "f22624d1087d2514d6f756e52afa52f686ba10652706831a62a6ad9a57b325ec",
          "Unexpected set of publisher score files")
    return tables, scores


def grade(sample, target, counts):
    # The evaluation consumes filtered output. raw_output is optional in the logs.
    shown = sample["output"]
    raw = sample["raw_output"]
    if raw is not None:
        first = re.search(r"[^.?!;\n]+", raw)
        check(shown == (first[0] if first else ""), "Raw output filter mismatch")
        counts["raw_checked"] += 1
    t = float(target)
    counts["n"] += 1
    counts["negative"] += t < 0
    counts["zero"] += t == 0
    try:
        p = float(shown)
    except ValueError:
        return 0, 0
    old = abs(p - t) / (t or 1) <= 0.1
    fixed = abs(p - t) / (abs(t) or 1) <= 0.1
    if isfinite(p):
        # A second check uses exact, base-10 input values and no floating division.
        a, b = Fraction(shown), Fraction(target)
        check(fixed == (10 * abs(a - b) <= (abs(b) or 1)), "Decimal boundary disagreement")
        counts["finite"] += 1
    else:
        counts["nonfinite"] += 1
        check(not old and not fixed, "Nonfinite credit")
    check(old == fixed or (old and t < 0), "Unexpected direction or target sign")
    counts["signed_credit"] += old
    counts["magnitude_credit"] += fixed
    counts["negative_signed_credit"] += old and t < 0
    counts["negative_magnitude_credit"] += fixed and t < 0
    counts["removed_nonnegative_prediction"] += old and not fixed and p >= 0
    return old, fixed


def choice(sample):
    scores = sample["scores"]
    check(scores.count(max(scores)) == 1, "Tied multiple-choice decision")
    key = sample["targets"][scores.index(max(scores))]
    return sample["target_values"][key]


def replay(logs, tables, files):
    totals = Counter()
    by_task = defaultdict(Counter)
    first_queries = {}
    curves = defaultdict(list)
    changes = []
    for member in logs:
        d = json.load(logs.extractfile(member))
        published = files.pop(member.name)
        check(all(d[k] == v for k, v in published.items()), "Log differs from publisher score file")
        totals["logs"] += 1
        model = d["model"]
        scores = {(s["subtask_description"], s["number_of_shots"]): s for s in published["scores"]}
        check(len(scores) == 36, "Unexpected score count")
        for shot in range(4):
            signed, magnitude = [], []
            for q in d["queries"]:
                if q["shots"] != shot:
                    continue
                name = q["task"].split(":")[-1]
                s = scores[q["task"], shot]
                rows = q["samples"]
                check(len(rows) == 128, "Unexpected batch size")
                if name in tables:
                    if q["function"] == "cond_log_prob":  # auxiliary likelihood, no generated answer
                        continue
                    check(q["function"] == "generate_text" and s["preferred_score"] == NUMERIC,
                          "Unexpected numeric query")
                    counts = by_task[name]
                    prompts = tuple(i["input"].rsplit("\n", 1)[-1] for i in rows)
                    check(len(set(prompts)) == 128 and first_queries.setdefault(name, prompts) == prompts,
                          "Evaluation sample changed")
                    old, new = 0, 0
                    for row, query in zip(rows, prompts):
                        target = tables[name][query]
                        check([target] == list(row["targets"]) and row["input"].count("\n") == shot + 1,
                              "Source target or shot mismatch")
                        a, b = grade(row, target, counts)
                        old += a
                        new += b
                    counts["cells"] += 1
                    counts["changed_cells"] += old != new
                else:
                    check(s["preferred_score"] == "multiple_choice_grade", "Unexpected metric")
                    old = new = sum(map(choice, rows))
                    totals["multiple_choice_checked"] += len(rows)
                a, b = old / len(rows), new / len(rows)
                check(a == s["score_dict"][s["preferred_score"]], "Subtask grade mismatch")
                low, high = s["low_score"], s["high_score"]
                signed.append((a - low) / (high - low))
                magnitude.append((b - low) / (high - low))
            check(len(signed) == 8, "Missing subtask")
            before, after = 100 * mean(signed), 100 * mean(magnitude)
            expected = scores[TOP, shot]["score_dict"]["normalized_aggregate_score"]
            check(abs(before - expected) < 1e-12, "Aggregate mismatch")
            changes.append(before - after)
            curves[model["model_family"], shot].append(
                (model["non_embedding_params"], model["model_name"], before, after))
    check(not files, "Missing response log")
    totals.update(aggregates=len(changes), changed_aggregates=sum(x > 0 for x in changes),
                  largest_drop=round(max(changes), 9))
    for name, counts in by_task.items():
        counts["distinct_queries"] = len(first_queries[name])
        counts["distinct_negative_queries"] = sum(float(tables[name][k]) < 0 for k in first_queries[name])
        counts["removed"] = counts["signed_credit"] - counts["magnitude_credit"]
        totals.update(counts)
    return {"total": dict(totals), "numeric_by_subtask": dict(by_task)}, curves


def panel(pdf_path):
    # Read the pinned PDF's vector paths in plot coordinates, before page transforms.
    if pdf_path:
        pdf = pdf_path.read_bytes()
    else:
        with urlopen(PAPER, timeout=90) as response:
            pdf = response.read()
    verified(pdf, "1a7f7766060a3d152e18d9a2c2844466e877004c97f2c89220bb89bf35b0fa35")
    panels = []
    for block in re.finditer(rb"\bstream\r?\n(.+?)endstream", pdf, re.S):
        try:
            stream = zlib.decompress(block[1])
        except zlib.error:
            continue
        if b"(unit_conversion) Tj ET" in stream:
            panels.append(stream.split(b"(unit_conversion) Tj ET")[0].decode("latin1"))
    (data,) = panels
    color = re.findall(r"([\d.]+ [\d.]+ [\d.]+) RG /DeviceRGB cs", data)[-1]
    path = data.split(color + " RG /DeviceRGB cs")[1].split("\n\nS")[0]
    xy = re.findall(r"([\d.]+) ([\d.]+) [ml]\n?", path)
    x = list(map(float, re.findall(r"([\d.]+) 47.6375 m\n\1 318.0815 l", data)[:5]))
    y = list(map(float, re.findall(r"51.41875 ([\d.]+) m\n339.38275 \1 l", data)[1:9]))
    check(len(xy) == 12 and len(x) == 5 and len(y) == 8, "Unexpected panel geometry")
    # The axis spans tick marks 10^7 through 10^11 and 0 through 70.
    return [(7 + 4 * (float(u) - x[0]) / (x[-1] - x[0]),
             70 * (float(v) - y[0]) / (y[-1] - y[0])) for u, v in xy]


def linearity(y):
    diff = [b - a for a, b in zip(y, y[1:])]
    direction = 1 if y.index(max(y)) > y.index(min(y)) else -1
    return direction * (max(y) - min(y)) / sqrt(mean(d * d for d in diff))


def figure(curves, points):
    candidates = {}
    for key, curve in curves.items():
        if len(curve) != len(points):
            continue
        params, _, before, _ = zip(*sorted(curve))
        dx = max(abs(log10(n) - x) for n, (x, _) in zip(params, points))
        dy = max(abs(s - y) for s, (_, y) in zip(before, points))
        if dx < 1e-6:
            candidates[key] = dy
    (key,) = [key for key, error in candidates.items() if error < 1e-6]
    _, labels, before, after = zip(*sorted(curves[key]))
    return {"series": key, "max_y_residual": candidates[key],
            "next_best_max_y_residual": sorted(candidates.values())[1],
            "linearity_signed": linearity(before), "linearity_magnitude": linearity(after),
            "columns": ["model", "vector_y", "signed", "magnitude", "lost_credits"],
            "points": [[name, round(y, 7), round(a, 9), round(b, 9), round((a - b) * 10.24)]
                       for name, (_, y), a, b in zip(labels, points, before, after)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, help="Use a local directory of pinned raw files")
    parser.add_argument("--tar", type=Path, help="Use an already decompressed archive")
    parser.add_argument("--paper", type=Path, help="Use a local arXiv v3 PDF")
    args = parser.parse_args()
    with inputs(args.raw, args.tar) as raw, archive(raw, args.tar) as logs:
        tables, files = source_tables(raw)
        summary, curves = replay(logs, tables, files)
    summary["figure_7a"] = figure(curves, panel(args.paper))
    print(json.dumps({"revision": REVISION, "paper": PAPER, **summary}, indent=2))


if __name__ == "__main__":
    main()
