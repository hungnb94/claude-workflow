Đọc bởi B4 của `/feature-workflow` khi vào bước này.

## B4. Code

1. Đọc `03-plan.md`. Thiếu dòng `Status: done`: quay lại B3, không code. B4 không tự chọn phương án và không
   dựng `Step table`.
2. `Step table`, `Batches` và `Follow-up work` lấy từ `03-plan.md`. Kế hoạch sai với code thật thì dừng và
   báo người dùng, không tự sửa bảng.
3. `DESIGN` = `03-plan.md` kèm heading `## Design`.
4. Đang ở nhánh mặc định hoặc detached HEAD thì `git switch -c feature/<SLUG>`. Boot thiết bị chạy nền ngay lúc này
   khi [`b4-device-boot.md`](b4-device-boot.md) (cùng thư mục, `${CLAUDE_SKILL_DIR}/b4-device-boot.md`) cho phép.
   Trước commit đầu tiên, ghi ngay vào `04-implementation.md` (chưa có dòng trạng thái): phương án, nhánh,
   `BASE` = `git rev-parse HEAD`, rồi chép nguyên `Batches`, `Step table` và `Follow-up work` từ `03-plan.md`.
   Làm lại B4 mà `04-implementation.md` đã có `BASE` thì giữ `BASE` cũ, không ghi đè, để review vẫn thấy các commit
   đã có.
5. Lần lượt với từng lô còn dòng `todo`, spawn một agent `fw-4-implement` mới (trong plugin:
   `workflow:fw-4-implement`). Mỗi lô một agent. Lô sau chỉ bắt đầu khi lô trước trả về; không chạy hai
   agent cùng lúc, không dùng `subagent_type: "fork"`: agent code trong context mới, chỉ biết những gì
   được truyền. Truyền:
   - `STEP`: các dòng `todo` của lô, mỗi dòng giữ số `#`, mục tiêu và file dự kiến; dòng đầu
     `KIND: step table`.
   - `REQUIREMENTS`: đường dẫn tuyệt đối tới `01-requirements.md`.
   - `DESIGN`: đường dẫn tuyệt đối tới `03-plan.md` kèm heading `## Design`.
   - `STANDARDS`: các đường dẫn trong `Applied standards`, hoặc `none`.
   - `COMMENT_POLICY`: `<Base directory của skill này>/../solution-brainstorm/comment-policy.md`.
   - `COMMIT_STYLE`: `<Base directory của skill này>/../atomic-commit/SKILL.md`.
   - `LEGACY_RULES`: `<Base directory của skill này>/../legacy-refactoring/SKILL.md`.
   - `STORY_BASE`: `BASE` trong `04-implementation.md`.

   Agent làm lần lượt từng dòng: viết test của dòng trước rồi code nếu repo có test, không chạy test,
   build hay lint nào (test đã viết chạy lần đầu ở B5), tự commit dòng đó (chỉ `git add -- <file>`, không
   `--no-verify`), rồi sang dòng sau. Commit có thể chứa test đỏ cho tới khi B5 và `Vòng sửa` sửa.
6. Agent trả về thì ghi ngay từng dòng trong `Step table` theo đúng dòng agent trả: `<#> done <hash>` ghi
   `done <commit>`, `<#> failed <reason>` ghi `failed <reason>`, `<#> todo` giữ `todo`. `<commit>` chép
   nguyên `<hash>`, kể cả dạng `<refactor-hash>+<hash>` của mục có commit `refactor` riêng; `<lý do>`
   chép nguyên, kể cả `(kept refactor <refactor-hash>)`. Chép nguyên từng dòng trong
   `Follow-up work` của nó (giữ tag `[outdated]`) vào mục cùng tên của `04-implementation.md`; không làm luôn
   việc ngoài phạm vi.
   Chép các dòng test của mục (`<#> | <test file>` hoặc `<#> | no item test: <reason>`) vào mục
   `## Item tests` của `04-implementation.md`.
   Chép khối `Improvements` của nó (`<#> <kind>: <description>` hoặc `<#> no improvement: <reason>`) vào mục
   `## Improvements` của `04-implementation.md`.
   Có dòng `failed` hoặc agent trả `error`: dừng, không chạy lô sau, báo người dùng lỗi và những gì đã thử.
   Riêng dòng `failed existing test needs a new expectation: <test>` và dòng
   `failed cannot enter the test harness: <file or area>`:
   xử lý theo `## Quyết định khi bị chặn` của `blocker-decision.md` trước khi hỏi người dùng.
   Người dùng chọn sửa tại chỗ tối thiểu cho vùng đó thì ghi dòng `In-place fix agreed: <file or area>` vào
   `Decisions` của `01-requirements.md`, rồi giao lại như bước 3 của `## Quyết định khi bị chặn` của
   `blocker-decision.md`; không chọn thì dừng.
7. Mọi dòng đã `done`: ghi `Status: done`. B4 không kiểm diff và không spawn agent kiểm nào: test bị xoá,
   skip hay nới lỏng và file nằm ngoài yêu cầu do `fw-6-review` bắt ở B6, vì nó review cả `BASE..HEAD`. B4 không chạy
   B5 hay B7: B5 chạy một lần sau B4. Không tự sửa code trong session chính. Test đã được viết nhưng chưa chạy
   lần nào: agent code không chạy test, build hay lint; chúng chạy lần đầu ở B5.
