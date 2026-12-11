## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-12-11T09:06:08Z
**Iteration:** 2
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261211-module-boundary-refactor/construction/functional-design/rules.md > BR4.2; entities.md > Module (private_surface) | BR4.2 đòi một contract cấm import trực tiếp `app.modules.M.repository` cho "mỗi module trong 12 module". Thực tế `backend/src/app/modules/ai/` không có `repository.py` (cũng không có `service.py` hay `schemas.py`; chỉ có `agents`, `memory`, `models`, `observability`, `prompts`, `runtime`, `skills`, `tools`, `dependencies.py`). Chỉ 11 module có `repository.py`. Một contract cấm một module không tồn tại sẽ không chạy được (hành vi của import-linter ở điểm này chưa kiểm chứng được trong lần review này, nhưng tiền đề về mã đã kiểm chứng). Thiết kế cũng không có phát biểu nào cho `ai` về bề mặt công khai. | Sửa BR4.2 và thực thể Module: contract cấm repository chỉ lập cho 11 module có `repository.py`; `ai` chỉ tham gia contract `layers`. Ghi rõ bề mặt công khai và riêng tư của `ai` (không có service hay repository). | Resolved (reviewer) |
| R-02 | Major | aidlc/spaces/default/intents/261211-module-boundary-refactor/construction/functional-design/rules.md > nhóm 4 (BR4.1 đến BR4.8); traceability.json > FR4.1 | FR4.1(c) yêu cầu contract "`app.common` không import module feature, trừ ngoại lệ". Không có quy tắc nào định nghĩa contract này (loại, nguồn, đích bị cấm, có cho import gián tiếp hay không, cách kiểm). BR4.1 là `layers`, BR4.2 là cấm repository, BR3.4 và BR4.6 chỉ nhắc nó như nơi áp ngoại lệ. BR4.4 chỉ thử hai loại vi phạm, không thử vi phạm của `app.common`. traceability.json vẫn ghi FR4.1 là OK, nên đây là khoảng trống bị che. | Thêm một BR định nghĩa contract thứ ba (nguồn `app.common`, đích `app.modules`, ngoại lệ đúng danh sách BR3.4, xử lý import gián tiếp), thêm bước thử vi phạm cho nó vào BR4.4, và cập nhật traceability.json cho FR4.1. | Resolved (reviewer) |
| R-03 | Major | aidlc/spaces/default/intents/261211-module-boundary-refactor/construction/functional-design/rules.md > BR3.3 (statement) | BR3.3 nêu thứ tự "đọc token, giải mã, kiểm tra CSRF, rồi tra Principal". Mã hiện tại `common/dependencies/auth.py` (`_authenticate`) gọi `require_same_origin` trước `decode_token`. Chính `logic` của BR3.3 và bước 2 đến 3 của luồng W8 trong functional-spec.md lại nói CSRF trước. Phát biểu của quy tắc mâu thuẫn với mã và với phần còn lại của thiết kế. Người cài đặt làm theo câu chữ sẽ đảo thứ tự, và cookie sai nguồn mang token hỏng sẽ trả mã lỗi khác trước (401 thay vì lỗi CSRF), phá yêu cầu giữ nguyên hành vi. | Sửa statement của BR3.3 cho khớp mã và W8: đọc token, kiểm tra CSRF (cookie và phương thức không an toàn), giải mã, rồi `session_principal`. | Resolved (reviewer) |
| R-04 | Minor | aidlc/spaces/default/intents/261211-module-boundary-refactor/construction/functional-design/functional-spec.md > mục 4 (W1 đến W9) và mục 3; entities.md > PublicOperation | Mã định danh trùng nghĩa. Luồng W1 đến W9 và thao tác công khai W1, W2 (`WorkspaceService`) dùng chung mã. Ví dụ W6 bước 2 viết "gọi W1 `personal_workspace_id`" trong khi W1 cũng là luồng "Tải tệp của hội thoại". | Đổi tên một nhóm, ví dụ luồng thành `FLOW-1` đến `FLOW-9` hoặc thao tác thành `S1`, `S2`, rồi cập nhật mọi tham chiếu. | Resolved (reviewer) |
| R-05 | Minor | aidlc/spaces/default/intents/261211-module-boundary-refactor/construction/functional-design/entities.md > PublicOperation F4 `add_copy_of(source, ...)` | `source` là dòng thô từ truy vấn `snapshot_file_links` của `shares` (cần các cột `bucket`, `original_name`, `content_type`, `size_bytes`, `checksum_sha256`). Chữ ký làm `files` phụ thuộc vào hình dạng dòng của `shares`, trong khi `CopiedTurn` được tạo đúng để tránh kiểu coupling này. | Định nghĩa một giá trị trung lập (ví dụ `CopiedFile`) trong schemas của `files`, hoặc ghi rõ các trường bắt buộc của `source` trong chữ ký. | Resolved (reviewer) |
| R-06 | Minor | aidlc/spaces/default/intents/261211-module-boundary-refactor/construction/functional-design/rules.md > BR3.4, BR4.6 | Hai cạnh `common.dependencies.workspace` và `common.dependencies.organization` tới `workspaces.service` và `workspaces.schemas` đều đi xuống (workspaces ở đáy thứ tự lớp), nên không cần ngoại lệ cho contract `layers`. Chúng chỉ cần cho contract `app.common`. Thiết kế lại ghi ngoại lệ áp cho cả hai contract. | Chỉ ghi ngoại lệ ở nơi cần thiết: cạnh tới `auth.service` cho `layers` và `app.common`; bốn cạnh tới `workspaces` chỉ cho `app.common`. | Resolved (reviewer) |
| R-07 | Minor | aidlc/spaces/default/intents/261211-module-boundary-refactor/construction/functional-design/entities.md > PublicOperation F4 `add_copy_of`; functional-spec.md > W6 bước 6 | Mã hiện tại do `shares` sinh id tệp mới (`uuid7`) rồi lưu cặp (tệp cũ, tệp mới) vào `add_copy_files`. Chữ ký F4 `add_copy_of(source, workspace_id, uploaded_by)` không có tham số id và không nói giá trị trả về, nên không rõ `shares` lấy id tệp mới từ đâu. | Ghi rõ F4 trả về id tệp mới (hoặc nhận `file_id` do nơi gọi sinh) trong bảng PublicOperation và bước 6 của W6. | New |

