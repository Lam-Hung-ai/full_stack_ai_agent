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
Trả lời (nguyên văn): "A. Đúng, chỉ workspace tổ chức — Chat cá nhân không có kiểu chia sẻ chung"
Quyết định: A. Đúng, chỉ workspace tổ chức (Chat cá nhân không có kiểu chia sẻ chung)
decided_by: operator

## DEC-2 [domain] Q1: Chia sẻ cho ai: một số thành viên được chọn hay toàn tổ chức?
Bối cảnh: chia sẻ snapshot hiện tại là một link cho mọi thành viên active của tổ chức, không có danh sách người nhận. Với chat chung có quyền ghi, chọn đối tượng quyết định ai được viết vào chat.
Phương án: A. Chủ chọn từng thành viên cụ thể (danh sách người được mời, thêm/bớt được) · B. Mọi thành viên active của tổ chức có link đều tham gia được (một công tắc bật/tắt) · C. Cả hai: công tắc cho cả tổ chức hoặc danh sách người
Khuyến nghị: A, vì người được chia sẻ có thể viết và chạy AI bằng quyền của họ, nên đối tượng cần hẹp và biết rõ; B làm mọi người trong tổ chức ghi được.
Trả lời (nguyên văn): "A. Chọn từng thành viên — Chủ chọn từng thành viên active của tổ chức"
Quyết định: A. Chọn từng thành viên (Chủ chọn từng thành viên active của tổ chức)
decided_by: operator

## DEC-3 [domain] Q2: Quan hệ với chia sẻ snapshot hiện có
Bối cảnh: một conversation hiện có tối đa một share snapshot sống (`live_share`), chia sẻ lại là version mới sau cùng link.
Phương án: A. Hai tính năng tồn tại song song, độc lập: cùng một chat vừa có link snapshot vừa là chat chung, thu hồi cái này không ảnh hưởng cái kia · B. Chat chung thay thế snapshot: bật chat chung thì snapshot hiện có bị thu hồi · C. Không đụng snapshot, nhưng chặn bật chat chung khi đang có snapshot
Khuyến nghị: A, vì yêu cầu nói "khác hẳn kiểu hiện có" và không yêu cầu bỏ nó; giữ nguyên hành vi cũ là rủi ro thấp nhất.
Trả lời (nguyên văn): "A. Song song, độc lập — Giữ nguyên snapshot; chat chung là tính năng riêng"
Quyết định: A. Song song, độc lập (Giữ nguyên snapshot; chat chung là tính năng riêng)
decided_by: operator

## DEC-4 [security] Q3: Người được chia sẻ được làm gì trong chat chung?
Bối cảnh: hiện có các thao tác: gửi tin, sửa tin (edit, tạo nhánh), regenerate, dừng lượt, xử lý yêu cầu hỏi lại của agent (ask_user), đổi tên/ghim/lưu trữ/chuyển folder, xóa, chia sẻ.
Phương án: A. Người được chia sẻ: xem, gửi tin mới và dừng lượt đang chạy, trả lời yêu cầu hỏi lại của agent; mọi thao tác còn lại (sửa, regenerate, đổi tên, ghim, lưu trữ, folder, xóa, quản lý chia sẻ) chỉ chủ · B. Như A, thêm edit/regenerate (tạo nhánh mới trong cùng cây) · C. Ngang quyền chủ, trừ xóa và quản lý chia sẻ
Khuyến nghị: A, vì yêu cầu chỉ nêu "trò chuyện tiếp"; edit/regenerate đổi nhánh hiện tại của cả hai bên và dễ gây xung đột.
Trả lời (nguyên văn): "C. Ngang chủ — Mọi thao tác trừ xóa chat và quản lý chia sẻ"
Quyết định: C. Ngang chủ (Mọi thao tác trừ xóa chat và quản lý chia sẻ)
decided_by: operator

## DEC-5 [security] Q4: Lượt do người được chia sẻ gửi chạy bằng quyền của ai?
Bối cảnh: lượt agent dùng tool, file đính kèm, model và bộ nhớ theo người gọi và workspace (turns.py `_tool_allowed`, `_offered_tools`, `_with_files`). Chat chung thuộc workspace tổ chức của chủ.
Phương án: A. Quyền của người gửi tin: tool được phép theo vai trò của họ trong tổ chức, file họ đính kèm thuộc về họ nhưng chat đọc được cho người tham gia; không dùng quyền của chủ · B. Quyền của chủ chat (người được chia sẻ tận dụng được tool/file của chủ) · C. Chỉ cho phép tool không cần quyền (không tool nào có hậu quả) trong lượt của người được chia sẻ
Khuyến nghị: A, vì B cho leo thang đặc quyền; C quá hạn chế so với yêu cầu "trò chuyện tiếp".
Trả lời (nguyên văn): "A. Quyền người gửi tin — Agent chỉ dùng quyền của chính người gửi lượt đó"
Quyết định: A. Quyền người gửi tin (Agent chỉ dùng quyền của chính người gửi lượt đó)
decided_by: operator

