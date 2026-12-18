# Yêu cầu đã chốt

Phần của skill `feature-workflow`. Đọc ở `## Khởi tạo` của `SKILL.md` khi dòng đầu của args là
`YÊU CẦU ĐÃ CHỐT: requirements-interview`. Đây là nguồn duy nhất của đường vào này; B1 tới B7 là các mục của
`SKILL.md` cùng thư mục.

## Nhận diện

Skill `requirements-interview` chạy riêng gửi dòng đó khi người dùng chọn chuyển sang `feature-workflow` ở bước chốt.
Phần sau dòng đó là bản yêu cầu người dùng đã xác nhận, theo `## Output` của skill đó. Người dùng vừa xác nhận nó,
nên B1 không phỏng vấn lại.

Bản yêu cầu thiếu bảng AC, bảng AC còn ô trống, hoặc thiếu trường `UI`: bỏ dòng đánh dấu, dùng cả phần còn lại làm
`STORY` và chạy B1 như thường.

## Khởi tạo

`STORY` = mục tiêu của bản yêu cầu. Mọi việc khác của `## Khởi tạo` vẫn chạy với `STORY` đó: phân loại bàn giao theo
`deliverable-routing.md`, `SLUG`, `DIR`, kiểm nhánh và thay đổi chưa commit, plan mode.

## B1

1. Bỏ bước 1 của B1: không gọi `requirements-interview`. Ghi nguyên bản yêu cầu, bỏ dòng đánh dấu, vào
   `01-requirements.md` (chưa có `Trạng thái: xong`). Ở plan mode thì ghi vào mục `## 01-requirements.md` của
   `PLAN_FILE` theo `plan-mode.md`.
2. Làm bước 2 của B1 như thường.
3. Làm bước 3 của B1, nhưng bản tóm tắt chỉ gồm các dòng của bước 2 và đường dẫn tới `01-requirements.md` (hay tên
   mục trong `PLAN_FILE`), vì phần của skill người dùng vừa xác nhận. Người dùng sửa yêu cầu thì cập nhật file; câu
   trả lời mở thêm quyết định thì hỏi tiếp theo `questions.md` của skill `requirements-interview`.

Luật còn lại của B1 không đổi: bảng AC còn ô trống, hoặc thiếu trường `UI` thì chưa ghi `Trạng thái: xong` và chưa
sang B2.
