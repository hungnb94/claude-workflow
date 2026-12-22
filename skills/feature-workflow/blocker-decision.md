Phần của skill `feature-workflow`. B1 tới B7, `Fix loop` và `Final report` là các mục của `SKILL.md`
cùng thư mục.

## Blocker decisions

Luật cho dòng `failed existing test needs a new expectation` và `failed cannot enter the test harness` mà agent code
trả, và
cho phát hiện `intent change` của `fw-6-review` (`SUBJECT` `intent`), ở B4, B6, `Fix loop` và `Resume`
(`resume.md`). Chạy trước mọi câu hỏi gửi người dùng về blocker đó. Dòng `failed` khác
vẫn theo luật của bước đó.
Mọi lần giao lại cho `fw-4-implement` ở đây theo luật `Retry on Opus` của `## Step transitions` trong
`SKILL.md`.

1. Tra history do `fw-0-blocker` làm ở bước 2: với test, theo bước 1 của `## Changing an existing test expectation` của
   `test-expectation-change.md`; với vùng, `git log -L` và/hoặc `git log -S` trên vùng đó. Agent giữ hash +
   subject của tối đa 3 commit, hoặc "no related commit found".
2. Giao một `fw-0-blocker` mới (trong plugin: `workflow:fw-0-blocker`), truyền `BLOCKER` (dòng `failed` agent
   trả), `REQUIREMENTS` (đường dẫn tuyệt đối tới `01-requirements.md`), `OUT` là `DIR/blocker-<step>-<#>.md`
   (`<step>` là `b3`, `b4-<round>`, `b6-<finding>` (blocker của review) hoặc `fix-<round>`
   (`Fix loop`); `<#>` là số của dòng, phát hiện hay mục) và `SUBJECT`
   (`test`, `area` hoặc `intent`, kèm `file:line` hay tên test). Agent chạy history rồi gọi Skill `solution-brainstorm`
   với `CALLER: feature-workflow`, ghi `OUT`, không đụng `02-solution.md`, và trả khuyến nghị cùng dòng
   `auto-decide: met` hoặc `auto-decide: not met (<condition>)`. Agent trả `failed` (Skill lỗi) thì dừng và báo
   người dùng.
   Phát hiện `intent change`: `BLOCKER` là phát hiện (kèm `file:line`), `SUBJECT` là `intent`; chạy bước 1-2 để có
   shortlist, bỏ bước 3 (không tự quyết), luôn hỏi người dùng ở bước 4. Người dùng chọn một phương án thì giao
   lại phát hiện đó cho `fw-4-implement` như một phát hiện `clear fix` của cùng lần sửa (cùng mốc sửa, rồi
   verify của luồng sửa hiện hành); ghi trạng thái `intent change: <option> (user's pick)`,
   `Final report` liệt kê các dòng này, và không ghi vào `01-requirements.md`.
3. Tự quyết khi agent trả `auto-decide: met`, nghĩa là đủ cả ba:
   (a) phương án đứng đầu theo Total trong dòng `Top 2:` của `Recommendation` của file đó hơn phương án
   thứ hai ít nhất **Auto-decide margin** điểm Total (con số nằm trong `## Counts` của
   `<Base directory of this skill>/../solution-brainstorm/templates.md`);
   (b) phương án giữ ý định mà history cho thấy: trường hợp guard chặn vẫn bị bắt, không chỉ xoá hay nới
   guard;
   (c) không đổi AC, `Out of scope` hay ràng buộc bất biến của `01-requirements.md`.
   Đủ thì ghi dòng
   `Auto-decided by brainstorm: <blocker> → <option> (<Total>, margin <n>); history: <hash> <subject>`
   vào `Decisions` của `01-requirements.md` (`<n>` là chênh Total giữa phương án đứng đầu và phương án thứ hai),
   không hỏi người dùng, rồi giao lại cho một `fw-4-implement` mới với `DESIGN` là file blocker kèm heading của
   phương án đó: ở B4 `STEP` chỉ có dòng đó; dòng đó `done` rồi mới giao các dòng `todo` còn lại của lô
   như step 5 of B4 với `DESIGN` gốc (`${CLAUDE_SKILL_DIR}/b4-code.md`);
   ở B6 (blocker của review) giao lại phát hiện đó;
   ở `Fix loop` (B5 hoặc verify sau sửa của B6) giao lại mục đó, vẫn là lần sửa đó.
4. Không đủ: hỏi người dùng một câu kèm shortlist các phương án `⭐ top` của file blocker (số phương án là
   **Detailed** trong `## Counts`; Total và một dòng mỗi phương án), khuyến nghị,
   history ở bước 1 và điều kiện nào chưa đạt.
   Không hỏi câu chỉ đồng ý hay không đồng ý một thay đổi.
   Người dùng chọn đổi kỳ vọng thì làm theo bước 5 của `## Changing an existing test expectation` của
   `test-expectation-change.md`;
   chọn sửa tại chỗ thì làm theo step 6 of B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`); chọn phương án khác thì
   giao lại như bước 3 với `DESIGN` là file blocker kèm heading phương án đó; không chọn phương án nào thì dừng và báo
   người dùng.
5. Làm tiếp: chưa có file blocker thì làm từ bước 1; file blocker đã có mà `Decisions` chưa có quyết
   định cho blocker đó thì không chạy lại brainstorm, kiểm điều kiện ở bước 3 trên file đó rồi làm bước 3
   hoặc 4. Đã có dòng `Auto-decided by brainstorm` cho blocker đó mà dòng, phát hiện hay mục vẫn `failed` thì
   giao cho một `fw-4-implement` mới như bước 3, không hỏi lại.
