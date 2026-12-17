Đọc bởi B6 của `/feature-workflow` khi vào bước này.

## B6. Review và sửa

1. Spawn agent `fw-5-review` (trong plugin: `workflow:fw-5-review`). Chỉ truyền `REQUIREMENTS` (đường dẫn tuyệt
   đối tới `01-requirements.md`), `BASE`, `COMMENT_POLICY` (đường dẫn tuyệt đối), `COMMENT_CHECK`
   (`<Base directory của skill này>/../solution-brainstorm/comment-check.sh`), và `STANDARDS` (các đường dẫn
   trong `Chuẩn áp dụng`, hoặc `không có`). Không truyền `02-solution.md` hay `04-implementation.md`, không dùng
   `subagent_type: "fork"`: reviewer phải đánh giá code mà không biết ý định của người viết.
2. Ghi kết quả vào `06-review.md` ngay khi reviewer trả về, trước khi sửa, rồi kiểm
   phát hiện. Reviewer có ≥ 1 phát hiện thì spawn một `fw-5-review-check` mới (trong plugin:
   `workflow:fw-5-review-check`), không dùng `subagent_type: "fork"`; 0 phát hiện thì không spawn.
   Truyền `REQUIREMENTS`, `BASE`, `COMMENT_POLICY`, `STANDARDS` như bước 1, và `FINDINGS` là bảng phát
   hiện của review (cột `#`, `Mức`, `file:line`, `Vấn đề`; bỏ gợi ý sửa). Không truyền `02-solution.md` hay
   `04-implementation.md`. Rút gọn theo `Quy mô`: `story-size.md`.
   Ghi verdict, `Loại sửa` (`sửa rõ`, `đổi ý định` hoặc `-`) và bằng chứng của mỗi phát hiện vào mục `## Verdict`
   của `06-review.md` theo khung ở **Ra**, ngay khi agent trả về, trước khi sửa. Phát hiện `xác nhận` không có
   `Loại sửa` là `sửa rõ`; Minor không qua checker (rút gọn `nhỏ`) coi là `sửa rõ`. Đếm verdict từ bảng, không từ
   dòng tổng.
   Verdict `xác nhận` hay `bác` mà bằng chứng không có file:line, đường gọi hay `input → output` thì hạ thành
   `chưa rõ`. Phát hiện không có dòng verdict là `chưa rõ`. Agent trả `lỗi`: chạy lại một lần bằng agent
   mới; vẫn lỗi thì mọi phát hiện chưa có verdict là `chưa rõ`, ghi lý do vào file. Sau bước này mỗi phát
   hiện có đúng một dòng trong `## Verdict`, kể cả dòng hạ thành `chưa rõ`.
   Phát hiện `bác` chép vào mục `## Phát hiện bị bác` của
   `06-review.md` theo khung `| # | Mức | file:line | Vấn đề | Bằng chứng bác |`.
