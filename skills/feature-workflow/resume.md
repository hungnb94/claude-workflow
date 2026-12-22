Phần làm tiếp của skill `feature-workflow`. B1 tới B7, `Fix loop` và `Final report` là các mục của
`SKILL.md` cùng thư mục.

## Resume

Context đầy hoặc session bị ngắt thì người dùng có thể mở session mới và chạy `/feature-workflow <SLUG>`.
`DIR` không có file: theo mục `Moving an old ticket` của [`ticket-dir.md`](ticket-dir.md). Run bị ngắt ở plan mode
trước khi duyệt cũng không để lại file nào, nên chạy lại từ B1 (`## Interrupted in plan mode` của
[`plan-mode.md`](plan-mode.md)).

Làm tiếp chỉ cần các file trong `DIR` và các lệnh git ngắn của `## The main session is the coordinator` trong
`SKILL.md` (`git status --porcelain`, `git log --oneline`, `git diff --name-only`); không đọc diff hay source
(trừ B1: xem ngoại lệ ở `## The main session is the coordinator`),
việc cần đọc chúng giao agent theo bảng trong [`coordinator.md`](coordinator.md).

Khi người dùng chọn làm tiếp (mọi lần giao lại mục `failed` theo luật `Retry on Opus` của
`## Step transitions` trong `SKILL.md`):

1. Kiểm trước khi đọc file nào khác: `DIR` có file bước nhưng `01-requirements.md` thiếu hoặc không có dòng
   heading `## Applied standards`, hoặc `DIR` có `03-implementation.md` mà không có `03-plan.md` (bố cục 6 bước cũ):
   dừng, báo người dùng chạy lại bằng slug mới hoặc dùng plugin bản cũ, không đọc tiếp. Câu báo nói run này do bản
   plugin cũ tạo. Không sửa và không chuyển file nào. Không thì đọc Out file theo thứ tự `01` tới `07`. Bước làm
   tiếp là bước đầu tiên có Out file thiếu hoặc thiếu `Status: done`. Không dựa vào trí nhớ hay bản tóm tắt hội
   thoại cho bước đã xong. Làm tiếp từ B1 mà `$ARGUMENTS` chỉ là slug: hỏi lại người dùng nội dung story. Ở mọi
   bước, việc có dòng `skipped: <reason>` trong Out file coi là xong, không chạy lại (`## Recording a skip` của
   `${CLAUDE_SKILL_DIR}/story-size.md`).
2. Có thay đổi chưa commit: đó thường là việc dở của một `fw-4-implement` bị ngắt, chưa commit
   xong mục. Đề nghị người dùng stash hoặc bỏ, không commit nó; bước đó làm lại bằng một agent mới. Làm bước
   này trước khi switch nhánh.
3. Đã có `04-implementation.md`: nhánh ghi trong file đó (mặc định `feature/<SLUG>`) phải còn và chứa
   `BASE` (`git merge-base --is-ancestor <BASE> <nhánh>`); switch sang nhánh đó. Không thoả thì dừng và
   hỏi người dùng.
3b. At B2 (có `02-solution.md` mà thiếu dòng `User's pick:`): `01-requirements.md` có dòng `auto pilot`
   thì sang B3 không hỏi; không có thì trình lại các phương án của `02-solution.md` và hỏi lại người dùng chọn
   (luật của B2 trong `SKILL.md`), không chọn thay.
