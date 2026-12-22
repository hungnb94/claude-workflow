---
name: legacy-refactoring
description: Rules for changing untested or legacy code - characterization tests, Boy Scout rule, Sprout/Wrap, seams, Branch by Abstraction, Strangler Fig, Mikado, cost ladder, SRP check, owner scope check. Use when a task touches legacy code, or when planning, coding, or reviewing an incremental refactor. Do not use for platform rules (use android-standards or kmp-standards).
---

# Legacy refactoring

Nguồn duy nhất cho cách xử lý code cũ bị chạm, luật Boy Scout, thang chi phí, SRP check,
Owner scope check và định nghĩa kỹ thuật.
Đọc khi code đích là legacy chưa test (không có test bao phủ, hoặc không khởi tạo được trong test),
hoặc khi cần Boy Scout, SRP check/Owner scope check.
Đây là heuristic tổng hợp từ Feathers, Fowler, Hammant, Ellnestam/Brolund, không phải quy tắc chuẩn ngành.

The output follows the user's language. Keep technical terms in English.

Luật mũ (Two Hats): mục `Hat: feature` chỉ dành cho task thêm tính năng; task refactor thuần
(ví dụ phương án refactor của `/solution-brainstorm`) chỉ dùng mục `Hat: any`.

## Touched legacy code

- Phạm vi: code mà task sửa (không tính code chỉ đọc/gọi tới) đang lệch chuẩn hoặc lẫn trách nhiệm.
  Sửa một base kém về sau tốn hơn làm đúng ngay khi chạm tới.
- Chưa có test: viết characterization test cho phần chạm tới trước, chốt hành vi hiện tại.
- Rồi refactor phần chạm tới về chuẩn thành commit `refactor` riêng, trước commit tính năng;
  commit tính năng chỉ thêm hành vi lên phần đã refactor.
- Sửa tại chỗ tối thiểu (không refactor) chỉ khi người dùng đồng ý ở B1 của `/feature-workflow`,
  tức `Decisions` của `01-requirements.md` có dòng `In-place fix agreed: <file or area>` phủ phần chạm tới
  (chạy riêng `/solution-brainstorm` thì hỏi ở Step 3); ghi nợ như cũ: `SRP debt` theo mục SRP check,
  `untested debt` theo mục Full tests for new code.
- Phần chạm tới không đưa được vào harness: không refactor nó, ghi `untested debt: <symbol>`.
  Chạy riêng `/solution-brainstorm` thì hỏi người dùng ở Step 3.
  Trong `/feature-workflow`, `fw-4-implement` không hỏi được người dùng:
  có dòng `In-place fix agreed` phủ phần đó thì sửa tại chỗ tối thiểu;
  có dòng `Auto-decided by brainstorm` phủ phần đó thì làm theo phương án của dòng đó;
  không có dòng nào thì ghi `<#> failed cannot enter the test harness: <file or area>` cho mục đó;
  session chính xử lý theo `## Blocker decisions` của `feature-workflow/blocker-decision.md`.
- Phần lệch chuẩn ngoài phạm vi chạm tới không refactor; ghi vào `Follow-up refactors`
  (trong `/feature-workflow`: `fw-4-implement` ghi vào `Follow-up work` kèm danh sách file, không ghi hai nơi).
- Luật không dựng abstraction mới khi <2 implementation (mục Shared conventions) vẫn giữ:
  refactor về chuẩn không phải lý do dựng abstraction.

## Boy Scout

- Đơn vị: mỗi mục `STEP` sửa file có sẵn (trong `/feature-workflow`: mỗi mục của `fw-4-implement`).
  Áp dụng cho mọi file có sẵn mà mục sửa, kể cả doc và prompt (skill/agent markdown), vì ở repo kiểu này
  đó là code. Config thuần (JSON, version) được miễn và không cần ghi lý do.
- Phạm vi: chỉ hàm hoặc class (với doc/prompt: section) mục đó sửa; phần chỉ đọc hoặc gọi tới thì ngoài phạm vi.
- Cải thiện ít nhất một chỗ trong phạm vi, không đổi hành vi. Được phép (danh sách đóng): `rename` (đổi tên cho rõ),
  `extract function`, `remove duplication`, `named constant` (thay magic number), `delete dead code` (gồm
  comment cũ), `simplify condition`, `add missing test` (cho hành vi bị chạm). Loại khác không tính là cải thiện.
- Cấm: đổi hành vi; thêm abstraction mới (luật <2 implementation ở mục Shared conventions vẫn giữ); đổi chỉ format;
  đổi ngoài phạm vi chạm.
- Commit `refactor` riêng, test xanh, đứng trước commit tính năng của mục.
  Mục cũng chạy `## Touched legacy code` thì commit `refactor` của mục đó tính là cải thiện; không tạo commit thứ hai.
- Không có gì đáng sửa: ghi `no improvement: <reason>`; không đổi chỉ để đủ luật.

## Replaced paths

- Phạm vi: mục thay một đường code: hàm, class, nhánh flag/config, resource (chuỗi, asset, key config), và test chỉ
  kiểm đường cũ. Áp cả cho config thuần (JSON); miễn trừ config của `## Boy Scout` không áp ở đây.
- Grep tên và literal của đường cũ (code, test, config, chuỗi). Khi đếm tham chiếu (counting rule), không tính tham
  chiếu từ chính đường cũ và từ test chỉ kiểm đường cũ (các test đó xoá cùng commit theo ngoại lệ dưới). Không còn
  tham chiếu thì xoá trong commit tính năng của mục, không tách thành commit `refactor`; còn tham chiếu thì giữ.
  Việc xoá này là hành vi của mục, không tính là cải thiện `## Boy Scout`.
