#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
root=https://media.githubusercontent.com/media/google/BIG-bench/092b196c1f8f14a54bbc62f24759d43bde46dd3b
fetch() {
  curl --retry 4 --retry-delay 2 -fsSL "$1" -o "$2"
}
python3 -B -m unittest test_sign
python3 -B audit.py | tee "$work/audit.txt"
cmp summary.txt "$work/audit.txt"
fetch "$root/bigbench/benchmark_tasks/unit_conversion/results/full-logs_BIG-G_BIG-G-sparse.tar.lrz" "$work/log.tar.lrz"
python3 -B - "$work/log.tar.lrz" <<'PY'
from pathlib import Path
import hashlib
import sys
data = Path(sys.argv[1]).read_bytes()
if hashlib.sha256(data).hexdigest() != 'a5c50381efed1e973add4949fbf4764acd0d49030ec4372b980d04ca6b568192':
    sys.exit('The compressed archive checksum does not match the pinned LFS pointer')
PY
lrzip -d "$work/log.tar.lrz"
python3 -B replay.py "$work/log.tar" --out "$work"
python3 -B crosscheck.py "$work/log.tar" --output "$work"
cmp credits.csv "$work/credits.csv"
cmp aggregate.csv "$work/aggregate.csv"
fetch "$root/docs/paper/figures/linearities.pdf" "$work/figure.pdf"
python3 -B figure.py "$work/figure.pdf" "$work/aggregate.csv"
python3 -B zero.py "$work/log.tar" --out "$work/zero.csv"
cmp zero.csv "$work/zero.csv"