4. At B3 (thiếu `03-plan.md`, hoặc chưa có `Status: done`): làm tiếp từ việc còn thiếu. Kế hoạch chưa
   đủ (phương án, `Batches`, `Step table`) thì làm tiếp steps 1-3 of B3 rồi bước 4; đủ mà chưa có
   `Status: done` thì ghi nó.
   At B4: đọc `Batches`, `Step table` và `Follow-up work` của `04-implementation.md`, cùng
   `git log --oneline BASE..HEAD`. Commit có trên nhánh mà bảng chưa ghi: ghi `done <commit>` vào dòng
   tương ứng trước. Commit `refactor` mà sau nó chưa có commit tính năng của cùng dòng thì chưa tính
   `done`: dòng đó giữ `todo`. Dòng `failed` thì hỏi người dùng làm lại hay dừng; dòng
   `failed cannot enter the test harness` hoặc `failed existing test needs a new expectation` thì xử lý theo bước 5 của
   `## Blocker decisions` của `blocker-decision.md`. Các dòng `todo` còn lại giao cho
   `fw-4-implement` mới theo step 5 of B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`), giữ lô đã ghi, mỗi lô một agent. Mọi dòng
   đã `done` thì chạy step 7 of B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`).
   Khôi phục `## Improvements` của `04-implementation.md` từ `git log --oneline BASE..HEAD`: commit có subject
   `refactor` mà chưa có dòng thì ghi `<#> <subject>`; commit trong
   `git log --oneline --grep='no improvement:' BASE..HEAD` mà chưa có dòng thì ghi
   `<#> no improvement: see body <hash>`; không đọc body hay diff.
5. At B5: Out file `01` tới `04` đều `done` và chưa có `05-verify.md` thì chạy B5. Đã có `05-verify.md`: đọc nó và
   `git log --oneline BASE..HEAD`.
   Các lần sửa đã ghi trong `05-verify.md` được tính vào giới hạn lần sửa của B5. Commit trên nhánh mà
   chưa file nào ghi thì ghi vào lần sửa tương ứng trước.
   Khôi phục `## Improvements` trong lần sửa của `05-verify.md` từ `git log --oneline <start>..<end>`, `<start>` là
   mốc của lần sửa đó (không phải `BASE`), `<end>` là mốc của lần sửa sau nếu đã có, không thì dải là `<start>..HEAD`:
   commit có subject `refactor` mà chưa có dòng trong lần sửa đó thì ghi
   `<#> <subject>`; commit trong `git log --oneline --grep='no improvement:' <start>..<end>` mà chưa có dòng
   trong lần sửa đó thì ghi `<#> no improvement: see body <hash>`; không đọc body hay diff.
   Lần sửa có mục `failed cannot enter the test harness`
   hoặc `failed existing test needs a new expectation` thì xử lý theo bước 5 của `## Blocker decisions` của
   `blocker-decision.md`
   (vẫn là lần sửa đó) trước, rồi:
   - Lần sửa bị ngắt (còn mục chưa `done` hay `failed`): các mục đó giao cho một `fw-4-implement` mới,
     vẫn là lần sửa đó, rồi chạy lại B5 bằng một `fw-5-verify` mới.
   - Lần sửa đã xong mà chưa chạy lại: chạy lại B5 bằng một `fw-5-verify` mới.
   - Lần chạy mới nhất trong `05-verify.md` có lệnh đỏ, mà `HEAD` của lần chạy đó bằng `HEAD` hiện tại
     và chưa có lần sửa: sửa theo `Fix loop` nếu chưa hết giới hạn, hết thì dừng và báo người dùng.
