Phần của skill `feature-workflow`. B1 tới B7, `Vòng sửa` và `Báo cáo cuối` là các mục của `SKILL.md`
cùng thư mục.

## Quyết định khi bị chặn

Luật cho dòng `hỏng test có sẵn cần đổi kỳ vọng` và `hỏng không đưa được vào harness` mà agent code trả, và
cho phát hiện `đổi ý định` của `fw-5-review-check` (`SUBJECT` `ý định`), ở B4, B6, `Vòng sửa` và `Làm tiếp`
(`resume.md`). Chạy trước mọi câu hỏi gửi người dùng về blocker đó. Dòng `hỏng` khác
vẫn theo luật của bước đó.
Mọi lần giao lại cho `fw-4-implement` ở đây theo luật `Retry trên Opus` của `## Luật chuyển bước` trong
`SKILL.md`.

1. Tra history do `fw-0-blocker` làm ở bước 2: với test, theo bước 1 của `## Đổi kỳ vọng của test có sẵn` của
   `test-expectation-change.md`; với vùng, `git log -L` và/hoặc `git log -S` trên vùng đó. Agent giữ hash +
   subject của tối đa 3 commit, hoặc "không tìm thấy commit liên quan".
2. Giao một `fw-0-blocker` mới (trong plugin: `workflow:fw-0-blocker`), truyền `BLOCKER` (dòng `hỏng` agent
   trả), `REQUIREMENTS` (đường dẫn tuyệt đối tới `01-requirements.md`), `OUT` là `DIR/blocker-<bước>-<#>.md`
   (`<bước>` là `b3`, `b4-<vòng>`, `b6-<phát hiện>` (blocker của review) hoặc `fix-<lần sửa>`
   (`Vòng sửa`); `<#>` là số của dòng, phát hiện hay mục) và `SUBJECT`
   (`test`, `vùng` hoặc `ý định`, kèm `file:line` hay tên test). Agent chạy history rồi gọi Skill `solution-brainstorm`
   với `CALLER: feature-workflow`, ghi `OUT`, không đụng `02-solution.md`, và trả khuyến nghị cùng dòng
   `auto-decide: đạt` hoặc `auto-decide: không đạt (<điều kiện>)`. Agent không spawn được `sb-1-generator` thì ghi
   `brainstorm: inline` vào `OUT`; agent trả `hỏng` (Skill lỗi) thì dừng và báo người dùng.
   Phát hiện `đổi ý định`: `BLOCKER` là phát hiện (kèm `file:line`), `SUBJECT` là `ý định`; chạy bước 1-2 để có
   shortlist, bỏ bước 3 (không tự quyết), luôn hỏi người dùng ở bước 4. Người dùng chọn một phương án thì giao
   lại phát hiện đó cho `fw-4-implement` như một phát hiện `sửa rõ` của cùng lần sửa (cùng mốc sửa, rồi
   diff-check và verify của luồng sửa hiện hành); ghi trạng thái `đổi ý định: <phương án> (người dùng chọn)`,
   `Báo cáo cuối` liệt kê các dòng này, và không ghi vào `01-requirements.md`.
3. Tự quyết khi agent trả `auto-decide: đạt`, nghĩa là đủ cả ba:
   (a) phương án đứng đầu theo Total trong dòng `Top 2:` của `Recommendation` của file đó hơn phương án
   thứ hai ít nhất **Auto-decide margin** điểm Total (con số nằm trong `## Counts` của
   `<Base directory của skill này>/../solution-brainstorm/templates.md`);
   (b) phương án giữ ý định mà history cho thấy: trường hợp guard chặn vẫn bị bắt, không chỉ xoá hay nới
   guard;
   (c) không đổi AC, `Ngoài phạm vi` hay ràng buộc bất biến của `01-requirements.md`.
   Đủ thì ghi dòng
   `Tự quyết qua brainstorm: <blocker> → <phương án> (<Total>, margin <n>); history: <hash> <subject>`
   vào `Các quyết định` của `01-requirements.md` (`<n>` là chênh Total giữa phương án đứng đầu và phương án thứ hai),
   không hỏi người dùng, rồi giao lại cho một `fw-4-implement` mới với `DESIGN` là file blocker kèm heading của
   phương án đó: ở B4 `STEP` chỉ có dòng đó; dòng đó `xong` rồi mới giao các dòng `chưa` còn lại của lô
   như bước 5 của B4 với `DESIGN` gốc (`${CLAUDE_SKILL_DIR}/b4-code.md`); ở B6 (blocker của review) giao lại phát hiện đó;
   ở `Vòng sửa` (B5 hoặc verify sau sửa của B6) giao lại mục đó, vẫn là lần sửa đó.
4. Không đủ: hỏi người dùng một câu kèm shortlist các phương án `⭐ top` của file blocker (số phương án là
   **Detailed** trong `## Counts`; Total và một dòng mỗi phương án), khuyến nghị,
   history ở bước 1 và điều kiện nào chưa đạt.
   Không hỏi câu chỉ đồng ý hay không đồng ý một thay đổi.
   Người dùng chọn đổi kỳ vọng thì làm theo bước 5 của `## Đổi kỳ vọng của test có sẵn` của `test-expectation-change.md`;
   chọn sửa tại chỗ thì làm theo bước 6 của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`); chọn phương án khác thì
   giao lại như bước 3 với `DESIGN` là file blocker kèm heading phương án đó; không chọn phương án nào thì dừng và báo
   người dùng.
5. Làm tiếp: chưa có file blocker thì làm từ bước 1; file blocker đã có mà `Các quyết định` chưa có quyết
   định cho blocker đó thì không chạy lại brainstorm, kiểm điều kiện ở bước 3 trên file đó rồi làm bước 3
   hoặc 4. Đã có dòng `Tự quyết qua brainstorm` cho blocker đó mà dòng, phát hiện hay mục vẫn `hỏng` thì
   giao cho một `fw-4-implement` mới như bước 3, không hỏi lại.
