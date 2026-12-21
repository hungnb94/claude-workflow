# Phương án đã chọn

Phần của skill `feature-workflow`. Đọc ở `## Khởi tạo` của `SKILL.md` khi dòng đầu của args là
`PHƯƠNG ÁN ĐÃ CHỌN: solution-brainstorm`. Đây là nguồn duy nhất của đường vào này; B1 tới B7 là các mục của
`SKILL.md` cùng thư mục.

## Nhận diện

Skill `solution-brainstorm` chạy riêng gửi dòng đó khi người dùng chọn `<nhãn> 2` ở phần `Chuyển tiếp`. Phần sau
dòng đó gồm phần 4-6 của output brainstorm (các phương án giữ lại, chi tiết, `Recommendation`), dòng
`Người dùng chọn: <nhãn>`, rồi bản yêu cầu đã chốt nếu có (bắt đầu bằng dòng `YÊU CẦU ĐÃ CHỐT: requirements-interview`,
giữ nguyên dòng đó). Người dùng vừa chọn phương án, nên B2 không brainstorm lại.

## Khởi tạo

- Có bản yêu cầu đã chốt: `STORY` và `01-requirements.md` lấy theo `agreed-requirements.md` như khi dòng đầu args là
  dòng `YÊU CẦU ĐÃ CHỐT`.
- Không có: `STORY` là task người dùng đã nêu cho brainstorm; không xác định được thì hỏi, không đoán.
- Mọi việc khác của `## Khởi tạo` vẫn chạy: phân loại bàn giao theo `deliverable-routing.md`, `SLUG`, `DIR`, kiểm nhánh
  và thay đổi chưa commit, plan mode.

## B1

- Có bản yêu cầu đã chốt: B1 chỉ xác nhận, theo `agreed-requirements.md`.
- Không có: B1 phỏng vấn đầy đủ như thường.
- Ở bước xác nhận mà người dùng sửa yêu cầu: hỏi đúng một câu "giữ phương án `<nhãn>` (`1`) hay so lại ở B2 (`2`)".
  Người dùng không sửa thì không hỏi.

## B2

- Giữ phương án (hoặc không hỏi): không gọi `solution-brainstorm`. Ghi phần 4-6 nhận được cùng dòng
  `Người dùng chọn: <nhãn>` vào `02-solution.md` (plan mode: mục `## 02-solution.md` của `PLAN_FILE`), rồi sang B3;
  B3 dùng phương án đó qua bước 0 có sẵn.
- Chọn so lại: B2 chạy như thường (gọi `solution-brainstorm` ở chế độ caller); bỏ phần nhận được và dòng
  `Người dùng chọn` cũ.
