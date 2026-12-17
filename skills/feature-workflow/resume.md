Phần làm tiếp của skill `feature-workflow`. B1 tới B7, `Vòng sửa` và `Báo cáo cuối` là các mục của
`SKILL.md` cùng thư mục.

## Làm tiếp

Context đầy hoặc session bị ngắt thì người dùng có thể mở session mới và chạy `/feature-workflow <SLUG>`.
`DIR` không có file: theo mục `Chuyển ticket cũ` của [`ticket-dir.md`](ticket-dir.md).

Làm tiếp chỉ cần các file trong `DIR` và các lệnh git ngắn của `## Session chính là coordinator` trong
`SKILL.md` (`git status --porcelain`, `git log --oneline`, `git diff --name-only`); không đọc diff hay source
(trừ B1: xem ngoại lệ ở `## Session chính là coordinator`),
việc cần đọc chúng giao agent theo bảng trong [`coordinator.md`](coordinator.md).

Khi người dùng chọn làm tiếp (mọi lần giao lại mục `hỏng` theo luật `Retry trên Opus` của
`## Luật chuyển bước` trong `SKILL.md`):

1. `DIR` có `03-implementation.md` mà không có `03-plan.md` (bố cục 6 bước cũ): dừng, báo người dùng chạy
   lại bằng slug mới hoặc dùng plugin bản cũ, không đọc tiếp. Không thì đọc file Ra theo thứ tự `01` tới
   `07`. Bước làm tiếp là bước đầu tiên có file Ra thiếu hoặc thiếu
   `Trạng thái: xong`. Không dựa vào trí nhớ hay bản tóm tắt hội thoại cho bước đã xong. Làm tiếp từ B1
   mà `$ARGUMENTS` chỉ là slug: hỏi lại người dùng nội dung story. Ở mọi bước, việc có dòng
   `bỏ qua: <lý do>` trong file Ra coi là xong, không chạy lại (`## Ghi bỏ qua` của
   `${CLAUDE_SKILL_DIR}/story-size.md`).
2. Có thay đổi chưa commit: đó thường là việc dở của một `fw-4-implement` bị ngắt, chưa qua test của
   mục. Đề nghị người dùng stash hoặc bỏ, không commit nó; bước đó làm lại bằng một agent mới. Làm bước
   này trước khi switch nhánh.
3. Đã có `04-implementation.md`: nhánh ghi trong file đó (mặc định `feature/<SLUG>`) phải còn và chứa
   `BASE` (`git merge-base --is-ancestor <BASE> <nhánh>`); switch sang nhánh đó. Không thoả thì dừng và
   hỏi người dùng.
3b. Đang ở B2 (có `02-solution.md` mà thiếu dòng `Người dùng chọn:`): `01-requirements.md` có dòng `auto pilot`
   thì sang B3 không hỏi; không có thì trình lại các phương án của `02-solution.md` và hỏi lại người dùng chọn
   (luật của B2 trong `SKILL.md`), không chọn thay.
4. Đang ở B3 (thiếu `03-plan.md`, hoặc chưa có `Trạng thái: xong`): làm tiếp từ việc còn thiếu. Kế hoạch chưa
   đủ (phương án, `Số lô`, `Bảng bước`) thì làm tiếp bước 1-3 của B3 rồi bước 4; chưa có kết quả review
   trong `## Review kế hoạch` (và chưa có dòng `bỏ qua:`) thì chạy mục `Spawn reviewer` của
   `plan-review.md`; đã có phát hiện chưa xử lý thì làm theo `plan-review.md`, không chạy lại review đã
   có kết quả.
   Đang ở B4: đọc `Số lô`, `Bảng bước` và `Việc phát sinh` của `04-implementation.md`, cùng
   `git log --oneline BASE..HEAD`. Commit có trên nhánh mà bảng chưa ghi: ghi `xong <commit>` vào dòng
   tương ứng trước. Commit `refactor` mà sau nó chưa có commit tính năng của cùng dòng thì chưa tính
   `xong`: dòng đó giữ `chưa`. Dòng `hỏng` thì hỏi người dùng làm lại hay dừng; dòng
   `hỏng không đưa được vào harness` hoặc `hỏng test có sẵn cần đổi kỳ vọng` thì xử lý theo bước 5 của
   `## Quyết định khi bị chặn` của `blocker-decision.md`. Các dòng `chưa` còn lại giao cho
   `fw-4-implement` mới theo bước 5 của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`), giữ lô đã ghi, mỗi lô một agent. Mọi dòng
   đã `xong` thì chạy
   bước 7 của B4; các lô sửa diff đã ghi trong `Số lô` được tính vào giới hạn 2 lần sửa của bước đó
   (`${CLAUDE_SKILL_DIR}/b4-code.md`).
   Khôi phục `## Cải thiện` của `04-implementation.md` từ `git log --oneline BASE..HEAD`: commit có subject
   `refactor` mà chưa có dòng thì ghi `<#> <subject>`; commit trong
   `git log --oneline --grep='không có cải thiện:' BASE..HEAD` mà chưa có dòng thì ghi
   `<#> không có cải thiện: xem body <hash>`; không đọc body hay diff.
