# Quyết định: 261220-FEAT-1-chia-se-tro-chuyen-chung

## DEC-1 [domain] Q0: Các điểm nguồn đã trả lời, và xung đột cần xác nhận
Bối cảnh: tra nguồn trước khi hỏi, kết quả:
1. Chia sẻ hiện có là bản chụp bất biến của toàn cây, người nhận không đọc conversation live (docs/database_decisions/phase-1-decisions.md §7: "Người nhận share đọc bản snapshot, không đọc conversation live"; schema.sql: "A share is NOT a grant to the live source conversation"). Muốn hỏi tiếp thì sao chép sang chat mới (modules/shares/copies.py).
2. Conversation chỉ chủ sở hữu đọc/ghi trực tiếp; thành viên cùng workspace không tự có quyền (phase-1 §7; schema: "Workspace membership does not grant chat read access"; `ConversationService.require_owned`). Tính năng mới là một loại grant mới trên conversation live, nên đổi quy tắc này: đây là thay đổi chủ ý, không phải lỗi.
3. Chia sẻ chat tổ chức chỉ dành cho thành viên active của tổ chức đó, không có public link cho chat tổ chức (phase-1 §7); quyền tạo chia sẻ là `conversation.share` (Owner/Admin/Member đều có, SHARE_PERMISSION trong shares/service.py).
4. Xóa conversation và thành viên rời tổ chức đều tự thu hồi share hiện có (trigger `revoke_deleted_conversation_shares`, `revoke_departed_member_shares`).
5. Mỗi conversation chỉ cho một lượt chạy cùng lúc (`_ensure_idle` trong conversations/turns.py); lượt đang chạy có trạng thái live ở Redis (ai/runtime/live.py) cho phép người đọc khác nhận snapshot rồi các event tiếp theo.
6. Chưa có work item nào khác về chia sẻ chung; không tìm thấy non-goal cũ cấm tính năng này (work/ chỉ có item hiện tại).
Phương án: A. Đúng hết, và "trong cùng tổ chức" nghĩa là chỉ chat thuộc workspace tổ chức; chat trong workspace cá nhân không có chia sẻ chung · B. Đúng hết, chat cá nhân cũng chia sẻ chung được (với ai? cần hỏi thêm) · C. Có điểm cần sửa (nêu rõ)
Khuyến nghị: A, vì yêu cầu nói "trong cùng tổ chức" và workspace cá nhân không có thành viên.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-2 [domain] Q1: Chia sẻ cho ai: một số thành viên được chọn hay toàn tổ chức?
Bối cảnh: chia sẻ snapshot hiện tại là một link cho mọi thành viên active của tổ chức, không có danh sách người nhận. Với chat chung có quyền ghi, chọn đối tượng quyết định ai được viết vào chat.
Phương án: A. Chủ chọn từng thành viên cụ thể (danh sách người được mời, thêm/bớt được) · B. Mọi thành viên active của tổ chức có link đều tham gia được (một công tắc bật/tắt) · C. Cả hai: công tắc cho cả tổ chức hoặc danh sách người
Khuyến nghị: A, vì người được chia sẻ có thể viết và chạy AI bằng quyền của họ, nên đối tượng cần hẹp và biết rõ; B làm mọi người trong tổ chức ghi được.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-3 [domain] Q2: Quan hệ với chia sẻ snapshot hiện có
Bối cảnh: một conversation hiện có tối đa một share snapshot sống (`live_share`), chia sẻ lại là version mới sau cùng link.
Phương án: A. Hai tính năng tồn tại song song, độc lập: cùng một chat vừa có link snapshot vừa là chat chung, thu hồi cái này không ảnh hưởng cái kia · B. Chat chung thay thế snapshot: bật chat chung thì snapshot hiện có bị thu hồi · C. Không đụng snapshot, nhưng chặn bật chat chung khi đang có snapshot
Khuyến nghị: A, vì yêu cầu nói "khác hẳn kiểu hiện có" và không yêu cầu bỏ nó; giữ nguyên hành vi cũ là rủi ro thấp nhất.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-4 [security] Q3: Người được chia sẻ được làm gì trong chat chung?
Bối cảnh: hiện có các thao tác: gửi tin, sửa tin (edit, tạo nhánh), regenerate, dừng lượt, xử lý yêu cầu hỏi lại của agent (ask_user), đổi tên/ghim/lưu trữ/chuyển folder, xóa, chia sẻ.
Phương án: A. Người được chia sẻ: xem, gửi tin mới và dừng lượt đang chạy, trả lời yêu cầu hỏi lại của agent; mọi thao tác còn lại (sửa, regenerate, đổi tên, ghim, lưu trữ, folder, xóa, quản lý chia sẻ) chỉ chủ · B. Như A, thêm edit/regenerate (tạo nhánh mới trong cùng cây) · C. Ngang quyền chủ, trừ xóa và quản lý chia sẻ
Khuyến nghị: A, vì yêu cầu chỉ nêu "trò chuyện tiếp"; edit/regenerate đổi nhánh hiện tại của cả hai bên và dễ gây xung đột.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-5 [security] Q4: Lượt do người được chia sẻ gửi chạy bằng quyền của ai?
Bối cảnh: lượt agent dùng tool, file đính kèm, model và bộ nhớ theo người gọi và workspace (turns.py `_tool_allowed`, `_offered_tools`, `_with_files`). Chat chung thuộc workspace tổ chức của chủ.
Phương án: A. Quyền của người gửi tin: tool được phép theo vai trò của họ trong tổ chức, file họ đính kèm thuộc về họ nhưng chat đọc được cho người tham gia; không dùng quyền của chủ · B. Quyền của chủ chat (người được chia sẻ tận dụng được tool/file của chủ) · C. Chỉ cho phép tool không cần quyền (không tool nào có hậu quả) trong lượt của người được chia sẻ
Khuyến nghị: A, vì B cho leo thang đặc quyền; C quá hạn chế so với yêu cầu "trò chuyện tiếp".
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-6 [security] Q5: Người được chia sẻ thấy gì: toàn bộ lịch sử hay chỉ từ lúc được chia sẻ, cả các nhánh?
Bối cảnh: cây turn có nhánh (edit/regenerate); share snapshot hiện lấy toàn cây. File đính kèm của chủ trong các tin cũ cũng sẽ hiển thị.
Phương án: A. Toàn bộ cây và file đính kèm kể từ đầu (đúng nghĩa "cùng nhìn thấy một cuộc trò chuyện") · B. Chỉ phần từ lúc bắt đầu chia sẻ trở đi · C. Toàn bộ nhánh hiện tại, không thấy nhánh cũ
Khuyến nghị: A, vì yêu cầu nói hai bên cùng nhìn thấy một cuộc trò chuyện; B cần theo dõi mốc thời gian và làm lệch cây.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-7 [security] Q6: Thu hồi quyền khi đang có người dùng chat
Bối cảnh: chủ dừng chia sẻ, bỏ một người khỏi danh sách, người đó rời tổ chức hoặc bị khóa, hoặc chủ xóa chat; có thể đang có lượt agent chạy do người đó gửi.
Phương án: A. Mất quyền xem và gửi ngay từ request kế tiếp (404); lượt đang chạy của người đó vẫn chạy xong và kết quả nằm trong chat (chủ vẫn thấy); người đó không còn nhận stream · B. Như A nhưng lượt đang chạy do người đó gửi bị dừng ngay · C. Quyền hết hiệu lực sau tối đa N giây (nêu N)
Khuyến nghị: B, vì cùng cách xử lý hiện có khi thành viên rời tổ chức (`stop_departed` trong turns.py) và tránh chạy tool nhân danh người đã mất quyền; xóa chat bởi chủ thì dừng mọi lượt như hiện nay.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-8 [domain] Q7: Hai người gửi tin cùng lúc hoặc gửi khi agent đang trả lời
Bối cảnh: hệ thống chỉ cho một lượt chạy trên mỗi conversation; hiện gửi khi đang chạy bị từ chối (`_ensure_idle`).
Phương án: A. Từ chối người gửi sau với lỗi "đang có lượt chạy" (409), giao diện vô hiệu hóa ô nhập và nói rõ ai đang chạy; không xếp hàng · B. Xếp hàng tin thứ hai và chạy tự động khi lượt đầu xong · C. Cho gửi và dừng lượt đang chạy
Khuyến nghị: A, vì giữ nguyên quy tắc một lượt chạy và không đổi runtime; tin gửi đồng thời không mất vì người sau nhận lỗi rõ ràng và bản nháp được giữ.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-9 [domain] Q8: "Cập nhật cho cả hai bên": mức thời gian thực và độ trễ
Bối cảnh: runtime có sẵn luồng event live qua Redis để người khác đọc lượt đang chạy; yêu cầu chưa nói độ trễ.
Phương án: A. Người kia thấy trực tiếp từng đoạn trả lời đang stream của lượt đang chạy và tin mới của người gửi trong tối đa 5 giây, không cần tải lại trang · B. Chỉ thấy khi lượt kết thúc (trong 5 giây sau khi xong), không thấy stream · C. Phải tải lại trang để thấy nội dung mới
Khuyến nghị: A, vì "cùng nhìn thấy" và nghiệm thu bằng video hai người dùng; hạ tầng live đã hỗ trợ.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-10 [domain] Q9: Người tham gia nhìn thấy nhau như thế nào?
Bối cảnh: hiện mỗi conversation có một owner và tin nhắn không gắn tác giả hiển thị. Nhiều người viết cùng chat thì cần biết tin của ai.
Phương án: A. Mỗi tin người dùng ghi người gửi (tên hiển thị) và hiển thị trên giao diện; chat có danh sách người tham gia; chủ có huy hiệu "chủ" · B. Không phân biệt người gửi, chỉ hiện "người dùng" · C. Chỉ hiện người gửi khi khác chủ
Khuyến nghị: A, vì không có tác giả thì không truy vết được ai gọi tool và không hiểu được chat; cần lưu tác giả từng turn (thay đổi schema).
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-11 [domain] Q10: Người được chia sẻ tìm và mở chat chung ở đâu?
Bối cảnh: chat chia sẻ hiện mở qua link `/s/[token]`; danh sách chat chỉ có chat của mình.
Phương án: A. Mục "Được chia sẻ với tôi" trong thanh bên cạnh danh sách chat, và vẫn mở bằng đường dẫn trực tiếp của chat · B. Chỉ mở bằng link chủ gửi, không có danh sách · C. Chỉ có danh sách, không link
Khuyến nghị: A, vì người được mời cần tìm lại chat sau này, và đường dẫn trực tiếp giúp gửi link cho nhau.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)

## DEC-12 [domain] Q11: Chủ rời tổ chức hoặc bị khóa, và chat sau khi chủ ngừng chia sẻ
Bối cảnh: chủ rời tổ chức hiện thu hồi share và chat của họ trong workspace tổ chức (không chuyển quyền sở hữu; chỉ một owner mỗi chat). Người được chia sẻ có thể đã viết nhiều trong chat.
Phương án: A. Chủ rời hoặc ngừng chia sẻ thì người được chia sẻ mất truy cập hoàn toàn; chat vẫn thuộc chủ; nội dung họ viết nằm lại trong chat của chủ, họ không giữ bản sao nào (có thể dùng chia sẻ snapshot nếu chủ muốn) · B. Như A, thêm: khi ngừng chia sẻ người được chia sẻ nhận được một bản sao riêng của chat · C. Chuyển quyền sở hữu chat cho người tham gia
Khuyến nghị: A, vì giữ mô hình một chủ và không có yêu cầu về bản sao; B, C mở rộng phạm vi.
Trả lời (nguyên văn): (chờ)
Quyết định: (chờ)
