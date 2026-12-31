# Search for earlier public reports

On 31 December 2026 UTC, we looked for earlier public work identifying either the signed denominator in the [BIG-bench numeric scorer](https://github.com/google/BIG-bench/blob/092b196c1f8f14a54bbc62f24759d43bde46dd3b/bigbench/api/task_metrics.py#L454-L495) or its effect on published Unit Conversion scores. We found neither in the material searched. This search cannot establish priority.

## Coverage

- The [GitHub issues endpoint](https://api.github.com/repos/google/BIG-bench/issues?state=all&per_page=100) returned 1,010 distinct thread numbers, comprising 151 issues and 859 pull requests opened from 20 January 2021 through 29 December 2025. We searched titles and bodies across both states, queried indexed comments and checked all 108 general comments on [the task submission](https://github.com/google/BIG-bench/pull/372).
- We searched 9,098 public [GitHub event records](https://www.gharchive.org/) with a title or body for this repository in [ClickHouse](https://play.clickhouse.com/). The records span 26 January 2021 through 17 May 2025 and include 5,330 issue or pull request comments, 808 inline review comments, 1,164 review events and 26 commit comments. Multiple events can describe one thread. We screened terms including `relative error`, `negative`, `denominator`, `ftarget`, `numeric_match` and `unit_conversion`, then checked relevant matches in context.
- We compared the helper after removing whitespace in all 89 [file revisions returned by GitHub](https://api.github.com/repos/google/BIG-bench/commits?path=bigbench/api/task_metrics.py&per_page=100), dated 15 January 2021 through 25 May 2022. All 42 revisions containing it used the signed denominator. The [fork endpoint](https://api.github.com/repos/google/BIG-bench/forks?sort=oldest&per_page=100) listed 584 public forks. At the same path on each default branch, 403 files contained one of the three upstream versions of the helper, 172 lacked the metric and nine returned HTTP 404.

## Related findings

The [earlier unit arithmetic proposal](https://github.com/google/BIG-bench/pull/275/files) used `np.isclose` with 5% relative tolerance. The [original scorer change](https://github.com/google/BIG-bench/commit/a6bb46d2f397b8d9e9faa495072b48e83803a363) includes the signed formula and tests that mark two out-of-range negative examples as wrong. This documents intended behavior. Later reports concerned [list-shaped targets](https://github.com/google/BIG-bench/issues/476), [missing correct multiple-choice options in subtasks 0 through 4](https://github.com/google/BIG-bench/pull/531) and [nonnumeric targets](https://github.com/google/BIG-bench/pull/819).

## Limits

Public indexes can omit events, edits and deleted material. The repository counter showed 620 forks, of which the API listed 584. The scan excludes other branches, moved files and private work. Some global commit and code searches were incomplete or rate limited. The matching commit for this audit was excluded from earlier work.
