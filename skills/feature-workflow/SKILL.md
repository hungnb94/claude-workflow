---
name: feature-workflow
description: Làm trọn một story hoặc tính năng, từ lúc chốt yêu cầu tới khi code đã được review độc lập và commit local. Dùng khi người dùng gõ /feature-workflow, yêu cầu rõ kiểu "chạy quy trình feature", "chạy quy trình story". Không dùng cho yêu cầu tính năng thông thường, sửa vài dòng, hay điều tra bug đã xảy ra.
---

# Feature Workflow (7 steps)

Làm một story theo 7 bước cố định: chốt yêu cầu, tìm giải pháp, lập kế hoạch, code, verify (build và
test), review rồi sửa, lấy bằng chứng UI (video hoặc ảnh của UI đã đổi) khi người dùng yêu cầu. Mỗi bước
ghi một file, và bước sau chỉ chạy khi đã đọc được file của bước trước.

Câu mở đầu: "I am using the feature-workflow skill, 7 steps."

The output follows the user's language. Keep technical terms in English. Fixed labels stay in English.

## Setup

- `STORY` = `$ARGUMENTS`. Rỗng thì hỏi người dùng muốn làm gì, không đoán.
- Dòng đầu của args là `AGREED REQUIREMENTS: requirements-interview`: yêu cầu đã được người dùng xác nhận; lấy `STORY`
  và làm B1 theo [`agreed-requirements.md`](agreed-requirements.md) (`${CLAUDE_SKILL_DIR}/agreed-requirements.md`).
- Dòng đầu của args là `CHOSEN SOLUTION: solution-brainstorm`: người dùng đã chọn phương án; làm theo
  [`chosen-solution.md`](chosen-solution.md) (`${CLAUDE_SKILL_DIR}/chosen-solution.md`).
- Auto pilot: chỉ bật khi người dùng viết rõ `auto pilot` hoặc token `auto` riêng trong `$ARGUMENTS` hay một
  câu trả lời B1, không tự đoán. Bật thì B1 ghi dòng `auto pilot` vào `01-requirements.md`, bỏ cụm đó khỏi `STORY`.
- Story là bug đã xảy ra, hoặc chỉ cần sửa 1-2 dòng: nói ra và hỏi có muốn làm trực tiếp, bỏ quy trình không.
- Có Jira key (kể cả nằm trong URL): dùng skill `jira-lookup` lấy title và description làm `STORY`.
- Phân loại kết quả bàn giao theo ý định, không theo từ khoá, bằng [`deliverable-routing.md`](deliverable-routing.md)
  (`${CLAUDE_SKILL_DIR}/deliverable-routing.md`) trước khi tạo nhánh hay chạy B1; chỉ loại `code` đi tiếp.
- Session đang ở plan mode: chạy B1-B3 trong plan file rồi dừng ở `ExitPlanMode` theo
  [`plan-mode.md`](plan-mode.md) (`${CLAUDE_SKILL_DIR}/plan-mode.md`); file đó thắng các luật ghi `DIR` bên dưới.
- `DIR`: theo [`ticket-dir.md`](ticket-dir.md) (`${CLAUDE_SKILL_DIR}/ticket-dir.md`), dùng `SLUG` bên dưới.
- `SLUG`: Jira key nếu có; `STORY` trùng tên một thư mục trong `<ROOT><PROJECT>/` hoặc `<repo root>/.workflows/`
  thì dùng tên đó; còn lại kebab-case tối đa 4 từ. `DIR` không có file thì theo mục `Moving an old ticket` của
  `ticket-dir.md` trước. `DIR` đã có file, hoặc nhánh `feature/<SLUG>` đã tồn tại: hỏi muốn làm tiếp (theo mục
  `Resume` của `resume.md`), đặt slug mới, hay chạy lại từ đầu (ghi đè file; nhánh cũ do người dùng tự xoá/đổi tên
  trước). Chạy lại mà `04-implementation.md` cũ có `BASE` và `BASE..HEAD` còn commit trên nhánh hiện tại: liệt kê
  các commit đó và hỏi người dùng giữ hay bỏ trước khi ghi đè. Không ghi đè im lặng.
