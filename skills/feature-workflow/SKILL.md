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
- Dòng đầu của args là `YÊU CẦU ĐÃ CHỐT: requirements-interview`: yêu cầu đã được người dùng xác nhận; lấy `STORY`
  và làm B1 theo [`agreed-requirements.md`](agreed-requirements.md) (`${CLAUDE_SKILL_DIR}/agreed-requirements.md`).
- Dòng đầu của args là `PHƯƠNG ÁN ĐÃ CHỌN: solution-brainstorm`: người dùng đã chọn phương án; làm theo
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
  thì dùng tên đó; còn lại kebab-case tối đa 4 từ. `DIR` không có file thì theo mục `Chuyển ticket cũ` của
  `ticket-dir.md` trước. `DIR` đã có file, hoặc nhánh `feature/<SLUG>` đã tồn tại: hỏi muốn làm tiếp (theo mục
  `Làm tiếp` của `resume.md`), đặt slug mới, hay chạy lại từ đầu (ghi đè file; nhánh cũ do người dùng tự xoá/đổi tên
  trước). Chạy lại mà `04-implementation.md` cũ có `BASE` và `BASE..HEAD` còn commit trên nhánh hiện tại: liệt kê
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
- Ngoại lệ chỉ cho B1 (trong lúc chạy skill `requirements-interview` và bước 2 của B1): session chính tự tra (Grep,
  Glob, Read source, `platforms.md`, chuẩn), không giới hạn lượng đọc, và ghi dữ kiện kèm file:line vào
  `01-requirements.md` ngay khi tìm thấy, vì kết quả tra quyết định câu hỏi kế; giao subagent thì mất chi tiết và tốn
  một vòng. B2-B7 giữ dòng `Cấm`.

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
  trong lần sửa của file của bước), rồi chạy lại verify của bước gọi bằng một `fw-5-verify` mới. Không kiểm diff
  giữa hai bước đó; session chính không đọc diff. Commit sửa của B5 được `fw-6-review` review ở B6; commit sửa
  sau review B6 chỉ qua verify và được liệt kê ở dòng `chưa review` của `Báo cáo cuối`.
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
  B4 và sửa phát hiện ở B6 không chạy test nào; ở `LOẠI: verify` agent code chỉ chạy riêng file test đỏ, và lần
  chạy đó không thay lần chạy lại của verify; `fw-6-review` review tĩnh, không chạy lệnh
  build hay test nào.

## Đổi kỳ vọng của test có sẵn

Có đề xuất đổi assertion, expected value hay hành vi mà một test có sẵn kiểm: đọc và làm theo
[`test-expectation-change.md`](test-expectation-change.md) (`${CLAUDE_SKILL_DIR}/test-expectation-change.md`).

## Quyết định khi bị chặn

Dòng `hỏng test có sẵn cần đổi kỳ vọng`, `hỏng không đưa được vào harness` hay phát hiện `đổi ý định`: đọc
[`blocker-decision.md`](blocker-decision.md) (`${CLAUDE_SKILL_DIR}/blocker-decision.md`) trước khi hỏi người dùng.

## B1. Chốt yêu cầu

**Vào:** `STORY`.

1. Gọi Skill `requirements-interview` (trong plugin: `workflow:requirements-interview`). Dòng đầu của args là
   `CALLER: feature-workflow`; tiếp theo là dòng `DIR: <DIR>` rồi `STORY`. Skill phỏng vấn người dùng theo
   `questions.md` của nó, tự tra code theo ngoại lệ ở `## Session chính là coordinator`, và ghi phần yêu cầu của nó vào
   `01-requirements.md` (chưa có `Trạng thái: xong`). Args có dòng đầu `YÊU CẦU ĐÃ CHỐT: requirements-interview`:
   không gọi skill, ghi yêu cầu đã chốt theo `agreed-requirements.md`.
2. Skill trả quyền: session chính, vẫn theo ngoại lệ đó, ghi thêm vào `01-requirements.md` dòng `Kết quả bàn giao:
   <loại>: <output cụ thể>` (theo `deliverable-routing.md`), dòng `Quy mô: <nhỏ|vừa|lớn> - <lý do>` và dòng `Các bước`
   (theo `story-size.md`), mục `Lệnh build và test` (mọi lệnh build, test và check của repo), và dòng `auto pilot` khi
   một câu trả lời bật nó (`## Khởi tạo`).
3. Trình một bản tóm tắt gồm phần của skill (theo `## Bản tóm tắt` của skill) và các dòng ở bước 2, rồi chờ người dùng
   xác nhận. Bản tóm tắt có dòng `Kết quả bàn giao: <loại>: <output cụ thể>`, dòng `Quy mô: <nhỏ|vừa|lớn> - <lý do>` và
   dòng `Các bước` (theo `story-size.md`) để người dùng xác nhận cùng. Người dùng sửa thì cập nhật file; câu trả lời mở
   thêm quyết định thì hỏi tiếp theo `questions.md` của skill. Chưa xác nhận thì không sang B2.

**Ra:** `01-requirements.md` gồm: mục tiêu; dòng `Kết quả bàn giao: <loại>: <output cụ thể>`; trường `Quy mô:
<nhỏ|vừa|lớn> - <lý do>`; dòng `Các bước`; bảng AC; trường `UI`; trường `Bằng chứng UI`; mục `Môi trường chạy`; ngoài
phạm vi; các quyết định (câu hỏi và câu trả lời, kèm dòng `Sửa tại chỗ được đồng ý` nếu có); impact và rủi ro bug; file
hoặc khu vực liên quan (kèm danh sách chỗ dùng và các mẫu `không copy`, nếu có); mục `Lệnh build và test`; ràng buộc bất
biến người dùng nêu, nếu có; mục `Chuẩn áp dụng`. Khung các mục của skill nằm ở `## Output` của nó.

