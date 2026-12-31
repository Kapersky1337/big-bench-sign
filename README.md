# When +100 passes for −100

Zeel Patel, a researcher

[Try the rule](https://kapersky1337.github.io/big-bench-sign/) · [Read the audit](audit.pdf) · [View the twelve points](figure.txt) · [Request a correction](https://github.com/Kapersky1337/big-bench-sign/issues)

The archived BIG-bench grader awarded 4,036 credits for 52,224 responses in the three numeric parts of Unit Conversion. Fixing one denominator leaves 1,603. All twelve points on the Unit Conversion curve in [Figure 7(a)](https://arxiv.org/pdf/2206.04615v3#page=14) move down. The paper’s broader conclusion about scaling stands.

A correction request for Google BIG-bench at revision [092b196c1f8f](https://github.com/google/BIG-bench/tree/092b196c1f8f14a54bbc62f24759d43bde46dd3b). The [archive](https://github.com/google/BIG-bench) is read-only. These are independent audit results, with no claim of priority, institutional review or an official revision.

## What if every answer is zero?

There are 384 numeric questions per setting. Nine answers really are zero. Another 68 are negative. That is why a control that always returns the string `0` gets 77 credits before the fix and nine after it.

| Dense BIG-G, temperature zero, one example | Archived rule | With the sign fixed |
|---|---:|---:|
| Always answer zero | 77 / 384 | 9 / 384 |
| 128b model | 71 / 384 | 45 / 384 |
| Model sizes outscored by zero | 12 / 12 | 4 / 12 |

Across the full archive, the zero control outscores 132 of 136 model settings before the fix and 69 after. The 136 runs reuse the same questions. This is a new diagnostic calculation restricted to the three numeric subtasks. The published curve also includes five multiple-choice subtasks. The control has no score on those.

[Run the control](zero.py) · [Compare every setting](zero.csv) · [Download the chart](zero-control.png)

## Verification and earlier work

[Original public replay](https://github.com/Kapersky1337/big-bench-sign/actions/runs/52997506806) · [Second implementation](second-replay/README.md) · [Earlier reports and limits of the search](prior-work/README.md)

The second implementation extracted the plotted line directly from the paper. It also recomputed all 87,040 multiple-choice decisions. It was developed separately within this project, using AI assistance. The initial hosted run predates the constant-zero comparison. Outside replication is welcome.

## What to check

The [numeric scorer](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/api/task_metrics.py#L454-L495) takes the absolute difference and divides by the signed target unless the target is zero. At a 10% tolerance it accepts every finite numeric response to a finite negative target. With a response of +100 and target of -100 the quotient is -2. In the mirror case it is +2. The corrected denominator uses the target magnitude. At zero the existing absolute tolerance remains 0.1.

The [test](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/api/test_task_metrics.py#L278-L309) marks the -111 and -89 responses to -100 as wrong. Both pass. It also marks +10 and -10 as correct for zero. Both fail. The opposing mismatches leave the count at the expected 9 of 18. With corrected scoring the existing pairs yield 7 hits. The [patch](sign.patch) uses actual zero-boundary cases of ±0.1, asserts each comparison and retains an expected total of 9.

## What changed in historical scores

The [publisher’s Unit Conversion archive](https://github.com/google/BIG-bench/tree/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/benchmark_tasks/unit_conversion/results) includes 34 BIG-G and BIG-G-sparse log files. Each contains results with zero, one, two and three examples. Each setting reuses the same 128 questions per numeric subtask. The counts below represent 52,224 responses to 384 distinct questions. They include responses the scorer cannot parse.

| Numeric subtask | Responses | Published hits | After fixing sign | Removed |
|---|---:|---:|---:|---:|
| General addition and subtraction | 17,408 | 1,284 | 163 | 1,121 |
| Same-unit addition and subtraction | 17,408 | 1,589 | 277 | 1,312 |
| Conversion only | 17,408 | 1,163 | 1,163 | 0 |
| Total | 52,224 | 4,036 | 1,603 | 2,433 |

The [replay](replay.py) uses the [postprocessed output](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/api/results.py#L188-L207), checks each target against the published task, and reproduces all 408 [numeric scores](credits.csv) before changing the denominator. All 34 separate public score files agree with the scores and model metadata in the logs. Of 2,467 numeric responses credited on negative targets, 34 remain within tolerance. The 2,433 removed credits represent 60.28% of the original credits on these three subtasks, or 4.66% of responses.

The [eight-subtask score](aggregate.csv) changes in 106 of 136 settings. Following the [official normalization](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/api/results.py#L547-L577), the replay retains all five multiple-choice results. For BIG-G 128b at temperature zero with three examples, the three numeric hit counts change from 36, 77 and 34 to 11, 48 and 34. The overall Unit Conversion score drops from 51.5869140625 to 46.3134765625. The loss is exactly 54 × 100 / (128 × 8) points. The published figure uses a different prompt setting, checked below.

## Which plotted results change?

[figure.py](figure.py) reads both the markers and the path in the [original PDF graphic](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/docs/paper/figures/linearities.pdf). Only one of the eight dense series agrees at all twelve sizes to within one millionth of a point. It uses one example and temperature zero. The archive and corrected scores are in [figure.txt](figure.txt).

Those twelve runs lose 166 credits. At 128b, hits fall from 22 to 7 for general arithmetic and 32 to 21 for same-unit arithmetic. The third numeric subtask stays at 17. That changes the normalized score by 26 × 100 / (8 × 128), from 43.9209 to 41.3818. The 8b and 27b models exchange places, separated by just 0.073 points after correction. This sample cannot establish general model superiority. The Appendix B linearity measure moves from 7.053 to 7.140, still sixth of the six displayed curves when the other five are held fixed.

## Run the full check

On Linux or macOS with Python 3.10+, curl, lrzip and pypdf installed, run `bash verify.sh`. It fetches pinned sources into a temporary directory and checks both CSVs. The standalone figure check is `python3 -B figure.py`. No model access is needed.

## Reproduce the scoring check alone

Use Python 3.10 or newer. No packages or API keys are needed.

```sh
python3 -B audit.py
python3 -B -m unittest test_sign
```

The audit fetches two files of code and three datasets, checks their pinned SHA-256 values and runs only the two numeric functions extracted from the scorer. This avoids installing unrelated model packages. The zero and 10^100 controls cross-check the results against exact fractions. Expected output is in [summary.txt](summary.txt). The [task description](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/benchmark_tasks/unit_conversion/README.md#L42-L47) specifies a 10% tolerance. The [loader](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/api/json_task.py#L459-L490) removes 64 exact duplicates from the 9,000 rows across these three tasks.

| Subtask | Distinct rows | Negative targets | Always zero, original | Always zero, fixed |
|---|---:|---:|---:|---:|
| General addition and subtraction | 2,998 | 762 | 784 | 22 |
| Same-unit addition and subtraction | 2,999 | 722 | 761 | 39 |
| Conversion only | 2,939 | 0 | 66 | 66 |
| Total | 8,936 | 1,484 | 1,611 | 127 |

These counts cover every distinct item in the three numerical Unit Conversion tasks. The five multiple-choice tasks use a different metric. An evaluation run may sample fewer questions. A genuine numeric answer within tolerance remains correct for a negative target. Text the scorer cannot parse as a number remains ineligible. The count of negative targets alone cannot establish any particular model’s score change.

## Replay the archived models

Run from this packet directory with `lrzip` installed. The [Git LFS pointer](https://raw.githubusercontent.com/google/BIG-bench/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/benchmark_tasks/unit_conversion/results/full-logs_BIG-G_BIG-G-sparse.tar.lrz) specifies the compressed file’s hash and 9,651,461-byte size. The uncompressed file needs about 234 MB. Both scripts verify the uncompressed SHA-256 before reading JSON members directly from the tar file.

```sh
set -e
rev=092b196c1f8f14a54bbc62f24759d43bde46dd3b
file=full-logs_BIG-G_BIG-G-sparse.tar
curl -fL "https://media.githubusercontent.com/media/google/BIG-bench/$rev/bigbench/benchmark_tasks/unit_conversion/results/$file.lrz" -o "$file.lrz"
echo "a5c50381efed1e973add4949fbf4764acd0d49030ec4372b980d04ca6b568192  $file.lrz" | shasum -a 256 -c -
lrzip -d "$file.lrz"
python3 -B replay.py "$file" --out checks
python3 -B crosscheck.py "$file" --output checks
cmp credits.csv checks/credits.csv
cmp aggregate.csv checks/aggregate.csv
python3 -B zero.py "$file" --out checks/zero.csv
cmp zero.csv checks/zero.csv
```

The [second implementation](crosscheck.py) reads targets directly from the archive and checks exact rational intervals without importing the original scorer or the first replay. It verifies the aggregate changes by counting individual lost credits. To verify the separate score files too, download all 34 `scores_BIG-G*.json` files from the linked results directory into one folder and add `--public path/to/folder` to the cross-check command.

## Scope of verification

The patch applied to the pinned versions of both files in a temporary directory. The revised test passed against the two patched numeric functions. All 18,000 comparisons for the two constant responses on the raw dataset matched the exact rational calculation. Three groups of additional checks cover both signs, the absolute zero boundary, nonnumeric responses and nonfinite responses. The full BIG-bench test suite was not run. The proposed patch retains the original floating-point arithmetic apart from the sign correction.

This analysis uses AI assistance for research, code and drafting. The source files are fetched from the publisher and no benchmark questions are redistributed.
