---
name: feature-workflow
description: Làm trọn một story hoặc tính năng, từ lúc chốt yêu cầu tới khi code đã được review độc lập và commit local. Dùng khi người dùng gõ /feature-workflow, yêu cầu rõ kiểu "chạy quy trình feature", "chạy quy trình story". Không dùng cho yêu cầu tính năng thông thường, sửa vài dòng, hay điều tra bug đã xảy ra.
---

# Feature Workflow (7 bước)

Làm một story theo 7 bước cố định: chốt yêu cầu, tìm giải pháp, lập kế hoạch, code, verify (build và
test), review rồi sửa, lấy bằng chứng UI (video hoặc ảnh của UI đã đổi) khi người dùng yêu cầu. Mỗi bước
ghi một file, và bước sau chỉ chạy khi đã đọc được file của bước trước.

Câu mở đầu: "Tôi đang dùng skill feature-workflow, gồm 7 bước."

## Khởi tạo

- `STORY` = `$ARGUMENTS`. Rỗng thì hỏi người dùng muốn làm gì, không đoán.
- Auto pilot: chỉ bật khi người dùng viết rõ `auto pilot` hoặc token `auto` riêng trong `$ARGUMENTS` hay một
  câu trả lời B1, không tự đoán. Bật thì B1 ghi dòng `auto pilot` vào `01-requirements.md`, bỏ cụm đó khỏi `STORY`.
- Story là bug đã xảy ra, hoặc chỉ cần sửa 1-2 dòng: nói ra và hỏi có muốn làm trực tiếp, bỏ quy trình không.
- Có Jira key (kể cả nằm trong URL): dùng skill `jira-lookup` lấy title và description làm `STORY`.
- Phân loại kết quả bàn giao theo ý định, không theo từ khoá, bằng [`deliverable-routing.md`](deliverable-routing.md)
  (`${CLAUDE_SKILL_DIR}/deliverable-routing.md`) trước khi tạo nhánh hay chạy B1; chỉ loại `code` đi tiếp.
- `DIR`: theo [`ticket-dir.md`](ticket-dir.md) (`${CLAUDE_SKILL_DIR}/ticket-dir.md`), dùng `SLUG` bên dưới.
- `SLUG`: Jira key nếu có; `STORY` trùng tên một thư mục trong `<ROOT><PROJECT>/` hoặc `<repo root>/.workflows/`
  thì dùng tên đó; còn lại kebab-case tối đa 4 từ. `DIR` không có file thì theo mục `Chuyển ticket cũ` của
  `ticket-dir.md` trước. `DIR` đã có file, hoặc nhánh `feature/<SLUG>` đã tồn tại: hỏi muốn làm tiếp (theo mục
  `Làm tiếp` của `resume.md`), đặt slug mới, hay chạy lại từ đầu (ghi đè file; nhánh cũ do người dùng tự xoá/đổi tên trước).
  Chạy lại mà `04-implementation.md` cũ có `BASE` và `BASE..HEAD` còn commit trên nhánh hiện tại: liệt kê
  các commit đó và hỏi người dùng giữ hay bỏ trước khi ghi đè. Không ghi đè im lặng.
- `git status --porcelain` có thay đổi chưa commit: liệt kê, hỏi người dùng commit hoặc stash trước, không
  commit lẫn chúng. Người dùng chọn làm tiếp thì theo bước 2 của `resume.md` thay cho dòng này.

## Session chính là coordinator

Session chính chỉ hỏi người dùng, giao việc cho subagent, ghi trạng thái trong `DIR` và báo cáo. Bảng việc →
agent và khung trả về: [`coordinator.md`](coordinator.md) (`${CLAUDE_SKILL_DIR}/coordinator.md`).

- Được làm: hỏi người dùng (B1), spawn agent, ghi file Ra vào `DIR` từ text agent trả, báo cáo.
- Được chạy lệnh git ngắn chỉ trả tên file hay hash: `git status --porcelain`, `git log --oneline`,
  `git diff --name-only`.
