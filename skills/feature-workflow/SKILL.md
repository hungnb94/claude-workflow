---
name: feature-workflow
description: Làm trọn một story hoặc tính năng, từ lúc chốt yêu cầu tới khi code đã được review độc lập và commit local. Dùng khi người dùng gõ /feature-workflow, yêu cầu rõ kiểu "chạy quy trình feature", "chạy quy trình story". Không dùng cho yêu cầu tính năng thông thường, sửa vài dòng, hay điều tra bug đã xảy ra.
---

# Feature Workflow (6 bước)

Làm một story theo 6 bước cố định: chốt yêu cầu, tìm giải pháp, code, review rồi sửa, verify (build và
test), lấy bằng chứng UI (video hoặc ảnh của UI đã đổi). Mỗi bước ghi một file, và bước sau chỉ chạy khi
đã đọc được file của bước trước.

Câu mở đầu: "Tôi đang dùng skill feature-workflow, gồm 6 bước."

## Khởi tạo

- `STORY` = `$ARGUMENTS`. Rỗng thì hỏi người dùng muốn làm gì, không đoán.
- Story là bug đã xảy ra, hoặc chỉ cần sửa 1-2 dòng: nói ra và hỏi có muốn làm trực tiếp, bỏ quy trình không.
- Có Jira key (kể cả nằm trong URL): dùng skill `jira-lookup` lấy title và description làm `STORY`.
- Phân loại kết quả bàn giao theo ý định, không theo từ khoá, bằng [`deliverable-routing.md`](deliverable-routing.md)
  (`${CLAUDE_SKILL_DIR}/deliverable-routing.md`) trước khi tạo nhánh hay chạy B1; chỉ loại `code` đi tiếp.
- `DIR`: theo [`ticket-dir.md`](ticket-dir.md) (`${CLAUDE_SKILL_DIR}/ticket-dir.md`), dùng `SLUG` bên dưới.
- `SLUG`: Jira key nếu có; `STORY` trùng tên một thư mục trong `<ROOT><PROJECT>/` hoặc `<repo root>/.workflows/`
  thì dùng tên đó; còn lại kebab-case tối đa 4 từ. `DIR` không có file thì theo mục `Chuyển ticket cũ` của
  `ticket-dir.md` trước. `DIR` đã có file, hoặc nhánh `feature/<SLUG>` đã tồn tại: hỏi muốn làm tiếp (theo mục
  `Làm tiếp`), đặt slug mới, hay chạy lại từ đầu (ghi đè file; nhánh cũ do người dùng tự xoá/đổi tên trước).
  Chạy lại mà `03-implementation.md` cũ có `BASE` và `BASE..HEAD` còn commit trên nhánh hiện tại: liệt kê
  các commit đó và hỏi người dùng giữ hay bỏ trước khi ghi đè. Không ghi đè im lặng.
- `git status --porcelain` có thay đổi chưa commit: liệt kê, hỏi người dùng commit hoặc stash trước, không
  commit lẫn chúng. Người dùng chọn làm tiếp thì theo bước 2 của mục `Làm tiếp` thay cho dòng này.

## Luật chuyển bước

Hội thoại dài sẽ bị tóm tắt và mất chi tiết; file trong `DIR` thì không. Vì vậy:

- Mỗi bước có **Vào** (file phải đọc trước khi làm) và **Ra** (file phải ghi trước khi sang bước sau).
- Dòng đầu của file Ra là `Trạng thái: xong`. Chỉ ghi dòng này khi mọi mục của file đã có nội dung.
- Trước khi làm bước N, đọc file Ra của bước N-1. Thiếu file hoặc thiếu dòng trạng thái thì làm lại bước
  N-1, không đoán nội dung của nó.
- Xong mỗi bước, báo người dùng một dòng: bước nào xong, file nào.
- Giữ context của session chính nhỏ: ở mọi bước, việc tìm kiếm hay đọc nhiều file giao subagent
  `Explore` và chỉ nhận về bản tóm tắt có file:line; output dài của lệnh chỉ giữ dòng tóm tắt và các dòng
  lỗi.
- Trả lời giữa run mâu thuẫn với `Kết quả bàn giao`: theo `## Mâu thuẫn giữa run` của `deliverable-routing.md`.
- Rút gọn theo `Quy mô` của B1: `${CLAUDE_SKILL_DIR}/story-size.md`; việc bỏ ghi `bỏ qua: <lý do>`,
  `Làm tiếp` coi là xong.
- Trạng thái nằm trong file, không nằm trong chat: tiến độ, việc phát sinh và kết quả từng lần sửa được
  ghi vào file của bước ngay khi có, không đợi cuối bước.

## Làm tiếp

Context đầy hoặc session bị ngắt thì người dùng có thể mở session mới và chạy `/feature-workflow <SLUG>`.
`DIR` không có file: theo mục `Chuyển ticket cũ` của [`ticket-dir.md`](ticket-dir.md).

Khi người dùng chọn làm tiếp:

1. Đọc file Ra theo thứ tự `01` tới `06`. Bước làm tiếp là bước đầu tiên có file Ra thiếu hoặc thiếu
   `Trạng thái: xong`. Không dựa vào trí nhớ hay bản tóm tắt hội thoại cho bước đã xong. Làm tiếp từ B1
   mà `$ARGUMENTS` chỉ là slug: hỏi lại người dùng nội dung story.
2. Có thay đổi chưa commit: đó thường là việc dở của một `fw-3-implement` bị ngắt, chưa qua test của
   mục. Đề nghị người dùng stash hoặc bỏ, không commit nó; bước đó làm lại bằng một agent mới. Làm bước
   này trước khi switch nhánh.
3. Đã có `03-implementation.md`: nhánh ghi trong file đó (mặc định `feature/<SLUG>`) phải còn và chứa
   `BASE` (`git merge-base --is-ancestor <BASE> <nhánh>`); switch sang nhánh đó. Không thoả thì dừng và
   hỏi người dùng.
