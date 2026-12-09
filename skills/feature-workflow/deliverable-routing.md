# Phân loại kết quả bàn giao

Đọc bởi `## Khởi tạo` của `/feature-workflow` trước khi tạo nhánh hay chạy B1. Loại, route và ví dụ chỉ
nằm ở đây; thêm loại mới là thêm một dòng vào `## Routes`, không sửa luật trong `SKILL.md`.

## Phân loại

Xếp `STORY` vào một loại trong `## Routes` theo ý định: người dùng muốn nhận về cái gì khi xong (commit,
một file hay ticket, một câu trả lời, một nhận xét). Phân loại theo ý định, không theo từ khoá: chữ
"ticket", "code" hay "fix" trong câu không quyết định loại; câu nói về code vẫn có thể là yêu cầu tạo
ticket. Đọc cả câu, xem động từ chính và thứ được giao.

Ví dụ incident: `/feature-workflow tạo ticket thay vì dùng .workflow trên local thì dùng trong thư mục
~/.claude ...` là `artifact`: người dùng muốn một ticket mô tả thay đổi, không muốn code nó ngay. Kết
quả đúng: tạo 1 issue, 0 commit.

Không chắc giữa hai loại thì coi là chưa rõ và theo `## Câu hỏi`.

## Câu hỏi

Loại khác `code`, hoặc chưa rõ: nói một câu điều đã hiểu (loại và output cụ thể), rồi hỏi một câu có các
lựa chọn route lấy từ `## Routes` (route của loại đã hiểu, route `code`, và lựa chọn khác); không hỏi
có/không. Chỉ `code` mới chạy B1-B6. Loại khác không tạo nhánh, không commit: làm theo route người dùng
chọn rồi dừng skill.

## Routes

| Loại | Dấu hiệu ý định | Route |
|---|---|---|
| `code` | Muốn thay đổi hành vi của code, nhận về commit | Chạy 6 bước của `/feature-workflow` |
| `artifact` | Muốn một sản phẩm không phải code: ticket, mô tả PR, tài liệu | Ticket: skill `issue-writing` rồi `gh issue create` (GitHub) hoặc skill `bio:jira-ticket` (Jira); mô tả PR: skill `pr-explainer`; tài liệu: ghi một file doc |
| `answer` | Muốn hiểu, so sánh hay chọn hướng, chưa muốn đổi gì | Trả lời trực tiếp; cần so phương án thì skill `solution-brainstorm`; cần tra cứu sâu thì skill `deep-research` |
| `review` | Muốn nhận xét về code hay PR đã có | Skill `code-review`; review theo SOLID thì skill `review-pr-solid` |
| `mixed` | Gồm nhiều loại trên | Tách thành từng phần theo loại, xác nhận thứ tự với người dùng, rồi chạy từng route |

## Ví dụ

- "Viết issue mô tả việc chuyển cache sang Redis" → `artifact`; route `issue-writing` rồi
  `gh issue create`; không tạo nhánh.
- "Vì sao test X hay flaky, nên sửa theo hướng nào?" → `answer`; route trả lời trực tiếp hoặc
  `solution-brainstorm`; không tạo nhánh.
- "Xem giúp PR #42 có vấn đề gì không" → `review`; route `code-review`; không tạo nhánh.

## Mâu thuẫn giữa run

`01-requirements.md` ghi `Kết quả bàn giao: <loại>: <output cụ thể>`. Giữa run, một câu trả lời của
người dùng mâu thuẫn với `Kết quả bàn giao` (ví dụ chỉ muốn ticket khi đang ở loại `code`) thì dừng trước
bước kế tiếp, nói mâu thuẫn đó, và quay lại `## Phân loại`.
