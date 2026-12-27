# 09. Thêm module mới

Áp dụng sau khi refactor xong.

## Trước khi tạo

Trả lời đủ năm câu. Không trả lời được thì chưa nên tạo module.

| Câu hỏi | Dấu hiệu nên đặt vào module có sẵn |
| --- | --- |
| Nó sở hữu bảng nào? | Không có bảng riêng, hoặc chỉ đọc |
| Quy tắc bất biến là gì? | Quy tắc thực chất của module khác |
| Ai được làm gì? | Dùng đúng quyền của module khác |
| Nó gọi module nào, module nào gọi nó? | Hai chiều |
| Nó có vòng đời riêng không? | Luôn được sửa cùng module khác, trong cùng transaction |

## Các bước

1. **Schema.** Viết migration, chạy trên database dùng một lần, sinh lại `schema.sql` và `generated_tables.py`. Bảng nghiệp
   vụ có `workspace_id`.
2. **Quyền.** Thêm vào `authorization/catalog.py`, chạy `uv run iam sync-permissions`.
3. **Code.** Tạo thư mục `modules/<tên>/` với `__init__.py` rỗng. Thêm `schemas.py`, `repository.py`, `service.py`,
   `router.py` khi có nội dung thật.
4. **Ranh giới.** Mẫu cụ thể đã chạy thử ở [11, mục 5](11-huong-dan-tach-import-linter.md#thêm-module-mới).
   - `tach.toml`: một khối `[[modules]]` với `depends_on` tường minh; một khối `[[interfaces]]` nếu có module khác gọi;
     thêm tên vào khối interface của router và vào `app.main`.
   - `importlinter.toml`: đặt tên vào đúng tầng của contract `tang-module`. Thêm repository phụ vào
     `bang-chi-repository` và `repository-khong-goi-nguoc` nếu có.
5. **Lắp ráp.** Thêm router vào `main.py`.
6. **Dữ liệu.** Thêm vào [07](07-so-huu-du-lieu.md) và vào `OWNED`, `BORROWED` của `test_data_ownership.py`: bảng sở hữu,
   bảng đọc nhờ. Route không cần đăng nhập thì thêm vào `ANYONE` của `test_every_operation.py`.
7. **Test.** Luồng chính, bị từ chối quyền, cách ly workspace, rollback, ghi đồng thời nếu có bất biến.
8. **Frontend.** `pnpm --dir frontend generate:api`.

Bỏ sót bước 4, 5 hoặc 6 thì CI đỏ. Xong thì chạy `scripts/gate.sh full`.

## Khung service

```python
class InvoiceService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._invoices = InvoiceRepository(session)

    async def create(
        self, *, user: Principal, workspace: WorkspaceContext, data: InvoiceCreate
    ) -> InvoiceResponse:
        """Gốc transaction: router gọi, hàm này commit."""
        await AuthorizationService(self._session).require(workspace, "invoice", "create")
        row = await self._invoices.create(workspace_id=workspace.id, owner_user_id=user.id, name=data.name)
        await self._session.commit()
        return InvoiceResponse.model_validate(dict(row))

    async def attach(self, *, invoice_id: UUID, file_id: UUID) -> None:
        """Joins the caller's transaction: the caller commits."""
        await self._invoices.attach(invoice_id=invoice_id, file_id=file_id)
```

`Invoice` chỉ là ví dụ minh họa, không phải tính năng dự kiến.

## Tình huống hay gặp

| Cần | Làm |
| --- | --- |
| Lấy dữ liệu module khác | Gọi service công khai của nó. Cần join để tránh nhiều truy vấn thì thêm ngoại lệ đọc |
| Ghi dữ liệu module khác | Gọi hàm tham gia của nó, trong transaction của mình |
| Hai module phải gọi nhau | Xem lại ranh giới trước. Thường là một phần nằm sai chỗ, như `files` trước đây |
| Đính kèm file | Tự có bảng liên kết với `ON DELETE RESTRICT`, tự kiểm tra quyền, gọi `FileService`. Bổ sung `FileRepository.unattached` |
| Việc sau commit, mất cũng được | `infrastructure/background.py` |
| Việc sau commit, không được mất | Lưu ý định cùng transaction rồi có cơ chế làm lại. Dự án chưa có; cần một QD |
| Phản ứng khi thành viên rời tổ chức | Hiện `organizations` gọi thẳng `TurnService`. Khi có module thứ hai cần việc này, cân nhắc danh sách xử lý đăng ký ở `main.py` |

## Tool cho agent

Hiện mọi tool nằm trong `ai/tools/` và `ai/tools/catalog.py` liệt kê cứng. Cách này đủ cho tool chung. Tool đọc dữ liệu của
một module nghiệp vụ thì không, vì `ai` sẽ phải import module đó.

Khi có tool nghiệp vụ đầu tiên:

1. Tool nằm ở `modules/<m>/tools.py`, khai báo bằng `ToolSpec` của `ai/tools/registry.py`. Chiều phụ thuộc là `<m>` tới `ai`.
2. `main.py` ghép danh sách tool của các module rồi đưa cho `ai`, thay cho danh sách cứng.
3. `TurnContext` hiện chỉ có kiểm tra quyền, chỗ lưu file và model đã lỗi. Bổ sung người dùng, workspace và cách mở session.
4. Tool gọi service của module, không gọi repository. Quyền kiểm tra lại trong service.

Không làm trước khi có nhu cầu. Đây là thay đổi hợp đồng của `ai`, cần một QD riêng.
