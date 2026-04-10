#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY_SCRIPT="${SCRIPT_DIR}/review_fengru_pdf.py"

if [[ $# -lt 1 ]]; then
  cat <<'EOF'
Usage:
  run_fengru_format_review.sh --pdf /path/to/paper.pdf [--track auto|main|creative] [--group auto|production|paper|philosophy] [--json-out result.json] [--md-out result.md]
EOF
  exit 2
fi

python3 "${PY_SCRIPT}" "$@"
