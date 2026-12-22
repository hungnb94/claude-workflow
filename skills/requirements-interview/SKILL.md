---
name: requirements-interview
description: Phỏng vấn người dùng bằng question card để chốt yêu cầu và AC đo được của một story trước khi code. Dùng khi người dùng gõ /requirements-interview, "chốt yêu cầu", "lấy yêu cầu", "grill", "grill me", "hỏi kỹ yêu cầu", muốn stress-test một ý tưởng hay kế hoạch, hoặc khi /feature-workflow B1 gọi. Không dùng để tìm giải pháp (solution-brainstorm) hay viết ticket (issue-writing).
argument-hint: <story hoặc Jira key>
---

# Requirements Interview

Chốt yêu cầu của một story bằng cách phỏng vấn người dùng, tự tra code để trả lời những gì code đã có, và chỉ hỏi
những gì người dùng phải quyết định. Kết quả là bản yêu cầu có AC đo được.

The output follows the user's language. Keep technical terms in English. Fixed labels stay in English.

## Input

- `STORY` = `$ARGUMENTS`. Rỗng thì hỏi người dùng muốn làm gì, không đoán.
- Có Jira key (kể cả nằm trong URL): dùng skill `jira-lookup` lấy title và description làm `STORY`.
- Dòng đầu của args là `CALLER: feature-workflow`: chế độ caller. Các dòng kế là `DIR: <path>` rồi `STORY`.
  Không có dòng đó: chạy riêng.
- Chế độ caller có thêm dòng `PLAN_FILE: <path>` (caller đang ở plan mode): mọi chỗ ghi
  `<DIR>/01-requirements.md` ghi vào mục `## 01-requirements.md` của plan file đó thay thế, không ghi gì vào `DIR`.

## Standards detection

Trước câu hỏi đầu tiên, nhận diện nền tảng qua `platforms.md` theo `standards-lookup.md` (đường dẫn: `<Base directory
of this skill>/../solution-brainstorm/standards-lookup.md`; không có thì Glob
`**/solution-brainstorm/standards-lookup.md`) và đọc chuẩn tìm được, rồi đọc [`questions.md`](questions.md) (cùng
thư mục, `${CLAUDE_SKILL_DIR}/questions.md`). Tự nhận diện và đọc chuẩn, rồi ghi đường dẫn vào `Applied standards`. File
`questions.md` giữ số câu mỗi vòng, số lựa chọn, luật lựa chọn, khung câu hỏi và cú pháp trả lời; mỗi câu hỏi viết theo
`## Question card` của file đó.

## Interview

Phỏng vấn người dùng theo cây quyết định, như skill grilling: hỏi dồn tới khi hai bên hiểu story như nhau. Mỗi vòng
hỏi mọi câu đã đủ điều kiện để hỏi, chờ trả lời rồi mới tính vòng sau. Câu cha hỏi trước câu con: mỗi câu trả lời mở
ra câu con về hệ quả của nó (chọn "lưu nháp" thì nháp giữ bao lâu, đăng xuất thì nháp đi đâu), và hỏi tiếp tới khi
không còn câu con. Đi qua mọi nhánh trong `## Required branches` của `questions.md` và đóng từng nhánh theo một trong ba
cách ở đó. Tự tra code (Grep, Glob, Read), không giới hạn lượng đọc, và ghi dữ kiện kèm file:line ngay khi tìm thấy,
vì kết quả tra quyết định câu hỏi kế. Người trả lời có thể mới vào dự án và gần như không biết gì về code, nên:

- Mọi sự thật có trong code do bạn tra và trả lời. Chỉ hỏi những gì người dùng phải quyết định. Điều bạn tự trả lời
  vẫn hiện trong khối `Looked up` của vòng (khung ở `## Question card`), để người dùng gạt đi khi bạn tra sai; người
  dùng gạt dòng nào thì dòng đó thành câu hỏi ở vòng sau.
