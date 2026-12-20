# 261220-FEAT-1-chia-se-tro-chuyen-chung: Chia sẻ trò chuyện chung trong tổ chức

## Mục tiêu
Chủ một cuộc trò chuyện trong workspace tổ chức mời từng thành viên active của tổ chức vào cuộc trò chuyện đó; chủ và người được mời cùng nhìn thấy một cuộc trò chuyện, nội dung cập nhật cho cả hai bên (stream trực tiếp, tin mới trong tối đa 5 giây) và người được mời trò chuyện tiếp ngay trong đó bằng quyền của chính họ. Tính năng chạy song song, độc lập với chia sẻ bản chụp hiện có. [req]

## Nguồn
- [req] work/261220-FEAT-1-chia-se-tro-chuyen-chung/request.md: lời người vận hành (host ghi lúc ach new)
- [DEC-1] work/261220-FEAT-1-chia-se-tro-chuyen-chung/decisions.md
- [doc:docs/database_decisions/phase-1-decisions.md#7-rieng-tu-va-chia-se] Riêng tư mặc định, chia sẻ tổ chức chỉ cho thành viên active, snapshot bất biến, thu hồi khi xóa chat hoặc rời tổ chức
- [doc:backend/AGENTS.md#11-tenant-isolation-theo-organization_id] Tenant isolation theo organization_id

## Acceptance criteria
- **AC-1** [req][DEC-2][DEC-26] Khi chủ của chat trong workspace tổ chức gọi PUT /conversations/{id}/participants với danh sách id thành viên active của tổ chức thì nhận 200, GET /conversations/{id}/participants trả `data` gồm chủ (`is_owner: true`, đứng đầu) và đúng những người được mời (`is_owner: false`), và mỗi người được mời thấy chat trong GET /conversations/shared-with-me. Kiểm: api — gọi lại PUT cùng danh sách vẫn 200 và không tạo bản ghi trùng; PUT `{"user_ids": []}` đưa chat về chỉ-chủ (GET participants chỉ còn chủ).
- **AC-2** [DEC-1][DEC-2] Thành viên cùng tổ chức không nằm trong danh sách nhận 404 khi GET chat, GET turns, mở stream live và gửi tin; người trong danh sách gọi cùng các endpoint nhận 200. Kiểm: api — đối chứng dương là người được mời, đối chứng âm là thành viên thứ ba cùng tổ chức và người dùng tổ chức khác.
- **AC-3** [DEC-6] Người được mời đọc toàn bộ cây turn từ đầu qua GET /conversations/{id}/turns (nhánh hiện tại kèm `sibling_ids` của mọi turn, đi tới được mọi nhánh) và tải được file đính kèm của chat, kể cả tin gửi trước lúc được mời. Kiểm: api — chủ tạo cây có hai nhánh và một file trước khi mời, người được mời thấy `sibling_ids` đủ hai nhánh, đọc được nhánh còn lại và tải được file.
- **AC-4** [req][DEC-10] Khi người được mời gửi tin qua POST /conversations/{id}/turns thì lượt chạy và kết quả nằm trong chat, mỗi turn người dùng có `author` = `{user_id, display_name}` của người gửi, chủ GET turns thấy tin đó kèm `author`; turn tạo trước khi chia sẻ có `author` là chủ. Kiểm: api — đối chứng: tin của chủ có tác giả là chủ.
- **AC-5** [DEC-5][DEC-20][DEC-22] Lượt của người được mời chạy bằng quyền của chính người gửi: chỉ cung cấp các tool mà vai trò của người gửi trong tổ chức cho phép; người được mời thiếu quyền conversation.create nhận 403 ở mọi thao tác ghi (gửi tin, sửa, regenerate, dừng, đổi tên) nhưng vẫn đọc được chat. Kiểm: api — đối chứng: thành viên có conversation.create gửi được 200; tool chủ có mà người gửi không có không xuất hiện trong lượt của người gửi.
- **AC-6** [DEC-8] Khi chat đang có lượt chạy, người thứ hai gửi tin nhận 409 với mã lỗi nêu đang có lượt chạy, không có turn mới nào được tạo; khi lượt xong, người đó gửi được 200. Kiểm: api — hai request gần đồng thời chỉ một request thành công.
- **AC-7** [DEC-4] Người được mời dừng được lượt đang chạy (kể cả lượt do chủ gửi) và chat về trạng thái rảnh. Kiểm: api — đối chứng: người ngoài danh sách nhận 404 và lượt vẫn chạy.
- **AC-8** [DEC-16] Khi agent trong lượt của A hỏi lại (ask_user), chỉ A trả lời được (200, lượt tiếp tục); người tham gia khác kể cả chủ nhận 403 và lượt vẫn chờ, nhưng vẫn đọc được câu hỏi. Kiểm: api — đối chứng dương: A trả lời thành công; kiểm cả khi A là chủ và B là người được mời.
- **AC-9** [DEC-4][DEC-14][DEC-21] Khi người được mời sửa tin hoặc regenerate thì tạo nhánh mới trong cùng cây, nhánh hiện tại là một giá trị chung cho cả chat: chủ GET chat trong 5 giây thấy `current_turn_id` đã chuyển; tin mới nối vào nhánh hiện tại, và khi chủ chuyển nhánh (qua endpoint ghi nhánh, AC-26) thì người được mời thấy nhánh đó. Kiểm: api — kiểm hai chiều (chủ đổi, người được mời đọc và ngược lại).
- **AC-10** [DEC-13] Đổi tên chat (PATCH `title`) bởi bất kỳ người tham gia nào thì mọi người thấy tên mới; ghim, lưu trữ và chuyển folder (PATCH `pinned`, `archived`, `folder_id`) là riêng từng người: khi người được mời ghim, lưu trữ hoặc chuyển folder thì `pinned_at`, `archived_at`, `folder_id` trong GET chat và danh sách chat của chủ không đổi và ngược lại. Kiểm: api — đối chứng: thao tác của chủ không đổi danh sách của người được mời; folder phải thuộc chính người thao tác, folder của người khác nhận 404.
- **AC-11** [DEC-4] Người được mời gọi xóa chat, PUT participants hoặc tạo/thu hồi chia sẻ snapshot thì nhận 403 và chat, danh sách người tham gia, snapshot không đổi; chủ làm được các thao tác đó. Kiểm: api — người ngoài danh sách nhận 404 chứ không phải 403.
- **AC-12** [DEC-1][DEC-26] Chat trong workspace cá nhân không có chia sẻ chung: PUT participants với `user_ids` không rỗng nhận 422 (`personal_workspace`) và GET participants vẫn trả 200 với `data` chỉ có chủ; PUT `{"user_ids": []}` nhận 200 và không đổi gì; cùng thao tác thêm người trên chat workspace tổ chức nhận 200. Kiểm: api.
- **AC-13** [DEC-2][DEC-17][DEC-18] PUT participants chỉ nhận thành viên active của cùng tổ chức, không nhận chính chủ, thành viên đã bị vô hiệu hoặc đã rời tổ chức, người tổ chức khác, id không tồn tại, hoặc quá 20 người: các trường hợp đó nhận 422 (`invalid_participants`) và danh sách cũ không đổi; đúng 20 người thì 200. Kiểm: api — đối chứng dương 20 người hợp lệ; mời trùng trong cùng request không tạo bản ghi trùng.
- **AC-14** [DEC-7][DEC-13] Khi chủ bỏ người X khỏi danh sách thì X nhận 404 ở request kế tiếp, không nhận được stream live nữa, lượt đang chạy do X gửi bị dừng, phần kết quả đã có vẫn nằm trong chat của chủ, và trạng thái ghim/lưu trữ/folder của X cho chat đó bị xóa. Kiểm: api — đối chứng: người còn lại trong danh sách vẫn truy cập được và lượt của họ không bị dừng.
- **AC-15** [DEC-7][DEC-18] Khi người tham gia X rời tổ chức hoặc bị vô hiệu (is_active=false của thành viên trong tổ chức) thì X mất quyền truy cập chat chung ngay (404) và lượt đang chạy do X gửi bị dừng; X không còn trong danh sách người tham gia. Kiểm: api — đối chứng: người tham gia khác không bị ảnh hưởng.
- **AC-16** [DEC-12][DEC-18][DEC-27] Khi chủ xóa chat, chủ rời tổ chức hoặc chủ bị vô hiệu (is_active=false của thành viên trong tổ chức) thì mọi người được mời nhận 404, lượt đang chạy bị dừng, chat không còn trong shared-with-me của họ và họ không giữ bản sao nào. Kiểm: api — đối chứng: trước khi xóa họ truy cập được.
- **AC-17** [DEC-15][DEC-5] Agent trong lượt của bất kỳ người tham gia nào đọc được mọi file đính kèm của chính chat này, kể cả file do người khác tải lên; nhưng không đọc được file của chat khác của chủ mà người gửi không có quyền. Kiểm: api — đối chứng dương là file của chat này, đối chứng âm là file của chat khác (agent nhận không tìm thấy hoặc không có quyền).
- **AC-18** [req][DEC-9] Khi chat đang có lượt chạy do người này gửi thì người kia mở stream live nhận snapshot rồi các event tiếp theo của lượt đó, và tin mới hoặc thay đổi khác của chat hiện trong GET sau tối đa 5 giây mà không cần tải lại trang. Kiểm: api — đối chứng: người bị thu hồi không nhận event.
- **AC-19** [DEC-3][DEC-17] Chia sẻ snapshot hiện có không đổi: chat có chia sẻ chung và snapshot cùng lúc, thu hồi snapshot không đổi danh sách người tham gia và ngược lại; người được mời không thấy thông tin snapshot (token, version) của chủ. Kiểm: api — đối chứng: người nhận snapshot đọc bản chụp bất biến như trước.
- **AC-20** [DEC-11] GET /conversations/shared-with-me chỉ trả các chat mà người gọi đang là người tham gia (không phải chat của chính họ, không phải chat khác của chủ), có phân trang với thứ tự xác định, và trả danh sách rỗng khi không có. Kiểm: api — đối chứng: sau khi được mời chat xuất hiện, sau khi bị bỏ khỏi danh sách chat biến mất.
- **AC-21** [req][DEC-9][DEC-10][DEC-11] Hai người dùng thật: chủ mở chat, bấm nút "Chia sẻ chung", trong hộp thoại "Chat chung" chọn người ở ô "Thêm thành viên", thấy họ trong danh sách "Người tham gia" cạnh huy hiệu "Chủ"; người được mời mở mục thanh bên "Được chia sẻ với tôi", vào chat, thấy toàn bộ lịch sử và tên người gửi trên mỗi tin, gửi tin mới và thấy câu trả lời stream; chủ thấy tin và câu trả lời đó hiện ra trong 5 giây không tải lại. Kiểm: e2e — Playwright hai browser context, verifier quay video nghiệm thu.
- **AC-22** [DEC-8] Khi chat đang có lượt chạy thì ô nhập của người kia bị khóa với chữ "Đang có lượt chạy", nội dung nháp họ đã gõ còn nguyên, và ô nhập mở lại khi lượt xong. Kiểm: e2e — đối chứng: khi chat rảnh ô nhập dùng được.
- **AC-23** [DEC-7][DEC-24] Khi chủ bấm nút "Xóa quyền" cạnh người được mời trong danh sách "Người tham gia" thì người đó, đang mở chat, trong 5 giây mất quyền xem (chat biến mất khỏi mục "Được chia sẻ với tôi" và trang chat đổi sang màn hình có tiêu đề (heading) "Không còn quyền truy cập" và dòng chữ "Bạn không còn quyền truy cập cuộc trò chuyện này.", không còn ô nhập). Kiểm: e2e — đối chứng: người tham gia còn lại vẫn thấy chat.
- **AC-24** [DEC-4][DEC-16][DEC-24] Trên giao diện người được mời: trong menu thao tác của chat không có mục "Xoá" (mục này có với chủ); trong hộp thoại "Chat chung" danh sách "Người tham gia" hiện nhưng không có ô "Thêm thành viên" và không có nút "Xóa quyền"; và khi lượt của người khác đang chờ ask_user thì câu hỏi hiện kèm dòng chữ "Chỉ người gửi lượt này mới trả lời được" và không có form "Trả lời câu hỏi của agent" cũng không có nút "Gửi trả lời" (người gửi lượt thấy form và nút đó). Kiểm: e2e — đối chứng: chủ thấy mục "Xoá", ô "Thêm thành viên" và nút "Xóa quyền".
- **AC-25** [DEC-19][DEC-5] Khi người được mời regenerate hoặc sửa tin của chủ (và ngược lại) thì cả turn người dùng mới (nếu sửa) và dòng trả lời của trợ lý đều có `author` là người bấm, lượt chạy bằng tool/model/quyền của người bấm, và chỉ người bấm trả lời được ask_user của lượt đó (người khác kể cả chủ nhận 403). Kiểm: api — đối chứng: `author` của tin gốc không đổi; kiểm cả hai chiều chủ/người được mời.
- **AC-26** [DEC-21][DEC-14] Khi người tham gia gọi PUT /conversations/{id}/current-turn với turn_id thuộc chat thì nhận 200 và GET chat của mọi người tham gia (kể cả chủ) trả `current_turn_id` mới trong 5 giây; turn_id không thuộc chat này hoặc không tồn tại nhận 422 (`invalid_turn`) và nhánh không đổi; người ngoài danh sách nhận 404; người thiếu conversation.create nhận 403. Kiểm: api — đối chứng: chuyển nhánh không tạo turn mới và không đổi cây; kiểm hai chiều chủ/người được mời.
- **AC-27** [DEC-13][DEC-25] Chat đã ghim, lưu trữ hoặc nằm trong folder của chủ trước migration vẫn giữ nguyên trạng thái đó sau migration và cutover: `pinned_at`, `archived_at`, `folder_id` trong GET chat và danh sách chat của chủ y như trước; chạy backfill lần hai không đổi gì; chat không ghim, không lưu trữ, không folder vẫn như vậy. Kiểm: unit — dựng DB theo schema trước migration với chat đã ghim/lưu trữ/ở folder và chat thường, chạy migration và backfill rồi đọc qua repository của conversations (không hạ xuống api được vì hidden test black-box không chạy migration trên dữ liệu cũ).
- **AC-28** [DEC-7][DEC-8][DEC-25] Khi chủ bỏ X trong lúc X đang gửi tin thì kết quả cuối chỉ có hai khả năng: X gửi trước thì lượt của X bị dừng như AC-14 và phần đã có nằm trong chat; chủ bỏ trước thì X nhận 404 và không có turn mới; không bao giờ còn lượt chạy của X sau khi X không còn trong danh sách. Kiểm: api — gửi tin của X và PUT participants bỏ X chạy đồng thời, rồi khẳng định trạng thái cuối (X nhận 404, chat không có lượt đang chạy của X); đối chứng: người còn lại không bị ảnh hưởng.
- **AC-29** [DEC-13] Khi một folder bị xóa thì chat của mỗi người từng đặt vào folder đó (kể cả người được mời) về không có folder, chat không bị xóa, và trạng thái ghim/lưu trữ của họ giữ nguyên. Kiểm: api — đối chứng: chat trong folder khác không đổi.

## Invariant phải giữ
- **INV-1** [doc:backend/AGENTS.md#11-tenant-isolation-theo-organization_id] Mọi truy vấn, bảng mới (người tham gia, trạng thái theo người) và cache live mới đều lọc hoặc mang organization_id; người dùng tổ chức khác không đọc, ghi hay mời được vào chat chung.
- **INV-2** [DEC-1][DEC-2] Người không phải chủ và không nằm trong danh sách người tham gia không có quyền đọc hay ghi conversation (giữ quy tắc riêng tư mặc định hiện có); quyền thành viên workspace một mình không cấp quyền đọc chat.
- **INV-3** [DEC-5][DEC-22] Agent chỉ dùng quyền và tool của chính người gửi lượt, không bao giờ của chủ chat; ngoại lệ duy nhất là file đính kèm của chính chat (DEC-15).
- **INV-4** [DEC-3] Chia sẻ snapshot hiện có (link, version, thu hồi) giữ nguyên hành vi.
- **INV-5** [DEC-8] Mỗi conversation chỉ có tối đa một lượt chạy tại một thời điểm.
- **INV-6** [DEC-7] Quyền tham gia mất hiệu lực ngay khi người bị bỏ, rời tổ chức, bị vô hiệu trong tổ chức hoặc chat bị xóa; không có đường nào còn đọc được chat sau đó.

## Non-goals
- [DEC-17] Không có thông báo đẩy hoặc email khi được mời.
- [DEC-17] Không có chỉ báo "đang gõ" và trạng thái đã đọc.
- [DEC-1] Không có link công khai cho chat tổ chức và không có chat chung ở workspace cá nhân.
- [DEC-12] Không chuyển quyền sở hữu chat và không tạo bản sao riêng cho người mất quyền.
- [DEC-18] Không thêm AC riêng cho tài khoản bị khóa toàn hệ thống: đã bị chặn 401 ở tầng auth và giữ nguyên.
- [DEC-20] Không thêm quyền mới vào catalog quyền (authorization).
- [DEC-17] Không thêm kênh push mới (WebSocket); tin mới nhận bằng tải lại định kỳ.
- [DEC-22] Không tính usage, chi phí token hay bộ nhớ theo người gửi (chưa có hạ tầng); AC-5 chỉ kiểm quyền tool của người gửi.
- [DEC-25] Không ghi kép (dual-write) cột cũ conversations.pinned_at/archived_at/folder_id và bảng trạng thái theo người; cột cũ được giữ nguyên chỉ để đảo migration, bản cũ của ứng dụng không chạy song song với bản mới sau cutover, và rollback sau cutover có thể làm mất thay đổi ghim/lưu trữ/folder đã ghi vào bảng mới.

## Interface delta
Quy ước tên (DEC-23): một tên cho mỗi khái niệm, dùng y nguyên trong contract, plan, impact và code. `author` = `{user_id: uuid, display_name: str}`; `is_owner: bool`; `user_ids: list[uuid]`; `current_turn_id` (đã có); lỗi theo định dạng lỗi hiện có của `fail(status, code)`.
- `GET /conversations/{id}/participants`: 200 `{"data": [{"user_id": uuid, "display_name": str, "is_owner": bool}]}`, chủ luôn đứng đầu với `is_owner: true`, rồi người được mời theo thứ tự thêm (`created_at`, rồi `user_id`); chat workspace cá nhân trả 200 chỉ có chủ; 404 với người không có quyền; chủ và người tham gia đều gọi được. [DEC-10][DEC-26]
- `PUT /conversations/{id}/participants`: body `{"user_ids": [uuid, ...]}` là danh sách người được mời đầy đủ, không gồm chủ (đặt lại toàn bộ, idempotent); 200 trả cùng hình dạng như GET participants; 403 với người tham gia, 404 với người ngoài; 422 với `code` `invalid_participants` (id không hợp lệ, chính chủ, thành viên đã vô hiệu hoặc rời, tổ chức khác, trùng không phải lỗi, quá 20) hoặc `personal_workspace` (chat workspace cá nhân và `user_ids` không rỗng). [DEC-2][DEC-17][DEC-26]
- `GET /conversations/shared-with-me`: tham số `page`, `page_size` (như `page_params` hiện có); 200 `{"data": [{"id": uuid, "title": str, "workspace_id": uuid, "owner": author, "created_at": datetime, "updated_at": datetime}], "pagination": Pagination}`; thứ tự `updated_at` giảm dần rồi `id` giảm dần; không trả chat của chính người gọi. [DEC-11]
- `PUT /conversations/{id}/current-turn`: body `{"turn_id": uuid}`; 200 trả `ConversationResponse` với `current_turn_id` mới (không tạo turn); 422 `invalid_turn` nếu turn_id không thuộc chat; 404 với người ngoài; 403 nếu thiếu conversation.create; chủ và người tham gia đều gọi được. [DEC-21][DEC-14][DEC-23]
- Mở cho người tham gia các endpoint conversation, turn, file và agent hiện có (đọc, gửi, sửa, regenerate, đổi nhánh, đổi tên, dừng, stream live); xóa chat, chia sẻ snapshot và PUT participants vẫn chỉ chủ (403); trả lời ask_user (resume) chỉ người gửi lượt gốc, người khác 403 `code` `not_turn_sender`. PATCH conversation: `title` là giá trị chung; `pinned`, `archived`, `folder_id` ghi vào trạng thái theo người của người gọi, và `pinned_at`, `archived_at`, `folder_id` trong `ConversationResponse` và danh sách chat luôn là của người gọi. [DEC-4][DEC-13][DEC-16][DEC-23]
- `TurnResponse` thêm `author: {user_id, display_name}` (không null; cả turn `user` lẫn turn `assistant`; bản ghi cũ là chủ). `ConversationResponse` thêm `is_owner: bool` (của người gọi). Thêm field, không đổi kiểu hay xóa field cũ, nên không phá tương thích với client cũ. Quyền ghi của người tham gia dùng conversation.create (không đổi catalog). Lỗi 409 `assistant_active` (đã có, nay áp cho nhiều người gửi) khi đang có lượt chạy. Timeout và retry: không đổi; poll phía client mỗi tối đa 5 giây. [DEC-9][DEC-10][DEC-20][DEC-23]
- Consumer phải đổi: `frontend/src/generated` (sinh lại bằng pnpm --dir frontend generate:api), feature chat và feature shares; thay đổi schema DB qua migration dbmate và cập nhật db/schema/schema.sql. [DEC-17]

## Giả định
- [assumption] G1: seam kiểm là hidden test black-box gọi HTTP vào app thật với các endpoint nêu ở Interface delta; người không có quyền nhận 404, người tham gia gọi thao tác chỉ chủ hoặc trả lời ask_user của lượt người khác nhận 403; AC giao diện là e2e Playwright hai browser context có video. Chấp nhận: DEC-17
- [assumption] G2: người tham gia nhận stream lượt đang chạy qua cơ chế live hiện có (snapshot rồi event); tin mới và thay đổi khác (tên chat, nhánh hiện tại) nhận bằng tải lại định kỳ tối đa 5 giây, không thêm kênh push. Chấp nhận: DEC-17
- [assumption] G3: tối đa 20 người tham gia ngoài chủ mỗi chat, vượt thì 422. Chấp nhận: DEC-17
- [assumption] G4: chỉ mời thành viên active của cùng tổ chức, không mời chính chủ, mời trùng là idempotent, chat workspace cá nhân thì API mời trả 422 (DEC-26). Chấp nhận: DEC-17
- [assumption] G5: schema thêm bảng người tham gia (conversation_id, user_id, organization_id, created_at, unique), cột tác giả trên turn (cả turn người dùng và dòng trả lời của trợ lý; bản ghi cũ coi là chủ), bảng trạng thái theo người cho ghim/lưu trữ/folder, trigger thu hồi như share hiện có; tên chat và con trỏ nhánh hiện tại là giá trị chung. Chấp nhận: DEC-17
- [assumption] G6: tool theo quyền người gửi; tin sửa hoặc regenerate ghi tác giả (turn người dùng và dòng trả lời của trợ lý) là người bấm, lượt chạy bằng quyền người bấm (DEC-19); file đính kèm của chat đọc được bởi agent trong lượt của mọi người tham gia, chỉ trong chat đó. Chấp nhận: DEC-22
- [assumption] G7: người tham gia cần quyền conversation.create (không đổi catalog quyền), thiếu thì 403 ở thao tác ghi nhưng vẫn xem được; trả lời ask_user chỉ người gửi lượt (người bấm gửi/sửa/regenerate). Chấp nhận: DEC-20
- [assumption] G8: chia sẻ snapshot giữ nguyên, chỉ chủ quản lý, người tham gia không thấy thông tin share của chủ. Chấp nhận: DEC-17
- [assumption] G9: các non-goal ở mục Non-goals (thông báo, đang gõ, đã đọc, link công khai, chuyển quyền sở hữu, bản sao riêng, chat chung ở workspace cá nhân). Chấp nhận: DEC-17
- [assumption] G10: nhãn UI cho e2e là nút "Chia sẻ chung", hộp thoại "Chat chung", ô "Thêm thành viên", danh sách "Người tham gia", nút "Xóa quyền", huy hiệu "Chủ", mục thanh bên "Được chia sẻ với tôi", tên người gửi trên mỗi tin, chữ "Đang có lượt chạy" khóa ô nhập và giữ nháp; các nhãn bổ sung cho AC-23, AC-24 chốt kỹ thuật ở DEC-24. Chấp nhận: DEC-17
- [assumption] G11: có endpoint ghi nhánh hiện tại (tên và hình dạng PUT /conversations/{id}/current-turn chốt kỹ thuật ở DEC-23); chuyển nhánh chung cho mọi người, mọi người tham gia có quyền ghi đều gọi được. Chấp nhận: DEC-21

## Câu hỏi còn mở
- Không có.

## Corner sweep
| Thành phần | Bề mặt | Điều kiện | Xử lý |
| --- | --- | --- | --- |
| PUT/GET participants | Danh tính, tenant | Người ngoài, tổ chức khác, IDOR theo id chat | AC-2, AC-13, INV-1, INV-2 |
| PUT participants | Quyền theo đối tượng | Người tham gia cố quản lý danh sách | AC-11 |
| PUT participants | Số, biên | 0, 20, 21 người, trùng, chính chủ | AC-1, AC-13 |
| PUT participants | Danh tính đối tượng | Thành viên bị vô hiệu hoặc đã rời | AC-13, AC-15 |
| PUT participants | Đồng thời | Hai request PUT cùng lúc | G5 (danh sách đặt lại toàn bộ, DB unique; người sau thắng, như chạy tuần tự) |
| Chat workspace cá nhân | Tenant | Không có thành viên để mời | AC-12 |
| Gửi tin/agent | Đồng thời | Hai người gửi cùng lúc | AC-6, INV-5 |
| Gửi tin/agent | Quyền | Agent chạy bằng quyền ai | AC-5, INV-3 |
| Gửi tin/agent | Run bị dừng | Dừng lượt của người khác, resume ask_user | AC-7, AC-8 |
| Stream live | Quyền bị thu hồi khi đang xem | Mất stream, lượt dừng | AC-14, AC-15, AC-18 |
| Stream live | Stream bị ngắt | UI hiển thị phần đã nhận, không treo | AC-21, AC-23 |
| File của chat | File và path, tenant | Agent đọc file chat khác | AC-17 |
| Cây turn, nhánh | Đồng thời, trạng thái | Hai người sửa hoặc chuyển nhánh | AC-9 (một con trỏ chung, thay đổi sau thắng) |
| PUT current-turn | Danh tính, tenant, biên | turn của chat khác, người ngoài, thiếu quyền | AC-26, G11 |
| Regenerate/sửa | Danh tính | Tác giả và quyền của lượt do người khác kích hoạt | AC-25 |
| Tài khoản bị khóa toàn hệ thống | Danh tính | Đã 401 ở tầng auth | Non-goals (DEC-18) |
| Ghim/lưu trữ/folder | Danh tính, lưu trữ | Folder của người khác, dọn khi thu hồi | AC-10, AC-14 |
| Xóa chat/chủ rời | Xóa, tham chiếu treo | Người được mời đang mở chat | AC-16, AC-23 |
| shared-with-me | Danh sách | Rỗng, rất nhiều, chat đã bị thu hồi | AC-20 |
| Snapshot hiện có | Tương thích | Hai kiểu chia sẻ cùng tồn tại | AC-19, INV-4 |
| Migration turn cũ | Migration | Bản ghi cũ chưa có tác giả | AC-4, G5 |
| Ghim/lưu trữ/folder của chủ | Migration, rollout | Backfill sang bảng theo người; bản cũ còn ghi cột cũ; rollback sau cutover | AC-27, Non-goals (DEC-25) |
| Bỏ người vs gửi tin | Đồng thời | X gửi tin đúng lúc chủ bỏ X | AC-28 |
| Xóa folder | Xóa, tham chiếu treo | Folder bị xóa khi chat của nhiều người trỏ vào | AC-29 |
| Chủ bị vô hiệu | Danh tính | Chủ is_active=false chưa rời | AC-16 |
| Giao diện chat chung | Màn hình | Ô nhập bị khóa, nháp, chỉ-xem | AC-22, AC-24 |
| Tên người gửi trên tin | Văn bản | Tên dài, ký tự đặc biệt hiển thị an toàn (escape khi render) | G6 (render qua component hiện có, không dùng HTML thô) |
| Client sinh ra | Phiên bản | Client cũ gặp field mới | Interface delta (chỉ thêm field) |