- Cấm: không đọc source, không đọc nội dung `git diff`, không sửa code, không chạy build hay test, không nạp
  skill chuẩn. Việc đó là của agent trong bảng.
- Ngoại lệ chỉ cho B1: session chính tự tra (Grep, Glob, Read source, `platforms.md`, chuẩn), không giới hạn lượng
  đọc, và ghi dữ kiện kèm file:line vào `01-requirements.md` ngay khi tìm thấy, vì kết quả tra quyết định câu hỏi
  kế; giao subagent thì mất chi tiết và tốn một vòng. B2-B7 giữ dòng `Cấm`.

## Luật chuyển bước

Hội thoại dài sẽ bị tóm tắt và mất chi tiết; file trong `DIR` thì không. Vì vậy:

- Mỗi bước có **Vào** (file phải đọc trước khi làm) và **Ra** (file phải ghi trước khi sang bước sau).
- Dòng đầu của file Ra là `Trạng thái: xong`. Chỉ ghi dòng này khi mọi mục của file đã có nội dung.
- Trước khi làm bước N, đọc file Ra của bước N-1. Thiếu file hoặc thiếu dòng trạng thái thì làm lại bước
  N-1, không đoán nội dung của nó.
- Xong mỗi bước, báo người dùng một dòng: bước nào xong, file nào.
- Giữ context của session chính nhỏ: từ B2 (B1: xem ngoại lệ ở mục coordinator), việc tìm kiếm hay đọc nhiều file giao
  subagent `Explore` và chỉ nhận về bản tóm tắt có file:line; output dài của lệnh chỉ giữ dòng tóm tắt và các dòng
  lỗi.
- Trả lời giữa run mâu thuẫn với `Kết quả bàn giao`: theo `## Mâu thuẫn giữa run` của `deliverable-routing.md`.
- Rút gọn theo `Quy mô` của B1: `${CLAUDE_SKILL_DIR}/story-size.md`; việc bỏ ghi `bỏ qua: <lý do>`,
  `Làm tiếp` coi là xong.
- Retry trên Opus: giao lại cho `fw-4-implement` một dòng, phát hiện hay mục đã `hỏng` (ở B4, B6,
  `Vòng sửa`, `Làm tiếp` hay `Quyết định khi bị chặn`) thì spawn agent đó với tham số `model: "opus"`; mục
  chưa từng `hỏng` dùng model của agent.

## Làm tiếp

Làm tiếp run cũ (`/feature-workflow <SLUG>`): đọc [`resume.md`](resume.md) (`${CLAUDE_SKILL_DIR}/resume.md`);
`DIR` có `05-review-<n>.md`: B5-B7 theo [`legacy-resume.md`](legacy-resume.md) (`${CLAUDE_SKILL_DIR}/legacy-resume.md`).

## Vòng sửa

Luật sửa lệnh đỏ của bước verify; B7 không có vòng sửa. "Xong", "xanh", "đã sửa" chỉ đúng khi vừa chạy lại; kết
quả cũ hay lời tự đánh giá không tính. File của bước là file của bước gọi `Vòng sửa` (B5 gọi với `05-verify.md`,
verify sau sửa của B6 gọi với `06-review.md`).

- Trước khi spawn, ghi `HEAD` lúc đó vào file của bước làm mốc của lần sửa. Spawn một `fw-4-implement`
  mới, truyền như bước 5 của B4 với `STEP` là các mục đỏ của bước (mỗi mục kèm exit code và dòng lỗi),
  dòng đầu `LOẠI: verify` (`${CLAUDE_SKILL_DIR}/b4-code.md`).