5. Đang ở B5: File Ra `01` tới `04` đều `xong` và chưa có `05-verify.md` thì chạy B5. Đã có `05-verify.md`: đọc nó và
   `git log --oneline BASE..HEAD`.
   Các lần sửa đã ghi trong `05-verify.md` được tính vào giới hạn lần sửa của B5. Commit trên nhánh mà
   chưa file nào ghi thì ghi vào lần sửa tương ứng trước.
   Khôi phục `## Cải thiện` trong lần sửa của `05-verify.md` từ `git log --oneline <mốc>..<giới hạn>`, `<mốc>` là
   mốc của lần sửa đó (không phải `BASE`), `<giới hạn>` là mốc của lần sửa sau nếu đã có, không thì dải là `<mốc>..HEAD`:
   commit có subject `refactor` mà chưa có dòng trong lần sửa đó thì ghi
   `<#> <subject>`; commit trong `git log --oneline --grep='không có cải thiện:' <mốc>..<giới hạn>` mà chưa có dòng
   trong lần sửa đó thì ghi `<#> không có cải thiện: xem body <hash>`; không đọc body hay diff.
   Lần sửa có mục `hỏng không đưa được vào harness`
   hoặc `hỏng test có sẵn cần đổi kỳ vọng` thì xử lý theo bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md`
   (vẫn là lần sửa đó) trước, rồi:
   - Lần sửa bị ngắt (còn mục chưa `xong` hay `hỏng`): các mục đó giao cho một `fw-4-implement` mới,
     vẫn là lần sửa đó, rồi chạy lại B5 bằng một `fw-6-verify` mới.
   - Lần sửa đã xong mà chưa chạy lại: chạy lại B5 bằng một `fw-6-verify` mới.
   - Lần chạy mới nhất trong `05-verify.md` có lệnh đỏ, mà `HEAD` của lần chạy đó bằng `HEAD` hiện tại
     và chưa có lần sửa: sửa theo `Vòng sửa` nếu chưa hết giới hạn, hết thì dừng và báo người dùng.
6. Đang ở B6: `05-verify.md` xong mà chưa có `06-review.md` thì chạy B6. Đã có `06-review.md`: đọc nó và
   `git log --oneline BASE..HEAD`. Commit sửa chưa ghi vào
   file đó: ghi `xong <commit>` vào phát hiện tương ứng trước, để không sửa một phát hiện hai lần.
   Commit `refactor` mà sau nó chưa có commit sửa của cùng phát hiện thì chưa tính `xong`.
   Sau đó, trước các luật dưới đây: `06-review.md` có phát hiện mà chưa có verdict (bị
   ngắt giữa reviewer và kiểm phát hiện) thì kiểm như bước 2 của B6 bằng một `fw-5-review-check` mới,
   chỉ cho các phát hiện chưa có verdict và chưa ghi trạng thái sửa (`xong`, `hỏng`, `không sửa`),
   danh sách rỗng thì không spawn (`${CLAUDE_SKILL_DIR}/b6-review.md`); verdict đã ghi giữ nguyên, không chạy lại
   reviewer. Phát hiện chưa
   có verdict là phát hiện chưa có dòng trong mục `## Verdict`. Phát hiện đã ghi trạng thái sửa mà
   không có verdict (run cũ) giữ nguyên trạng thái, không kiểm và không vào `## Phát hiện bị bác`.
   Phát hiện `bác` không bao giờ giao cho `fw-4-implement`. Phát hiện `xác nhận` có `Loại sửa` `đổi ý định`
   mà chưa có trạng thái thì xử lý theo bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md`. Dòng
   `bác` trong `## Verdict` mà chưa có trong `## Phát hiện bị bác` (bị ngắt giữa hai lần ghi ở bước 2 của B6)
   thì chép sang theo khung ở bước 2 của B6 (`${CLAUDE_SKILL_DIR}/b6-review.md`).
   Blocker hoặc Major ghi `hỏng` thì hỏi người dùng làm lại hay dừng, trừ lý do
   `hỏng không đưa được vào harness`: không hỏi câu đó mà theo bước 5 của `## Quyết định khi bị chặn` của `blocker-decision.md`;
   Minor `hỏng` vào "Minor đã bỏ qua" của `Báo cáo cuối`, không hỏi. Phát hiện ghi
   `hỏng test có sẵn cần đổi kỳ vọng` ở mọi mức, kể cả Minor, thì xử lý theo bước 5 của
   `## Quyết định khi bị chặn` của `blocker-decision.md`. Các phát hiện còn lại chưa ghi gì và không bị bác (bị ngắt giữa
   bước 2 và bước 3 của B6, hoặc lúc agent đang sửa) thì xử lý như bước 3 của B6: Minor có file ngoài
   `git diff --name-only BASE..HEAD` ghi `không sửa: ngoài diff`, phần còn lại
   giao cho một `fw-4-implement` mới.
   Khôi phục `## Cải thiện` của `06-review.md` từ `git log --oneline <mốc>..HEAD`, `<mốc>` là hash trong dòng
   `Mốc sửa: <hash>` của `06-review.md` (không phải `BASE`): commit có subject `refactor` mà chưa có dòng
   trong file đó thì ghi `<#> <subject>`; commit trong `git log --oneline --grep='không có cải thiện:' <mốc>..HEAD`
   mà chưa có dòng trong file đó thì ghi `<#> không có cải thiện: xem body <hash>`; không đọc body hay diff. File
   không có dòng `Mốc sửa: <hash>` (run cũ) thì không khôi phục `## Cải thiện`, không quay về `BASE`, và báo trong
   `Báo cáo cuối`.
   Sau các luật trên, đọc `06-review.md` theo thứ tự này, dừng ở dấu hiệu đầu tiên khớp (không spawn `fw-5-review`
   lần nữa):
   - Có `Mốc sửa` và `HEAD` khác `Mốc sửa` (có commit sửa, kể cả khi không có dòng `xong` nào),
     chưa có dòng `Kiểm diff`: chạy kiểm diff như bước 4 của B6
     với `BASE` là
     `Mốc sửa` (`${CLAUDE_SKILL_DIR}/b6-review.md`).
   - `Kiểm diff: <vấn đề>`: dừng, báo người dùng, không verify.
   - `Kiểm diff: ổn`, chưa có lần chạy trong `## Verify sau sửa`: một `fw-6-verify` mới.
   - Lần chạy mới nhất trong `## Verify sau sửa` đỏ: `Vòng sửa` với file của bước là `06-review.md`; lần sửa đã ghi
     tính vào giới hạn, lần sửa bị ngắt hay đã xong chưa chạy lại xử lý như bước 5.