B7 dựa vào trường `UI` và `Bằng chứng UI` để quyết định có lấy bằng chứng UI hay không. Bảng AC còn ô trống, hoặc thiếu
trường `UI` thì chưa ghi `Trạng thái: xong` và chưa sang B2. Build và test không làm AC: chúng thuộc mục `Lệnh build và
test`, chạy riêng một lần sau khi code xong.

## B2. Tìm giải pháp

**Vào:** `01-requirements.md`.

Args có dòng đầu `PHƯƠNG ÁN ĐÃ CHỌN: solution-brainstorm`: không gọi skill, làm B2 theo `chosen-solution.md`.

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
4. Giao một `fw-3-plan` mới (trong plugin: `workflow:fw-3-plan`), không dùng `subagent_type: "fork"`, viết
   `03-plan.md` cùng bước 1-3 và chia lô; truyền `REQUIREMENTS` (đường dẫn tuyệt đối tới `01-requirements.md`),
   `SOLUTION` (`02-solution.md`), `PLAN` (`03-plan.md`) và `STANDARDS` (các đường dẫn trong `Chuẩn áp dụng`, hoặc
   `không có`). Agent trả `Trạng thái: xong` thì ghi `Trạng thái: xong` vào dòng đầu của `03-plan.md`; agent trả
   `hỏng` hoặc `lỗi` thì dừng và báo người dùng, không sang B4.
   Plan mode: xong bước này thì gọi `ExitPlanMode` và chờ duyệt theo `plan-mode.md` trước khi sang B4.

**Ra:** `03-plan.md` gồm: phương án đã chọn và điểm; đánh giá maintain và mở rộng; thiết kế nếu phải tự viết; dòng `Số
lô`; `Bảng bước`; `Việc phát sinh`.

## B4. Code

**Vào:** `03-plan.md`, và `01-requirements.md` để lấy acceptance criteria, ràng buộc, `Chuẩn áp dụng` và
mục `Lệnh build và test`.

Làm theo [`b4-code.md`](b4-code.md) (`${CLAUDE_SKILL_DIR}/b4-code.md`) khi vào bước này.

**Ra:** `04-implementation.md` gồm: phương án đã chọn; nhánh; `BASE`; dòng `Số lô`; `Bảng bước` với mọi dòng
`xong`; `Việc phát sinh`; `## Test của mục`; `## Cải thiện`; danh sách commit (`git log --oneline BASE..HEAD`).
Test đã viết ở B4 chưa chạy lần nào; chúng chạy lần đầu ở B5.

## B5. Verify

**Vào:** `04-implementation.md`.

Làm theo [`b5-verify.md`](b5-verify.md) (`${CLAUDE_SKILL_DIR}/b5-verify.md`) khi vào bước này.

**Ra:** `05-verify.md` gồm: các lần chạy (`HEAD`, lệnh, exit code, dòng tóm tắt, dòng lỗi, comment check) và các
lần sửa (mốc, dòng agent trả, `## Cải thiện`, `## Việc phát sinh`). Ghi `Trạng thái: xong` khi lần
chạy mới nhất không có lệnh đỏ. Lần chạy mới có lệnh đỏ thì bỏ dòng `Trạng thái: xong` đã ghi.

## B6. Review và sửa

**Vào:** `05-verify.md` có `Trạng thái: xong`, và `04-implementation.md` để lấy `BASE`.

Làm theo [`b6-review.md`](b6-review.md) (`${CLAUDE_SKILL_DIR}/b6-review.md`) khi vào bước này.

**Ra:** `06-review.md` gồm: mục `## Phát hiện` theo khung trong `b6-review.md`, mỗi phát hiện của reviewer
một dòng với bằng chứng (hoặc `thiếu bằng chứng`), `Loại sửa` và trạng thái: đã sửa (commit nào), `hỏng` (lý do)
hay không sửa (lý do), cột `#` giữ đúng số
`#` reviewer đặt (cũng là số trong `STEP`); mục `## Phát hiện bị bác` (các dòng `không sửa` của agent sửa);
dòng `Mốc sửa: <hash>` khi có commit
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
hoặc ảnh để người dùng tự xem, các commit sửa của B5 (từ mốc lần sửa đầu tới `HEAD`) và của B6 (từ `Mốc sửa` tới
`HEAD`), dòng `chưa review: <Mốc sửa>..HEAD` khi `06-review.md` có `Mốc sửa` khác `HEAD` (commit sửa sau review B6
chỉ qua verify, không qua review nào; người dùng tự xem trước khi push), Blocker hoặc Major còn lại (không tính
phát hiện bị bác), Minor đã bỏ qua (các Minor `hỏng` và `không sửa` trong
mục `## Phát hiện` của `06-review.md`, trừ `không sửa: bị bác`), "Phát hiện bị bác" (các dòng trong mục
`## Phát hiện bị bác` của `06-review.md`, kèm bằng chứng bác, để người dùng tự xem lại), "Phát hiện thiếu bằng
chứng" (các dòng `thiếu bằng chứng` trong `## Phát hiện`, kèm trạng thái, để người dùng tự xem lại), `Việc phát sinh`,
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