- Ghi lần sửa và các dòng agent trả (`<#> xong <hash>`, `<#> hỏng <lý do>`, chép nguyên `<hash>` kể cả dạng
  `<refactor-hash>+<hash>`) vào file của bước, cùng khối `Cải thiện` của agent (mục `## Cải thiện` trong lần sửa của
  file của bước) và từng dòng `Việc phát sinh` của agent, chép nguyên (giữ tag `[lỗi thời]`, mục `## Việc phát sinh`
  trong lần sửa của file của bước), rồi giao kiểm diff của lần sửa cho một `fw-5-review-check` mới (trong plugin:
  `workflow:fw-5-review-check`) với `LOẠI: diff-check`, `BASE` là mốc, `REQUIREMENTS`, `COMMENT_POLICY`, `STANDARDS` và
  `ITEMS` (các mục đã sửa). Agent chạy `git diff <mốc>..HEAD` và kiểm như bước 7 của B4 (không test hay assertion nào bị
  xoá, skip hay nới lỏng, trừ ngoại lệ ở `## Đường cũ bị thay` của `legacy-refactoring`, không file nào nằm ngoài yêu
  cầu, kể cả luật thay đổi tự quyết ở bước 7 của B4) (`${CLAUDE_SKILL_DIR}/b4-code.md`); session chính không đọc diff.
  Agent trả vấn đề: ghi vào file của bước. Diff có vấn đề: ghi vào file của bước, không chạy lại, dừng và báo người
  dùng, không báo xong. Agent trả `ổn` là diff ổn. Diff ổn thì chạy lại verify của bước gọi bằng một `fw-6-verify` mới.
  Agent sửa trả có mục `<#> hỏng` thì vẫn chạy lại để có kết quả mới; lần sửa đó vẫn tính vào giới hạn.
- Tối đa 2 lần sửa, đếm trong file của bước. Sau 2 lần sửa vẫn đỏ thì dừng và báo người dùng lỗi kèm output.
- Mục `hỏng không đưa được vào harness` hoặc `hỏng test có sẵn cần đổi kỳ vọng`: trước lần sửa sau, xử lý
  theo `## Quyết định khi bị chặn` của `blocker-decision.md`; mục giao lại vẫn là lần sửa đó.
  Người dùng không chọn phương án nào thì dừng và báo người dùng.
- `fw-4-implement` của vòng sửa trả `lỗi` mà không có dòng `<#>` nào: dừng và báo người dùng như bước 6
  của B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`).
- Agent trả `lỗi` vì working tree bẩn: liệt kê thay đổi, đề nghị người dùng stash hoặc bỏ, không commit
  nó; chỉ chạy lại bằng agent mới khi working tree đã sạch. Lỗi khác: chạy lại một lần bằng agent mới;
  vẫn lỗi thì dừng và báo người dùng.
- Không viết "should pass", "looks correct" khi không kèm output. Lint sạch không thay build hay test.
  Test của mục mà agent code chạy không thay lần chạy của B5; `fw-5-review` review tĩnh, không chạy lệnh
  build hay test nào.

## Đổi kỳ vọng của test có sẵn

Có đề xuất đổi assertion, expected value hay hành vi mà một test có sẵn kiểm: đọc
[`test-expectation-change.md`](test-expectation-change.md) (`${CLAUDE_SKILL_DIR}/test-expectation-change.md`) rồi làm theo.

## Quyết định khi bị chặn

Dòng `hỏng test có sẵn cần đổi kỳ vọng`, `hỏng không đưa được vào harness` hay phát hiện `đổi ý định`: đọc
[`blocker-decision.md`](blocker-decision.md) (`${CLAUDE_SKILL_DIR}/blocker-decision.md`) trước khi hỏi người dùng.

## B1. Chốt yêu cầu

**Vào:** `STORY`.

Trước câu hỏi đầu tiên, nhận diện nền tảng qua `platforms.md` theo `standards-lookup.md` (đường dẫn: `<Base directory
của skill này>/../solution-brainstorm/standards-lookup.md`; không có thì Glob
`**/solution-brainstorm/standards-lookup.md`) và đọc chuẩn tìm được, rồi đọc [`b1-questions.md`](b1-questions.md) (cùng
thư mục, `${CLAUDE_SKILL_DIR}/b1-questions.md`). Session chính tự nhận diện và đọc chuẩn theo ngoại lệ ở
`## Session chính là coordinator`, rồi ghi đường dẫn vào `Chuẩn áp dụng`. File này giữ số câu mỗi vòng, số lựa chọn,
luật lựa chọn, khung câu hỏi và cú pháp trả lời; mỗi câu hỏi viết theo `## Question card` của file đó.