## DEC-6 [security] Q5: Người được chia sẻ thấy gì: toàn bộ lịch sử hay chỉ từ lúc được chia sẻ, cả các nhánh?
Bối cảnh: cây turn có nhánh (edit/regenerate); share snapshot hiện lấy toàn cây. File đính kèm của chủ trong các tin cũ cũng sẽ hiển thị.
Phương án: A. Toàn bộ cây và file đính kèm kể từ đầu (đúng nghĩa "cùng nhìn thấy một cuộc trò chuyện") · B. Chỉ phần từ lúc bắt đầu chia sẻ trở đi · C. Toàn bộ nhánh hiện tại, không thấy nhánh cũ
Khuyến nghị: A, vì yêu cầu nói hai bên cùng nhìn thấy một cuộc trò chuyện; B cần theo dõi mốc thời gian và làm lệch cây.
Trả lời (nguyên văn): "A. Toàn bộ từ đầu — Toàn bộ cây hội thoại và file kể từ đầu"
Quyết định: A. Toàn bộ từ đầu (Toàn bộ cây hội thoại và file kể từ đầu)
decided_by: operator

## DEC-7 [security] Q6: Thu hồi quyền khi đang có người dùng chat
Bối cảnh: chủ dừng chia sẻ, bỏ một người khỏi danh sách, người đó rời tổ chức hoặc bị khóa, hoặc chủ xóa chat; có thể đang có lượt agent chạy do người đó gửi.
Phương án: A. Mất quyền xem và gửi ngay từ request kế tiếp (404); lượt đang chạy của người đó vẫn chạy xong và kết quả nằm trong chat (chủ vẫn thấy); người đó không còn nhận stream · B. Như A nhưng lượt đang chạy do người đó gửi bị dừng ngay · C. Quyền hết hiệu lực sau tối đa N giây (nêu N)
Khuyến nghị: B, vì cùng cách xử lý hiện có khi thành viên rời tổ chức (`stop_departed` trong turns.py) và tránh chạy tool nhân danh người đã mất quyền; xóa chat bởi chủ thì dừng mọi lượt như hiện nay.
Trả lời (nguyên văn): "B. Mất quyền + dừng lượt — Mất quyền ngay và dừng lượt đang chạy của người đó"
Quyết định: B. Mất quyền + dừng lượt (Mất quyền ngay và dừng lượt đang chạy của người đó)
decided_by: operator

## DEC-8 [domain] Q7: Hai người gửi tin cùng lúc hoặc gửi khi agent đang trả lời
Bối cảnh: hệ thống chỉ cho một lượt chạy trên mỗi conversation; hiện gửi khi đang chạy bị từ chối (`_ensure_idle`).
Phương án: A. Từ chối người gửi sau với lỗi "đang có lượt chạy" (409), giao diện vô hiệu hóa ô nhập và nói rõ ai đang chạy; không xếp hàng · B. Xếp hàng tin thứ hai và chạy tự động khi lượt đầu xong · C. Cho gửi và dừng lượt đang chạy
Khuyến nghị: A, vì giữ nguyên quy tắc một lượt chạy và không đổi runtime; tin gửi đồng thời không mất vì người sau nhận lỗi rõ ràng và bản nháp được giữ.
Trả lời (nguyên văn): "A. Từ chối người sau — Người sau nhận 409; UI khóa ô nhập khi đang có lượt và giữ bản nháp"
Quyết định: A. Từ chối người sau (Người sau nhận 409; UI khóa ô nhập khi đang có lượt và giữ bản nháp)
decided_by: operator

## DEC-9 [domain] Q8: "Cập nhật cho cả hai bên": mức thời gian thực và độ trễ
Bối cảnh: runtime có sẵn luồng event live qua Redis để người khác đọc lượt đang chạy; yêu cầu chưa nói độ trễ.
Phương án: A. Người kia thấy trực tiếp từng đoạn trả lời đang stream của lượt đang chạy và tin mới của người gửi trong tối đa 5 giây, không cần tải lại trang · B. Chỉ thấy khi lượt kết thúc (trong 5 giây sau khi xong), không thấy stream · C. Phải tải lại trang để thấy nội dung mới
Khuyến nghị: A, vì "cùng nhìn thấy" và nghiệm thu bằng video hai người dùng; hạ tầng live đã hỗ trợ.
Trả lời (nguyên văn): "A. Stream trực tiếp, ≤5 giây — Người kia thấy câu trả lời đang stream; tin mới hiện trong tối đa 5 giây, không cần tải lại"
Quyết định: A. Stream trực tiếp, ≤5 giây (Người kia thấy câu trả lời đang stream; tin mới hiện trong tối đa 5 giây, không cần tải lại)
decided_by: operator