7. Đang ở B7: đọc `05-verify.md`, `06-review.md` và `07-evidence.md` (nếu có). Commit trên nhánh chưa file nào ghi
   thì ghi vào file của bước tương ứng trước.
   - Lần chạy B7 mới nhất có trạng thái B7 (`không có UI`, `không yêu cầu bằng chứng`, `video: <file>`,
     `chỉ có ảnh: <lý do>` hoặc `chưa kiểm: <lý do>`) và có `HEAD` bằng `HEAD` hiện tại: sang `Báo cáo cuối`, không chạy
     lại. Ngoại lệ: trạng thái `không yêu cầu bằng chứng` mà người dùng giờ yêu cầu video hay ảnh thì chạy lại B7 từ
     bước 2 (bước 2 ghi `Bằng chứng UI` vào `07-evidence.md`).

   Không rơi vào trường hợp nào ở trên thì chạy B7; bước 1 của B7 verify lại khi cần
   (`${CLAUDE_SKILL_DIR}/b7-evidence.md`). Run cũ có
   `07-evidence.md` theo khung cũ (bảng trạng thái AC, không có trạng thái B7) thì chạy lại B7 theo luật mới.
8. Lần chạy B7 bị ngắt (thư mục trong `DIR/evidence/` mà chưa có `RUN_DIR` nào đã ghi trỏ tới):
   bỏ qua thư mục dở đó, không xoá, vì chỉ `RUN_DIR` của lần chạy mới được tính; rồi chạy lại B7
   bằng một `fw-7-evidence` mới.