4. Đang ở B3: đọc `Số lô`, `Bảng bước` và `Việc phát sinh` của `03-implementation.md`, cùng
   `git log --oneline BASE..HEAD`. Commit có trên nhánh mà bảng chưa ghi: ghi `xong <commit>` vào dòng
   tương ứng trước. Commit `refactor` mà sau nó chưa có commit tính năng của cùng dòng thì chưa tính
   `xong`: dòng đó giữ `chưa`. Dòng `hỏng` thì hỏi người dùng làm lại hay dừng; dòng
   `hỏng không đưa được vào harness` hoặc `hỏng test có sẵn cần đổi kỳ vọng` thì xử lý theo bước 5 của
   `## Quyết định khi bị chặn`. Các dòng `chưa` còn lại giao cho
   `fw-3-implement` mới theo bước 5 của B3, giữ lô đã ghi, mỗi lô một agent. Mọi dòng đã `xong` thì chạy
   bước 7 của B3; các lô sửa diff đã ghi trong `Số lô` được tính vào giới hạn 2 lần sửa của bước đó.
5. Đang ở B4: đọc `04-review-<n>.md` mới nhất và `git log --oneline BASE..HEAD`. Commit sửa chưa ghi vào
   file đó: ghi `xong <commit>` vào phát hiện tương ứng trước, để không sửa một phát hiện hai lần.
   Commit `refactor` mà sau nó chưa có commit sửa của cùng phát hiện thì chưa tính `xong`.
   Sau đó, trước các luật dưới đây: `04-review-<n>.md` mới nhất có phát hiện mà chưa có verdict (bị
   ngắt giữa reviewer và kiểm phát hiện) thì kiểm như bước 2 của B4 bằng một `fw-4-review-check` mới,
   chỉ cho các phát hiện chưa có verdict và chưa ghi trạng thái sửa (`xong`, `hỏng`, `không sửa`),
   danh sách rỗng thì không spawn; verdict đã ghi giữ nguyên, không chạy lại reviewer. Phát hiện chưa
   có verdict là phát hiện chưa có dòng trong mục `## Verdict`. Phát hiện đã ghi trạng thái sửa mà
   không có verdict (run cũ) giữ nguyên trạng thái, không kiểm và không vào `## Phát hiện bị bác`.
   Phát hiện `bác` không bao giờ giao cho `fw-3-implement`. Dòng `bác` trong `## Verdict` mà chưa có
   trong `## Phát hiện bị bác` (bị ngắt giữa hai lần ghi ở bước 2 của B4) thì chép sang theo khung ở
   bước 2 của B4.
   Blocker hoặc Major ghi `hỏng` thì hỏi người dùng làm lại hay dừng, trừ lý do
   `hỏng không đưa được vào harness`: không hỏi câu đó mà theo bước 5 của `## Quyết định khi bị chặn`;
   Minor `hỏng` vào "Minor đã bỏ qua" của `Báo cáo cuối`, không hỏi. Phát hiện ghi
   `hỏng test có sẵn cần đổi kỳ vọng` ở mọi mức, kể cả Minor, thì xử lý theo bước 5 của
   `## Quyết định khi bị chặn`. Các phát hiện còn lại chưa ghi gì và không bị bác (bị ngắt giữa
   bước 2 và bước 3 của B4, hoặc lúc agent đang sửa) thì xử lý như bước 3 của B4: Minor có file ngoài
   `git diff --name-only BASE..HEAD` ghi `không sửa: ngoài diff`, phần còn lại
   giao cho một `fw-3-implement` mới.
6. File Ra `01` tới `04` đều `xong` và chưa có `05-verify.md`: vòng review mới nhất là vòng 1 và có
   Blocker hoặc Major không bị bác thì chạy vòng 2 của B4; còn lại chạy B5. Run cũ có mục `## Bằng chứng cuối`
   trong `04-review-<n>.md` mà không có `05-verify.md`: coi B5 chưa chạy và chạy B5 từ đầu; mục cũ đó
   không tính vào giới hạn lần sửa của B5. Mục cũ đó có lần sửa mà chưa có `### Review lần sửa`:
   trước khi chạy B5, chép mốc của lần sửa đầu trong mục cũ sang `05-verify.md` thành dòng
   `Mốc sửa từ run cũ: <commit>`, làm mốc cho review ở bước 5 của B6.
7. Đang ở B5 hoặc B6: đọc `05-verify.md`, `06-evidence.md` (nếu có) và `git log --oneline BASE..HEAD`.
   Các lần sửa đã ghi trong `05-verify.md` được tính vào giới hạn lần sửa của B5. Commit trên nhánh mà
   chưa file nào ghi thì ghi vào lần sửa tương ứng trước. Lần sửa có mục `hỏng không đưa được vào harness`
   hoặc `hỏng test có sẵn cần đổi kỳ vọng` thì xử lý theo bước 5 của `## Quyết định khi bị chặn` (vẫn là
   lần sửa đó) trước, rồi:
   - Lần sửa bị ngắt (còn mục chưa `xong` hay `hỏng`): các mục đó giao cho một `fw-3-implement` mới,
     vẫn là lần sửa đó, rồi chạy lại B5 bằng một `fw-5-verify` mới.
   - Lần sửa đã xong mà chưa chạy lại: chạy lại B5 bằng một `fw-5-verify` mới.
   - Lần chạy mới nhất trong `05-verify.md` có lệnh đỏ, mà `HEAD` của lần chạy đó bằng `HEAD` hiện tại
     và chưa có lần sửa: sửa theo `Vòng sửa` nếu chưa hết giới hạn, hết thì dừng và báo người dùng.
   - Lần chạy B6 mới nhất có trạng thái B6 (`không có UI`, `video: <file>`, `chỉ có ảnh: <lý do>` hoặc
     `chưa kiểm: <lý do>`) và có `HEAD` bằng `HEAD` hiện tại: có commit sửa (kể cả `Mốc sửa từ run cũ`)
     mà chưa có `### Review lần sửa` thì chạy review đó như bước 5 của B6; rồi sang `Báo cáo cuối`, không chạy lại.

   Không rơi vào trường hợp nào ở trên thì chạy B6; bước 1 của B6 chạy lại B5 khi cần. Run cũ có
   `06-evidence.md` theo khung cũ (bảng trạng thái AC, không có trạng thái B6) thì chạy lại B6 theo luật mới.
