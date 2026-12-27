#!/usr/bin/env bash
# Cổng chất lượng của backend. Agent, pre-commit và CI cùng chạy file này.
#   scripts/gate.sh        phân tích tĩnh, vài giây
#   scripts/gate.sh full   thêm toàn bộ test và độ phủ của dòng vừa đổi
set -euo pipefail
cd "$(dirname "$0")/.."
run="uv run --frozen"

$run ruff format --check src tests
$run ruff check src tests
$run pyrefly check
$run tach check --exact
$run lint-imports --no-logo --no-cache
[[ ${1:-} == full ]] || exit 0

$run pytest -q -n "${PYTEST_WORKERS:-auto}" --cov --cov-report=xml:coverage.xml
$run diff-cover coverage.xml --compare-branch="${GATE_BASE:-origin/main}" --fail-under=90
DATABASE_URL=postgresql+psycopg://x:x@127.0.0.1:1/x JWT_SECRET=not-used-0123456789-0123456789-0123 \
  $run --quiet openapi | diff - ../frontend/src/generated/api/openapi.json
echo "ĐẠT: commit $(git rev-parse --short HEAD), $(git status --porcelain | wc -l) file chưa commit"
