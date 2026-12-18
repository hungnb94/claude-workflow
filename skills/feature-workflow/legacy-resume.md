Phần làm tiếp của skill `feature-workflow` cho run bố cục cũ. B1 tới B7, `Vòng sửa` và `Báo cáo cuối` là các mục của
`SKILL.md` cùng thư mục. Xoá file này khi không còn run bố cục cũ nào.

## Làm tiếp run bố cục cũ

Run bố cục cũ là `DIR` có `05-review-<n>.md`: B5 là review (`05-review-<n>.md`, có thể có vòng 2), B6 là verify
(`06-verify.md`), B7 là bằng chứng (`07-evidence.md`). Bố cục mới không bao giờ tạo `05-review-<n>.md`, và
`06-verify.md` cũ không trùng `06-review.md` mới. File này thay bước 5-7 của [`resume.md`](resume.md)
(`${CLAUDE_SKILL_DIR}/resume.md`) cho run đó; bước 1-4 và bước 8 của `resume.md` vẫn áp dụng. Run bố cục cũ không bao
giờ spawn `fw-6-review`: review đã chạy rồi thì không chạy lại, chưa chạy thì không chạy bù.

Tên agent đổi theo bước (#152): run cũ ghi tên cũ trong file của nó thì đọc theo bảng này, không spawn tên cũ.

| Tên cũ | Tên mới |
|---|---|
| `fw-6-verify` | `fw-5-verify` |
| `fw-5-review` | `fw-6-review` |

Mỗi luật của run mới đọc nguồn sau thay cho file mới:

| Luật mới đọc | Run cũ đọc thay |
|---|---|
| B7 Vào: `06-review.md` có `Trạng thái: xong` | `05-review-<n>.md` mới nhất có `Trạng thái: xong` và `06-verify.md` cũ có `Trạng thái: xong` |
| B7 bước 1: lần verify mới nhất | lần chạy mới nhất trong `06-verify.md` cũ; lệch `HEAD` hoặc đỏ thì `fw-5-verify` mới hoặc `Vòng sửa` với file `06-verify.md` cũ |
| `Báo cáo cuối`: Minor, `Phát hiện bị bác`, `Cải thiện`, `Việc phát sinh`, `[lỗi thời]` | mọi `05-review-<n>.md`, các lần sửa của `06-verify.md` cũ, `## Bằng chứng cuối` cũ nếu có |
| `Báo cáo cuối`: lần verify mới nhất | `06-verify.md` cũ |
| `Báo cáo cuối`: review commit sửa | `### Review lần sửa` của `07-evidence.md` cũ nếu có; không có mà có commit sửa sau review (mốc sớm nhất trong `06-verify.md` cũ, kể cả `Mốc sửa từ run cũ` và mốc của `## Bằng chứng cuối`) thì dòng `chưa review: <mốc>..HEAD` |

Làm tiếp theo dấu hiệu, dừng ở dấu hiệu đầu tiên khớp:

| Dấu hiệu | Làm |
|---|---|
| `05-review-<n>.md` mới nhất chưa `Trạng thái: xong` | phục hồi commit và verdict như bước 6 của `resume.md` cho file đó (ghi `xong <commit>`, áp `## Run có mục Verdict` bên dưới, xử lý dòng `hỏng`), không chạy lại reviewer; sửa nốt phát hiện mở bằng một `fw-4-implement` mới, rồi verify thẳng vào `06-verify.md` cũ, không kiểm diff; Blocker hoặc Major mở sau vòng 1 không chạy vòng 2 |
| `05-review-<n>.md` xong, chưa có `06-verify.md` (kể cả có `## Bằng chứng cuối`) | một `fw-5-verify` mới, ghi `06-verify.md` cũ; mục `## Bằng chứng cuối` không tính vào giới hạn lần sửa |
| `06-verify.md` cũ đỏ | `Vòng sửa` với file `06-verify.md` cũ |
| `06-verify.md` cũ xanh, `HEAD` khớp | chạy B7 theo `b7-evidence.md`, nguồn theo bảng map |
| `07-evidence.md` có trạng thái B7, `HEAD` khớp | `Báo cáo cuối` theo bảng map, không chạy lại B7 |

`## Cải thiện` của `05-review-<n>.md` khôi phục từ `git log --oneline <mốc>..<giới hạn>`: `<mốc>` là dòng
`Mốc sửa vòng <n>` của file đó, `<giới hạn>` là mốc của vòng sau nếu đã có, không thì `HEAD`. Không dòng nào ở trên
quay về B6 mới hay ghi lần chạy vào file của bố cục mới.

## Run có lô sửa diff hoặc dòng Kiểm diff

Run trước #151 có bước kiểm diff (`LOẠI: diff-check` của `fw-5-review-check`), bước nay đã bỏ. Bước 4 và bước 6 của
`resume.md` áp mục này khi gặp dấu vết của nó:

- `Số lô` của `04-implementation.md` có lô `sửa diff` (ví dụ `lô 2: sửa diff lần 1`): coi là lô thường. Dòng `xong`
  giữ nguyên, dòng `chưa` giao cho `fw-4-implement` như bước 5 của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`). Mọi dòng
  `xong` thì B4 xong, không kiểm diff.
- `06-review.md` có `Kiểm diff: <vấn đề>`: dừng, báo người dùng vấn đề đã ghi, không verify.
- `06-review.md` có `Kiểm diff: ổn`: bỏ qua dòng đó; bước 6 của `resume.md` chạy như run mới (có commit sửa mà chưa
  có lần chạy trong `## Verify sau sửa` thì một `fw-5-verify` mới như bước 4 của B6,
  `${CLAUDE_SKILL_DIR}/b6-review.md`).

