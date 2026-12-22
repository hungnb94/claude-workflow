Phần của skill `feature-workflow`. Luật coordinator nằm ở `## The main session is the coordinator` của `SKILL.md`;
file này giữ bảng việc → agent, khung trả về và luật ghi trạng thái.

## Work → agent table

Thêm một việc giao agent là thêm một dòng vào bảng và một file `agents/fw-*.md`, không sửa luật trong
`SKILL.md`. Agent viết tự ghi Out file vào `DIR` và chỉ trả đường dẫn; agent chỉ đọc trả text ngắn và session
chính ghi vào `DIR`.

| Work | Agent | Out file in `DIR` | Written by |
|---|---|---|---|
| B3 viết `03-plan.md` | `fw-3-plan` | `03-plan.md` | agent; plan mode: session chính ghi vào plan file, từ text agent trả |
| B4 code từng lô, `Fix loop` | `fw-4-implement` | không (commit; dòng `<#> done <hash>`) | session chính ghi vào `04-implementation.md` |
| B5 build và test, B6 verify sau sửa | `fw-5-verify` | không (text exit code, dòng lỗi) | session chính ghi `05-verify.md` hoặc `## Verify after fixes` của `06-review.md` |
| B6 review | `fw-6-review` | không (text phát hiện) | session chính ghi `06-review.md` |
| B7 bằng chứng | `fw-7-evidence` | `07-evidence.md` và `evidence/` | agent |
| Blocker (`failed existing test needs a new expectation`, `failed cannot enter the test harness`, phát hiện `intent change`) | `fw-0-blocker` | `blocker-<n>.md` | agent |

## Return frame

Mọi agent `fw-*` mở đầu báo cáo bằng khung này (mục `## Return` của mỗi agent):

- `Status: done | failed <reason> | error <reason>`
- `Facts: <at most 5 lines, file:line when there is one>`
- `File: <absolute path in DIR, or none>`

`fw-4-implement` giữ các dòng `<#> done <hash>`, `<#> failed <reason>` và
`<#> not fixed <reason>; evidence: <file:line>`
dưới `Facts`,
và giữ thêm khối `Improvements` dưới `Facts`.
Session chính chỉ đọc khung và file trong `DIR`, không đọc lại output dài của agent.

## State lives in files

Trạng thái nằm trong file, không nằm trong chat: tiến độ, việc phát sinh và kết quả từng lần sửa được ghi vào
file của bước ngay khi có, không đợi cuối bước.