> R-01 Reviewer note: BR4.2 và entities.md giờ chỉ nêu 11 module có `repository.py`; `ai` chỉ tham gia contract `layers`. Đã kiểm `ls modules/*/repository.py` cho 11 tệp và `modules/ai` không có repository.

> R-02 Reviewer note: BR4.9 định nghĩa contract cấm `app.common` import `app.modules`, BR4.4 có thử nghiệm vi phạm thứ ba, traceability FR4.1 trỏ tới BR4.9. Mã thật khớp: chỉ ba tệp `common/dependencies/{auth,workspace,organization}.py` import module.

> R-03 Reviewer note: BR3.3 và luồng W8 giờ ghi đúng thứ tự: đọc token, CSRF, giải mã, rồi `session_principal`. Khớp `common/dependencies/auth.py` (dòng 56 `require_same_origin` trước dòng 57 `decode_token`).

> R-04 Reviewer note: Thao tác workspace đổi thành WS1/WS2; luồng giữ W1..W9. Các tham chiếu trong rules.md, entities.md và functional-spec.md đều nhất quán.

> R-05 Reviewer note: `CopySource` được định nghĩa trong entities.md, BR2.7 và F4 dùng nó; các trường khớp các đối số `files.add` trong `shares/copies.py:99-109`.

> R-06 Reviewer note: BR4.6 phân biệt cạnh `auth.py` tới `auth.service` (cần cho `layers` và `app.common`) với các cạnh tới `workspaces` (chỉ cần cho `app.common`). Phù hợp với phân tích chiều import.

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| grep import repository chéo module trong `backend/src/app` | 10 import chéo, khớp 10 dòng ở bảng ánh xạ mục 3 của functional-spec.md | Phạm vi FR2.1 đầy đủ. |
| grep đường dẫn sâu `@/features/*/*` ở frontend | 6 dòng ngoài feature, khớp BR5.4 | Khớp. |
| `import-linter`, ESLint | Không chạy được (chưa cài, nằm ở Code Generation) | Hành vi của `ignore_imports` và `layers` với đường gián tiếp qua `app.common` chưa kiểm bằng công cụ; BR4.8 đã chặn rủi ro này ở Code Generation. |

### Summary

Cả sáu phát hiện trước đã được sửa đúng ở rules.md, entities.md, functional-spec.md và traceability.json, và mã thật khớp các khẳng định đã kiểm. Chỉ còn một điểm Minor (giá trị trả về của F4), không chặn thiết kế.