- `git status --porcelain` có thay đổi chưa commit: liệt kê, hỏi người dùng commit hoặc stash trước, không
  commit lẫn chúng. Người dùng chọn làm tiếp thì theo bước 2 của `resume.md` thay cho dòng này.

## The main session is the coordinator

The main session only asks the user, hands work to subagents, records state in `DIR`, and reports. Work → agent table
và khung trả về: [`coordinator.md`](coordinator.md) (`${CLAUDE_SKILL_DIR}/coordinator.md`).

- Được làm: hỏi người dùng (B1), spawn agent, ghi Out file vào `DIR` từ text agent trả, báo cáo.
- Được chạy lệnh git ngắn chỉ trả tên file hay hash: `git status --porcelain`, `git log --oneline`,
  `git diff --name-only`.
- Forbidden: the main session does not read source, does not read `git diff` content, does not edit code,
  does not run builds or tests, does not load standards skills. Việc đó là của agent trong bảng.
- Exception for B1 only (trong lúc chạy skill `requirements-interview` và step 2 of B1): session chính tự tra (Grep,
  Glob, Read source, `platforms.md`, chuẩn), không giới hạn lượng đọc, và ghi dữ kiện kèm file:line vào
  `01-requirements.md` ngay khi tìm thấy, vì kết quả tra quyết định câu hỏi kế; giao subagent thì mất chi tiết và tốn
  một vòng. B2-B7 giữ dòng `Forbidden`.

## Step transitions

Hội thoại dài sẽ bị tóm tắt và mất chi tiết; file trong `DIR` thì không. Vì vậy:

- Mỗi bước có **In** (file phải đọc trước khi làm) và **Out** (file phải ghi trước khi sang bước sau).
- Dòng đầu của Out file là `Status: done`. Chỉ ghi dòng này khi mọi mục của file đã có nội dung.
- Trước khi làm bước N, đọc Out file của bước N-1. Thiếu file hoặc thiếu dòng trạng thái thì làm lại bước
  N-1, không đoán nội dung của nó.
- Xong mỗi bước, báo người dùng một dòng: bước nào xong, file nào.
- Giữ context của session chính nhỏ: từ B2 (B1: xem ngoại lệ ở mục coordinator), việc tìm kiếm hay đọc nhiều file giao
  subagent `Explore` và chỉ nhận về bản tóm tắt có file:line; output dài của lệnh chỉ giữ dòng tóm tắt và các dòng
  lỗi.
- Trả lời giữa run mâu thuẫn với `Deliverable`: theo `## Mid-run conflict` của `deliverable-routing.md`.
- Rút gọn theo `Story size` của B1: `${CLAUDE_SKILL_DIR}/story-size.md`; việc bỏ ghi `skipped: <reason>`,
  `Resume` coi là xong.
- Retry on Opus: giao lại cho `fw-4-implement` một dòng, phát hiện hay mục đã `failed` (ở B4, B6,
  `Fix loop`, `Resume` hay `Blocker decisions`) thì spawn agent đó với tham số `model: "opus"`; mục
  chưa từng `failed` dùng model của agent.

## Resume

Làm tiếp run cũ (`/feature-workflow <SLUG>`): đọc [`resume.md`](resume.md) (`${CLAUDE_SKILL_DIR}/resume.md`).
Bước 1 của file đó dừng run do bản plugin cũ tạo (`01-requirements.md` không có heading `## Applied standards`).

## Fix loop

Luật sửa lệnh đỏ của bước verify; B7 không có vòng sửa. "Xong", "xanh", "đã sửa" chỉ đúng khi vừa chạy lại; kết
quả cũ hay lời tự đánh giá không tính. File của bước là file của bước gọi `Fix loop` (B5 gọi với `05-verify.md`,
verify sau sửa của B6 gọi với `06-review.md`).

