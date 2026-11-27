# Grafana cho agent-backend

Grafana nạp 7 dashboard từ thư mục `dashboards/` vào **Agent Backend · Operations** khi khởi động. Dashboard dùng các datasource có sẵn trong image LGTM với UID `prometheus`, `tempo` và `loki`. Có thể sửa JSON và commit để dùng lại trên máy khác. Volume `lgtm-data` tại `/data` giữ dữ liệu local qua các lần tạo lại container. Git chỉ lưu định nghĩa dashboard.

## Chạy local

Từ thư mục gốc của repo:

```bash
docker compose --profile observability up -d lgtm
```

Mở [Grafana](http://127.0.0.1:4010/dashboards/f/agent-ops-local). Nếu đã chạy container LGTM riêng trên cổng 4010/4317/4318, có thể tiếp tục dùng container đó. Khi chuyển sang Compose, cần giải phóng các cổng trước. Volume mới bắt đầu với dữ liệu trống; giữ container cũ hoặc sao lưu dữ liệu trước khi thay thế.

Từ thư mục `backend/`, nạp cấu hình OpenTelemetry vào tiến trình khởi chạy:

```bash
uv run --env-file ../deploy/grafana/backend.env.example opentelemetry-instrument uvicorn app.main:app --app-dir src --host 0.0.0.0 --port 8000
```

Trong [backend.env.example](backend.env.example), `OTEL_SERVICE_NAME=agent-backend` khớp bộ lọc trên dashboard. `OTEL_EXPORTER_OTLP_ENDPOINT` và `OTEL_EXPORTER_OTLP_PROTOCOL` chọn Collector và giao thức; ba biến `OTEL_*_EXPORTER` gửi metrics, traces và logs. Nếu backend chạy trong cùng mạng Compose, dùng endpoint `http://lgtm:4318`. Dashboard không cần khóa Langfuse hoặc token Grafana để provision local.

Các panel về CPU/RAM, TTFT, token, exporter PostgreSQL/Redis và external probe chỉ có dữ liệu khi nguồn tương ứng xuất metric đúng tên và nhãn trong truy vấn. Mục tiêu SLO mặc định trên dashboard chỉ là giá trị tham khảo.