## DEC-10 [domain] Q9: Người tham gia nhìn thấy nhau như thế nào?
Bối cảnh: hiện mỗi conversation có một owner và tin nhắn không gắn tác giả hiển thị. Nhiều người viết cùng chat thì cần biết tin của ai.
Phương án: A. Mỗi tin người dùng ghi người gửi (tên hiển thị) và hiển thị trên giao diện; chat có danh sách người tham gia; chủ có huy hiệu "chủ" · B. Không phân biệt người gửi, chỉ hiện "người dùng" · C. Chỉ hiện người gửi khi khác chủ
Khuyến nghị: A, vì không có tác giả thì không truy vết được ai gọi tool và không hiểu được chat; cần lưu tác giả từng turn (thay đổi schema).
Trả lời (nguyên văn): "A. Ghi người gửi + danh sách — Mỗi tin ghi người gửi, có danh sách người tham gia và huy hiệu 'chủ' (cần đổi schema)"
Quyết định: A. Ghi người gửi + danh sách (Mỗi tin ghi người gửi, có danh sách người tham gia và huy hiệu 'chủ' (cần đổi schema))
decided_by: operator

## DEC-11 [domain] Q10: Người được chia sẻ tìm và mở chat chung ở đâu?
Bối cảnh: chat chia sẻ hiện mở qua link `/s/[token]`; danh sách chat chỉ có chat của mình.
Phương án: A. Mục "Được chia sẻ với tôi" trong thanh bên cạnh danh sách chat, và vẫn mở bằng đường dẫn trực tiếp của chat · B. Chỉ mở bằng link chủ gửi, không có danh sách · C. Chỉ có danh sách, không link
Khuyến nghị: A, vì người được mời cần tìm lại chat sau này, và đường dẫn trực tiếp giúp gửi link cho nhau.
Trả lời (nguyên văn): "A. Mục thanh bên + link — Mục 'Được chia sẻ với tôi' ở thanh bên, cộng đường dẫn trực tiếp"
Quyết định: A. Mục thanh bên + link (Mục 'Được chia sẻ với tôi' ở thanh bên, cộng đường dẫn trực tiếp)
decided_by: operator

## DEC-12 [domain] Q11: Chủ rời tổ chức hoặc bị khóa, và chat sau khi chủ ngừng chia sẻ
Bối cảnh: chủ rời tổ chức hiện thu hồi share và chat của họ trong workspace tổ chức (không chuyển quyền sở hữu; chỉ một owner mỗi chat). Người được chia sẻ có thể đã viết nhiều trong chat.
Phương án: A. Chủ rời hoặc ngừng chia sẻ thì người được chia sẻ mất truy cập hoàn toàn; chat vẫn thuộc chủ; nội dung họ viết nằm lại trong chat của chủ, họ không giữ bản sao nào (có thể dùng chia sẻ snapshot nếu chủ muốn) · B. Như A, thêm: khi ngừng chia sẻ người được chia sẻ nhận được một bản sao riêng của chat · C. Chuyển quyền sở hữu chat cho người tham gia
Khuyến nghị: A, vì giữ mô hình một chủ và không có yêu cầu về bản sao; B, C mở rộng phạm vi.
Trả lời (nguyên văn): "A. Mất truy cập hoàn toàn — Chat vẫn thuộc chủ; người được chia sẻ không còn thấy"
Quyết định: A. Mất truy cập hoàn toàn (Chat vẫn thuộc chủ; người được chia sẻ không còn thấy)
decided_by: operator

## DEC-13 [security] Q12: Ghim, lưu trữ, folder, đổi tên: của chung hay của riêng từng người?
Bối cảnh: DEC-4 = C cho người được chia sẻ mọi thao tác trừ xóa chat và quản lý chia sẻ, gồm đổi tên, ghim, lưu trữ, chuyển folder. Hiện các thuộc tính này nằm trên conversation của chủ (folder thuộc workspace/người dùng của chủ), nên nếu chung thì người khác sắp xếp lại thanh bên của chủ.
Phương án: A. Chung đúng nghĩa đen: một bộ thuộc tính, ai đổi cũng ảnh hưởng chủ và mọi người (lưu trữ bởi người khác thì chat biến mất khỏi danh sách chính của chủ) · B. Đổi tên là chung; ghim, lưu trữ, folder là riêng từng người (mỗi người sắp xếp thanh bên của mình, không ảnh hưởng người khác; cần bảng trạng thái theo người) · C. Đổi tên cũng chung, ghim/lưu trữ/folder của chủ giữ nguyên, người được chia sẻ chỉ đổi tên (thu hẹp DEC-4, cần bạn xác nhận)
Khuyến nghị: B, vì giữ đúng "ngang chủ" cho từng người mà không để người này làm mất chat khỏi thanh bên người kia.
Trả lời (nguyên văn): "B. Tên chung, còn lại riêng — Đổi tên là chung; ghim, lưu trữ, folder là riêng từng người (thêm bảng trạng thái theo người)"
Quyết định: B. Tên chung, còn lại riêng (Đổi tên là chung; ghim, lưu trữ, folder là riêng từng người, thêm bảng trạng thái theo người)
decided_by: operator
Ngày: 2026-12-20