3. Chỉ phát hiện `sửa rõ` hoặc `chưa rõ` vào `STEP`; phát hiện `bác` không bao giờ giao cho
   `fw-4-implement`. Phát hiện `đổi ý định` không vào `STEP`: xử lý theo `## Quyết định khi bị chặn` của
   `blocker-decision.md` với `SUBJECT` `ý định`, luôn hỏi người dùng, không tự quyết. Người dùng chọn một
   phương án thì phát hiện đó giao lại cho `fw-4-implement` như một phát hiện `sửa rõ` của cùng lần sửa
   (cùng `Mốc sửa`, cùng agent nếu chưa spawn), ghi trạng thái `đổi ý định: <phương án> (người dùng chọn)`;
   không chọn thì ghi `không sửa: người dùng không chọn`, tính là Blocker hoặc Major còn lại ở `Báo cáo cuối`.
   Spawn đúng một `fw-4-implement` mới cho mọi Blocker, Major và mọi Minor có file nằm trong
   `git diff --name-only BASE..HEAD` (file story đã chạm), chỉ khi danh sách đó
   không rỗng (rỗng thì không spawn), truyền như bước 5 của B4 với `STEP` là danh sách các phát hiện đó
   (mỗi mục kèm số `#` reviewer đặt, file:line, vấn đề, gợi ý sửa), dòng đầu `LOẠI: phát hiện`
   (`${CLAUDE_SKILL_DIR}/b4-code.md`); không đánh số lại.
   Trong các phát hiện không bị bác, Minor có file ngoài
   danh sách đó ghi `không sửa: ngoài diff` vào mục `## Minor` của `06-review.md`.
   Trước khi spawn, ghi `HEAD` lúc đó vào `06-review.md` thành một dòng `Mốc sửa: <hash>`.
   Agent sửa mỗi phát hiện bằng một commit mới, kèm test khi phát hiện thêm hành vi, không chạy test. Agent
   trả về thì ghi ngay vào `06-review.md` từng phát hiện theo đúng dòng agent trả:
   `<#> xong <hash>` ghi `xong <commit>`, `<#> hỏng <lý do>` ghi `hỏng <lý do>`, chép nguyên như bước 6
   của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`). Chép khối `Cải thiện` của agent vào mục `## Cải thiện` của
   `06-review.md`. Chép nguyên từng dòng `Việc phát sinh` của agent (giữ tag `[lỗi thời]`) vào mục
   `## Việc phát sinh` của `06-review.md`. Blocker hoặc Major
   `hỏng`: dừng và hỏi người dùng làm lại hay dừng, trừ lý do `hỏng không đưa được vào harness` hay
   `hỏng test có sẵn cần đổi kỳ vọng`: không hỏi câu đó mà xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md`.
   Minor `hỏng` chỉ ghi, không dừng. Riêng dòng `hỏng test có sẵn cần đổi kỳ vọng: <test>`: xử lý theo
   `## Quyết định khi bị chặn` của `blocker-decision.md`, ở mọi mức kể cả Minor. Agent trả `lỗi` mà
   không có dòng nào cho các phát hiện: dừng và báo người dùng như bước 6 của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`).
   Bước này không chạy B5 hay B7, và
   không thêm dòng vào `Bảng bước` của `04-implementation.md` đã xong.
4. Có commit sửa (`HEAD` khác `Mốc sửa`, kể cả khi agent ở bước 3 không trả dòng `xong` nào,
   ví dụ commit `refactor` rồi `hỏng`): giao kiểm diff cho một
   `fw-5-review-check` mới với
   `LOẠI: diff-check`, `BASE` là `Mốc sửa`, `STORY_BASE` (`BASE` của `04-implementation.md`), `REQUIREMENTS`,
   `COMMENT_POLICY`, `STANDARDS` và `ITEMS` (các phát hiện đã sửa, kèm dòng test agent trả). Agent kiểm diff
   của các commit sửa (không test hay assertion nào bị xoá, skip hay nới lỏng, trừ ngoại lệ ở
   `## Đường cũ bị thay` của `legacy-refactoring`, kể cả luật thay đổi tự quyết ở bước 7 của B4
   (`${CLAUDE_SKILL_DIR}/b4-code.md`)). Ghi kết quả vào `06-review.md` thành một dòng `Kiểm diff: ổn` hoặc
   `Kiểm diff: <vấn đề>`. Diff có vấn đề: dừng, báo người dùng, không verify, không báo xong.
   Diff ổn: spawn một `fw-6-verify` mới như bước 1 của B5 (`${CLAUDE_SKILL_DIR}/b5-verify.md`) và ghi lần chạy
   vào mục `## Verify sau sửa` của `06-review.md` như bước 2 của B5. Có lệnh đỏ: sửa theo `Vòng sửa` với file của
   bước là `06-review.md`, dòng đầu `LOẠI: verify`; các lần sửa và lần chạy lại ghi tiếp vào `## Verify sau sửa`.
   Không spawn `fw-5-review` lần nữa: commit sửa chỉ qua kiểm diff và verify, không review lại.

**Ra:** khung của `06-review.md`:

   ```markdown
   Mốc sửa: <hash HEAD trước khi spawn fw-4-implement>
   Kiểm diff: <ổn hoặc vấn đề>

   ## Verdict

   | # | Verdict | Loại sửa | Bằng chứng |
   |---|---|---|---|
   | <# của reviewer> | <xác nhận, chưa rõ hoặc bác> | <sửa rõ, đổi ý định hoặc -> | <file:line, đường gọi hoặc input → output> |

   ## Minor

   | # | file:line | Vấn đề | Trạng thái |
   |---|---|---|---|
   | <# của reviewer> | <file:line> | <vấn đề> | xong <commit> |

   ## Verify sau sửa

   <các lần chạy của `fw-6-verify` và các lần sửa của `Vòng sửa`>
   ```

Trạng thái Minor: `xong <commit>`, `hỏng <lý do>`, `không sửa: <lý do>`.

`06-review.md` còn có `## Phát hiện bị bác`, `## Cải thiện` và `## Việc phát sinh` như các mục ở bước 2-3. Dòng
`Mốc sửa` và `Kiểm diff` chỉ có khi có commit sửa. `Trạng thái: xong` khi không có commit sửa (`HEAD` bằng
`Mốc sửa`, hoặc không có `Mốc sửa`), hoặc lần chạy mới nhất trong `## Verify sau sửa` không có lệnh đỏ.