- Test chỉ kiểm đường cũ là ngoại lệ duy nhất của luật không xoá test có sẵn: chỉ xoá khi mọi assertion của test chỉ
  kiểm symbol hoặc literal của đường cũ bị xoá trong cùng commit, và grep ở `HEAD` không còn tham chiếu tới các
  symbol, literal đó. Test có assertion kiểm thứ khác thì không xoá; đi theo luật đổi kỳ vọng có sẵn.
- Code chết có sẵn (diff không tạo ra): chỉ xoá trong phạm vi Boy Scout (hàm/class/section mục sửa), tính là cải
  thiện `## Boy Scout` loại "delete dead code"; ngoài phạm vi thì không xoá, ghi vào `Follow-up refactors` (trong
  `/feature-workflow`: dòng pattern lỗi thời trong `Follow-up work`, dạng dòng ở mục 4 `<output>` của
  `fw-4-implement`).

## SRP check

- Phạm vi: class/module và function mà task sửa hoặc thêm code vào, có test hay chưa (không tính code chỉ đọc/gọi tới).
  Đích lẫn trách nhiệm khi có ≥2 lý do thay đổi độc lập; ranh giới YAGNI:
  không tính helper private nhỏ dùng state, không tách chỉ vì file dài.
- Quy tắc cứng: không đặt trách nhiệm MỚI vào đích;
  trách nhiệm mới ở class mới (Sprout Class/Wrap Class, không Sprout/Wrap Method).
- Task sửa logic trong vùng lẫn: đích chưa có lưới test thì viết characterization test trước (mục Touched legacy code);
  rồi Extract Method/Class (Fowler) phần chạm tới ở commit `refactor` riêng trước commit tính năng,
  code tách ra có unit test happy/edge/error, rồi mới sửa ở code mới.
- Sửa tại chỗ tối thiểu chỉ khi người dùng đồng ý ở B1 (dòng `In-place fix agreed` như mục Touched legacy code;
  ví dụ phần tách vượt ngân sách story): ghi `SRP debt: <target> - <reason it is not split>`.
  Không Extract Class bằng tay trên code chưa có characterization test.
- Chỉ tách trách nhiệm task chạm tới; trách nhiệm còn lại ghi vào `Follow-up refactors`
  (trách nhiệm, file:line, kỹ thuật).

## Owner scope check

- Phạm vi: phụ thuộc vòng đời/đăng ký mà task thêm hoặc đổi chỗ gắn (lifecycle owner, listener host, scope, Context).
  Liệt kê owner ứng viên từ hẹp tới rộng, kèm nguyên nhân gắn đích với từng owner.
- Quy tắc cứng: dùng owner hẹp nhất dừng đúng lúc và đúng nguyên nhân đích phải dừng, do caller truyền vào;
  đích không nhận object rộng hơn rồi tự lấy owner ra.
- Hành vi hôm nay giống nhau không phải hòa: owner hẹp hơn thắng.
  Owner rộng hơn phải ghi `Wider scope reason`; "ít phải truyền thêm" không phải lý do.

## Cost ladder

| Rung | fw (adds a feature) | Enough when | Climb when |
|---|---|---|---|
| 1 | Sprout/Wrap | Thay đổi nhỏ, độc lập, không cần sửa logic cũ | Phải sửa logic đang có, hoặc điểm gọi buộc thêm nhánh điều kiện |
| 2 | dependency-breaking Feathers | Sửa/tạo seam được trong phạm vi một story | Phải thay thành phần có ≥2 implementation hoặc ≥2 consumer, đường cũ/mới cùng tồn tại qua nhiều commit |
| 3 | Branch by Abstraction | Phần thay thế nằm trong codebase | Thay cả hệ thống con qua ranh giới ngoài |
| 4 | Strangler Fig | Bậc cuối | Không có - đề nghị chẻ story |

Mikado Method là overlay áp dụng ở mọi bậc, không phải một bậc.
Thứ tự chi phí trong bậc 1 của fw: Sprout Method < Sprout Class < Wrap Method < Wrap Class.

## Shared conventions

- Leo bậc phải ghi `Why the cheaper rung is not enough`; thiếu thông tin thì ghi câu hỏi, không đoán.
- Chỉ so bậc giữa các option cùng phạm vi owner; bậc rẻ hơn không bù cho owner rộng hơn.
- Sprout/Wrap chỉ chèn MỘT điểm gọi không điều kiện (hoặc rename + method bọc), không thêm nhánh if-else vào method cũ.
- Interface đếm theo implementation, không theo consumer (nơi gọi). Nguồn dữ liệu thứ 2 mà task cần
  (fake, mock, stub, offline, demo, backend chưa xong; chọn lúc build, runtime hay trong test) là implementation thứ 2,
  kể cả khi chỉ có 1 consumer. Chỉ 1 implementation và task không cần nguồn thứ 2 thì không tạo interface.
- Không dựng abstraction mới khi <2 implementation;
  Extract Interface và Branch by Abstraction được dùng khi ≥2 implementation, kể cả khi chỉ có 1 consumer.
- Không tự leo bậc khi thực thi; không đạt thì ghi lý do và BLOCKED.

## Full tests for new code

- Code sprout/wrap/extract mới có unit test viết TRƯỚC (TDD), phủ happy/edge/error, nằm cùng commit.
- Điểm gọi vào legacy có characterization test nếu đưa vào harness được; nếu không, ghi `untested debt: <symbol>`
  vào plan/output.
- Không đặt ngưỡng coverage số.

## Read when needed

| Task | Đọc |
|---|---|
| Cần định nghĩa, các bước, test bắt buộc của một kỹ thuật (Sprout Method tới Mikado Method) | `techniques.md` |
| Cần nguồn của các luật | `references.md` |
