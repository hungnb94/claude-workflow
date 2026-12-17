# Quy mô story

Đọc bởi `/feature-workflow` từ B1 (chọn quy mô) và ở mỗi bước có dòng trong `## Rút gọn`. Luật chọn quy
mô và các rút gọn chỉ nằm ở đây; thêm một rút gọn mới là thêm một dòng vào `## Rút gọn`, không sửa luật
trong `SKILL.md`.

## Chọn quy mô

B1 ghi `Quy mô: <nhỏ|vừa|lớn> - <lý do>` vào bản tóm tắt và `01-requirements.md`; người dùng xác nhận
cùng bản tóm tắt.

Ngay dưới dòng đó, B1 ghi dòng `Các bước: B1-B7; rút gọn: <tên các việc trong ## Rút gọn có cột Quy mô
khớp quy mô đã chọn, hoặc không>; B7: <lấy bằng chứng UI | không yêu cầu bằng chứng | không có UI>` để người dùng
thấy trước việc nào bị cắt bớt (`UI: không` thì `không có UI`; còn lại `Bằng chứng UI: không` thì
`không yêu cầu bằng chứng`). Rút gọn của `mọi quy mô` tuỳ lúc chạy nên không liệt kê. Story loại `code` không bao giờ có
dòng `Các bước` thiếu B4, B5 hay B6 (`## Không bao giờ bỏ`).

| Quy mô | Khi nào |
|---|---|
| `nhỏ` | Chạm tối đa 3 file, không đổi public API hay data (schema, format lưu, migration), rủi ro thấp: sai thì dễ thấy và dễ revert |
| `vừa` | Không phải `nhỏ` hay `lớn` |
| `lớn` | Chạm nhiều module, đổi public API hay data, hoặc rủi ro cao (bảo mật, tiền, mất dữ liệu) |

Xét theo số file dự kiến chạm, có đổi public API hay data không, và rủi ro; một tiêu chí rơi vào mức cao
hơn thì lấy mức cao hơn. Mặc định khi không rõ quy mô: `vừa` (giữ hành vi đầy đủ).

Một Blocker từ review (B6) nâng story lên `vừa` cho phần còn lại của run: ghi `Quy mô: vừa - nâng
do Blocker <file:line>` vào file Ra của bước đó và không dùng các rút gọn chỉ dành cho `nhỏ` nữa. Một
Blocker nâng story lên `vừa`, không hạ quy mô `lớn`.

## Rút gọn

Mỗi dòng là một rút gọn; cột `Quy mô` ghi quy mô được dùng nó. Thêm một rút gọn mới là thêm một dòng.

| Bước/việc | Quy mô | Rút gọn | Lý do ghi `bỏ qua:` |
|---|---|---|---|
| B2 tìm giải pháp | `nhỏ` | Chạy profile `nhỏ` của `### Profiles` trong `solution-brainstorm` (chỉ lens `conventions`, không web, survey chỉ file yêu cầu), truyền qua dòng `SIZE:` ở args. B2 ở mọi quy mô đã chạy mode `inline` (0 subagent) của `### Execution` nhờ dòng `CALLER:`, nên rút gọn này chỉ bớt lens và web. Vẫn chạy B2, không bỏ | `—` |
| B3 bước 1-2 (chọn phương án) | `nhỏ` | Chỉ có một phương án thì bỏ bước 1-2, dùng phương án đó | `bỏ qua: nhỏ, chỉ một phương án` |
| B3 review kế hoạch | `nhỏ` | Không spawn `fw-3-plan-review`; ghi dòng bỏ qua vào `03-plan.md` | `bỏ qua: nhỏ, review kế hoạch không cần` |
| B5 lệnh build và test | mọi quy mô | Chạy tập con lệnh chỉ khi `Lệnh build và test` có mapping đường dẫn → lệnh rõ ràng và mọi file của `git diff --name-only BASE..HEAD` khớp mapping; không có mapping hoặc không chắc thì chạy hết | `bỏ qua: <lệnh> không khớp file đổi` |
| B6 kiểm phát hiện | `nhỏ` | Chỉ spawn `fw-5-review-check` cho phát hiện Blocker/Major; Minor vào thẳng danh sách sửa | `bỏ qua: nhỏ, Minor không cần kiểm` |

## Không bao giờ bỏ

B2 không bao giờ bị bỏ hẳn, ở mọi quy mô. B4, B5 và B6 không bao giờ bị bỏ khi code đổi, ở mọi quy mô:
rút gọn chỉ thu hẹp phạm vi của chúng (commit được review, lệnh được chạy), không bỏ cả bước.
B4 không chạy test, build hay lint ở mọi quy mô: test viết ở B4 chạy lần đầu ở B5, nên B5 là lần kiểm đầu tiên
của code, không phải rút gọn được bỏ.
Không chắc một rút gọn có áp dụng không thì không rút gọn.

## Ghi bỏ qua

Mỗi việc bị bỏ ghi một dòng `bỏ qua: <lý do>` vào file Ra của bước đó (ví dụ `03-plan.md` cho B3,
`06-review.md` cho B6), kèm tên việc. `Làm tiếp` coi việc đó là xong: dòng `bỏ qua:` thay cho kết quả của
việc, không chạy lại nó.

## Số subagent

Số subagent tối đa cho một story `nhỏ`, giả định không UI và `fw-5-review` chạy đúng một lần (B6). `fw-5-review-check`
spawn một lần mỗi lần kiểm phát hiện (không mỗi phát hiện), cộng một lần `LOẠI: diff-check` ở bước 7 của B4
(`${CLAUDE_SKILL_DIR}/b4-code.md`). B6 có sửa phát hiện thì thêm một `fw-4-implement`, một `LOẠI: diff-check` và một
`fw-6-verify`. `fw-0-blocker` chỉ spawn khi có dòng bị chặn nên không tính. Số này dùng trong PR; wall time chưa đo.

| | B1 | B2 | B3 | B4 | B5 | B6 | Tổng |
|---|---|---|---|---|---|---|---|
| Trước | 0 | 1 generator | 1 `fw-3-plan` + 1 `fw-3-plan-review` | 1 `fw-4-implement` + 1 `fw-5-review-check` | 1 `fw-6-verify` | 1 `fw-5-review` + 1 `fw-5-review-check` | 8 |
| Sau | 0 | 0 (mode `inline`, viết inline) | 1 `fw-3-plan` (bỏ review kế hoạch) | 1 `fw-4-implement` + 1 `fw-5-review-check` | 1 `fw-6-verify` | 1 `fw-5-review` (+ 1 `fw-5-review-check` chỉ khi có Blocker/Major; + 1 `fw-4-implement`, 1 `fw-5-review-check` (`diff-check`), 1 `fw-6-verify` khi có sửa) | 5-9 |

Không có Blocker/Major và không có sửa ở B6: 1 `fw-3-plan`, 1 `fw-4-implement`, 1 `fw-5-review-check`
(`diff-check`), 1 `fw-6-verify`, 1 `fw-5-review` (tối đa 5). Có Blocker/Major và có sửa ở B6: thêm 1 `fw-5-review-check`
(kiểm phát hiện), 1 `fw-4-implement`, 1 `fw-5-review-check` (`diff-check`) và 1 `fw-6-verify` (tối đa 9).