Phỏng vấn người dùng theo cây quyết định, như skill grilling: mỗi vòng hỏi mọi câu đã đủ điều kiện để
hỏi, chờ trả lời rồi mới tính vòng sau. Người trả lời có thể gần như không biết gì về code, nên:

- Mọi sự thật có trong code do session chính tra và trả lời. Chỉ hỏi những gì người dùng phải quyết định.
- Story sửa code lệch chuẩn hoặc lẫn trách nhiệm (`## Code cũ bị chạm` của `<Base directory của skill
  này>/../legacy-refactoring/SKILL.md`): mặc định là characterization test rồi refactor phần chạm tới. Chỉ khi người
  dùng chọn sửa tại chỗ tối thiểu cho một vùng thì ghi vào `Các quyết định` dòng `Sửa tại chỗ được đồng ý: <file hoặc
  vùng>`; không có dòng đó nghĩa là không đồng ý.
- Với mỗi constant, flag, config key hay rule story đổi hoặc đặt sau toggle, session chính grep **mọi** tham chiếu
  (production code, UI, service, test, config/JSON): tìm tên đầy đủ hoặc import trước, rồi literal value khi code
  chép giá trị (ví dụ `5 * 60`, `300_000`). Ghi từng chỗ dùng kèm file:line vào mục file hoặc khu vực liên quan của
  `01-requirements.md`, đánh dấu in scope hoặc out of scope kèm lý do.
- Code nêu làm mẫu: session chính đối chiếu mẫu với **Anti-patterns** và **Outdated signals** của nền
  tảng trong `platforms.md` và chuẩn, và ghi file:line; mẫu lỗi thời ghi vào mục file hoặc khu vực liên quan của
  `01-requirements.md` với nhãn `không copy` kèm file:line.

Trước khi trình bản tóm tắt, AC có từ như "giống", "đúng", "đẹp", "không bị đè" mà không có cách đo
thì viết lại thành điều kiện đo được (con số, mốc so, kịch bản kiểm).

Story có UI khi nó đổi thứ người dùng thấy được: màn hình app, trang web, kể cả CLI và TUI. Tự điền
trường `UI` khi code và story đã rõ nền tảng, màn hình hay luồng đổi và cách mở tới đó; thiếu điều nào thì hỏi người dùng.

Trường `Bằng chứng UI` là `Bằng chứng UI: <không | video | ảnh>`, mặc định `không`: chỉ đặt `video` hay `ảnh`
khi người dùng yêu cầu rõ quay video hay chụp ảnh trong `STORY` hoặc một câu trả lời; không có câu hỏi riêng
cho trường này. `UI: không` thì luôn `Bằng chứng UI: không`.

Khi `Bằng chứng UI` khác `không`, hoặc một AC cần thiết bị, emulator, browser, tài khoản test, dịch vụ ngoài hay người
kiểm, B1 hỏi trong cùng vòng (mỗi câu theo `## Question card` của `b1-questions.md`): thiết bị hoặc emulator nào (hay có
sẵn không); tài khoản test hay môi trường nào; cách đưa config hoặc feature flag cho app (JSON local, remote config,
build flag, ...). Ghi câu trả lời vào mục `Môi trường chạy` của `01-requirements.md`. Không ghi secret: chỉ ghi "người
dùng cung cấp lúc chạy" hoặc tên env var. Story không cần gì trong số đó thì ghi `Môi trường chạy: không cần`.