8. Lần chạy B6 bị ngắt (thư mục trong `DIR/evidence/` mà chưa có `RUN_DIR` nào đã ghi trỏ tới):
   bỏ qua thư mục dở đó, không xoá, vì chỉ `RUN_DIR` của lần chạy mới được tính; rồi chạy lại B6
   bằng một `fw-6-evidence` mới.

## Vòng sửa

Luật sửa lệnh đỏ của B5; B6 không có vòng sửa. "Xong", "xanh", "đã sửa" chỉ đúng khi vừa chạy lại; kết
quả cũ hay lời tự đánh giá không tính. File của bước là `05-verify.md`.

- Trước khi spawn, ghi `HEAD` lúc đó vào file của bước làm mốc của lần sửa. Spawn một `fw-3-implement`
  mới, truyền như bước 5 của B3 với `STEP` là các mục đỏ của bước (mỗi mục kèm exit code và dòng lỗi),
  dòng đầu `LOẠI: verify`.
- Ghi lần sửa và các dòng agent trả (`<#> xong <hash>`, `<#> hỏng <lý do>`, chép nguyên `<hash>` kể cả
  dạng `<refactor-hash>+<hash>`) vào file của bước, rồi kiểm diff của lần sửa: đọc `git diff <mốc>..HEAD`
  và kiểm như bước 7 của B3 (không test hay assertion nào bị xoá, skip hay nới lỏng, không file nào nằm
  ngoài yêu cầu, kể cả luật thay đổi tự quyết ở bước 7 của B3). Diff có vấn đề: ghi vào file của bước,
  không chạy lại, dừng và báo người dùng, không báo xong. Diff ổn thì chạy lại B5 bằng một `fw-5-verify` mới.
  Agent sửa trả có mục `<#> hỏng` thì vẫn chạy lại để có kết quả mới; lần sửa đó vẫn tính vào giới hạn.
- Tối đa 2 lần sửa, đếm trong file của bước. Sau 2 lần sửa vẫn đỏ thì dừng và báo người dùng lỗi kèm output.
- Mục `hỏng không đưa được vào harness` hoặc `hỏng test có sẵn cần đổi kỳ vọng`: trước lần sửa sau, xử lý
  theo `## Quyết định khi bị chặn`; mục giao lại vẫn là lần sửa đó. Người dùng không chọn phương án nào thì
  dừng và báo người dùng.
- `fw-3-implement` của vòng sửa trả `lỗi` mà không có dòng `<#>` nào: dừng và báo người dùng như bước 6
  của B3.
- Agent trả `lỗi` vì working tree bẩn: liệt kê thay đổi, đề nghị người dùng stash hoặc bỏ, không commit
  nó; chỉ chạy lại bằng agent mới khi working tree đã sạch. Lỗi khác: chạy lại một lần bằng agent mới;
  vẫn lỗi thì dừng và báo người dùng.
- Không viết "should pass", "looks correct" khi không kèm output. Lint sạch không thay build hay test.
  Test của mục mà agent code chạy không thay lần chạy của B5; `fw-4-review` review tĩnh, không chạy lệnh
  build hay test nào.

## Đổi kỳ vọng của test có sẵn

Luật cho mọi đề xuất đổi assertion hay expected value của một test có sẵn, hoặc hành vi production mà test
đó kiểm:

1. Tra history bằng `git log -S '<code hoặc literal chính>'` và/hoặc `git log -L <range>:<file>`, chạy
   trên code bị test và trên test.
2. Dòng `hỏng test có sẵn cần đổi kỳ vọng` của agent code: không hỏi người dùng ngay, xử lý theo
   `## Quyết định khi bị chặn` với history ở bước 1.
3. Câu hỏi gửi người dùng trích các commit tìm được (hash + subject) và nói hành vi hiện tại có được đặt có
   chủ ý không; không có commit nào thì ghi "không tìm thấy commit liên quan".
4. History cho thấy hành vi được đặt có chủ ý thì đề xuất mặc định là giữ, trừ khi story nói khác.
5. Người dùng đồng ý đổi kỳ vọng thì ghi dòng `Đổi kỳ vọng được đồng ý: <test>` vào `Các quyết định` của
   `01-requirements.md`, rồi giao lại như bước 3 của `## Quyết định khi bị chặn`.

## Quyết định khi bị chặn

Luật cho dòng `hỏng test có sẵn cần đổi kỳ vọng` và `hỏng không đưa được vào harness` mà agent code trả, ở
B3, B4, `Vòng sửa` và `Làm tiếp`. Chạy trước mọi câu hỏi gửi người dùng về blocker đó. Dòng `hỏng` khác
vẫn theo luật của bước đó.

1. Tra history: với test, theo bước 1 của `## Đổi kỳ vọng của test có sẵn`; với vùng, `git log -L` và/hoặc
   `git log -S` trên vùng đó. Giữ hash + subject của tối đa 3 commit, hoặc "không tìm thấy commit liên quan".
2. Gọi Skill `solution-brainstorm` (trong plugin: `workflow:solution-brainstorm`). Dòng đầu của args là
   `CALLER: feature-workflow`; tiếp theo là blocker (dòng `hỏng` agent trả), history ở bước 1 và đường dẫn
   tuyệt đối tới `01-requirements.md`. Ghi output vào `DIR/blocker-<bước>-<#>.md` (`<bước>` là `b3`,
   `b4-<vòng>` hoặc `b5-<lần sửa>`; `<#>` là số của dòng, phát hiện hay mục). Không đụng `02-solution.md`.
