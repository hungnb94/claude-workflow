Phần của skill `feature-workflow`. Luật coordinator nằm ở `## Session chính là coordinator` của `SKILL.md`;
file này giữ bảng việc → agent, khung trả về và luật ghi trạng thái.

## Bảng việc → agent

Thêm một việc giao agent là thêm một dòng vào bảng và một file `agents/fw-*.md`, không sửa luật trong
`SKILL.md`. Agent viết tự ghi file Ra vào `DIR` và chỉ trả đường dẫn; agent chỉ đọc trả text ngắn và session
chính ghi vào `DIR`.

| Việc | Agent | File Ra trong `DIR` | Ai ghi |
|---|---|---|---|
| B1 đọc `platforms.md`, chuẩn và dữ kiện code | `Explore` | không (tóm tắt có file:line) | session chính ghi đường dẫn vào `01-requirements.md` |
| B3 viết `03-plan.md`, áp fix của review | `fw-3-plan` | `03-plan.md` | agent |
| B3 review kế hoạch | `fw-3-plan-review` | `03-plan.md` mục `## Review kế hoạch` | session chính, từ text agent trả |
| B4 code từng lô, `Vòng sửa` | `fw-4-implement` | không (commit; dòng `<#> xong <hash>`) | session chính ghi vào `04-implementation.md` |
| B4 kiểm diff, B6 kiểm diff sau sửa, `Vòng sửa` kiểm diff | `fw-5-review-check` `LOẠI: diff-check` | không (text `ổn` hoặc vấn đề) | session chính |
| B5 build và test, B6 verify sau sửa | `fw-6-verify` | không (text exit code, dòng lỗi) | session chính ghi `05-verify.md` hoặc `## Verify sau sửa` của `06-review.md` |
| B6 review | `fw-5-review` | không (text phát hiện) | session chính ghi `06-review.md` |
| B6 kiểm phát hiện | `fw-5-review-check` | không (verdict) | session chính |
| B7 bằng chứng | `fw-7-evidence` | `07-evidence.md` và `evidence/` | agent |
| Blocker (`hỏng test có sẵn cần đổi kỳ vọng`, `hỏng không đưa được vào harness`, phát hiện `đổi ý định`) | `fw-0-blocker` | `blocker-<n>.md` | agent |

## Khung trả về

Mọi agent `fw-*` mở đầu báo cáo bằng khung này (mục `## Trả về` của mỗi agent):

- `Trạng thái: xong | hỏng <lý do> | lỗi <lý do>`
- `Dữ kiện: <≤5 dòng, file:line nếu có>`
- `File: <đường dẫn tuyệt đối trong DIR, hoặc không>`

`fw-4-implement` giữ các dòng `<#> xong <hash>` và `<#> hỏng <lý do>` dưới `Dữ kiện`,
và giữ thêm khối `Cải thiện` dưới `Dữ kiện`.
Session chính chỉ đọc khung và file trong `DIR`, không đọc lại output dài của agent.

## Trạng thái nằm trong file

Trạng thái nằm trong file, không nằm trong chat: tiến độ, việc phát sinh và kết quả từng lần sửa được ghi vào
file của bước ngay khi có, không đợi cuối bước.