## DEC-14 [domain] Q13: Sửa tin và regenerate tạo nhánh: nhánh đang xem là chung hay riêng từng người?
Bối cảnh: DEC-4 = C cho phép sửa tin, regenerate (tạo nhánh mới trong cây). DEC-6 = A cho mọi người thấy toàn cây. Cần biết "nhánh hiện tại" là một con trỏ chung hay mỗi người một con trỏ; ảnh hưởng đến việc tin mới hiện ra cho người kia (DEC-9).
Phương án: A. Một nhánh hiện tại chung cho cả chat: ai sửa/regenerate/chuyển nhánh thì mọi người thấy chuyển theo; tin mới luôn nối vào nhánh hiện tại · B. Mỗi người có nhánh đang xem riêng; tin gửi vào nhánh của người gửi, người kia thấy tin mới khi chuyển sang nhánh đó (có chỉ báo "có nội dung mới ở nhánh khác") · C. Nhánh hiện tại chung khi sửa/regenerate, nhưng chuyển nhánh bằng bộ chọn nhánh chỉ là xem cục bộ, không đổi nhánh chung
Khuyến nghị: A, vì chat chung là "một cuộc trò chuyện" và DEC-8 chỉ cho một lượt chạy tại một thời điểm; B và C thêm trạng thái theo người.
Trả lời (nguyên văn): "A. Một nhánh chung — Ai sửa, regenerate hay chuyển nhánh thì mọi người thấy chuyển theo"
Quyết định: A. Một nhánh chung (Ai sửa, regenerate hay chuyển nhánh thì mọi người thấy chuyển theo)
decided_by: operator
Ngày: 2026-12-20

## DEC-15 [security] Q14: Agent trong lượt của người này có đọc được file đính kèm của người khác trong chat?
Bối cảnh: DEC-5 = A: agent chỉ dùng quyền người gửi lượt; DEC-6 = A: mọi người thấy file từ đầu. File đính kèm thuộc người tải lên; tool đọc file của agent hiện kiểm quyền theo người gọi. Hai quyết định này chưa nói rõ file của người khác trong cùng chat.
Phương án: A. File đính kèm trong chat là tài nguyên chung của chat: agent trong lượt của bất kỳ người tham gia nào đọc được mọi file đính kèm của chat này (và chỉ của chat này); file khác của người đó vẫn theo quyền người gửi · B. Agent chỉ đọc file do chính người gửi lượt đính kèm; file của người khác chỉ xem/tải trong giao diện, agent không mở được · C. Như A nhưng khi người tải lên mất quyền thì file không còn cho agent dùng
Khuyến nghị: A, vì mọi người đã thấy file (DEC-6) và nội dung tin cũ nằm sẵn trong ngữ cảnh; B làm agent trả lời khác với những gì cả nhóm thấy. Phạm vi chỉ trong chat nên không vi phạm DEC-5.
Trả lời (nguyên văn): "A. File là của chung chat — Agent trong lượt của bất kỳ người tham gia nào đọc được mọi file của chính chat này"
Quyết định: A. File là của chung chat (Agent trong lượt của bất kỳ người tham gia nào đọc được mọi file của chính chat này)
decided_by: operator
Ngày: 2026-12-20

## DEC-16 [security] Q15: Ai trả lời yêu cầu hỏi lại của agent (ask_user) trong lượt của người khác?
Bối cảnh: khi agent hỏi lại, lượt dừng chờ; câu trả lời quyết định tool nào chạy tiếp, và các tool chạy bằng quyền của người gửi lượt (DEC-5). DEC-4 = C cho người được chia sẻ "mọi thao tác" nên mặc định ai cũng trả lời được.
Phương án: A. Mọi người tham gia trả lời được; tool vẫn chạy bằng quyền người gửi lượt gốc · B. Chỉ người gửi lượt gốc trả lời được; người khác thấy câu hỏi ở chế độ chỉ xem (thu hẹp DEC-4 ở điểm này) · C. Người gửi lượt gốc hoặc chủ chat
Khuyến nghị: B, vì người khác sẽ điều khiển hành động chạy bằng quyền của người gửi, trái tinh thần DEC-5; A nếu bạn muốn "ngang chủ" tuyệt đối.
Trả lời (nguyên văn): "B. Chỉ người gửi lượt — Người khác thấy câu hỏi ở chế độ chỉ xem (thu hẹp DEC-4 ở điểm này)"
Quyết định: B. Chỉ người gửi lượt (Người khác thấy câu hỏi ở chế độ chỉ xem; thu hẹp DEC-4 ở điểm này)
decided_by: operator
Ngày: 2026-12-20