Còn quyết định mở thì hỏi thêm vòng; câu trả lời mơ hồ cũng tính là quyết định còn mở: hỏi tiếp đúng câu đó, không
đoán. Khi không còn quyết định nào mở, trình bản tóm tắt yêu cầu và chờ người dùng xác nhận. Bản tóm tắt có dòng nền tảng và
chuẩn đã nhận diện; người dùng sửa thì dùng chuẩn họ chọn, tìm đường dẫn tuyệt đối của nó theo bước 2 của
`standards-lookup.md`. Bản tóm tắt có dòng `UI` và dòng `Bằng chứng UI` để người dùng xác nhận cùng. Bản tóm tắt có dòng
`Kết quả bàn giao: <loại>: <output cụ thể>`, dòng `Quy mô: <nhỏ|vừa|lớn> - <lý do>` và dòng `Các bước` (theo
`story-size.md`) để người dùng xác nhận cùng. Bản tóm tắt có danh sách chỗ dùng ở trên để người dùng thấy chỗ nào đổi,
chỗ nào không. Chưa xác nhận thì không sang B2.

**Ra:** `01-requirements.md` gồm: mục tiêu; dòng `Kết quả bàn giao: <loại>: <output cụ thể>`; trường `Quy mô:
<nhỏ|vừa|lớn> - <lý do>`; dòng `Các bước`; bảng AC theo khung dưới; trường `UI`; trường `Bằng chứng UI`; mục `Môi trường
chạy`; ngoài phạm vi; các quyết định (câu hỏi và câu trả lời, kèm dòng `Sửa tại chỗ được đồng ý` nếu có); impact và rủi
ro bug; file hoặc khu vực liên quan (kèm danh sách chỗ dùng ở trên và các mẫu `không copy`, nếu có); mục `Lệnh build và
test` (mọi lệnh build, test và check của repo); ràng buộc bất biến người dùng nêu, nếu có; mục `Chuẩn áp dụng` ghi những
gì `standards-lookup.md` bảo ghi (nền tảng, đường dẫn tuyệt đối tới chuẩn hoặc `không có`, thứ tự ưu tiên).

```markdown
| # | AC |
|---|---|
| 1 | <điều kiện đo được> |
```

Trường `UI` là `UI: không`, hoặc `UI: <nền tảng>: <màn hình/luồng đổi>, <cách mở tới đó>`; B7 dựa vào
nó và `Bằng chứng UI` để quyết định có lấy bằng chứng UI hay không. Bảng AC còn ô trống, hoặc thiếu trường `UI` thì chưa
ghi `Trạng thái: xong` và chưa sang B2.

Build và test không làm AC: chúng thuộc mục `Lệnh build và test`, chạy riêng một lần sau khi code xong.
Bảng AC chỉ ghi hành vi thấy được.

## B2. Tìm giải pháp

**Vào:** `01-requirements.md`.

Gọi Skill `solution-brainstorm` (trong plugin: `workflow:solution-brainstorm`). Dòng đầu của args là
`CALLER: feature-workflow`; tiếp theo là dòng `SIZE: <nhỏ|vừa|lớn>` (chỉ mức của dòng `Quy mô` trong
`01-requirements.md`, phần trước ` - `, không kèm lý do), rồi tóm tắt yêu cầu và đường dẫn tuyệt đối tới
`01-requirements.md`.
Rút gọn theo `Quy mô`: `story-size.md`.

Sau khi ghi `02-solution.md`: `01-requirements.md` có dòng `auto pilot` thì sang B3 không dừng (B3 bước 1 chọn theo
luật). Không có thì dừng, trình các phương án giữ lại (tên, Total, đánh đổi chính, `Recommendation`) và hỏi người dùng
chọn một. Trả lời không phải một phương án thì hỏi lại; không trả lời thì dừng và báo cáo, không dùng luật của B3 bước 1
thay. Khi chọn, ghi `Người dùng chọn: <phương án>` vào `02-solution.md`; chưa có dòng đó thì chưa sang B3.

**Ra:** `02-solution.md` gồm: bảng các phương án giữ lại kèm Total, bảng điểm theo tiêu chí, các phương án chi tiết, và
khuyến nghị, chép từ output của brainstorm; cộng dòng `Người dùng chọn: <phương án>` khi không có `auto pilot`.

## B3. Lập kế hoạch

**Vào:** `02-solution.md`, và `01-requirements.md` để lấy acceptance criteria, `Chuẩn áp dụng` và `Quy mô`.

