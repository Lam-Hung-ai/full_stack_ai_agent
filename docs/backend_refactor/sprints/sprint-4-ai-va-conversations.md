# Sprint 4: Bên trong `ai` và `conversations`

| | |
| --- | --- |
| Bắt đầu | 27/12/2026 |
| Kết thúc | 27/12/2026 |
| Nhánh | `refactor-2` |
| Phụ thuộc | S2, S3 |
| Gỡ | H-11 |
| Mốc | **M-C: Đúng kiến trúc đích** |
| Câu hỏi | Không |

## Mục tiêu

1. Không còn logic trong `__init__.py`.
2. File trong `conversations` chia theo việc: hội thoại, lượt, người tham gia.
3. Mọi luật ranh giới đều đạt.

## Không làm

- Đổi hành vi agent, tool, prompt.

## Task

| Mã | Việc | Chi tiết | Nghiệm thu | Trạng thái |
| --- | --- | --- | --- | --- |
| BR-S4-BE-01 | Bốn `__init__.py` của `ai` | Sang `agents/registry.py`, `models/factory.py`, `tools/catalog.py`, `skills/loader.py` | `__init__.py` rỗng; `tests/api/tools`, `tests/api/agent`, `tests/api/llm` xanh | ☑ |
| BR-S4-BE-02 | Tách repository của `conversations` | `turn_repository.py`, `participant_repository.py` | Không đổi câu truy vấn nào | ☑ |
| BR-S4-BE-03 | Tách `ParticipantService` | `conversations/participants.py` | `test_participants.py` xanh | ☑ |
| BR-S4-QA-01 | Đo ranh giới | `tach check --exact` và toàn bộ luật, không chọn `--contract` nữa | Tach 0 lỗi; 10/10 luật đạt | ☑ |
| BR-S4-DOC-01 | Đóng sprint | Tổng kết, bảng theo dõi, rủi ro | Definition of Done | ☑ |

**Migration**: không.

## Kịch bản nghiệm thu

1. **Người dùng** gửi câu hỏi, dừng giữa chừng, sửa câu hỏi, tạo lại câu trả lời.
   - Cây lượt đúng như trước refactor.

## Rủi ro riêng

- Vòng import khi module `ai` không còn nạp sẵn qua `__init__.py`. Luật `khong-vong` bắt được.

## Tổng kết

**Đã xong**: 5/5 task. Mốc **M-C** đạt: mọi luật ranh giới xanh, OpenAPI không đổi một byte.

| Kiểm tra | Kết quả |
| --- | --- |
| `gate.sh full` trên bản clone | `ĐẠT: commit 7d5f91f, 0 file chưa commit`; độ phủ dòng vừa đổi 96% |
| Test | 428 xanh. Không sửa assert nào của test cũ |
| OpenAPI | Giống từng byte |
| Tach `--exact`, import-linter | 0 lỗi; 10/10 luật đạt |
| Kịch bản nghiệm thu | `test_stop.py`, `test_branches.py` qua API, model giả. Chưa thử tay trên trình duyệt |

**Chứng minh không đổi hành vi:** so cây cú pháp từng hàm trước và sau: 289/302 hàm giống hệt, còn lại chỉ đổi tên được gọi.

**Thử phá có chủ đích** 16 luật truy cập chat: 12 luật có test canh, 2 luật là lớp chặn thứ hai (lớp kia vẫn từ chối), **2 luật không có test nào
canh** (L-54): danh sách chat lọc theo workspace, và tổ chức đã đóng không hiện chat chia sẻ. Kiểm thêm thì tìm kiếm và xuất chat theo workspace cũng
không có test. Code đúng ở cả bốn chỗ; đã thêm hai test.

**Khác kế hoạch**: không. Lần chạy cổng đầu tiên đỏ vì ổ `/tmp` của máy chạy thử hết chỗ (các lỗi đều là lỗi database); dọn chỗ rồi chạy lại cùng commit
thì đạt.

**Commit**: `74219e6` (S4), `7d5f91f` (test).

**Dời**: không.