3. Tự quyết khi đủ cả ba:
   (a) cùng một phương án đứng đầu ở mọi judge ordering trong `Recommendation` của file đó, và hơn phương án
   thứ hai ít nhất **Auto-decide margin** điểm ở từng ordering (con số nằm trong `## Counts` của
   `<Base directory của skill này>/../solution-brainstorm/templates.md`);
   (b) phương án giữ ý định mà history cho thấy: trường hợp guard chặn vẫn bị bắt, không chỉ xoá hay nới
   guard;
   (c) không đổi AC, `Ngoài phạm vi` hay ràng buộc bất biến của `01-requirements.md`.
   Đủ thì ghi dòng
   `Tự quyết qua brainstorm: <blocker> → <phương án> (<Total>, margin <n>); history: <hash> <subject>`
   vào `Các quyết định` của `01-requirements.md` (`<n>` là margin nhỏ nhất qua các ordering), không hỏi
   người dùng, rồi giao lại cho một `fw-3-implement` mới với `DESIGN` là file blocker kèm heading của
   phương án đó: ở B3 `STEP` chỉ có dòng đó; dòng đó `xong` rồi mới giao các dòng `chưa` còn lại của lô
   như bước 5 của B3 với `DESIGN` gốc; ở B4 giao lại phát hiện đó; ở B5 (`Vòng sửa`) giao lại mục đó, vẫn
   là lần sửa đó.
4. Không đủ: hỏi người dùng một câu kèm shortlist top 3 của file blocker (Total và một dòng mỗi phương
   án), khuyến nghị, history ở bước 1 và điều kiện nào chưa đạt. Không hỏi câu chỉ đồng ý hay không đồng ý
   một thay đổi. Người dùng chọn đổi kỳ vọng thì làm theo bước 5 của `## Đổi kỳ vọng của test có sẵn`;
   chọn sửa tại chỗ thì làm theo bước 6 của B3; chọn phương án khác thì giao lại như bước 3 với `DESIGN` là
   file blocker kèm heading phương án đó; không chọn phương án nào thì dừng và báo người dùng.
5. Làm tiếp: chưa có file blocker thì làm từ bước 1; file blocker đã có mà `Các quyết định` chưa có quyết
   định cho blocker đó thì không chạy lại brainstorm, kiểm điều kiện ở bước 3 trên file đó rồi làm bước 3
   hoặc 4. Đã có dòng `Tự quyết qua brainstorm` cho blocker đó mà dòng, phát hiện hay mục vẫn `hỏng` thì
   giao cho một `fw-3-implement` mới như bước 3, không hỏi lại.

## B1. Chốt yêu cầu

**Vào:** `STORY`.

Trước câu hỏi đầu tiên, nhận diện nền tảng qua `platforms.md` theo `standards-lookup.md` (đường dẫn:
`<Base directory của skill này>/../solution-brainstorm/standards-lookup.md`; không có thì Glob
`**/solution-brainstorm/standards-lookup.md`) và đọc chuẩn tìm được, rồi đọc
[`b1-questions.md`](b1-questions.md) (cùng thư mục, `${CLAUDE_SKILL_DIR}/b1-questions.md`). File này
giữ số câu mỗi vòng, số lựa chọn, luật lựa chọn, khung câu hỏi và cú pháp trả lời; mỗi câu hỏi viết theo
`## Question card` của file đó.

Phỏng vấn người dùng theo cây quyết định, như skill grilling: mỗi vòng hỏi mọi câu đã đủ điều kiện để
hỏi, chờ trả lời rồi mới tính vòng sau. Người trả lời có thể gần như không biết gì về code, nên:

- Tự tra mọi sự thật có trong code (dùng subagent `Explore` khi phải đọc rộng). Chỉ hỏi những gì người
  dùng phải quyết định.
- Story sửa code lệch chuẩn hoặc lẫn trách nhiệm (`## Code cũ bị chạm` của
  `<Base directory của skill này>/../solution-brainstorm/legacy-techniques.md`): mặc định là
  characterization test rồi refactor phần chạm tới. Chỉ khi người dùng chọn sửa tại chỗ tối
  thiểu cho một vùng thì ghi vào `Các quyết định` dòng `Sửa tại chỗ được đồng ý: <file hoặc vùng>`;
  không có dòng đó nghĩa là không đồng ý.
- Với mỗi constant, flag, config key hay rule story đổi hoặc đặt sau toggle, brief `Explore` grep **mọi**
  tham chiếu (production code, UI, service, test, config/JSON): tìm tên đầy đủ hoặc import trước, rồi literal
  value khi code chép giá trị (ví dụ `5 * 60`, `300_000`). Ghi từng chỗ dùng kèm file:line vào mục file hoặc
  khu vực liên quan của `01-requirements.md`, đánh dấu in scope hoặc out of scope kèm lý do.

Trước khi trình bản tóm tắt, AC có từ như "giống", "đúng", "đẹp", "không bị đè" mà không có cách đo
thì viết lại thành điều kiện đo được (con số, mốc so, kịch bản kiểm).

Story có UI khi nó đổi thứ người dùng thấy được: màn hình app, trang web, kể cả CLI và TUI. Tự điền
trường `UI` khi code và story đã rõ nền tảng, màn hình hay luồng đổi và cách mở tới đó; thiếu điều nào thì hỏi người dùng.

Khi `UI` không phải `không`, hoặc một AC cần thiết bị, emulator, browser, tài khoản test, dịch vụ ngoài hay
người kiểm, B1 hỏi trong cùng vòng (mỗi câu theo `## Question card` của `b1-questions.md`): thiết bị hoặc
emulator nào (hay có sẵn không); tài khoản test hay môi trường nào; cách đưa config hoặc feature flag cho app
(JSON local, remote config, build flag, ...). Ghi câu trả lời vào mục `Môi trường chạy` của
`01-requirements.md`. Không ghi secret: chỉ ghi "người dùng cung cấp lúc chạy" hoặc tên env var. Story không
cần gì trong số đó thì ghi `Môi trường chạy: không cần`.

Khi không còn quyết định nào mở, trình bản tóm tắt yêu cầu và chờ người dùng xác nhận. Bản tóm tắt có dòng nền
tảng và chuẩn đã nhận diện; người dùng sửa thì dùng chuẩn họ chọn, tìm đường dẫn tuyệt đối của nó theo bước 2 của
`standards-lookup.md`. Bản tóm tắt có dòng `UI` để người dùng xác nhận cùng. Bản tóm tắt có dòng
`Kết quả bàn giao: <loại>: <output cụ thể>` và dòng `Quy mô: <nhỏ|vừa|lớn> - <lý do>` (theo `story-size.md`) để
người dùng xác nhận cùng. Bản tóm tắt có danh sách chỗ dùng ở trên để người dùng thấy chỗ nào đổi, chỗ nào không.
Chưa xác nhận thì không sang B2.

