Phần làm tiếp của skill `feature-workflow`. B1 tới B6, `Vòng sửa` và `Báo cáo cuối` là các mục của
`SKILL.md` cùng thư mục.

## Làm tiếp

Context đầy hoặc session bị ngắt thì người dùng có thể mở session mới và chạy `/feature-workflow <SLUG>`.
`DIR` không có file: theo mục `Chuyển ticket cũ` của [`ticket-dir.md`](ticket-dir.md).

Khi người dùng chọn làm tiếp (mọi lần giao lại mục `hỏng` theo luật `Retry trên Opus` của
`## Luật chuyển bước` trong `SKILL.md`):

1. Đọc file Ra theo thứ tự `01` tới `06`. Bước làm tiếp là bước đầu tiên có file Ra thiếu hoặc thiếu
   `Trạng thái: xong`. Không dựa vào trí nhớ hay bản tóm tắt hội thoại cho bước đã xong. Làm tiếp từ B1
   mà `$ARGUMENTS` chỉ là slug: hỏi lại người dùng nội dung story.
2. Có thay đổi chưa commit: đó thường là việc dở của một `fw-3-implement` bị ngắt, chưa qua test của
   mục. Đề nghị người dùng stash hoặc bỏ, không commit nó; bước đó làm lại bằng một agent mới. Làm bước
   này trước khi switch nhánh.
3. Đã có `03-implementation.md`: nhánh ghi trong file đó (mặc định `feature/<SLUG>`) phải còn và chứa
   `BASE` (`git merge-base --is-ancestor <BASE> <nhánh>`); switch sang nhánh đó. Không thoả thì dừng và
   hỏi người dùng.
4. Đang ở B3: đọc `Số lô`, `Bảng bước` và `Việc phát sinh` của `03-implementation.md`, cùng
   `git log --oneline BASE..HEAD`. Commit có trên nhánh mà bảng chưa ghi: ghi `xong <commit>` vào dòng
   tương ứng trước. Commit `refactor` mà sau nó chưa có commit tính năng của cùng dòng thì chưa tính
   `xong`: dòng đó giữ `chưa`. Dòng `hỏng` thì hỏi người dùng làm lại hay dừng; dòng
   `hỏng không đưa được vào harness` hoặc `hỏng test có sẵn cần đổi kỳ vọng` thì xử lý theo bước 5 của
   `## Quyết định khi bị chặn` của `blocker-decision.md`. Các dòng `chưa` còn lại giao cho
   `fw-3-implement` mới theo bước 5 của B3, giữ lô đã ghi, mỗi lô một agent. Mọi dòng đã `xong` thì chạy
   bước 7 của B3; các lô sửa diff đã ghi trong `Số lô` được tính vào giới hạn 2 lần sửa của bước đó.
5. Đang ở B4: đọc `04-review-<n>.md` mới nhất và `git log --oneline BASE..HEAD`. Commit sửa chưa ghi vào
   file đó: ghi `xong <commit>` vào phát hiện tương ứng trước, để không sửa một phát hiện hai lần.
   Commit `refactor` mà sau nó chưa có commit sửa của cùng phát hiện thì chưa tính `xong`.
   Sau đó, trước các luật dưới đây: `04-review-<n>.md` mới nhất có phát hiện mà chưa có verdict (bị
   ngắt giữa reviewer và kiểm phát hiện) thì kiểm như bước 2 của B4 bằng một `fw-4-review-check` mới,
   chỉ cho các phát hiện chưa có verdict và chưa ghi trạng thái sửa (`xong`, `hỏng`, `không sửa`),
   danh sách rỗng thì không spawn; verdict đã ghi giữ nguyên, không chạy lại reviewer. Phát hiện chưa
   có verdict là phát hiện chưa có dòng trong mục `## Verdict`. Phát hiện đã ghi trạng thái sửa mà
   không có verdict (run cũ) giữ nguyên trạng thái, không kiểm và không vào `## Phát hiện bị bác`.
   Phát hiện `bác` không bao giờ giao cho `fw-3-implement`. Dòng `bác` trong `## Verdict` mà chưa có
   trong `## Phát hiện bị bác` (bị ngắt giữa hai lần ghi ở bước 2 của B4) thì chép sang theo khung ở
   bước 2 của B4.
   Blocker hoặc Major ghi `hỏng` thì hỏi người dùng làm lại hay dừng, trừ lý do
   `hỏng không đưa được vào harness`: không hỏi câu đó mà theo bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md`;
   Minor `hỏng` vào "Minor đã bỏ qua" của `Báo cáo cuối`, không hỏi. Phát hiện ghi
   `hỏng test có sẵn cần đổi kỳ vọng` ở mọi mức, kể cả Minor, thì xử lý theo bước 5 của
   `## Quyết định khi bị chặn` của `blocker-decision.md`. Các phát hiện còn lại chưa ghi gì và không bị bác (bị ngắt giữa
   bước 2 và bước 3 của B4, hoặc lúc agent đang sửa) thì xử lý như bước 3 của B4: Minor có file ngoài
   `git diff --name-only BASE..HEAD` ghi `không sửa: ngoài diff`, phần còn lại
   giao cho một `fw-3-implement` mới.