- Trước khi spawn, ghi `HEAD` lúc đó vào file của bước làm mốc của lần sửa. Spawn một `fw-4-implement`
  mới, truyền như step 5 of B4 với `STEP` là các mục đỏ của bước (mỗi mục kèm exit code và dòng lỗi),
  dòng đầu `KIND: verify` (`${CLAUDE_SKILL_DIR}/b4-code.md`).
- Ghi lần sửa và các dòng agent trả (`<#> done <hash>`, `<#> failed <reason>`, chép nguyên `<hash>` kể cả dạng
  `<refactor-hash>+<hash>`) vào file của bước, cùng khối `Improvements` của agent (mục `## Improvements` trong lần sửa
  của
  file của bước) và từng dòng `Follow-up work` của agent, chép nguyên (giữ tag `[outdated]`, mục `## Follow-up work`
  trong lần sửa của file của bước), rồi chạy lại verify của bước gọi bằng một `fw-5-verify` mới. Không kiểm diff
  giữa hai bước đó; session chính không đọc diff. Commit sửa của B5 được `fw-6-review` review ở B6; commit sửa
  sau review B6 chỉ qua verify và được liệt kê ở dòng `not reviewed` của `Final report`.
  Agent sửa trả có mục `<#> failed` thì vẫn chạy lại để có kết quả mới; lần sửa đó vẫn tính vào giới hạn.
- Tối đa 2 lần sửa, đếm trong file của bước. Sau 2 lần sửa vẫn đỏ thì dừng và báo người dùng lỗi kèm output.
- Mục `failed cannot enter the test harness` hoặc `failed existing test needs a new expectation`: trước lần sửa sau, xử
  lý
  theo `## Blocker decisions` của `blocker-decision.md`; mục giao lại vẫn là lần sửa đó.
  Người dùng không chọn phương án nào thì dừng và báo người dùng.
- `fw-4-implement` của vòng sửa trả `error` mà không có dòng `<#>` nào: dừng và báo người dùng như step 6
  of B4 (`${CLAUDE_SKILL_DIR}/b4-code.md`).
- Agent trả `error` vì working tree bẩn: liệt kê thay đổi, đề nghị người dùng stash hoặc bỏ, không commit
  nó; chỉ chạy lại bằng agent mới khi working tree đã sạch. Lỗi khác: chạy lại một lần bằng agent mới;
  vẫn lỗi thì dừng và báo người dùng.
- Không viết "should pass", "looks correct" khi không kèm output. Lint sạch không thay build hay test.
  B4 và sửa phát hiện ở B6 không chạy test nào; ở `KIND: verify` agent code chỉ chạy riêng file test đỏ, và lần
  chạy đó không thay lần chạy lại của verify; `fw-6-review` review tĩnh, không chạy lệnh
  build hay test nào.

## Changing an existing test expectation

Có đề xuất đổi assertion, expected value hay hành vi mà một test có sẵn kiểm: đọc và làm theo
[`test-expectation-change.md`](test-expectation-change.md) (`${CLAUDE_SKILL_DIR}/test-expectation-change.md`).

## Blocker decisions

Dòng `failed existing test needs a new expectation`, `failed cannot enter the test harness` hay phát hiện
`intent change`:
đọc
[`blocker-decision.md`](blocker-decision.md) (`${CLAUDE_SKILL_DIR}/blocker-decision.md`) trước khi hỏi người dùng.

## B1. Requirements

**In:** `STORY`.

1. Gọi Skill `requirements-interview` (trong plugin: `workflow:requirements-interview`). Dòng đầu của args là
   `CALLER: feature-workflow`; tiếp theo là dòng `DIR: <DIR>` rồi `STORY`. Skill phỏng vấn người dùng theo
   `questions.md` của nó, tự tra code theo ngoại lệ ở `## The main session is the coordinator`,
   và ghi phần yêu cầu của nó vào
   `01-requirements.md` (chưa có `Status: done`). Args có dòng đầu `AGREED REQUIREMENTS: requirements-interview`:
   không gọi skill, ghi yêu cầu đã chốt theo `agreed-requirements.md`.
