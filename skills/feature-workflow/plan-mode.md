# Plan mode

Phần của skill `feature-workflow`. Đọc ở `## Setup` của `SKILL.md` khi session đang ở plan mode. Đây là nguồn
duy nhất của luật plan mode; B1 tới B7 là các mục của `SKILL.md` cùng thư mục.

## Detection

Session ở plan mode khi harness báo plan mode đang bật: chỉ được ghi một plan file, không chạy lệnh ghi, kết thúc
bằng `ExitPlanMode`. `PLAN_FILE` = đường dẫn tuyệt đối tới plan file harness đưa. Không có báo đó thì skill chạy như
thường và bỏ qua file này.

## Scope

Plan mode chỉ chạy B1-B3. B4-B7 sửa code nên chỉ chạy sau khi người dùng duyệt `ExitPlanMode`. Chỉ loại bàn giao
`code` của `deliverable-routing.md` đi theo file này; loại khác theo route của nó.

## Setup in plan mode

- Các việc chỉ đọc của `## Setup` vẫn chạy: `git status --porcelain`, kiểm `DIR` và nhánh `feature/<SLUG>` đã có.
- Không tạo nhánh, không ghi gì vào `DIR`, không spawn agent ghi file. Câu hỏi "làm tiếp, slug mới hay chạy lại" vẫn
  hỏi; chọn làm tiếp thì báo người dùng thoát plan mode rồi chạy lại, vì làm tiếp có thể cần ghi.

## Plan file instead of DIR

Mỗi Out file của B1-B3 là một mục trong `PLAN_FILE`: `## 01-requirements.md`, `## 02-solution.md`, `## 03-plan.md`.
Nội dung mỗi mục y như file thật, kể cả dòng `Status: done`. `## Step transitions` không đổi: chỗ nào đọc hay ghi
`DIR/<file>` thì đọc hay ghi mục cùng tên trong `PLAN_FILE`. Báo người dùng sau mỗi bước nêu mục thay cho file.

- B1: gọi `requirements-interview` như B1 bước 1, thêm dòng `PLAN_FILE: <PLAN_FILE>` ngay sau dòng `DIR:`. Skill ghi
  vào mục `## 01-requirements.md`; session chính ghi thêm các dòng của B1 bước 2 vào cùng mục. Câu hỏi và bước xác
  nhận của B1 giữ nguyên. Yêu cầu đã chốt (`agreed-requirements.md`): không gọi skill, session chính ghi nguyên bản
  yêu cầu vào mục đó.
- B2: session chính ghi output brainstorm vào mục `## 02-solution.md`. Người dùng vẫn chọn phương án như B2; `auto
  pilot` giữ luật cũ. Phương án đã chọn (`chosen-solution.md`): không gọi brainstorm, session chính ghi phần nhận được
  và dòng `User's pick` vào mục `## 02-solution.md`.
- B3: bước 0-3 như cũ. Bước 4 như B3 của `SKILL.md`, với `REQUIREMENTS`, `SOLUTION`, `PLAN` là `PLAN_FILE` kèm
  heading của mục, và `fw-3-plan` nhận thêm `RETURN: text`: agent trả toàn văn kế hoạch, session chính ghi vào mục
  `## 03-plan.md`.

## Approval gate

Mục `## 03-plan.md` có `Status: done` thì gọi `ExitPlanMode`, kể cả `auto pilot`: viết code luôn cần người dùng
duyệt.

- Người dùng từ chối kèm góp ý: sửa mục liên quan trong `PLAN_FILE` theo luật của bước đó (đổi yêu cầu thì từ B1, đổi
  phương án thì từ B2), rồi gọi lại `ExitPlanMode`.
- Người dùng không duyệt: dừng. `DIR` không có file nào, không có nhánh nào.

## After approval

Plan mode đã tắt. Ghi ba mục ra `DIR/01-requirements.md`, `DIR/02-solution.md`, `DIR/03-plan.md`, chép nguyên nội
dung mục (bỏ dòng heading của mục). Từ đây `DIR` là nguồn sự thật, không đọc lại `PLAN_FILE`. Rồi sang B4 như thường.

## Interrupted in plan mode

Run bị ngắt trước khi duyệt không để lại file nào trong `DIR`, nên `/feature-workflow <SLUG>` sau đó chạy lại từ B1.
Plan file của session cũ không dùng làm nguồn.