**Ra:** `01-requirements.md` gồm: mục tiêu; dòng `Kết quả bàn giao: <loại>: <output cụ thể>`; trường
`Quy mô: <nhỏ|vừa|lớn> - <lý do>`; bảng AC theo khung dưới; trường `UI`; mục `Môi trường chạy`; ngoài phạm vi;
các quyết định (câu hỏi và câu trả lời, kèm dòng `Sửa tại chỗ được đồng ý` nếu có); impact và rủi ro bug; file
hoặc khu vực liên quan (kèm danh sách chỗ dùng ở trên, nếu có); mục `Lệnh build và test` (mọi lệnh build, test và
check của repo); ràng buộc bất biến người dùng nêu, nếu có; mục `Chuẩn áp dụng` ghi những gì
`standards-lookup.md` bảo ghi (nền tảng, đường dẫn tuyệt đối tới chuẩn hoặc `không có`, thứ tự ưu tiên).

```markdown
| # | AC |
|---|---|
| 1 | <điều kiện đo được> |
```

Trường `UI` là `UI: không`, hoặc `UI: <nền tảng>: <màn hình/luồng đổi>, <cách mở tới đó>`; B6 dựa vào
nó để quyết định có lấy bằng chứng UI hay không. Bảng AC còn ô trống, hoặc thiếu trường `UI` thì chưa
ghi `Trạng thái: xong` và chưa sang B2.

Build và test không làm AC: chúng thuộc mục `Lệnh build và test`, chạy riêng một lần sau khi code xong.
Bảng AC chỉ ghi hành vi thấy được.

## B2. Tìm giải pháp

**Vào:** `01-requirements.md`.

Gọi Skill `solution-brainstorm` (trong plugin: `workflow:solution-brainstorm`). Dòng đầu của args là
`CALLER: feature-workflow`; tiếp theo là tóm tắt yêu cầu và đường dẫn tuyệt đối tới `01-requirements.md`.
Không dừng hỏi người dùng sau bước này. Rút gọn theo `Quy mô`: `story-size.md`.

**Ra:** `02-solution.md` gồm: bảng các phương án giữ lại kèm Total, bảng điểm theo tiêu chí, các phương án
chi tiết, và khuyến nghị, chép từ output của brainstorm.

## B3. Chọn giải pháp và code

**Vào:** `02-solution.md`, và `01-requirements.md` để lấy acceptance criteria, ràng buộc, `Chuẩn áp dụng`
và mục `Lệnh build và test`.

1. Trong các phương án có tiêu chí #4 (Extensibility) và #7 (Maintainability) đều ≥ 4, chọn phương án có
   #4+#7 cao nhất; hoà thì Total cao hơn thắng, vẫn hoà thì theo luật hoà ở `## Weights` của
   `<Base directory của skill này>/../solution-brainstorm/templates.md`. Không phương án nào đạt thì
   dừng và hỏi người dùng.
2. Viết 3-5 câu đánh giá vì sao phương án này giữ dự án dễ maintain và dễ mở rộng về lâu dài, và chỗ nào
   có thể thành nợ. Phương án chọn ở bước 1 khác phương án trong `Recommendation` của `02-solution.md`
   thì thêm một câu nêu lý do lệch vào đánh giá này; luật chọn ở bước 1 không đổi.
3. Phương án đã chọn chưa có phần chi tiết (layers/files, skeleton) trong `02-solution.md`: tự viết phần
   đó trước khi code.
4. Đang ở nhánh mặc định hoặc detached HEAD thì `git switch -c feature/<SLUG>`. `UI` cần emulator hoặc simulator
   (Android, iOS) thì boot nó chạy nền ngay lúc này theo [`b3-device-boot.md`](b3-device-boot.md) (cùng thư mục,
   `${CLAUDE_SKILL_DIR}/b3-device-boot.md`). Trước commit đầu tiên, ghi ngay vào `03-implementation.md` (chưa có
   dòng trạng thái): phương án, đánh giá, thiết kế ở bước 3 nếu có, nhánh, `BASE` = `git rev-parse HEAD`,
   dòng `Số lô`, `Bảng bước` và `Việc phát sinh` theo khung dưới. Làm lại B3 mà `03-implementation.md` đã có
   `BASE` thì giữ `BASE` cũ, không ghi đè, để review vẫn thấy các commit đã có.

   ```markdown
   Số lô: <n> - <lý do>

   ## Bảng bước

   | # | Mục tiêu | File dự kiến | Lô | Trạng thái |
   |---|---|---|---|---|
   | 1 | <một thay đổi, một commit> | <file> | 1 | chưa |

   ## Việc phát sinh

   - <việc ngoài phạm vi thấy trong lúc code, chưa làm>
   ```

5. Chia các dòng của `Bảng bước` thành lô và ghi vào cột `Lô` và dòng `Số lô` trước khi spawn. Mặc định
   1 lô cho mọi dòng: việc nhỏ thì một agent vừa nhanh vừa chính xác. Chia 2-3 lô khi việc nhiều: các
   phần không chung file, hoặc một agent không đọc hết context cho mọi dòng. Tối đa 3 lô.

   Lần lượt với từng lô còn dòng `chưa`, spawn một agent `fw-3-implement` mới (trong plugin:
   `workflow:fw-3-implement`). Mỗi lô một agent. Lô sau chỉ bắt đầu khi lô trước trả về; không chạy hai
   agent cùng lúc, không dùng `subagent_type: "fork"`: agent code trong context mới, chỉ biết những gì
   được truyền. Truyền:
   - `STEP`: các dòng `chưa` của lô, mỗi dòng giữ số `#`, mục tiêu và file dự kiến; dòng đầu
     `LOẠI: bảng bước`.
   - `REQUIREMENTS`: đường dẫn tuyệt đối tới `01-requirements.md`.
   - `DESIGN`: đường dẫn tuyệt đối tới `02-solution.md` kèm heading của phương án đã chọn, hoặc tới
     `03-implementation.md` kèm heading thiết kế nếu đã tự viết ở bước 3.
   - `STANDARDS`: các đường dẫn trong `Chuẩn áp dụng`, hoặc `không có`.
   - `COMMENT_POLICY`: `<Base directory của skill này>/../solution-brainstorm/comment-policy.md`.
   - `COMMIT_STYLE`: `<Base directory của skill này>/../atomic-commit/SKILL.md`.

   Agent làm lần lượt từng dòng: code theo TDD nếu repo có test (test của dòng đỏ rồi xanh), chỉ chạy
   test của dòng, không chạy lệnh của `Lệnh build và test` (B5 chạy chúng), xanh mới tự commit dòng đó
   (chỉ `git add -- <file>`, không `--no-verify`), rồi sang dòng sau.