6. At B6: `05-verify.md` xong mà chưa có `06-review.md` thì chạy B6. Đã có `06-review.md`: đọc nó và
   `git log --oneline BASE..HEAD`. Commit sửa chưa ghi vào
   file đó: ghi `done <commit>` vào phát hiện tương ứng trước, để không sửa một phát hiện hai lần.
   Commit `refactor` mà sau nó chưa có commit sửa của cùng phát hiện thì chưa tính `done`.
   Sau đó không spawn agent nào để kiểm phát hiện. Phát hiện `not fixed: rejected` không bao giờ giao cho
   `fw-4-implement`;
   dòng đó mà chưa có trong `## Rejected findings` (bị ngắt giữa hai lần ghi ở step 3 of B6) thì chép sang theo
   khung ở step 3 of B6 (`${CLAUDE_SKILL_DIR}/b6-review.md`). Phát hiện `intent change` mà chưa có trạng thái thì
   xử lý theo bước 5 của `## Blocker decisions` của `blocker-decision.md`.
   Blocker hoặc Major ghi `failed` thì hỏi người dùng làm lại hay dừng, trừ lý do
   `failed cannot enter the test harness`: không hỏi câu đó mà theo bước 5 của `## Blocker decisions` của
   `blocker-decision.md`;
   Minor `failed` vào "Skipped Minors" của `Final report`, không hỏi. Phát hiện ghi
   `failed existing test needs a new expectation` ở mọi mức, kể cả Minor, thì xử lý theo bước 5 của
   `## Blocker decisions` của `blocker-decision.md`. Các phát hiện còn lại chưa ghi gì và không bị bác (bị ngắt giữa
   bước 2 và step 3 of B6, hoặc lúc agent đang sửa) thì xử lý như step 3 of B6: Minor có file ngoài
   `git diff --name-only BASE..HEAD` ghi `not fixed: outside the diff`, phần còn lại
   giao cho một `fw-4-implement` mới.
   Khôi phục `## Improvements` của `06-review.md` từ `git log --oneline <start>..HEAD`, `<start>` là hash trong dòng
   `Fix base: <hash>` của `06-review.md` (không phải `BASE`): commit có subject `refactor` mà chưa có dòng
   trong file đó thì ghi `<#> <subject>`; commit trong `git log --oneline --grep='no improvement:' <start>..HEAD`
   mà chưa có dòng trong file đó thì ghi `<#> no improvement: see body <hash>`; không đọc body hay diff. File
   không có dòng `Fix base: <hash>` (run cũ) thì không khôi phục `## Improvements`, không quay về `BASE`, và báo trong
   `Final report`.
   Sau các luật trên, đọc `06-review.md` theo thứ tự này, dừng ở dấu hiệu đầu tiên khớp (không spawn `fw-6-review`
   lần nữa):
   - Có `Fix base` và `HEAD` khác `Fix base` (có commit sửa, kể cả khi không có dòng `done` nào), chưa có lần chạy
     trong `## Verify after fixes`: một `fw-5-verify` mới như step 4 of B6 (`${CLAUDE_SKILL_DIR}/b6-review.md`).
   - Lần chạy mới nhất trong `## Verify after fixes` đỏ: `Fix loop` với file của bước là `06-review.md`; lần sửa đã ghi
     tính vào giới hạn, lần sửa bị ngắt hay đã xong chưa chạy lại xử lý như bước 5.
7. At B7: đọc `05-verify.md`, `06-review.md` và `07-evidence.md` (nếu có). Commit trên nhánh chưa file nào ghi
   thì ghi vào file của bước tương ứng trước.
   - Lần chạy B7 mới nhất có trạng thái B7 (`no UI`, `no evidence requested`, `video: <file>`,
     `screenshots only: <reason>` hoặc `unchecked: <reason>`) và có `HEAD` bằng `HEAD` hiện tại: sang `Final report`,
     không chạy
     lại. Ngoại lệ: trạng thái `no evidence requested` mà người dùng giờ yêu cầu video hay ảnh thì chạy lại B7 từ
     bước 2 (bước 2 ghi `UI evidence` vào `07-evidence.md`).

   Không rơi vào trường hợp nào ở trên thì chạy B7; step 1 of B7 verify lại khi cần
   (`${CLAUDE_SKILL_DIR}/b7-evidence.md`). Run cũ có
   `07-evidence.md` theo khung cũ (bảng trạng thái AC, không có trạng thái B7) thì chạy lại B7 theo luật mới.
8. Lần chạy B7 bị ngắt (thư mục trong `DIR/evidence/` mà chưa có `RUN_DIR` nào đã ghi trỏ tới):
   bỏ qua thư mục dở đó, không xoá, vì chỉ `RUN_DIR` của lần chạy mới được tính; rồi chạy lại B7
   bằng một `fw-7-evidence` mới.