6. File Ra `01` tới `04` đều `xong` và chưa có `05-verify.md`: vòng review mới nhất là vòng 1 và có
   Blocker hoặc Major không bị bác thì chạy vòng 2 của B4; còn lại chạy B5. Run cũ có mục `## Bằng chứng cuối`
   trong `04-review-<n>.md` mà không có `05-verify.md`: coi B5 chưa chạy và chạy B5 từ đầu; mục cũ đó
   không tính vào giới hạn lần sửa của B5. Mục cũ đó có lần sửa mà chưa có `### Review lần sửa`:
   trước khi chạy B5, chép mốc của lần sửa đầu trong mục cũ sang `05-verify.md` thành dòng
   `Mốc sửa từ run cũ: <commit>`, làm mốc cho review ở bước 5 của B6.
7. Đang ở B5 hoặc B6: đọc `05-verify.md`, `06-evidence.md` (nếu có) và `git log --oneline BASE..HEAD`.
   Các lần sửa đã ghi trong `05-verify.md` được tính vào giới hạn lần sửa của B5. Commit trên nhánh mà
   chưa file nào ghi thì ghi vào lần sửa tương ứng trước. Lần sửa có mục `hỏng không đưa được vào harness`
   hoặc `hỏng test có sẵn cần đổi kỳ vọng` thì xử lý theo bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md` (vẫn là
   lần sửa đó) trước, rồi:
   - Lần sửa bị ngắt (còn mục chưa `xong` hay `hỏng`): các mục đó giao cho một `fw-3-implement` mới,
     vẫn là lần sửa đó, rồi chạy lại B5 bằng một `fw-5-verify` mới.
   - Lần sửa đã xong mà chưa chạy lại: chạy lại B5 bằng một `fw-5-verify` mới.
   - Lần chạy mới nhất trong `05-verify.md` có lệnh đỏ, mà `HEAD` của lần chạy đó bằng `HEAD` hiện tại
     và chưa có lần sửa: sửa theo `Vòng sửa` nếu chưa hết giới hạn, hết thì dừng và báo người dùng.
   - Lần chạy B6 mới nhất có trạng thái B6 (`không có UI`, `video: <file>`, `chỉ có ảnh: <lý do>` hoặc
     `chưa kiểm: <lý do>`) và có `HEAD` bằng `HEAD` hiện tại: có commit sửa (kể cả `Mốc sửa từ run cũ`)
     mà chưa có `### Review lần sửa` thì chạy review đó như bước 5 của B6; rồi sang `Báo cáo cuối`, không
     chạy lại.

   Không rơi vào trường hợp nào ở trên thì chạy B6; bước 1 của B6 chạy lại B5 khi cần. Run cũ có
   `06-evidence.md` theo khung cũ (bảng trạng thái AC, không có trạng thái B6) thì chạy lại B6 theo luật mới.
8. Lần chạy B6 bị ngắt (thư mục trong `DIR/evidence/` mà chưa có `RUN_DIR` nào đã ghi trỏ tới):
   bỏ qua thư mục dở đó, không xoá, vì chỉ `RUN_DIR` của lần chạy mới được tính; rồi chạy lại B6
   bằng một `fw-6-evidence` mới.
