Đọc bởi B5 của `/feature-workflow` khi vào bước này.

## B5. Review và sửa

1. Spawn agent `fw-5-review` (trong plugin: `workflow:fw-5-review`). Chỉ truyền `REQUIREMENTS` (đường dẫn tuyệt
   đối tới `01-requirements.md`), `BASE`, `COMMENT_POLICY` (đường dẫn tuyệt đối), `COMMENT_CHECK`
   (`<Base directory của skill này>/../solution-brainstorm/comment-check.sh`), và `STANDARDS` (các đường dẫn
   trong `Chuẩn áp dụng`, hoặc `không có`). Không truyền `02-solution.md` hay `04-implementation.md`, không dùng
   `subagent_type: "fork"`: reviewer phải đánh giá code mà không biết ý định của người viết.
2. Ghi kết quả vào `05-review-<n>.md` (n là số vòng) ngay khi reviewer trả về, trước khi sửa, rồi kiểm
   phát hiện. Reviewer có ≥ 1 phát hiện thì spawn một `fw-5-review-check` mới (trong plugin:
   `workflow:fw-5-review-check`), không dùng `subagent_type: "fork"`; 0 phát hiện thì không spawn.
   Truyền `REQUIREMENTS`, `BASE`, `COMMENT_POLICY`, `STANDARDS` như bước 1, và `FINDINGS` là bảng phát
   hiện của vòng (cột `#`, `Mức`, `file:line`, `Vấn đề`; bỏ gợi ý sửa). Không truyền `02-solution.md` hay
   `04-implementation.md`. Rút gọn theo `Quy mô`: `story-size.md`.
   Ghi verdict, `Loại sửa` (`sửa rõ`, `đổi ý định` hoặc `-`) và bằng chứng của mỗi phát hiện vào mục `## Verdict`
   của `05-review-<n>.md` theo khung ở **Ra**, ngay khi agent trả về, trước khi sửa. Phát hiện `xác nhận` không có
   `Loại sửa` là `sửa rõ`; Minor không qua checker (rút gọn `nhỏ`) coi là `sửa rõ`. Đếm verdict từ bảng, không từ
   dòng tổng.
   Verdict `xác nhận` hay `bác` mà bằng chứng không có file:line, đường gọi hay `input → output` thì hạ thành
   `chưa rõ`. Phát hiện không có dòng verdict là `chưa rõ`. Agent trả `lỗi`: chạy lại một lần bằng agent
   mới; vẫn lỗi thì mọi phát hiện chưa có verdict là `chưa rõ`, ghi lý do vào file. Sau bước này mỗi phát
   hiện có đúng một dòng trong `## Verdict`, kể cả dòng hạ thành `chưa rõ`.
   Phát hiện `bác` chép vào mục `## Phát hiện bị bác` của
   `05-review-<n>.md` theo khung `| # | Mức | file:line | Vấn đề | Bằng chứng bác |`.
