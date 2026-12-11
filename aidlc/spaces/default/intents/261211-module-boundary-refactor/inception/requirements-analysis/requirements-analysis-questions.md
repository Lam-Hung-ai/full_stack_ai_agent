# Câu hỏi làm rõ yêu cầu: gỡ vòng phụ thuộc và thêm kiểm tra ranh giới

Yêu cầu gốc: "gỡ vòng phụ thuộc conversations ↔ files và thêm kiểm tra ranh giới". Đây là refactor: hành vi nghiệp vụ và API không đổi, bộ test hiện có phải giữ xanh. Các câu hỏi dưới đây chỉ chốt những quyết định mà code không tự trả lời được.

## Q1. [Kiến trúc sư] Cắt chu trình `conversations` ↔ `files` bằng cách nào?

Bối cảnh: `conversations/turns.py:50` import `files.service` (để kiểm tra và đính tệp vào lượt chat), còn `files/service.py:29` import `conversations.service` và chỉ dùng ở `files/service.py:184`, trong hàm `download`, để kiểm tra người dùng có sở hữu cuộc trò chuyện (`require_owned`). Cần bỏ một trong hai chiều để không còn chu trình.

A. Chuyển endpoint tải tệp của hội thoại sang module `conversations` (nơi sở hữu hội thoại, đã phụ thuộc `files` theo một chiều). `FileService.download` chỉ còn lo phần tệp; URL và hành vi API giữ nguyên.
B. Giữ endpoint ở `files`, nhưng `files` nhận một "cổng" kiểm quyền (một Protocol hoặc hàm) được tiêm từ ngoài; `conversations` cung cấp cài đặt. `files` không còn import `conversations`.
C. Đảo chiều: giữ `files` → `conversations`, còn `conversations` dùng `files` qua một cổng do `conversations` định nghĩa và `files` cài đặt.
X. Other (please specify)

[Answer]: A

## Q2. [Kiến trúc sư] Thay các import `repository` của module khác bằng gì?

Bối cảnh: có 10 câu import repository chéo module trong 6 tệp (`conversations/export.py`, `conversations/turns.py`, `members/service.py`, `shares/service.py`, `shares/copies.py`, `common/dependencies/auth.py`). Hai chỗ **ghi** dữ liệu của module khác: `conversations/turns.py:417` ghi liên kết tệp (`FileRepository.link`), và `shares/copies.py` tạo hội thoại, lượt và tệp. `backend/AGENTS.md` mục 6 cấm ghi dữ liệu của module khác và chỉ cho phép truy vấn đọc tổng hợp đi qua repository của module sở hữu màn hình.

A. Mọi chỗ (đọc và ghi) đi qua service công khai của module sở hữu dữ liệu: thêm method vào service đó khi thiếu (ví dụ cho việc liên kết tệp, sao chép hội thoại). `shares/copies.py` chỉ còn điều phối, không tự ghi.
B. Chỗ ghi đi qua service công khai như A; chỗ chỉ đọc (như `links_of`, `tree`, `roles`) đi qua một lớp truy vấn đọc công khai riêng của module sở hữu (ví dụ `queries.py`), không cần service đầy đủ.
C. Chỉ thay các chỗ ghi; chỗ chỉ đọc giữ nguyên và được ghi vào danh sách ngoại lệ tạm thời trong kiểm tra ranh giới, thu hẹp dần ở các lần refactor sau.
X. Other (please specify)

[Answer]: A

## Q3. [Kiến trúc sư] `common/dependencies` import `auth.repository`: xử lý ra sao?

Bối cảnh: `common/dependencies/auth.py:12` import `auth.repository.AuthRepository`, và kiểu `Principal` (người dùng đã xác thực) cũng nằm ở tệp này, được 7 tệp `service.py` cùng `shares/copies.py` và `conversations/turns.py` import. Quy tắc dự án (`backend/AGENTS.md:1087`) nói `common` không được import module feature, nhưng `auth` và `workspaces` là module nền tảng nên đây là điểm cần quyết.

A. Sửa: đưa `Principal` (kiểu dữ liệu thuần) ra `app/common/`, và phần dựng `Principal` từ cookie gọi `AuthService` thay vì `AuthRepository`. Khi đó `common` không còn import repository của module nào.
B. Không sửa code: ghi `common/dependencies` là ngoại lệ chính thức (lớp lắp ghép, được phép import module nền tảng `auth` và `workspaces`) trong ADR và trong cấu hình kiểm tra ranh giới.
X. Other (please specify)

[Answer]: A

## Q4. [Kỹ sư chất lượng] Kiểm tra ranh giới tự động chặn ở mức nào?

Bối cảnh: hiện chưa có công cụ nào ép quy tắc ranh giới (backend chưa có `import-linter`, frontend chưa có `no-restricted-imports`). Frontend có 7 dòng import đi vòng qua `index.ts` của feature (ở `app/(app)/layout.tsx`, `app/(app)/c/[conversationId]/page.tsx`, `app/(public)/s/[token]/page.tsx` và `features/auth/server.ts`). Quy trình CI hiện chạy `ruff`, `pyrefly`, `pytest` cho backend và lint, typecheck, test, build cho frontend.

A. Sửa hết vi phạm hiện có trong lần này, rồi bật kiểm tra chặn ngay trong CI cho cả backend và frontend, không có danh sách ngoại lệ (trừ các ngoại lệ chính thức đã chốt ở Q3 và Q1).
B. Bật kiểm tra chặn ngay trong CI, nhưng cho phép danh sách ngoại lệ tạm thời (ghi rõ lý do) cho những vi phạm chưa sửa; chỉ vi phạm mới mới làm CI đỏ.
C. Bật kiểm tra ở chế độ cảnh báo (không làm CI đỏ) trước, chuyển sang chặn ở một lần sau.
X. Other (please specify)

[Answer]: A

## Consolidated Summary Confirmation

- Looks correct
- Request changes

[Answer]: Looks correct