## DEC-17 [tech] Q16: Xác nhận seam kiểm thử, nhãn UI cho AC e2e và giả định mặc định G1–G10
Bối cảnh: cuối vòng cần một câu xác nhận gộp; G1–G10 đã điều chỉnh theo DEC-13..16.
Đề xuất:
G1 Seam: hidden test black-box gọi HTTP vào app thật. Endpoint mới (tên đề xuất): `GET /conversations/{id}/participants`, `PUT /conversations/{id}/participants` (chủ đặt toàn bộ danh sách người tham gia, id người dùng active của tổ chức), `GET /conversations/shared-with-me`; các endpoint conversation/turn/agent hiện có mở cho người tham gia. Người không có quyền: 404; người tham gia gọi thao tác chỉ chủ (xóa, quản lý chia sẻ/người tham gia) hoặc trả lời ask_user của lượt người khác: 403. AC `Kiểm: api`; AC giao diện `Kiểm: e2e` Playwright, hai browser context (chủ và người được chia sẻ), video nghiệm thu.
G2 Cập nhật: người tham gia nhận stream của lượt đang chạy qua cơ chế live hiện có (snapshot rồi event); tin mới và thay đổi khác (tên chat, nhánh hiện tại) nhận bằng tải lại định kỳ ≤5 giây (poll), không thêm kênh push mới.
G3 Tối đa 20 người tham gia ngoài chủ mỗi chat; vượt: 422.
G4 Chỉ mời được thành viên active của cùng tổ chức, không mời chính chủ; mời trùng là idempotent. Chat ở workspace cá nhân: API mời trả 422/404 (DEC-1).
G5 Schema: thêm bảng người tham gia (conversation_id, user_id, organization_id, created_at, unique), cột tác giả trên turn (`author_user_id`, bản ghi cũ coi là chủ) và bảng trạng thái theo người (conversation_id, user_id, organization_id, pinned, archived, folder_id; DEC-13) cho ghim/lưu trữ/folder của từng người, kể cả chủ; migration dbmate; trigger thu hồi khi chủ rời/chat xóa/người tham gia rời hoặc bị khóa (giống share hiện có), thu hồi cũng xóa trạng thái theo người của họ. Tên chat là một giá trị chung trên conversation. Con trỏ nhánh hiện tại là một giá trị chung (DEC-14).
G6 Người gửi lượt: usage/chi phí token, bộ nhớ, model, tool theo người gửi; tin sửa hoặc regenerate ghi tác giả là người thực hiện. File đính kèm của chat đọc được bởi agent trong lượt của mọi người tham gia và chủ, chỉ trong chat đó (DEC-15); file khác của người đó vẫn theo quyền người gửi.
G7 Người tham gia cần đủ quyền gửi chat như khi họ dùng chat của chính mình; thiếu quyền thì 403 ở thao tác ghi, vẫn xem được. Trả lời ask_user chỉ người gửi lượt gốc, người khác (kể cả chủ) 403 và thấy câu hỏi ở chế độ chỉ xem (DEC-16).
G8 Chia sẻ snapshot (link) giữ nguyên, chỉ chủ quản lý; người tham gia không thấy thông tin share của chủ.
G9 Non-goal: thông báo đẩy/email, chỉ báo "đang gõ", trạng thái đã đọc, link công khai cho chat tổ chức, chuyển quyền sở hữu, bản sao riêng cho người tham gia khi mất quyền, chat chung ở workspace cá nhân.
G10 Nhãn UI cho e2e: nút "Chia sẻ chung" ở tiêu đề chat mở hộp thoại tên "Chat chung" có ô chọn "Thêm thành viên", danh sách "Người tham gia" kèm nút "Xóa quyền" từng người và huy hiệu "Chủ"; mục thanh bên "Được chia sẻ với tôi"; mỗi tin người dùng hiện tên người gửi; khi đang có lượt chạy ô nhập bị khóa với chữ "Đang có lượt chạy" và nội dung nháp còn nguyên.
Phương án: A. Chấp nhận hết · B. Chuyển mục <…> thành câu hỏi
Khuyến nghị: A, sau khi DEC-13..16 chốt.
Trả lời (nguyên văn): "A. Chấp nhận hết — Dùng G1–G10 như trên, điều chỉnh theo DEC-13..16"
Quyết định: A. Chấp nhận hết (G1–G10 như trên, đã điều chỉnh theo DEC-13..16)
decided_by: operator
Ngày: 2026-12-20

## DEC-18 [security] Impact Q1: "bị khóa" trong AC-15 gồm những trường hợp nào?
Bối cảnh: impact.md: hệ thống chỉ có (a) member bị vô hiệu trong tổ chức, (b) users.is_active=false trả 401 từ tầng auth.
Phương án: A. Chỉ vô hiệu trong tổ chức; (b) giữ 401 · B. Thêm AC riêng cho khóa toàn hệ thống
Khuyến nghị: A.
Trả lời (nguyên văn): "Chỉ vô hiệu trong tổ chức — Tài khoản bị khóa toàn hệ thống đã bị chặn 401 ở tầng auth, không cần AC riêng"
Quyết định: Chỉ vô hiệu trong tổ chức; khóa toàn hệ thống đã bị 401 ở tầng auth, không có AC riêng
decided_by: operator
Ngày: 2026-12-20
Đề xuất thành BR: có

## DEC-19 [security] Impact Q2: ai là người gửi lượt khi regenerate hoặc sửa tin của người khác?
Bối cảnh: AC-8/DEC-16 cần "người gửi lượt gốc"; G5 chỉ nêu tác giả trên turn người dùng, thiếu trên dòng assistant.
Phương án: A. Người bấm regenerate/sửa · B. Tác giả của tin gốc
Khuyến nghị: A, khớp DEC-5.
Trả lời (nguyên văn): "Người bấm regenerate/sửa — Ghi tác giả trên cả dòng trả lời của trợ lý; lượt chạy bằng quyền người bấm"
Quyết định: Người bấm regenerate/sửa là người gửi lượt; tác giả ghi trên cả turn người dùng và dòng trả lời của trợ lý; lượt chạy bằng quyền người bấm
decided_by: operator
Ngày: 2026-12-20
Đề xuất thành BR: có