2. Skill trả quyền: session chính, vẫn theo ngoại lệ đó, ghi thêm vào `01-requirements.md` dòng
   `Deliverable: <type>: <concrete
   output>` (theo `deliverable-routing.md`), dòng `Story size: <small|medium|large> - <reason>` và dòng `Planned steps`
   (theo `story-size.md`), mục `Build and test commands` (mọi lệnh build, test và check của repo), và dòng `auto pilot`
   khi
   một câu trả lời bật nó (`## Setup`).
3. Trình một bản tóm tắt gồm phần của skill (theo `## Summary` của skill) và các dòng ở bước 2, rồi chờ người dùng
   xác nhận. Bản tóm tắt có dòng `Deliverable: <type>: <concrete output>`, dòng
   `Story size: <small|medium|large> - <reason>` và
   dòng `Planned steps` (theo `story-size.md`) để người dùng xác nhận cùng. Người dùng sửa thì cập nhật file; câu trả
   lời mở
   thêm quyết định thì hỏi tiếp theo `questions.md` của skill. Chưa xác nhận thì không sang B2.

**Out:** `01-requirements.md` gồm: `Goal`; dòng `Deliverable: <type>: <concrete output>`; trường `Story size:
<small|medium|large> - <reason>`; dòng `Planned steps`; bảng AC; trường `UI`; trường `UI evidence`; mục `Run
environment`; `Out of scope`;
`Decisions` (câu hỏi và câu trả lời, kèm dòng `In-place fix agreed` nếu có); `Impact and bug risk`;
`Related files or areas` (kèm danh sách chỗ dùng và các mẫu `do not copy`, nếu có); mục `Build and test commands`;
`Invariants`
người dùng nêu, nếu có; mục `Applied standards`. Khung các mục của skill nằm ở `## Output` của nó.

B7 dựa vào trường `UI` và `UI evidence` để quyết định có lấy bằng chứng UI hay không. Bảng AC còn ô trống, hoặc thiếu
trường `UI` thì chưa ghi `Status: done` và chưa sang B2. Build và test không làm AC: chúng thuộc mục `Build and test
commands`, chạy riêng một lần sau khi code xong.

## B2. Solution

**In:** `01-requirements.md`.

Args có dòng đầu `CHOSEN SOLUTION: solution-brainstorm`: không gọi skill, làm B2 theo `chosen-solution.md`.

Gọi Skill `solution-brainstorm` (trong plugin: `workflow:solution-brainstorm`). Dòng đầu của args là
`CALLER: feature-workflow`; tiếp theo là dòng `SIZE: <small|medium|large>` (chỉ mức của dòng `Story size` trong
`01-requirements.md`, phần trước ` - `, không kèm lý do), rồi tóm tắt yêu cầu và đường dẫn tuyệt đối tới
`01-requirements.md`.
Rút gọn theo `Story size`: `story-size.md`.

Sau khi ghi `02-solution.md`: `01-requirements.md` có dòng `auto pilot` thì sang B3 không dừng (B3 bước 1 chọn theo
luật). Không có thì dừng, trình các phương án giữ lại (tên, Total, đánh đổi chính, `Recommendation`) và hỏi người dùng
chọn một. Trả lời không phải một phương án thì hỏi lại; không trả lời thì dừng và báo cáo, không dùng luật của B3 bước 1
thay. Khi chọn, ghi `User's pick: <option>` vào `02-solution.md`; chưa có dòng đó thì chưa sang B3.

**Out:** `02-solution.md` gồm: bảng các phương án giữ lại kèm Total, bảng điểm theo tiêu chí, các phương án chi tiết, và
khuyến nghị, chép từ output của brainstorm; cộng dòng `User's pick: <option>` khi không có `auto pilot`.

## B3. Plan

**In:** `02-solution.md`, và `01-requirements.md` để lấy acceptance criteria, `Applied standards` và `Story size`.

