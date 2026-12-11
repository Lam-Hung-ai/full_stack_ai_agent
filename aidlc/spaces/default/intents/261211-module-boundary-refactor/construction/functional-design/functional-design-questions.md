# Câu hỏi thiết kế chức năng: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

Các yêu cầu (FR1–FR7, NFR1–NFR6) và 4 quyết định Q1–Q4 của Requirements Analysis đã chốt hướng đi. Thiết kế chi tiết dưới đây bám theo mã hiện có. Hai câu hỏi sau chỉ chốt những lựa chọn thiết kế mà mã không tự trả lời được.

## Q1. [Kiến trúc sư] Kiểm tra "không chu trình" giữa các module cấu hình thế nào?

Bối cảnh: sau refactor, 12 module tạo thành một đồ thị không chu trình (FR1.3, FR4.1 mục b). Có một thứ tự tuyến tính hợp lệ của chúng, từ trên xuống dưới: `members`, `shares`, `conversations`, `ai`, `files`, `folders`, `organizations`, `auth`, `authorization`, `llm`, `users`, `workspaces` (module trên được import module dưới, không được ngược lại). Thứ tự này được suy ra từ đồ thị trong `architecture.md` và sẽ được kiểm lại bằng cách chạy công cụ ở Code Generation.

A. Dùng contract `layers` với thứ tự trên: mọi import từ module dưới lên module trên đều bị chặn. Chặt hơn "không chu trình" và ghi lại hướng phụ thuộc ngay trong cấu hình; khi cần một cạnh hợp lệ theo chiều ngược, phải đổi thứ tự có chủ đích.
B. Chỉ cấm chu trình, không áp thứ tự (dùng loại contract riêng cho việc này nếu công cụ hỗ trợ, nếu không thì dùng A). Linh hoạt hơn, nhưng cấu hình không nói module nào phụ thuộc module nào.
C. Chỉ cấm đúng chu trình đã biết (`files` không được import `conversations`). Ít công nhất, nhưng không chặn chu trình mới giữa hai module khác.
X. Other (please specify)

[Answer]: A

## Q2. [Kiến trúc sư] Sao chép hội thoại ở `shares/copies.py`: service của `conversations` mở ra ở độ hạt nào?

Bối cảnh: hiện `shares/copies.py` tự tạo hội thoại, chèn từng lượt, liên kết tệp rồi đặt trạng thái và lượt hiện tại bằng repository của `conversations` và `files`. Có luật nội bộ phải giữ: liên kết tệp bị từ chối trên lượt đã hoàn tất nên phải chèn lượt ở trạng thái `pending`, liên kết, rồi mới đặt trạng thái cuối. Thứ tự toàn cục cũng không đổi: hội thoại đích, rồi bản ghi job, rồi tệp, rồi lượt (bản ghi job phải có trước khi có dữ liệu, theo `guard_copy_scope`).

A. Hai method thô: `create_copy_target` (tạo hội thoại rỗng) và `write_copied_tree` (nhận danh sách lượt trung lập gồm id mới, id cha mới, vai trò, trạng thái, nội dung và tệp đính kèm; tự chèn lượt, liên kết tệp qua `FileService` và đặt lượt hiện tại). Luật "lượt tạm, liên kết, hoàn tất" nằm trọn trong `conversations`; `shares` chỉ dựng danh sách.
B. Các method mịn đi theo từng lời gọi repository hiện tại (`create`, `insert_turn`, `set_turn_status`, `set_current_turn`). Diff nhỏ hơn, nhưng mỗi method chỉ chuyển tiếp xuống repository và `shares` vẫn phải biết luật nội bộ của `conversations` và `files`.
X. Other (please specify)

[Answer]: A

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct
