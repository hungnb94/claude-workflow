# Story size

Đọc bởi `/feature-workflow` từ B1 (chọn quy mô) và ở mỗi bước có dòng trong `## Reductions`. Luật chọn quy
mô và các rút gọn chỉ nằm ở đây; thêm một rút gọn mới là thêm một dòng vào `## Reductions`, không sửa luật
trong `SKILL.md`.

## Pick the size

B1 ghi `Story size: <small|medium|large> - <reason>` vào bản tóm tắt và `01-requirements.md`; người dùng xác nhận
cùng bản tóm tắt.

Ngay dưới dòng đó, B1 ghi dòng `Planned steps: B1-B7; reductions: <tên các việc trong ## Reductions có cột Story size
khớp quy mô đã chọn, hoặc không>; B7: <capture UI evidence | no evidence requested | no UI>` để người dùng
thấy trước việc nào bị cắt bớt (`UI: none` thì `no UI`; còn lại `UI evidence: none` thì
`no evidence requested`). Rút gọn của `every size` tuỳ lúc chạy nên không liệt kê. Story loại `code` không bao giờ có
dòng `Planned steps` thiếu B4, B5 hay B6 (`## Never skipped`).

| Story size | When |
|---|---|
| `small` | Chạm tối đa 3 file, không đổi public API hay data (schema, format lưu, migration), rủi ro thấp: sai thì dễ thấy và dễ revert |
| `medium` | Không phải `small` hay `large` |
| `large` | Chạm nhiều module, đổi public API hay data, hoặc rủi ro cao (bảo mật, tiền, mất dữ liệu) |

Xét theo số file dự kiến chạm, có đổi public API hay data không, và rủi ro; một tiêu chí rơi vào mức cao
hơn thì lấy mức cao hơn. Mặc định khi không rõ quy mô: `medium` (giữ hành vi đầy đủ).

Một Blocker từ review (B6) nâng story lên `medium` cho phần còn lại của run: ghi `Story size: medium - raised
by Blocker <file:line>` vào Out file của bước đó và không dùng các rút gọn chỉ dành cho `small` nữa. Một
Blocker nâng story lên `medium`, không hạ quy mô `large`.

## Reductions

Mỗi dòng là một rút gọn; cột `Story size` ghi quy mô được dùng nó. Thêm một rút gọn mới là thêm một dòng.

| Step or work | Story size | Reduction | Reason after `skipped:` |
|---|---|---|---|
| B2 solution | `small` | Chạy profile `small` của `### Profiles` trong `solution-brainstorm` (chỉ lens `conventions`, không web, survey chỉ file yêu cầu), truyền qua dòng `SIZE:` ở args. B2 ở mọi quy mô đã chạy mode `inline` (0 subagent) của `### Execution` nhờ dòng `CALLER:`, nên rút gọn này chỉ bớt lens và web. Vẫn chạy B2, không bỏ | `—` |
| B3 steps 1-2 (option pick) | `small` | Chỉ có một phương án thì bỏ bước 1-2, dùng phương án đó | `skipped: small, only one option` |
| B5 build and test commands | every size | Chạy tập con lệnh chỉ khi `Build and test commands` có mapping đường dẫn → lệnh rõ ràng và mọi file của `git diff --name-only BASE..HEAD` khớp mapping; không có mapping hoặc không chắc thì chạy hết | `skipped: <command> matches no changed file` |

## Never skipped

B2 không bao giờ bị bỏ hẳn, ở mọi quy mô. B4, B5 và B6 không bao giờ bị bỏ khi code đổi, ở mọi quy mô:
rút gọn chỉ thu hẹp phạm vi của chúng (commit được review, lệnh được chạy), không bỏ cả bước.
B4 không chạy test, build hay lint ở mọi quy mô: test viết ở B4 chạy lần đầu ở B5, nên B5 là lần kiểm đầu tiên
của code, không phải rút gọn được bỏ.
Không chắc một rút gọn có áp dụng không thì không rút gọn.

## Recording a skip

Mỗi việc bị bỏ ghi một dòng `skipped: <reason>` vào Out file của bước đó (ví dụ `03-plan.md` cho B3,
`06-review.md` cho B6), kèm tên việc. `Resume` coi việc đó là xong: dòng `skipped:` thay cho kết quả của
việc, không chạy lại nó.

## Subagent count

Số subagent tối đa cho một story `small`, giả định không UI và `fw-6-review` chạy đúng một lần (B6). B6 không có
bước kiểm phát hiện: mọi phát hiện đi thẳng vào danh sách sửa. Không bước nào kiểm diff riêng: `fw-6-review` kiểm
test bị xoá hay nới lỏng và file ngoài yêu cầu trong cùng lần review. B6 có sửa phát hiện thì thêm một
`fw-4-implement` và một `fw-5-verify`. `fw-0-blocker` chỉ spawn khi có dòng bị chặn
nên không tính. Số này dùng trong PR; wall time chưa đo.

| | B1 | B2 | B3 | B4 | B5 | B6 | Total |
|---|---|---|---|---|---|---|---|
| Before | 0 | 1 generator | 1 `fw-3-plan` + 1 reviewer kế hoạch | 1 `fw-4-implement` | 1 `fw-5-verify` | 1 `fw-6-review` | 6 |
| After | 0 | 0 (mode `inline`, viết inline) | 1 `fw-3-plan` | 1 `fw-4-implement` | 1 `fw-5-verify` | 1 `fw-6-review` (+ 1 `fw-4-implement`, 1 `fw-5-verify` khi có sửa) | 4-6 |

Không có sửa ở B6: 1 `fw-3-plan`, 1 `fw-4-implement`, 1 `fw-5-verify`, 1 `fw-6-review` (tối đa 4). Có sửa ở B6:
thêm 1 `fw-4-implement` và 1 `fw-5-verify` (tối đa 6).