6. Agent trả về thì ghi ngay từng dòng trong `Bảng bước` theo đúng dòng agent trả: `<#> xong <hash>` ghi
   `xong <commit>`, `<#> hỏng <lý do>` ghi `hỏng <lý do>`, `<#> chưa` giữ `chưa`. `<commit>` chép
   nguyên `<hash>`, kể cả dạng `<refactor-hash>+<hash>` của mục có commit `refactor` riêng; `<lý do>`
   chép nguyên, kể cả `(giữ refactor <refactor-hash>)`. Chép các việc trong
   `Việc phát sinh` của nó vào mục cùng tên của `03-implementation.md`; không làm luôn việc ngoài phạm vi.
   Có dòng `hỏng` hoặc agent trả `lỗi`: dừng, không chạy lô sau, báo người dùng lỗi và những gì đã thử.
   Riêng dòng `hỏng test có sẵn cần đổi kỳ vọng: <test>` và dòng `hỏng không đưa được vào harness: <vùng>`:
   xử lý theo `## Quyết định khi bị chặn` trước khi hỏi người dùng. Người dùng chọn sửa tại chỗ tối thiểu cho
   vùng đó thì ghi dòng `Sửa tại chỗ được đồng ý: <vùng>` vào `Các quyết định` của `01-requirements.md`,
   rồi giao lại như bước 3 của `## Quyết định khi bị chặn`; không chọn thì dừng.
7. Mọi dòng đã `xong`: đọc `git log --oneline BASE..HEAD` và `git diff BASE..HEAD`, kiểm không test hay
   assertion nào bị xoá, skip hay nới lỏng và không file nào nằm ngoài yêu cầu. Thay đổi theo một dòng
   `Tự quyết qua brainstorm` chỉ thu hẹp chỗ một lệnh cấm áp dụng thì không tính là nới lỏng khi trường
   hợp được guard vẫn bị bắt. B3 không chạy
   B5 hay B6: hai bước đó chạy một lần sau B4. Diff có vấn đề: thêm dòng vào
   `Bảng bước`, ghi vào một lô mới (số lô kế tiếp) và cập nhật `Số lô`; lô sửa này không tính vào giới
   hạn 3 lô. Ghi lô đó trong `Số lô` là lô sửa diff kèm lần sửa (ví dụ `lô 2: sửa diff lần 1`).
   Sửa bằng một `fw-3-implement` mới, truyền như bước 5 với `STEP` là các dòng mới, rồi làm lại bước
   này; sau 2 lần vẫn chưa ổn (đếm các lô sửa diff trong `Số lô`) thì dừng và báo người dùng.
   Commit trộn nhiều thay đổi thì không sửa được vì không viết lại commit: ghi vào `Việc phát sinh` và
   nói trong báo cáo cuối. Không tự
   sửa code trong session chính. Ghi `Trạng thái: xong` khi mọi dòng `xong` và diff đã kiểm; không
   dựa vào kết quả kiểm của agent code, vì nó chỉ chạy test của dòng: build và test chạy ở B5.

**Ra:** `03-implementation.md` gồm: phương án đã chọn và điểm; đánh giá maintain và mở rộng; thiết kế nếu
phải tự viết; nhánh; `BASE`; dòng `Số lô`; `Bảng bước` với mọi dòng `xong`; `Việc phát sinh`; danh sách
commit (`git log --oneline BASE..HEAD`).

## B4. Review và sửa

**Vào:** `03-implementation.md`.

1. Spawn agent `fw-4-review` (trong plugin: `workflow:fw-4-review`). Chỉ truyền `REQUIREMENTS` (đường dẫn tuyệt
   đối tới `01-requirements.md`), `BASE`, `COMMENT_POLICY` (đường dẫn tuyệt đối), `COMMENT_CHECK`
   (`<Base directory của skill này>/../solution-brainstorm/comment-check.sh`), và `STANDARDS` (các đường dẫn
   trong `Chuẩn áp dụng`, hoặc `không có`). Không truyền `02-solution.md` hay `03-implementation.md`, không dùng
   `subagent_type: "fork"`: reviewer phải đánh giá code mà không biết ý định của người viết.
2. Ghi kết quả vào `04-review-<n>.md` (n là số vòng) ngay khi reviewer trả về, trước khi sửa, rồi kiểm
   phát hiện. Reviewer có ≥ 1 phát hiện thì spawn một `fw-4-review-check` mới (trong plugin:
   `workflow:fw-4-review-check`), không dùng `subagent_type: "fork"`; 0 phát hiện thì không spawn.
   Truyền `REQUIREMENTS`, `BASE`, `COMMENT_POLICY`, `STANDARDS` như bước 1, và `FINDINGS` là bảng phát
   hiện của vòng (cột `#`, `Mức`, `file:line`, `Vấn đề`; bỏ gợi ý sửa). Không truyền `02-solution.md` hay
   `03-implementation.md`. Rút gọn theo `Quy mô`: `story-size.md`.
   Ghi verdict và bằng chứng của mỗi phát hiện vào mục `## Verdict` của `04-review-<n>.md` theo khung ở
   **Ra**, ngay khi agent trả về, trước khi sửa. Đếm verdict từ bảng, không từ dòng tổng. Verdict
   `xác nhận` hay `bác` mà bằng chứng không có file:line, đường gọi hay `input → output` thì hạ thành
   `chưa rõ`. Phát hiện không có dòng verdict là `chưa rõ`. Agent trả `lỗi`: chạy lại một lần bằng agent
   mới; vẫn lỗi thì mọi phát hiện chưa có verdict là `chưa rõ`, ghi lý do vào file. Sau bước này mỗi phát
   hiện có đúng một dòng trong `## Verdict`, kể cả dòng hạ thành `chưa rõ`.
   Phát hiện `bác` chép vào mục `## Phát hiện bị bác` của
   `04-review-<n>.md` theo khung `| # | Mức | file:line | Vấn đề | Bằng chứng bác |`.
3. Chỉ phát hiện `xác nhận` hoặc `chưa rõ` vào `STEP`; phát hiện `bác` không bao giờ giao cho
   `fw-3-implement`.
   Mỗi vòng spawn đúng một `fw-3-implement` mới cho mọi Blocker, Major của vòng đó và mọi Minor của vòng
   đó có file nằm trong `git diff --name-only BASE..HEAD` (file story đã chạm), chỉ khi danh sách đó
   không rỗng (rỗng thì không spawn),
   truyền như bước 5 của B3 với `STEP` là danh sách các phát hiện đó (mỗi mục kèm số `#` reviewer đặt,
   file:line, vấn đề, gợi ý sửa), dòng đầu `LOẠI: phát hiện`; không đánh số lại.
   Trong các phát hiện không bị bác, Minor có file ngoài
   danh sách đó ghi `không sửa: ngoài diff` vào mục `## Minor` của `04-review-<n>.md`.
   Agent sửa mỗi phát hiện bằng một commit mới, test của phát hiện xanh. Agent trả về thì
   ghi ngay vào `04-review-<n>.md` từng phát hiện theo đúng dòng agent trả:
   `<#> xong <hash>` ghi `xong <commit>`, `<#> hỏng <lý do>` ghi `hỏng <lý do>`, chép nguyên như bước 6
   của B3. Blocker hoặc Major
   `hỏng`: dừng và hỏi người dùng làm lại hay dừng, trừ lý do `hỏng không đưa được vào harness` hay
   `hỏng test có sẵn cần đổi kỳ vọng`: không hỏi câu đó mà xử lý theo `## Quyết định khi bị chặn`.
   Minor `hỏng` chỉ ghi, không dừng. Riêng dòng `hỏng test có sẵn cần đổi kỳ vọng: <test>`: xử lý theo
   `## Quyết định khi bị chặn`, ở mọi mức kể cả Minor. Agent trả `lỗi` mà
   không có dòng nào cho các phát hiện: dừng và báo người dùng như bước 6 của B3. Sửa xong thì kiểm diff
   của các commit sửa (không test hay assertion nào bị xoá, skip hay nới lỏng, kể cả luật thay đổi tự quyết
   ở bước 7 của B3); diff có vấn đề thì ghi
   vào `04-review-<n>.md` và nêu trong báo cáo cuối. Vòng này không chạy B5 hay B6, và
   không thêm dòng vào `Bảng bước` của `03-implementation.md` đã xong.
4. Chạy vòng 2 chỉ khi vòng 1 có Blocker hoặc Major không bị bác. Không có vòng 3: còn Blocker hoặc Major
   sau vòng 2 (trừ phát hiện bị bác) thì báo người dùng. Rút gọn theo `Quy mô`: `story-size.md`.

**Ra:** `04-review-<n>.md` gồm: các phát hiện của reviewer, verdict và bằng chứng của mỗi phát hiện trong
mục `## Verdict` theo khung dưới, mục `## Phát hiện bị bác`, và với mỗi phát hiện không bị bác: đã sửa
(commit nào), `hỏng` (lý do) hay không sửa (lý do); Minor ghi trong mục `## Minor` theo khung, cột `#` giữ đúng số
`#` reviewer đặt (cũng là số trong `STEP`):

   ```markdown
   ## Verdict

   | # | Verdict | Bằng chứng |
   |---|---|---|
   | <# của reviewer> | <xác nhận, chưa rõ hoặc bác> | <file:line, đường gọi hoặc input → output> |

   ## Minor

   | # | file:line | Vấn đề | Trạng thái |
   |---|---|---|---|
   | <# của reviewer> | <file:line> | <vấn đề> | xong <commit> |
   ```

Trạng thái Minor: `xong <commit>`, `hỏng <lý do>`, `không sửa: <lý do>`.

## B5. Verify

**Vào:** `04-review-<n>.md` mới nhất.

Build và test chỉ chạy ở bước này, sau B4 kể cả khi B4 không sửa gì: một lần, cộng các lần chạy lại sau mỗi lần
sửa của B5. B3, B4 và agent code không chạy chúng. Hit của comment check không làm B5 đỏ và không mở `Vòng sửa`.

1. Spawn một agent `fw-5-verify` mới (trong plugin: `workflow:fw-5-verify`), không dùng
   `subagent_type: "fork"`. Truyền `REQUIREMENTS` (đường dẫn tuyệt đối tới `01-requirements.md`), `CHECKS` (các
   lệnh trong `Lệnh build và test`, hoặc `không có`), `BASE` và `COMMENT_CHECK`
   (`<Base directory của skill này>/../solution-brainstorm/comment-check.sh`). Session chính không tự chạy lệnh
   kiểm, chỉ chép kết quả agent trả. Rút gọn theo `Quy mô`: `story-size.md`.
2. Ghi lần chạy vào `05-verify.md` ngay khi agent trả về: `HEAD` lúc chạy, từng lệnh, exit code, dòng tóm tắt chép
   từ output, dòng lỗi của lệnh đỏ, và kết quả comment check (exit code, số hit, các dòng hit). Agent ghi
   `không có lệnh kiểm` thì nói rõ trong báo cáo cuối là chưa có lần chạy nào.
3. Có lệnh đỏ: không sang B6, không báo xong. Sửa theo `Vòng sửa` với dòng đầu `LOẠI: verify`, `STEP`
   là các lệnh đỏ (mỗi mục kèm exit code và dòng lỗi). Agent trả `lỗi`: xử lý theo `Vòng sửa`.

**Ra:** `05-verify.md` gồm: các lần chạy (`HEAD`, lệnh, exit code, dòng tóm tắt, dòng lỗi, comment check) và các
lần sửa (mốc, dòng agent trả, kết quả kiểm diff). Ghi `Trạng thái: xong` khi lần chạy mới nhất không có lệnh
đỏ. Lần chạy mới có lệnh đỏ thì bỏ dòng `Trạng thái: xong` đã ghi.

