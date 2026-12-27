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
[[ ${1:-} == full ]] || exit 0

# Tuần tự: fixture database hiện đòi chạy trước mọi test khác (sửa ở S1c).
$run pytest -q -n "${PYTEST_WORKERS:-0}" --cov --cov-report=xml:coverage.xml
$run diff-cover coverage.xml --compare-branch="${GATE_BASE:-origin/main}" --fail-under=90
DATABASE_URL=postgresql+psycopg://x:x@127.0.0.1:1/x JWT_SECRET=not-used-0123456789-0123456789-0123 \
  $run --quiet openapi | diff - ../frontend/src/generated/api/openapi.json
echo "ĐẠT: commit $(git rev-parse --short HEAD), $(git status --porcelain | wc -l) file chưa commit"
