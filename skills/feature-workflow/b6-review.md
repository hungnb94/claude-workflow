Đọc bởi B6 của `/feature-workflow` khi vào bước này.

## B6. Review và sửa

1. Spawn agent `fw-6-review` (trong plugin: `workflow:fw-6-review`). Chỉ truyền `REQUIREMENTS` (đường dẫn tuyệt
   đối tới `01-requirements.md`), `BASE`, `COMMENT_POLICY` (đường dẫn tuyệt đối), `COMMENT_CHECK`
   (`<Base directory của skill này>/../solution-brainstorm/comment-check.sh`), và `STANDARDS` (các đường dẫn
   trong `Chuẩn áp dụng`, hoặc `không có`). Không truyền `02-solution.md` hay `04-implementation.md`,
   không dùng `subagent_type: "fork"`: reviewer phải đánh giá code mà không biết ý định của người viết.
2. Ghi mọi phát hiện của reviewer vào mục `## Phát hiện` của `06-review.md` theo khung ở **Ra**
   ngay khi reviewer trả về, trước khi sửa, giữ nguyên số `#`, `Bằng chứng` và `Loại sửa` reviewer ghi. Không có
   bước kiểm phát hiện: không spawn agent nào để bác phát hiện. Ô `Bằng chứng` không có file:line, hoặc không có
   input, kịch bản hay đường gọi làm sai, thì ghi `thiếu bằng chứng` (giữ phần reviewer đã ghi); phát hiện đó
   vẫn vào danh sách sửa. Ô `Loại sửa` trống thì là `sửa rõ`. Có Blocker thì nâng `Quy mô` theo `story-size.md`.
3. Phát hiện `đổi ý định` không vào `STEP`: xử lý theo `## Quyết định khi bị chặn` của
   `blocker-decision.md` với `SUBJECT` `intent`, luôn hỏi người dùng, không tự quyết. Người dùng chọn một
   phương án thì phát hiện đó giao lại cho `fw-4-implement` như một phát hiện `sửa rõ` của cùng lần sửa
   (cùng `Mốc sửa`, cùng agent nếu chưa spawn), ghi trạng thái `đổi ý định: <phương án> (người dùng chọn)`;
   không chọn thì ghi `không sửa: người dùng không chọn`, tính là Blocker hoặc Major còn lại ở `Báo cáo cuối`.
   Spawn đúng một `fw-4-implement` mới cho mọi Blocker, Major và mọi Minor có file nằm trong
   `git diff --name-only BASE..HEAD` (file story đã chạm), chỉ khi danh sách đó
   không rỗng (rỗng thì không spawn), truyền như bước 5 của B4 với `STEP` là danh sách các phát hiện đó
   (mỗi mục kèm số `#` reviewer đặt, file:line, vấn đề, bằng chứng, gợi ý sửa), dòng đầu `KIND: findings`
   (`${CLAUDE_SKILL_DIR}/b4-code.md`); không đánh số lại.
   Minor có file ngoài danh sách đó ghi `không sửa: ngoài diff` vào cột `Status` của `## Phát hiện`.
   Trước khi spawn, ghi `HEAD` lúc đó vào `06-review.md` thành một dòng `Mốc sửa: <hash>`.
   Agent sửa mỗi phát hiện bằng một commit mới, kèm test khi phát hiện thêm hành vi, không chạy test. Agent
   trả về thì ghi ngay vào `06-review.md` (cột `Status` của `## Phát hiện`) từng phát hiện theo đúng dòng agent trả:
   `<#> done <hash>` ghi `done <commit>`, `<#> failed <reason>` ghi `failed <reason>`, chép nguyên như bước 6
   của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`). `<#> not fixed <reason>; evidence: <file:line>` (agent thấy
   phát hiện sai): ghi `không sửa: bị bác` vào `Status`, chép phát hiện vào mục `## Phát hiện bị bác` theo
   khung `| # | Mức | file:line | Vấn đề | Bằng chứng bác |` (lý do và bằng chứng agent trả), và chạy tiếp,
   không hỏi người dùng; phát hiện bị bác không tính là Blocker hay Major còn lại.
   Chép khối `Cải thiện` của agent vào mục `## Cải thiện` của
   `06-review.md`. Chép nguyên từng dòng `Việc phát sinh` của agent (giữ tag `[lỗi thời]`) vào mục
   `## Việc phát sinh` của `06-review.md`. Blocker hoặc Major
   `failed`: dừng và hỏi người dùng làm lại hay dừng, trừ lý do `failed cannot enter the test harness` hay
   `failed existing test needs a new expectation`: không hỏi câu đó mà xử lý theo `## Quyết định khi bị chặn` của
   `blocker-decision.md`.
   Minor `failed` chỉ ghi, không dừng. Riêng dòng `failed existing test needs a new expectation: <test>`: xử lý theo
   `## Quyết định khi bị chặn` của `blocker-decision.md`, ở mọi mức kể cả Minor. Agent trả `error` mà
   không có dòng nào cho các phát hiện: dừng và báo người dùng như bước 6 của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`).
   Bước này không chạy B5 hay B7, và
   không thêm dòng vào `Bảng bước` của `04-implementation.md` đã xong.
4. Có commit sửa (`HEAD` khác `Mốc sửa`, kể cả khi agent ở bước 3 không trả dòng `done` nào,
   ví dụ commit `refactor` rồi `failed`): spawn ngay một `fw-5-verify` mới như bước 1 của B5
   (`${CLAUDE_SKILL_DIR}/b5-verify.md`), không kiểm diff trước, và ghi lần chạy vào mục `## Verify sau sửa` của
   `06-review.md` như bước 2 của B5. Có lệnh đỏ: sửa theo `Vòng sửa` với file của
   bước là `06-review.md`, dòng đầu `KIND: verify`; các lần sửa và lần chạy lại ghi tiếp vào `## Verify sau sửa`.
   Không spawn `fw-6-review` lần nữa: commit sửa chỉ qua verify, không review lại; `Báo cáo cuối` liệt kê dải
   `Mốc sửa..HEAD` ở dòng `chưa review`.

**Ra:** khung của `06-review.md`:

   ```markdown
   Mốc sửa: <hash HEAD trước khi spawn fw-4-implement>

   ## Phát hiện

   | # | Mức | file:line | Vấn đề | Bằng chứng | Loại sửa | Status |
   |---|---|---|---|---|---|---|
   | <# của reviewer> | <Blocker, Major hoặc Minor> | <file:line> | <vấn đề> | <input → output, đường gọi, hoặc thiếu bằng chứng> | <sửa rõ hoặc đổi ý định> | xong <commit> |

   ## Verify sau sửa

   <các lần chạy của `fw-5-verify` và các lần sửa của `Vòng sửa`>
   ```

Status: trống (chưa sửa), `done <commit>`, `failed <reason>`, `không sửa: <lý do>` (kể cả `không sửa: bị bác`,
`không sửa: ngoài diff`), `đổi ý định: <phương án> (người dùng chọn)`.

`06-review.md` còn có `## Phát hiện bị bác`, `## Cải thiện` và `## Việc phát sinh` như các mục ở bước 2-3. Dòng
`Mốc sửa` chỉ có khi có commit sửa. `Status: done` khi không có commit sửa (`HEAD` bằng
`Mốc sửa`, hoặc không có `Mốc sửa`), hoặc lần chạy mới nhất trong `## Verify sau sửa` không có lệnh đỏ.