## B6. Bằng chứng

**Vào:** `05-verify.md`.

1. Chỉ chạy khi lần chạy mới nhất trong `05-verify.md` không có lệnh đỏ và có `HEAD` bằng
   `git rev-parse --short HEAD`. Không thì làm B5 trước (chạy lại, hoặc sửa theo `Vòng sửa` nếu đỏ), không
   lấy bằng chứng trên code chưa qua build và test.
2. `01-requirements.md` không có trường `UI` (run cũ): hỏi người dùng giá trị `UI` theo định dạng của B1,
   ghi `UI: <giá trị>` vào `06-evidence.md` thay trường đó (đã có thì dùng lại), không sửa
   `01-requirements.md`. `UI` (trong `01-requirements.md` hoặc ghi ở bước này) là `UI: không`: không spawn
   agent, ghi lần chạy vào `06-evidence.md` với `HEAD` và trạng thái `không có UI`, rồi sang bước 5.
3. Có UI: spawn một `fw-6-evidence` mới (trong plugin: `workflow:fw-6-evidence`), không dùng `subagent_type: "fork"`,
   truyền `REQUIREMENTS`, `BASE`, `EVIDENCE_DIR` = `DIR/evidence/`, `UI` nếu lấy ở bước 2, `DEVICE` = id trong dòng
   `Thiết bị` mà B3 ghi, nếu có (bước 4 chép cả thời gian boot của dòng đó). Session chính không tự quay hay chụp, chỉ
   chép kết quả agent trả. `lỗi working tree bẩn`: liệt kê thay đổi, đề nghị stash hoặc bỏ (không commit), chạy agent
   mới khi đã sạch. `lỗi không có UI`: hỏi `UI` như bước 2 rồi làm lại bước 2. Lỗi khác: thử lại một lần bằng agent mới;
   vẫn lỗi thì ghi vào `06-evidence.md`, dừng, báo người dùng.
4. Ghi lần chạy vào `06-evidence.md`: `HEAD`, `RUN_DIR` agent trả, trạng thái chép nguyên (`video: <file>`,
   `chỉ có ảnh: <lý do>` hoặc `chưa kiểm: <lý do>`) và các file, dòng `Thời gian` agent trả. File không nằm trong
   `RUN_DIR` của lần chạy này (kiểm bằng `ls`) thì bỏ; không còn file nào thì ghi `chưa kiểm: không có file bằng chứng`.
   `chưa kiểm` không chặn và không mở vòng sửa, chỉ đổi lời báo cuối. Trạng thái B6 chỉ ghi vào `06-evidence.md` và báo
   cáo cuối, không ghi vào `01-requirements.md`; file đó không đổi sau B1, trừ dòng `Sửa tại chỗ được đồng ý` của bước 6
   B3 (kể cả khi hỏi ở B4, `Làm tiếp` hay `Vòng sửa`), dòng `Đổi kỳ vọng được đồng ý` của
   `## Đổi kỳ vọng của test có sẵn` và dòng `Tự quyết qua brainstorm` của `## Quyết định khi bị chặn`.
5. Review lần sửa: commit sửa có sau B4, reviewer chưa thấy. Khi B5 có ít nhất một commit sửa hoặc `05-verify.md` có
   dòng `Mốc sửa từ run cũ`: spawn một `fw-4-review` mới, truyền như bước 1 B4 nhưng `BASE` là mốc của lần sửa đầu tiên
   (sớm nhất trong `05-verify.md`, kể cả `Mốc sửa từ run cũ`), để chỉ review các commit sửa. Ghi kết quả vào `### Review
   lần sửa` trong `06-evidence.md`. Không sửa tiếp các phát hiện này, vì không có vòng review thứ 3: còn Blocker hoặc
   Major thì không báo xong, dừng, báo người dùng kèm chúng; Minor vào "Minor đã bỏ qua" của `Báo cáo cuối`. Không có
   commit sửa nào thì không spawn. Rút gọn theo `Quy mô`: `story-size.md`.

**Ra:** `06-evidence.md` gồm: các lần chạy (`HEAD`, `RUN_DIR` nếu có, trạng thái B6, các file, dòng `Thời gian` và
thời gian boot) và `### Review lần sửa` nếu có. Ghi `Trạng thái: xong` khi đã ghi lần chạy và `Review lần sửa` nếu cần.

## Không làm

Không push, không tạo PR, không merge, không viết lại commit đã có. Session chính không tự sửa code: mọi
thay đổi code do `fw-3-implement` làm, mỗi lần một agent.

## Báo cáo cuối

Chạy sau B6, kể cả khi B4 không sửa gì, rồi báo người dùng: nhánh, `BASE`, danh sách commit, từng lệnh và exit code
của lần chạy B5 mới nhất (từ `05-verify.md`), kết quả comment check của lần chạy B5 mới nhất (exit code, số hit, các
dòng hit), trạng thái B6 của lần chạy B6 mới nhất (từ `06-evidence.md`) kèm đường dẫn tuyệt đối tới từng file video
hoặc ảnh để người dùng tự xem, các commit sửa của B5 (từ mốc lần sửa đầu tới `HEAD`) và kết quả `### Review lần sửa`,
Blocker hoặc Major còn lại (không tính phát hiện bị bác), Minor đã bỏ qua (các dòng `hỏng` và `không sửa` trong
mục `## Minor` của các `04-review-<n>.md`, và Minor của `### Review lần sửa`), "Phát hiện bị bác" (các dòng trong mục
`## Phát hiện bị bác` của mọi `04-review-<n>.md`, kèm bằng chứng bác, để người dùng tự xem lại), `Việc phát sinh`,
đường dẫn `DIR`, và lệnh `git push -u origin <nhánh>` để họ tự push. Báo cáo có một khối riêng chép nguyên mọi dòng
`Tự quyết qua brainstorm` trong `Các quyết định` của `01-requirements.md`, kèm history, để người dùng chép vào PR
body.
Trạng thái B6 là `chưa kiểm: <lý do>` thì báo "chờ kiểm UI" kèm lý do, không báo xong.