- Story sửa code lệch chuẩn hoặc lẫn trách nhiệm (`## Touched legacy code` của `<Base directory of this
  skill>/../legacy-refactoring/SKILL.md`): mặc định là characterization test rồi refactor phần chạm tới. Chỉ khi người
  dùng chọn sửa tại chỗ tối thiểu cho một vùng thì ghi vào `Decisions` dòng `In-place fix agreed: <file or
  area>`; không có dòng đó nghĩa là không đồng ý.
- Với mỗi constant, flag, config key hay rule story đổi hoặc đặt sau toggle, grep **mọi** tham chiếu
  (production code, UI, service, test, config/JSON): tìm tên đầy đủ hoặc import trước, rồi literal value khi code
  chép giá trị (ví dụ `5 * 60`, `300_000`). Ghi từng chỗ dùng kèm file:line vào mục `Related files or areas`,
  đánh dấu in scope hoặc out of scope kèm lý do.
- Code nêu làm mẫu: đối chiếu mẫu với **Anti-patterns** và **Outdated signals** của nền tảng trong `platforms.md` và
  chuẩn, và ghi file:line; mẫu lỗi thời ghi vào mục `Related files or areas` với nhãn `do not copy` kèm file:line.

Trước khi trình bản tóm tắt, AC có từ như "giống", "đúng", "đẹp", "không bị đè" mà không có cách đo
thì viết lại thành điều kiện đo được (con số, mốc so, kịch bản kiểm).

Story có UI khi nó đổi thứ người dùng thấy được: màn hình app, trang web, kể cả CLI và TUI. Tự điền
trường `UI` khi code và story đã rõ nền tảng, màn hình hay luồng đổi và cách mở tới đó; thiếu điều nào thì hỏi người
dùng.

Trường `UI evidence` là `UI evidence: <none | video | screenshots>`, mặc định `none`: chỉ đặt `video` hay `screenshots`
khi người dùng yêu cầu rõ quay video hay chụp ảnh trong `STORY` hoặc một câu trả lời; không có câu hỏi riêng
cho trường này. `UI: none` thì luôn `UI evidence: none`.

Khi `UI evidence` khác `none`, hoặc một AC cần thiết bị, emulator, browser, tài khoản test, dịch vụ ngoài hay người
kiểm, hỏi trong cùng vòng (mỗi câu theo `## Question card` của `questions.md`): thiết bị hoặc emulator nào (hay có
sẵn không); tài khoản test hay môi trường nào; cách đưa config hoặc feature flag cho app (JSON local, remote config,
build flag, ...). Ghi câu trả lời vào mục `Run environment`. Không ghi secret: chỉ ghi "người dùng cung cấp lúc chạy"
hoặc tên env var. Story không cần gì trong số đó thì ghi `Run environment: not needed`.

Còn quyết định mở thì hỏi thêm vòng; câu trả lời mơ hồ cũng tính là quyết định còn mở: hỏi tiếp đúng câu đó, không
đoán. Khi không còn quyết định nào mở và mọi nhánh bắt buộc đã đóng, trình bản tóm tắt yêu cầu và chờ người dùng
xác nhận.

## Summary

Bản tóm tắt có dòng nền tảng và chuẩn đã nhận diện; người dùng sửa thì dùng chuẩn họ chọn, tìm đường dẫn tuyệt đối của
nó theo bước 2 của `standards-lookup.md`. Bản tóm tắt có dòng `UI` và dòng `UI evidence` để người dùng xác nhận cùng.
Bản tóm tắt có danh sách chỗ dùng ở trên để người dùng thấy chỗ nào đổi, chỗ nào không. Bản tóm tắt có bảng
`Branch | How it closed` đủ 7 nhánh bắt buộc, mỗi ô ghi câu hỏi đã chốt nó, dòng `Looked up` kèm file:line, hoặc `not
applicable: <reason>`. Chạy riêng thì bản tóm tắt kết thúc bằng khối `## Handoff` của `questions.md`; chế độ caller
không có khối đó vì caller tự chốt. Chưa xác nhận thì chưa xong.