## Run có mục Verdict

Run có mục `## Verdict` trong `06-review.md` (hoặc `05-review-<n>.md` của bố cục cũ) đã chạy bước kiểm phát hiện bằng
`fw-5-review-check`, bước nay đã bỏ. Bước 6 của `resume.md` áp mục này trước các luật khác của nó:

- Verdict đã ghi giữ nguyên, không kiểm lại và không chạy lại reviewer.
- Phát hiện `bác` không bao giờ giao cho `fw-4-implement`. Dòng `bác` mà chưa có trong `## Phát hiện bị bác`
  thì chép sang theo khung `| # | Mức | file:line | Vấn đề | Bằng chứng bác |`.
- Phát hiện `xác nhận` có `Loại sửa` `đổi ý định` mà chưa có trạng thái thì xử lý theo bước 5 của
  `## Quyết định khi bị chặn` của `blocker-decision.md`.
- Phát hiện chưa có dòng trong `## Verdict` và chưa ghi trạng thái sửa (`xong`, `hỏng`, `không sửa`) thì không
  kiểm: coi là `sửa rõ` và xử lý như bước 3 của B6 (`${CLAUDE_SKILL_DIR}/b6-review.md`).
- Trạng thái sửa đọc từ `## Minor` và các dòng phát hiện của run đó; ghi trạng thái mới vào cùng chỗ, không chép
  sang `## Phát hiện`. `Báo cáo cuối` lấy "Minor đã bỏ qua" từ `## Minor` của run đó; run đó không có
  "Phát hiện thiếu bằng chứng".

## Run có review kế hoạch cũ

Run trước #170 có bước review kế hoạch ở B3, bước nay đã bỏ: `03-plan.md` của run đó có thể có mục
`## Review kế hoạch` với bảng phát hiện. Bước 4 của `resume.md` áp mục này trước khi làm tiếp B3 hay B4:

- Mục có dòng Blocker hoặc Major ở trạng thái `mở`: dừng, báo người dùng sửa tay `03-plan.md` hoặc dùng plugin bản
  cũ, không sang B4.
- Không có dòng nào như vậy: bỏ qua mục đó và làm tiếp như run mới.

Không spawn reviewer và không giao `fw-3-plan` sửa theo phát hiện cũ.