0. `02-solution.md` có dòng `Người dùng chọn: <phương án>`: dùng phương án đó, bỏ bước 1, dù nó khác
   `Recommendation`. Không có dòng đó và không `auto pilot`: quay lại B2, không chọn thay người dùng.
1. Trong các phương án có tiêu chí #4 (Extensibility) và #7 (Maintainability) đều ≥ 4, chọn phương án có #4+#7 cao nhất;
  hoà thì Total cao hơn thắng, vẫn hoà thì theo luật hoà ở `## Weights` của `<Base directory của skill
  này>/../solution-brainstorm/templates.md`. Không phương án nào đạt thì dừng và hỏi người dùng.
2. Viết 3-5 câu đánh giá vì sao phương án này giữ dự án dễ maintain và dễ mở rộng về lâu dài, và chỗ nào
   có thể thành nợ. Phương án chọn ở bước 1 khác phương án trong `Recommendation` của `02-solution.md`
   thì thêm một câu nêu lý do lệch vào đánh giá này; luật chọn ở bước 1 không đổi.
3. Phương án đã chọn chưa có phần chi tiết (layers/files, skeleton) trong `02-solution.md`: phần đó viết
   trước khi lập bảng bước.
4. Giao `fw-3-plan` (trong plugin: `workflow:fw-3-plan`) viết `03-plan.md` cùng bước 1-3 và chia lô; review
   kế hoạch theo `Quy mô` và xử lý phát hiện theo [`plan-review.md`](plan-review.md) (cùng thư mục,
   `${CLAUDE_SKILL_DIR}/plan-review.md`). Ghi `Trạng thái: xong` chỉ khi `03-plan.md` không còn Blocker hay Major mở.

**Ra:** `03-plan.md` gồm: phương án đã chọn và điểm; đánh giá maintain và mở rộng; thiết kế nếu phải tự viết; dòng `Số
lô`; `Bảng bước`; `Việc phát sinh`; mục `## Review kế hoạch` (kết quả review hoặc dòng `bỏ qua:`).

## B4. Code

**Vào:** `03-plan.md`, và `01-requirements.md` để lấy acceptance criteria, ràng buộc, `Chuẩn áp dụng` và
mục `Lệnh build và test`.

Làm theo [`b4-code.md`](b4-code.md) (`${CLAUDE_SKILL_DIR}/b4-code.md`) khi vào bước này.

**Ra:** `04-implementation.md` gồm: phương án đã chọn; nhánh; `BASE`; dòng `Số lô`; `Bảng bước` với mọi dòng
`xong`; `Việc phát sinh`; `## Cải thiện`; danh sách commit (`git log --oneline BASE..HEAD`).

## B5. Verify

**Vào:** `04-implementation.md`.

Làm theo [`b5-verify.md`](b5-verify.md) (`${CLAUDE_SKILL_DIR}/b5-verify.md`) khi vào bước này.

**Ra:** `05-verify.md` gồm: các lần chạy (`HEAD`, lệnh, exit code, dòng tóm tắt, dòng lỗi, comment check) và các
lần sửa (mốc, dòng agent trả, kết quả kiểm diff, `## Cải thiện`, `## Việc phát sinh`). Ghi `Trạng thái: xong` khi lần chạy
mới nhất không có lệnh đỏ. Lần chạy mới có lệnh đỏ thì bỏ dòng `Trạng thái: xong` đã ghi.

## B6. Review và sửa

**Vào:** `05-verify.md` có `Trạng thái: xong`, và `04-implementation.md` để lấy `BASE`.

Làm theo [`b6-review.md`](b6-review.md) (`${CLAUDE_SKILL_DIR}/b6-review.md`) khi vào bước này.

