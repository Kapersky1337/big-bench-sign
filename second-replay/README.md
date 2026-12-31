# Second implementation of the Unit Conversion replay

A separate AI agent received the original public sources without the first implementation or its results. This internal cross-check uses the v3 paper directly. External scientific review remains open.

Replacing the signed denominator with the target's magnitude removes **2,433 of 4,036 numeric credits**. All 12 Unit Conversion points in [Figure 7a](https://arxiv.org/pdf/2206.04615v3#page=14) decrease. The paper's linearity statistic rises slightly.

## Reproduce

Use Python 3.10 or newer, the `lrzip` executable on your PATH, network access and about 300 MiB of free temporary storage. No Python packages are required.

```sh
python3 replay.py > rerun.json
diff -u results.json rerun.json
```

The script fetches the [publisher's task files and logs](https://github.com/google/BIG-bench/tree/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/benchmark_tasks/unit_conversion) and the arXiv v3 paper. It checks SHA-256 digests, reads the JSON members directly from the decompressed tar and deletes the temporary data on exit. No model calls are needed. Downloads and decompression can take several minutes. The JSON contains aggregate results only.

For an offline run, use `python3 replay.py --raw RAW --paper PAPER.pdf`. Put the 34 publisher `scores_BIG-G*.json` files in `RAW`, plus each numeric subtask's `task.json` renamed to its subtask directory name without an extension. Save `results/full-logs_BIG-G_BIG-G-sparse.tar.lrz` there as `log.tar.lrz` using the Git LFS object. Supplying `--tar FILE.tar` replaces that last file and bypasses lrzip.

## What the replay checks

The [scorer](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/api/task_metrics.py#L454-L495) accepts a prediction when the absolute difference divided by the signed target is at most 0.1. A negative target makes every finite prediction pass. We change only the denominator to the absolute target and retain the absolute tolerance of 0.1 at zero. Exact rational arithmetic confirms every finite corrected decision.

The script joins each final query to its source target, checks the log's target independently and uses the archived filtered response. It verifies the [default filter](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/api/json_task.py#L76) on all 51,068 available raw responses. For the remaining 1,156 only the filtered value is available. The one nonfinite prediction earns zero under both rules. The replay leaves filtering and target construction unchanged.

All 408 numeric scores and 136 [normalized aggregates](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/api/results.py#L558-L576) reproduce. The five multiple-choice subtasks are also scored from their logged option scores. Each removed credit lowers the corresponding aggregate by 100 / (8 × 128) points.

| Numeric subtask | Archived credits | Corrected credits | Removed |
| --- | ---: | ---: | ---: |
| Conversion | 1,163 | 1,163 | 0 |
| Same-unit addition | 1,589 | 277 | 1,312 |
| General addition | 1,284 | 163 | 1,121 |

Across the 34 logs and four shot settings, 205 numeric scores and 106 aggregates fall. The 52,224 numeric evaluations reuse the same 128 questions for each of three subtasks. The 9,248 negative-target evaluations represent 68 distinct questions. Of 2,467 credits on those questions, only 34 survive. The pooled counts describe repeated evaluations of this archive.

## Figure 7a

The script follows the Unit Conversion legend color to its vector path and converts the path vertices into log parameter counts and normalized scores using the printed grid. Eight dense series have all 12 model sizes. Only one-shot BIG-G at temperature zero matches within one millionth of a point. Its maximum vertical discrepancy is 0.00000021 points. The next closest series differs by up to 2.37 points.

The 128B point falls from 43.9209 to 41.3818. The 8B model goes from 0.6104 points above 27B to 0.0732 below it. [Appendix B, equation 1](https://arxiv.org/pdf/2206.04615v3#page=44) divides the signed score range by the root mean square of adjacent score changes. Its value moves from 7.05315 to 7.13980. This check supports the paper's qualitative scaling interpretation for Unit Conversion. It does not establish any change to the cross-task ranking.