## DEC-20 [security] Impact Q3: "đủ quyền gửi chat" của G7 là quyền nào?
Bối cảnh: Gửi tin trong chat của mình hiện không kiểm quyền; chỉ conversation.create khi tạo chat.
Phương án: A. Dùng conversation.create, không đổi catalog · B. Thêm quyền mới (đụng authorization, R3)
Khuyến nghị: A.
Trả lời (nguyên văn): "Dùng conversation.create — Không đổi catalog quyền; thiếu quyền này thì chỉ xem, ghi bị 403"
Quyết định: Dùng conversation.create; không đổi catalog quyền; thiếu quyền này thì chỉ xem, thao tác ghi bị 403
decided_by: operator
Ngày: 2026-12-20
Đề xuất thành BR: có

## DEC-21 [domain] Impact Q4: ghi con trỏ nhánh hiện tại khi chuyển nhánh bằng cách nào?
Bối cảnh: F4: hiện chỉ ghi khi bắt đầu lượt mới; chuyển nhánh cục bộ theo tab, không có endpoint ghi.
Phương án: A. Thêm endpoint ghi nhánh vào Interface delta · B. Giữ cục bộ theo tab (trái DEC-14)
Khuyến nghị: A.
Trả lời (nguyên văn): "Thêm endpoint ghi nhánh — Thêm vào Interface delta; chuyển nhánh là chung cho mọi người như DEC-14"
Quyết định: Thêm endpoint ghi nhánh hiện tại vào Interface delta; chuyển nhánh là chung cho mọi người như DEC-14
decided_by: operator
Ngày: 2026-12-20
Đề xuất thành BR: có

## Xác nhận
Người vận hành (2026-12-20), chọn trong hộp thoại do người điều phối chuyển: "A. Chấp nhận hết — Dùng G1–G10 như trên, điều chỉnh theo DEC-13..16". Bản tóm tắt được xác nhận: chat chung chỉ ở workspace tổ chức, mời từng thành viên (≤20), song song với snapshot, người tham gia ngang chủ trừ xóa chat, quản lý chia sẻ/người tham gia và trả lời ask_user của lượt người khác; tên chat và nhánh hiện tại là chung, ghim/lưu trữ/folder riêng từng người; file của chat chung cho agent; một lượt chạy tại một thời điểm (409); thu hồi có hiệu lực ngay và dừng lượt của người đó.

Bổ sung sau impact (2026-12-20): người vận hành trả lời bốn câu hỏi của impact thành DEC-18..21 (hộp thoại do người điều phối chuyển).

Bổ sung sau plan-review (2026-12-20): findings P1, P3, P4, P5, P6 và các low thuộc contract/decisions. P5 do người vận hành trả lời (DEC-22); phần còn lại người vận hành ủy quyền chọn cho các câu [tech] ("Agent tự chọn — Chỉ các câu [tech]; câu domain/security mới phát sinh vẫn hỏi bạn. Bạn xem lại tất cả DEC lúc freeze"): DEC-23..27, `decided_by: operator-delegated`.

## DEC-22 [domain] Plan-review P5: AC-5 có phải tính usage và bộ nhớ theo người gửi?
Bối cảnh: AC-5 đòi chi phí token ghi cho người gửi và bộ nhớ theo người gửi; impact cho thấy không có bảng usage (chỉ log) và không có bộ nhớ theo người dùng, hidden test black-box không quan sát được hai vế này.
Phương án: A. Thu hẹp: AC-5 chỉ giữ "lượt chạy bằng quyền người gửi" (kiểm được); usage/bộ nhớ theo người ngoài phạm vi · B. Hạ xuống quan sát được (log user_id) · C. Giữ nguyên và dựng hạ tầng usage
Khuyến nghị: A.
Trả lời (nguyên văn): "Thu hẹp: chỉ quyền tool — AC-5 chỉ giữ 'lượt chạy bằng quyền người gửi' (kiểm được); tính usage/bộ nhớ theo người thành ngoài phạm vi (chưa có hạ tầng)"
Quyết định: Thu hẹp: AC-5 chỉ giữ lượt chạy bằng quyền (tool) của người gửi; usage, chi phí token và bộ nhớ theo người là ngoài phạm vi (non-goal, bỏ khỏi G6 và INV-3)
decided_by: operator
Ngày: 2026-12-20