0. `02-solution.md` có dòng `User's pick: <option>`: dùng phương án đó, bỏ bước 1, dù nó khác
   `Recommendation`. Không có dòng đó và không `auto pilot`: quay lại B2, không chọn thay người dùng.
1. Trong các phương án có tiêu chí #4 (Extensibility) và #7 (Maintainability) đều ≥ 4, chọn phương án có #4+#7 cao nhất;
  hoà thì Total cao hơn thắng, vẫn hoà thì theo luật hoà ở `## Weights` của `<Base directory of this
  skill>/../solution-brainstorm/templates.md`. Không phương án nào đạt thì dừng và hỏi người dùng.
2. Viết 3-5 câu đánh giá vì sao phương án này giữ dự án dễ maintain và dễ mở rộng về lâu dài, và chỗ nào
   có thể thành nợ. Phương án chọn ở bước 1 khác phương án trong `Recommendation` của `02-solution.md`
   thì thêm một câu nêu lý do lệch vào đánh giá này; luật chọn ở bước 1 không đổi.
3. Phương án đã chọn chưa có phần chi tiết (layers/files, skeleton) trong `02-solution.md`: phần đó viết
   trước khi lập bảng bước.
4. Giao một `fw-3-plan` mới (trong plugin: `workflow:fw-3-plan`), không dùng `subagent_type: "fork"`, viết
   `03-plan.md` cùng bước 1-3 và chia lô; truyền `REQUIREMENTS` (đường dẫn tuyệt đối tới `01-requirements.md`),
   `SOLUTION` (`02-solution.md`), `PLAN` (`03-plan.md`) và `STANDARDS` (các đường dẫn trong `Applied standards`, hoặc
   `none`). Agent trả `Status: done` thì ghi `Status: done` vào dòng đầu của `03-plan.md`; agent trả
   `failed` hoặc `error` thì dừng và báo người dùng, không sang B4.
   Plan mode: xong bước này thì gọi `ExitPlanMode` và chờ duyệt theo `plan-mode.md` trước khi sang B4.

**Out:** `03-plan.md` gồm: phương án đã chọn và điểm; đánh giá maintain và mở rộng; thiết kế nếu phải tự viết; dòng
`Batches`; `Step table`; `Follow-up work`.

## B4. Code

**In:** `03-plan.md`, và `01-requirements.md` để lấy acceptance criteria, ràng buộc, `Applied standards` và
mục `Build and test commands`.

Follow [`b4-code.md`](b4-code.md) (`${CLAUDE_SKILL_DIR}/b4-code.md`) when entering this step.

**Out:** `04-implementation.md` gồm: phương án đã chọn; nhánh; `BASE`; dòng `Batches`; `Step table` với mọi dòng
`done`; `Follow-up work`; `## Item tests`; `## Improvements`; danh sách commit (`git log --oneline BASE..HEAD`).
Test đã viết ở B4 chưa chạy lần nào; chúng chạy lần đầu ở B5.

## B5. Verify

**In:** `04-implementation.md`.

Follow [`b5-verify.md`](b5-verify.md) (`${CLAUDE_SKILL_DIR}/b5-verify.md`) when entering this step.

**Out:** `05-verify.md` gồm: các lần chạy (`HEAD`, lệnh, exit code, dòng tóm tắt, dòng lỗi, comment check) và các
lần sửa (mốc, dòng agent trả, `## Improvements`, `## Follow-up work`). Ghi `Status: done` khi lần
chạy mới nhất không có lệnh đỏ. Lần chạy mới có lệnh đỏ thì bỏ dòng `Status: done` đã ghi.

## B6. Review and fix

**In:** `05-verify.md` có `Status: done`, và `04-implementation.md` để lấy `BASE`.

Follow [`b6-review.md`](b6-review.md) (`${CLAUDE_SKILL_DIR}/b6-review.md`) when entering this step.

