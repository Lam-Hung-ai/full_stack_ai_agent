# Tài liệu phát triển chat

Cập nhật: **29/10/2026**. Backend FastAPI + LangGraph OSS + LangGraphAgent/EventEncoder, frontend AG-UI hiện có. Không dùng CopilotKit runtime/SDK; source CopilotKit chỉ để tham khảo API.

## Quyết định hiện hành

- [Database đã chốt giai đoạn 1–4](database-decisions.md): **điểm vào chính** cho identity/workspace/quyền, conversation/message, file/share/copy và checkpoint. SQL gốc ở [database_decisions](../database_decisions/README.md).
- [Quy ước conversation/message/run ID](conversation-message-run-id-decisions.md): public thread là conversation, native checkpoint thread là assistant message, ID ứng dụng UUIDv7, runId chỉ ở protocol và stop theo assistant message.
- [Kiến trúc chat hiện hành](agent-chat-architecture.md): PostgreSQL/Redis/worker/SSE theo phạm vi đã chốt và giới hạn vận hành.
- [Lưu trữ và scale theo database mới](production-data-storage-design.md): áp dụng nguồn LangChain đã đọc lại cho PostgreSQL/Redis/worker/S3; phân biệt baseline và đề xuất vận hành.
- [API contract đã chốt](chat-agent-api-contract.md): input nghiệp vụ riêng, gửi/edit/regenerate/resume, connect không cursor và stop; tạm bỏ requestId/Idempotency-Key.
- [ChatAgent kế thừa HttpAgent](chat-agent-client-decisions.md): tái sử dụng HTTP/SSE, pipeline events và subscriber của SDK AG-UI.
- [32 use case và quyền tổ chức](chat-use-cases-and-organization-access.md): phân biệt hiện tại, backend cần hoàn thiện và feature để sau; không là catalogue bảng bắt buộc.

Đã xóa DDL/catalogue database cũ và các đoạn mâu thuẫn. Không còn một baseline schema thứ hai trong thư mục này. Các SQL từng giai đoạn trong database_decisions giữ nguyên làm lịch sử và dependency áp dụng; đọc cấu trúc cuối sau toàn chuỗi.

## Kế hoạch và nhật ký

- [Kế hoạch sprint](ke-hoach-sprint.md): lộ trình S0 → S9, mốc, Definition of Done, nhánh/commit, nghi thức sprint. File từng sprint ở [sprints/](sprints/) (bắt đầu từ [mẫu](sprints/_mau-sprint.md)).
- [Kế hoạch nâng cấp từ hr-ai](ke-hoach-nang-cap.md): đợt S13 → S20, lấy cải tiến dùng chung của dự án kế thừa hr-ai; làm thẳng trên `main` (QD-36).
- [Skill (hướng dẫn cho agent)](skill.md): skill trong code, `read_skill`, cách thêm skill (S17).
- [Tìm kiếm web](tim-kiem-web.md): `search_web`, `read_web_page`, chuyển nhà cung cấp, chặn SSRF, chip trích dẫn (S18).
- [Vận hành](van-hanh.md): dịch vụ cần có, lệnh mỗi lần triển khai, proxy cho SSE, sức chứa, log/trace, kết quả load test.
- [Refactor backend theo modular monolith](../backend_refactor/README.md): đợt S0 → S7 riêng, có bảng theo dõi, `sprints/` và `nhat-ky/` của nó; mã từ `QD-48`, `Q-19`, `TD-034`, `L-46`, `RR-23` nằm ở đó.
- [Nhật ký dự án](nhat-ky/README.md): dòng thời gian chung, thay đổi (`TD`), lỗi (`L`), quyết định và câu hỏi (`QD`, `Q`), rủi ro (`RR`). Ghi khi phát sinh, chỉ thêm không sửa lịch sử.

## LangGraph và AG-UI

- [Tham khảo API CopilotKit, dùng LangGraphAgent](copilotkit-agui-integration.md): ranh giới wrapper/worker/gateway, không thêm package CopilotKit.
- [Manual wiring endpoint](ag-ui-manual-wiring.md): snippet endpoint hiện tại và lý do kiểm soát auth/lifecycle bằng route custom.
- [Native storage findings](langgraph-native-storage-findings.md): các quan sát Saver/Store/checkpoint, không phải DDL sản phẩm.
- [Proof checkpoint sync/async](../experiments/langgraph-action-checkpoints/README.md): code tái lập và kết quả kiểm tra với database tạm/model mô phỏng.
- [Khảo sát các dự án](../database_research/README.md): nguồn nghiên cứu, không thay quyết định sản phẩm hiện hành.

## Kinh nghiệm frontend

- [Hiển thị phần làm việc của agent](hien-thi-lam-viec-agent.md): **đọc trước khi thêm công cụ** hoặc sửa phần suy nghĩ/công cụ dưới câu trả lời; luồng dữ liệu, quy tắc báo lỗi `status="error"`, trạng thái, checklist.
- [Reasoning có dữ liệu nhưng không hiển thị](reasoning-render-gap-bug.md).
- [Dòng tóm tắt reasoning sống](live-reasoning-summary.md) (đã thay bằng tài liệu hiển thị phần làm việc).
- [Gộp cập nhật stream theo requestAnimationFrame](raf-batched-reasoning-updates.md).
- [Hiển thị công thức toán](math-rendering.md).

Các ghi chú UI được giữ nguyên. Database và proof đã kiểm tra không có nghĩa backend auth, Redis reconnect, real LLM/MCP/S3, activity renderer hoặc production load đã được triển khai.