## Output

Bản yêu cầu gồm: `Goal`; bảng AC theo khung dưới; trường `UI`; trường `UI evidence`; mục `Run environment`;
`Out of scope`;
`Decisions` (câu hỏi và câu trả lời, kèm dòng `In-place fix agreed` nếu có); `Impact and bug risk`;
`Related files or areas` (kèm danh sách chỗ dùng ở trên và các mẫu `do not copy`, nếu có); `Invariants` người dùng
nêu, nếu có; mục `Applied standards` ghi những gì `standards-lookup.md` bảo ghi (nền tảng, đường dẫn tuyệt đối tới chuẩn
hoặc `none`, thứ tự ưu tiên). Mục này luôn có và luôn là heading `## Applied standards`, kể cả khi giá trị là `none`.

```markdown
| # | AC |
|---|---|
| 1 | <measurable condition> |
```

Trường `UI` là `UI: none`, hoặc `UI: <platform>: <changed screen or flow>, <how to open it>`. Bảng AC còn ô trống, hoặc
thiếu trường `UI` thì chưa xong.

Build và test không làm AC: chúng chạy riêng sau khi code xong. Bảng AC chỉ ghi hành vi thấy được.

- Chạy riêng: trình bản tóm tắt, chờ xác nhận, rồi in bản yêu cầu đã xác nhận trong chat. Không ghi file. Câu trả
  lời cho khối `## Handoff` vừa là xác nhận vừa chọn bước kế, nên làm ngay trong lượt đó, không hỏi lại:
  - `1` hoặc `2`: gọi Skill `solution-brainstorm` hoặc `feature-workflow` (trong plugin: `workflow:solution-brainstorm`,
    `workflow:feature-workflow`). Args có dòng đầu `AGREED REQUIREMENTS: requirements-interview`, rồi nguyên bản yêu cầu
    đã xác nhận.
  - `3`: skill xong; session implement theo bản yêu cầu và `Applied standards`, làm theo `direct-implement.md` (đường
    dẫn:
    `<Base directory of this skill>/../solution-brainstorm/direct-implement.md`; không có thì Glob
    `**/solution-brainstorm/direct-implement.md`): plan mode, nhánh, test trước, `atomic-commit`, rồi build và test.
    Viết code theo `comment-policy.md` (đường dẫn:
    `<Base directory of this skill>/../solution-brainstorm/comment-policy.md`; không có thì Glob
    `**/solution-brainstorm/comment-policy.md`).
  - `4` hoặc trả lời tự do: hỏi thêm vòng, rồi trình lại bản tóm tắt cùng khối `## Handoff`.
  - Session đang ở plan mode: trước khi trình bản tóm tắt, đọc `plan-mode-handoff.md` (đường dẫn:
    `<Base directory of this skill>/../solution-brainstorm/plan-mode-handoff.md`; không có thì Glob
    `**/solution-brainstorm/plan-mode-handoff.md`) và hỏi bước kế theo file đó, trước mọi màn duyệt kế hoạch.
- Chế độ caller: khi không còn quyết định nào mở, ghi bản yêu cầu vào `<DIR>/01-requirements.md`, không ghi dòng
  `Status: done` và không tự trình bản tóm tắt; trả quyền cho caller. Có `PLAN_FILE`: ghi vào mục của plan
  file theo `## Input`. Caller thêm trường của nó, trình bản tóm tắt và chờ người dùng xác nhận.

## Do not

Không sửa code, không tạo nhánh, không commit. Chạy riêng thì không ghi file. Lựa chọn `3` của `## Handoff` là
việc của session sau khi skill này xong, không phải của skill.

## Báo cáo

Chạy riêng: bản yêu cầu đã xác nhận, các quyết định còn để ngỏ (nếu có), và bước kế người dùng đã chọn. Chế độ
caller: một dòng đường dẫn `01-requirements.md` đã ghi.