## DEC-23 [tech] Plan-review P1: tên field và hình dạng JSON của Interface delta
Bối cảnh: Interface delta không nêu tên field; contract, plan và impact gọi cùng một khái niệm bằng ba tên (is_owner / cờ vai trò, author / trường tác giả).
Phương án: A. Một bộ tên, bám quy ước schema hiện có (Pagination, `data`, `fail(status, code)`): `author {user_id, display_name}` trên mọi `TurnResponse`; `is_owner` trên `ConversationResponse`; body PUT participants `{"user_ids": [...]}` (không gồm chủ); GET/PUT participants trả `{"data": [{user_id, display_name, is_owner}]}`; shared-with-me trả `{"data": [{id, title, workspace_id, owner, created_at, updated_at}], "pagination"}` với `page`/`page_size`; PUT current-turn body `{"turn_id"}` trả `ConversationResponse`; mã lỗi `invalid_participants`, `personal_workspace`, `invalid_turn`, `not_turn_sender` (403), `assistant_active` (409, đã có) · B. `author_user_id` phẳng trên turn · C. Mảng trần cho participants
Khuyến nghị: A, vì khớp kiểu schema đang dùng (`data`, `pagination`) và cho UI một object tác giả hiển thị được ngay.
Trả lời (nguyên văn): (ủy quyền) "Agent tự chọn — Chỉ các câu [tech]; câu domain/security mới phát sinh vẫn hỏi bạn. Bạn xem lại tất cả DEC lúc freeze"
Quyết định: Bạn để tôi chọn tên field và hình dạng JSON, tôi chọn A (chi tiết ở Interface delta trong contract.md). Plan.yaml và impact.md phải dùng đúng các tên này (`author`, `is_owner`, `user_ids`); cột DB `author_user_id` ở G5 là tên cột, không phải tên field API.
decided_by: operator-delegated
Ngày: 2026-12-20

## DEC-24 [tech] Plan-review P3: nhãn thấy được cho AC-23 và AC-24
Bối cảnh: AC e2e phải nêu chữ hoặc vai trò phần tử vì hidden test viết trước khi UI tồn tại. Đã kiểm code hiện có: mục xóa chat là mục menu "Xoá" (`conversation-actions-menu.tsx`), form ask_user có aria-label "Trả lời câu hỏi của agent" và nút "Gửi trả lời" (`question-panel.tsx`).
Phương án: A. Màn hình mất quyền: heading "Không còn quyền truy cập" và dòng "Bạn không còn quyền truy cập cuộc trò chuyện này.", không còn ô nhập; người được mời: không có mục menu "Xoá", hộp thoại "Chat chung" chỉ có danh sách "Người tham gia" (không có ô "Thêm thành viên", không có nút "Xóa quyền"); ask_user của lượt người khác: dòng chữ "Chỉ người gửi lượt này mới trả lời được", không có form "Trả lời câu hỏi của agent" và không có nút "Gửi trả lời" · B. Nút bị disabled thay vì ẩn · C. Chuỗi khác
Khuyến nghị: A, vì khẳng định bằng sự vắng mặt của nhãn hiện có (kiểm được cả đối chứng dương cho chủ) và không đoán thuộc tính disabled.
Trả lời (nguyên văn): (ủy quyền) "Agent tự chọn — Chỉ các câu [tech]; câu domain/security mới phát sinh vẫn hỏi bạn. Bạn xem lại tất cả DEC lúc freeze"
Quyết định: Bạn để tôi chọn nhãn, tôi chọn A (ghi nguyên văn trong AC-23, AC-24).
decided_by: operator-delegated
Ngày: 2026-12-20

## DEC-25 [tech] Plan-review P4: kiểm backfill ghim/lưu trữ/folder và cửa sổ rollout
Bối cảnh: G5/DEC-13 chuyển ghim/lưu trữ/folder của cả chủ sang bảng theo người; dữ liệu thật phải được giữ, và plan giữ cột cũ "để rollback".
Phương án: A. AC `Kiểm: unit` dựng dữ liệu theo schema trước migration, chạy migration/backfill (idempotent), đọc qua repository (AC-27); không dual-write: cột cũ giữ để đảo migration, bản cũ không chạy song song sau cutover, rollback sau cutover có thể mất thay đổi ghi vào bảng mới (ghi thành non-goal); thêm AC cho race bỏ-người vs gửi-tin (AC-28) · B. Dual-write trong cửa sổ rollout (thêm độ phức tạp ở mọi đường ghi) · C. Chỉ migration test hiện có
Khuyến nghị: A, vì ứng dụng chạy một bản tại một thời điểm, dual-write đổi lấy rủi ro lớn hơn lợi ích.
Trả lời (nguyên văn): (ủy quyền) "Agent tự chọn — Chỉ các câu [tech]; câu domain/security mới phát sinh vẫn hỏi bạn. Bạn xem lại tất cả DEC lúc freeze"
Quyết định: Bạn để tôi chọn cách kiểm backfill và rollout, tôi chọn A: AC-27 (unit), không dual-write (non-goal), corner sweep thêm dòng rollout/backfill. AC-29 giữ hành vi xóa folder (ON DELETE SET NULL cho mọi người).
decided_by: operator-delegated
Ngày: 2026-12-20

