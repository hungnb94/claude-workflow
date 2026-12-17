Đọc bởi B6 của `/feature-workflow` khi vào bước này.

## B6. Verify

Build và test chỉ chạy ở bước này, sau B5 kể cả khi B5 không sửa gì: một lần, cộng các lần chạy lại sau mỗi lần
sửa của B6. B4, B5 và agent code không chạy chúng. Hit của comment check không làm B6 đỏ và không mở `Vòng sửa`.

1. Spawn một agent `fw-6-verify` mới (trong plugin: `workflow:fw-6-verify`), không dùng
   `subagent_type: "fork"`. Truyền `REQUIREMENTS` (đường dẫn tuyệt đối tới `01-requirements.md`), `CHECKS` (các
   lệnh trong `Lệnh build và test`, hoặc `không có`), `BASE` và `COMMENT_CHECK`
   (`<Base directory của skill này>/../solution-brainstorm/comment-check.sh`). Session chính không tự chạy lệnh
   kiểm, chỉ chép kết quả agent trả. Rút gọn theo `Quy mô`: `story-size.md`.
2. Ghi lần chạy vào `06-verify.md` ngay khi agent trả về: `HEAD` lúc chạy, từng lệnh, exit code, dòng tóm tắt chép
   từ output, dòng lỗi của lệnh đỏ, và kết quả comment check (exit code, số hit, các dòng hit). Agent ghi
   `không có lệnh kiểm` thì nói rõ trong báo cáo cuối là chưa có lần chạy nào.
3. Có lệnh đỏ: không sang B7, không báo xong. Sửa theo `Vòng sửa` với file của bước là `06-verify.md`, dòng đầu `LOẠI: verify`,
   `STEP` là các lệnh đỏ (mỗi mục kèm exit code và dòng lỗi). Agent trả `lỗi`: xử lý theo `Vòng sửa`.