3. Chỉ phát hiện `sửa rõ` hoặc `chưa rõ` vào `STEP`; phát hiện `bác` không bao giờ giao cho
   `fw-4-implement`. Phát hiện `đổi ý định` không vào `STEP`: xử lý theo `## Quyết định khi bị chặn` của
   `blocker-decision.md` với `SUBJECT` `ý định`, luôn hỏi người dùng, không tự quyết. Người dùng chọn một
   phương án thì phát hiện đó giao lại cho `fw-4-implement` như một phát hiện `sửa rõ` của cùng lần sửa
   (cùng `Mốc sửa`, cùng agent nếu chưa spawn), ghi trạng thái `đổi ý định: <phương án> (người dùng chọn)`;
   không chọn thì ghi `không sửa: người dùng không chọn`, tính là Blocker hoặc Major còn lại ở `Báo cáo cuối`.
   Mỗi vòng spawn đúng một `fw-4-implement` mới cho mọi Blocker, Major của vòng đó và mọi Minor của vòng
   đó có file nằm trong `git diff --name-only BASE..HEAD` (file story đã chạm), chỉ khi danh sách đó
   không rỗng (rỗng thì không spawn), truyền như bước 5 của B4 với `STEP` là danh sách các phát hiện đó
   (mỗi mục kèm số `#` reviewer đặt, file:line, vấn đề, gợi ý sửa), dòng đầu `LOẠI: phát hiện`
   (`${CLAUDE_SKILL_DIR}/b4-code.md`); không đánh số lại.
   Trong các phát hiện không bị bác, Minor có file ngoài
   danh sách đó ghi `không sửa: ngoài diff` vào mục `## Minor` của `05-review-<n>.md`.
   Trước khi spawn, ghi `HEAD` lúc đó vào `05-review-<n>.md` thành một dòng `Mốc sửa vòng <n>: <hash>`.
   Agent sửa mỗi phát hiện bằng một commit mới, test của phát hiện xanh. Agent trả về thì
   ghi ngay vào `05-review-<n>.md` từng phát hiện theo đúng dòng agent trả:
   `<#> xong <hash>` ghi `xong <commit>`, `<#> hỏng <lý do>` ghi `hỏng <lý do>`, chép nguyên như bước 6
   của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`). Chép khối `Cải thiện` của agent vào mục `## Cải thiện` của
   `05-review-<n>.md`. Chép nguyên từng dòng `Việc phát sinh` của agent (giữ tag `[lỗi thời]`) vào mục
   `## Việc phát sinh` của `05-review-<n>.md`. Blocker hoặc Major
   `hỏng`: dừng và hỏi người dùng làm lại hay dừng, trừ lý do `hỏng không đưa được vào harness` hay
   `hỏng test có sẵn cần đổi kỳ vọng`: không hỏi câu đó mà xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md`.
   Minor `hỏng` chỉ ghi, không dừng. Riêng dòng `hỏng test có sẵn cần đổi kỳ vọng: <test>`: xử lý theo
   `## Quyết định khi bị chặn` của `blocker-decision.md`, ở mọi mức kể cả Minor. Agent trả `lỗi` mà
   không có dòng nào cho các phát hiện: dừng và báo người dùng như bước 6 của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`). Sửa
   xong thì kiểm diff
   của các commit sửa (không test hay assertion nào bị xoá, skip hay nới lỏng, trừ ngoại lệ ở `## Đường cũ bị thay`
   của `legacy-refactoring`, kể cả luật thay đổi tự quyết
   ở bước 7 của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`)); diff có vấn đề thì ghi
   vào `05-review-<n>.md` và nêu trong báo cáo cuối. Vòng này không chạy B6 hay B7, và
   không thêm dòng vào `Bảng bước` của `04-implementation.md` đã xong.
4. Chạy vòng 2 chỉ khi vòng 1 có Blocker hoặc Major không bị bác. Không có vòng 3: còn Blocker hoặc Major
   sau vòng 2 (trừ phát hiện bị bác) thì báo người dùng. Rút gọn theo `Quy mô`: `story-size.md`.

**Ra:** khung của `05-review-<n>.md`:

   ```markdown
   Mốc sửa vòng <n>: <hash HEAD trước khi spawn fw-4-implement>

   ## Verdict

   | # | Verdict | Loại sửa | Bằng chứng |
   |---|---|---|---|
   | <# của reviewer> | <xác nhận, chưa rõ hoặc bác> | <sửa rõ, đổi ý định hoặc -> | <file:line, đường gọi hoặc input → output> |

   ## Minor

   | # | file:line | Vấn đề | Trạng thái |
   |---|---|---|---|
   | <# của reviewer> | <file:line> | <vấn đề> | xong <commit> |
   ```

Trạng thái Minor: `xong <commit>`, `hỏng <lý do>`, `không sửa: <lý do>`.