**Out:** `06-review.md` gồm: mục `## Findings` theo khung trong `b6-review.md`, mỗi phát hiện của reviewer
một dòng với bằng chứng (hoặc `missing evidence`), `Fix type` và trạng thái: đã sửa (commit nào), `failed` (lý do)
hay `not fixed` (lý do), cột `#` giữ đúng số
`#` reviewer đặt (cũng là số trong `STEP`); mục `## Rejected findings` (các dòng `not fixed` của agent sửa);
dòng `Fix base: <hash>` khi có commit
sửa; `## Improvements`; `## Follow-up work`; `## Verify after fixes` (các lần chạy và các lần sửa). Ghi `Status: done`
khi
không có commit sửa (`HEAD` bằng `Fix base`, hoặc không có `Fix base`),
hoặc lần chạy mới nhất trong `## Verify after fixes` không có lệnh đỏ.

## B7. Evidence

**In:** `06-review.md` có `Status: done`.

Follow [`b7-evidence.md`](b7-evidence.md) (`${CLAUDE_SKILL_DIR}/b7-evidence.md`) when entering this step.

**Out:** `07-evidence.md` gồm: các lần chạy (`HEAD`, `RUN_DIR` nếu có, trạng thái B7, các file, dòng `Timing` và
thời gian boot). Ghi `Status: done` khi đã ghi lần chạy.

## Do not

Không push, không tạo PR, không merge, không viết lại commit đã có. Session chính không tự sửa code: mọi
thay đổi code do `fw-4-implement` làm, mỗi lần một agent.

## Final report

Chạy sau B7, kể cả khi B6 không sửa gì, rồi báo người dùng: nhánh, `BASE`, danh sách commit, từng lệnh và exit code
của lần verify mới nhất (`## Verify after fixes` của `06-review.md` nếu có, không thì `05-verify.md`),
kết quả comment check của lần verify mới nhất (exit code, số hit, các
dòng hit), trạng thái B7 của lần chạy B7 mới nhất (từ `07-evidence.md`) kèm đường dẫn tuyệt đối tới từng file video
hoặc ảnh để người dùng tự xem, các commit sửa của B5 (từ mốc lần sửa đầu tới `HEAD`) và của B6 (từ `Fix base` tới
`HEAD`), dòng `not reviewed: <Fix base>..HEAD` khi `06-review.md` có `Fix base` khác `HEAD` (commit sửa sau review B6
chỉ qua verify, không qua review nào; người dùng tự xem trước khi push), Blocker hoặc Major còn lại (không tính
phát hiện bị bác), Skipped Minors (các Minor `failed` và `not fixed` trong
mục `## Findings` của `06-review.md`, trừ `not fixed: rejected`), "Rejected findings" (các dòng trong mục
`## Rejected findings` của `06-review.md`, kèm bằng chứng bác, để người dùng tự xem lại), "Findings with missing
evidence" (các dòng `missing evidence` trong `## Findings`, kèm trạng thái, để người dùng tự xem lại), `Follow-up work`,
`Improvements` (các dòng `## Improvements` của `04-implementation.md`, `06-review.md` và các lần sửa của
`05-verify.md`, mỗi cải thiện một dòng),
các dòng `intent change: <option> (user's pick)`, đường dẫn `DIR`, và lệnh `git push -u origin <nhánh>` để họ
tự push. Báo cáo có một khối riêng chép nguyên mọi dòng `Auto-decided by brainstorm` trong `Decisions` của
`01-requirements.md`, kèm history, để người dùng chép vào PR
body.
Trạng thái B7 là `unchecked: <reason>` thì báo "waiting for a UI check" kèm lý do, không báo xong.
`Follow-up work` của `04-implementation.md`, `06-review.md` và các lần sửa của `05-verify.md` có dòng
bắt đầu bằng `[outdated]` thì ghi `DIR/cleanup-issue.md` theo khung `## Task / Chore` của
`<Base directory of this skill>/../issue-writing/templates.md`, dòng đầu `# <Title>` (động từ + đối tượng), thân
lấy file, pattern, chuẩn thay thế từ các dòng đó, rồi báo đường dẫn và tiêu đề; không có dòng nào thì không ghi
file và không có dòng đó. Không tự tạo issue.