## DEC-26 [tech] Plan-review P6: nghĩa của "danh sách người tham gia" và GET/PUT participants ở chat cá nhân
Bối cảnh: AC-1 nói GET trả cả chủ, AC-12 nói danh sách "vẫn rỗng" ở chat cá nhân: mâu thuẫn.
Phương án: A. GET participants luôn gồm chủ (đứng đầu, `is_owner: true`); body PUT `user_ids` là người được mời, không gồm chủ. Chat cá nhân: GET 200 chỉ có chủ; PUT `user_ids` không rỗng 422 `personal_workspace`; PUT `[]` 200 không đổi · B. GET chat cá nhân trả 404 · C. GET trả mảng rỗng (không gồm chủ)
Khuyến nghị: A, vì nhất quán với AC-1 và không có ngoại lệ trạng thái ở chat cá nhân; "chỉ-chủ" luôn biểu diễn là một phần tử.
Trả lời (nguyên văn): (ủy quyền) "Agent tự chọn — Chỉ các câu [tech]; câu domain/security mới phát sinh vẫn hỏi bạn. Bạn xem lại tất cả DEC lúc freeze"
Quyết định: Bạn để tôi chọn nghĩa của danh sách, tôi chọn A: sửa AC-1, AC-12 và Interface delta theo đó; 422 là mã duy nhất cho mời ở chat cá nhân (chốt "422/404" của DEC-17 G4 về 422).
decided_by: operator-delegated
Ngày: 2026-12-20

## DEC-27 [tech] Plan-review P11: chủ bị vô hiệu, race bỏ-người vs gửi-tin
Bối cảnh: AC-16 chỉ nói chủ xóa hoặc rời; chủ bị vô hiệu trong tổ chức chưa rời không có xử lý; race bỏ người và gửi tin không có AC.
Phương án: A. Chủ bị vô hiệu trong tổ chức xử lý như chủ rời (DEC-12 và DEC-18: mất truy cập ngay cho người được mời, lượt dừng), vì hệ thống đã coi vô hiệu và rời cùng cách khi thu hồi share; race: khóa dòng conversation tuần tự hóa, kết quả cuối theo AC-28 · B. Chủ bị vô hiệu vẫn giữ chat chung cho tới khi rời · C. Không xử lý
Khuyến nghị: A, vì không để lượt chạy bằng quyền của người đã bị vô hiệu và khớp hành vi thu hồi share hiện có. Đây là hướng thu hẹp quyền; người vận hành xem lại lúc freeze.
Trả lời (nguyên văn): (ủy quyền) "Agent tự chọn — Chỉ các câu [tech]; câu domain/security mới phát sinh vẫn hỏi bạn. Bạn xem lại tất cả DEC lúc freeze"
Quyết định: Bạn để tôi chọn xử lý chủ bị vô hiệu và race, tôi chọn A: AC-16 thêm vế chủ bị vô hiệu, thêm AC-28 và dòng corner sweep.
decided_by: operator-delegated
Ngày: 2026-12-20

## DEC-28 [tech] Plan-review vòng 2 P13: dọn trạng thái ghim/lưu trữ/folder khi bỏ người
Bối cảnh: AC-14 (node T5) có vế dọn trạng thái theo người của X, nhưng người tham gia chỉ ghi được trạng thái từ T8 nên T5 không quan sát được; và trigger T1 chỉ nêu xóa chat, rời, vô hiệu, chưa nêu DELETE participants qua PUT.
Phương án: A. Tách vế đó thành AC-30 (kiểm api, gán T8), bỏ khỏi AC-14; đường dọn là service PUT participants xóa dòng `conversation_user_state` của người bị bỏ trong cùng giao dịch (không chỉ dựa vào trigger) · B. Chỉ trigger trên DELETE participants · C. Giữ nguyên trạng thái, không dọn (mời lại thì X thấy lại ghim cũ)
Khuyến nghị: A, vì kiểm được ở T8 và không phụ thuộc vào việc trigger có bắt DELETE do PUT; dọn tường minh nhất quán với DEC-13 (thu hồi thì mất trạng thái).
Trả lời (nguyên văn): (ủy quyền) "Agent tự chọn — Chỉ các câu [tech]; câu domain/security mới phát sinh vẫn hỏi bạn. Bạn xem lại tất cả DEC lúc freeze"
Quyết định: Bạn để tôi chọn, tôi chọn A: AC-14 bỏ vế trạng thái (trỏ AC-30), thêm AC-30 và nối dòng corner sweep. Không đánh số lại.
decided_by: operator-delegated
Ngày: 2026-12-20

## DEC-29 [tech] Plan-review vòng 2 P14: cách kiểm backfill ở AC-27
Bối cảnh: bộ test khởi tạo từ schema.sql; chỉ test_migrations chạy dbmate, nên hidden test viết AC-27 phải biết dựng DB trước migration thế nào.
Phương án: A. Nêu trong AC-27: backfill là file migration dbmate riêng; dựng trạng thái trước bằng dbmate áp mọi migration trừ file backfill (như test_migrations), chèn chat cũ bằng SQL, áp file backfill, chạy lại để kiểm idempotent, đọc qua repository của conversations hoặc SELECT bảng mới · B. Hàm Python chạy backfill · C. Để hidden-writer tự đoán
Khuyến nghị: A, vì dùng đúng cơ chế đã có và không thêm seam mới vào code.
Trả lời (nguyên văn): (ủy quyền) "Agent tự chọn — Chỉ các câu [tech]; câu domain/security mới phát sinh vẫn hỏi bạn. Bạn xem lại tất cả DEC lúc freeze"
Quyết định: Bạn để tôi chọn, tôi chọn A (chi tiết trong AC-27). Plan.yaml T2 observable_via phải nêu tên file backfill cụ thể.
decided_by: operator-delegated
Ngày: 2026-12-20
