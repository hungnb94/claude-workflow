Đọc bởi B4 của `/feature-workflow` khi vào bước này.

## B4. Code

1. Đọc `03-plan.md`. Thiếu dòng `Trạng thái: xong`, hoặc còn Blocker hay Major mở trong
   `## Review kế hoạch`: quay lại B3, không code. B4 không tự chọn phương án và không dựng `Bảng bước`.
2. `Bảng bước`, `Số lô` và `Việc phát sinh` lấy từ `03-plan.md`. Kế hoạch sai với code thật thì dừng và
   báo người dùng, không tự sửa bảng.
3. `DESIGN` = `03-plan.md` kèm heading `## Thiết kế`.
4. Đang ở nhánh mặc định hoặc detached HEAD thì `git switch -c feature/<SLUG>`. Boot thiết bị chạy nền ngay lúc này
   khi [`b4-device-boot.md`](b4-device-boot.md) (cùng thư mục, `${CLAUDE_SKILL_DIR}/b4-device-boot.md`) cho phép.
   Trước commit đầu tiên, ghi ngay vào `04-implementation.md` (chưa có dòng trạng thái): phương án, nhánh,
   `BASE` = `git rev-parse HEAD`, rồi chép nguyên `Số lô`, `Bảng bước` và `Việc phát sinh` từ `03-plan.md`.
   Làm lại B4 mà `04-implementation.md` đã có `BASE` thì giữ `BASE` cũ, không ghi đè, để review vẫn thấy các commit
   đã có.
5. Lần lượt với từng lô còn dòng `chưa`, spawn một agent `fw-4-implement` mới (trong plugin:
   `workflow:fw-4-implement`). Mỗi lô một agent. Lô sau chỉ bắt đầu khi lô trước trả về; không chạy hai
   agent cùng lúc, không dùng `subagent_type: "fork"`: agent code trong context mới, chỉ biết những gì
   được truyền. Truyền:
   - `STEP`: các dòng `chưa` của lô, mỗi dòng giữ số `#`, mục tiêu và file dự kiến; dòng đầu
     `LOẠI: bảng bước`.
   - `REQUIREMENTS`: đường dẫn tuyệt đối tới `01-requirements.md`.
   - `DESIGN`: đường dẫn tuyệt đối tới `03-plan.md` kèm heading `## Thiết kế`.
   - `STANDARDS`: các đường dẫn trong `Chuẩn áp dụng`, hoặc `không có`.
   - `COMMENT_POLICY`: `<Base directory của skill này>/../solution-brainstorm/comment-policy.md`.
   - `COMMIT_STYLE`: `<Base directory của skill này>/../atomic-commit/SKILL.md`.
   - `LEGACY_RULES`: `<Base directory của skill này>/../legacy-refactoring/SKILL.md`.
   - `STORY_BASE`: `BASE` trong `04-implementation.md`.

   Agent làm lần lượt từng dòng: viết test của dòng trước rồi code nếu repo có test, không chạy test,
   build hay lint nào (test đã viết chạy lần đầu ở B5), tự commit dòng đó (chỉ `git add -- <file>`, không
   `--no-verify`), rồi sang dòng sau. Commit có thể chứa test đỏ cho tới khi B5 và `Vòng sửa` sửa.
6. Agent trả về thì ghi ngay từng dòng trong `Bảng bước` theo đúng dòng agent trả: `<#> xong <hash>` ghi
   `xong <commit>`, `<#> hỏng <lý do>` ghi `hỏng <lý do>`, `<#> chưa` giữ `chưa`. `<commit>` chép
   nguyên `<hash>`, kể cả dạng `<refactor-hash>+<hash>` của mục có commit `refactor` riêng; `<lý do>`
   chép nguyên, kể cả `(giữ refactor <refactor-hash>)`. Chép nguyên từng dòng trong
   `Việc phát sinh` của nó (giữ tag `[lỗi thời]`) vào mục cùng tên của `04-implementation.md`; không làm luôn
   việc ngoài phạm vi.
   Chép các dòng test của mục (`<#> | <file test>` hoặc `<#> | không có test của mục: <lý do>`) vào mục
   `## Test của mục` của `04-implementation.md`.
   Chép khối `Cải thiện` của nó (`<#> <loại>: <mô tả>` hoặc `<#> không có cải thiện: <lý do>`) vào mục
   `## Cải thiện` của `04-implementation.md`.
   Có dòng `hỏng` hoặc agent trả `lỗi`: dừng, không chạy lô sau, báo người dùng lỗi và những gì đã thử.
   Riêng dòng `hỏng test có sẵn cần đổi kỳ vọng: <test>` và dòng `hỏng không đưa được vào harness: <vùng>`:
   xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md` trước khi hỏi người dùng.
   Người dùng chọn sửa tại chỗ tối thiểu cho vùng đó thì ghi dòng `Sửa tại chỗ được đồng ý: <vùng>` vào
   `Các quyết định` của `01-requirements.md`, rồi giao lại như bước 3 của `## Quyết định khi bị chặn` của
   `blocker-decision.md`; không chọn thì dừng.
7. Mọi dòng đã `xong`: đọc `git log --oneline BASE..HEAD`, rồi giao kiểm diff cho một `fw-5-review-check`
   mới (trong plugin: `workflow:fw-5-review-check`) với `LOẠI: diff-check`, `BASE`, `REQUIREMENTS`,
   `COMMENT_POLICY`, `STANDARDS`, `STORY_BASE` (cùng `BASE`) và `ITEMS` (các dòng của `Bảng bước`, mỗi dòng kèm
   dòng của nó trong `## Test của mục`). Agent chạy `git diff BASE..HEAD`, kiểm mỗi dòng có hành vi mới có test
   trong commit của nó, kiểm không test hay assertion nào bị xoá, skip hay nới lỏng (trừ ngoại lệ ở
   `## Đường cũ bị thay` của `legacy-refactoring`) và không file nào nằm ngoài yêu cầu; session
   chính không đọc diff. Thay đổi theo một dòng
   `Tự quyết qua brainstorm` chỉ thu hẹp chỗ một lệnh cấm áp dụng thì không tính là nới lỏng khi trường
   hợp được guard vẫn bị bắt. B4 không chạy
   B5 hay B7: B5 chạy một lần sau B4. Diff có vấn đề: thêm dòng vào
   `Bảng bước`, ghi vào một lô mới (số lô kế tiếp) và cập nhật `Số lô`; lô sửa này không theo luật
   kích thước lô của `plan-review.md`. Ghi lô đó trong `Số lô` là lô sửa diff kèm lần sửa (ví dụ `lô 2: sửa diff lần 1`).
   Sửa bằng một `fw-4-implement` mới, truyền như bước 5 với `STEP` là các dòng mới, rồi làm lại bước
   này; sau 2 lần vẫn chưa ổn (đếm các lô sửa diff trong `Số lô`) thì dừng và báo người dùng.
   Commit trộn nhiều thay đổi thì không sửa được vì không viết lại commit: ghi vào `Việc phát sinh` và
   nói trong báo cáo cuối. Không tự
   sửa code trong session chính. Ghi `Trạng thái: xong` khi mọi dòng `xong` và diff-check trả `ổn`. Test
   đã được viết nhưng chưa chạy lần nào: agent code không chạy test, build hay lint; chúng chạy lần đầu ở B5.