**Ra:** `06-review.md` gồm: các phát hiện của reviewer, verdict và bằng chứng của mỗi phát hiện trong
mục `## Verdict` theo khung `## Verdict` và `## Minor` trong `b6-review.md`, mục `## Phát hiện bị bác`, và với
mỗi phát hiện không bị bác: đã sửa (commit nào), `hỏng` (lý do) hay không sửa (lý do); Minor ghi trong mục
`## Minor` theo khung, cột `#` giữ đúng số
`#` reviewer đặt (cũng là số trong `STEP`); dòng `Mốc sửa: <hash>` và dòng `Kiểm diff: <ổn hoặc vấn đề>` khi có commit
sửa; `## Cải thiện`; `## Việc phát sinh`; `## Verify sau sửa` (các lần chạy và các lần sửa). Ghi `Trạng thái: xong` khi
không có commit sửa (`HEAD` bằng `Mốc sửa`, hoặc không có `Mốc sửa`),
hoặc lần chạy mới nhất trong `## Verify sau sửa` không có lệnh đỏ.

## B7. Bằng chứng

**Vào:** `06-review.md` có `Trạng thái: xong` (run bố cục cũ: theo `legacy-resume.md`).

Làm theo [`b7-evidence.md`](b7-evidence.md) (`${CLAUDE_SKILL_DIR}/b7-evidence.md`) khi vào bước này.

**Ra:** `07-evidence.md` gồm: các lần chạy (`HEAD`, `RUN_DIR` nếu có, trạng thái B7, các file, dòng `Thời gian` và
thời gian boot). Ghi `Trạng thái: xong` khi đã ghi lần chạy.

## Không làm

Không push, không tạo PR, không merge, không viết lại commit đã có. Session chính không tự sửa code: mọi
thay đổi code do `fw-4-implement` làm, mỗi lần một agent.

## Báo cáo cuối

Chạy sau B7, kể cả khi B6 không sửa gì, rồi báo người dùng: nhánh, `BASE`, danh sách commit, từng lệnh và exit code
của lần verify mới nhất (`## Verify sau sửa` của `06-review.md` nếu có, không thì `05-verify.md`),
kết quả comment check của lần verify mới nhất (exit code, số hit, các
dòng hit), trạng thái B7 của lần chạy B7 mới nhất (từ `07-evidence.md`) kèm đường dẫn tuyệt đối tới từng file video
hoặc ảnh để người dùng tự xem, các commit sửa của B5 (từ mốc lần sửa đầu tới `HEAD`) và của B6 (từ `Mốc sửa` tới `HEAD`),
Blocker hoặc Major còn lại (không tính phát hiện bị bác), Minor đã bỏ qua (các dòng `hỏng` và `không sửa` trong
mục `## Minor` của `06-review.md`), "Phát hiện bị bác" (các dòng trong mục
`## Phát hiện bị bác` của `06-review.md`, kèm bằng chứng bác, để người dùng tự xem lại), `Việc phát sinh`,
`Cải thiện` (các dòng `## Cải thiện` của `04-implementation.md`, `06-review.md` và các lần sửa của
`05-verify.md`, mỗi cải thiện một dòng),
các dòng `đổi ý định: <phương án> (người dùng chọn)`, đường dẫn `DIR`, và lệnh `git push -u origin <nhánh>` để họ
tự push. Báo cáo có một khối riêng chép nguyên mọi dòng `Tự quyết qua brainstorm` trong `Các quyết định` của
`01-requirements.md`, kèm history, để người dùng chép vào PR
body.
Trạng thái B7 là `chưa kiểm: <lý do>` thì báo "chờ kiểm UI" kèm lý do, không báo xong. Run bố cục cũ lấy nguồn
theo bảng map của `legacy-resume.md`, kèm dòng `chưa review` nếu có.
`Việc phát sinh` của `04-implementation.md`, `06-review.md` và các lần sửa của `05-verify.md` có dòng
bắt đầu bằng `[lỗi thời]` thì ghi `DIR/cleanup-issue.md` theo khung `## Task / Chore` của
`<Base directory của skill này>/../issue-writing/templates.md`, dòng đầu `# <Title>` (động từ + đối tượng), thân
lấy file, pattern, chuẩn thay thế từ các dòng đó, rồi báo đường dẫn và tiêu đề; không có dòng nào thì không ghi
file và không có dòng đó. Không tự tạo issue.
