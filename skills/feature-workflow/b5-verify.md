Đọc bởi B5 của `/feature-workflow` khi vào bước này.

## B5. Verify

Build và test chỉ chạy ở bước này, sau B4: một lần, cộng các lần chạy lại sau mỗi lần sửa của B5. B4,
steps 1-3 of B6 và agent code không chạy chúng; verify sau sửa của B6 dùng lại bước 1-2.
Hit của comment check không làm B5 đỏ và không mở `Fix loop`.

1. Spawn một agent `fw-5-verify` mới (trong plugin: `workflow:fw-5-verify`), không dùng
   `subagent_type: "fork"`. Truyền `REQUIREMENTS` (đường dẫn tuyệt đối tới `01-requirements.md`), `CHECKS` (các
   lệnh trong `Build and test commands`, hoặc `none`), `BASE` và `COMMENT_CHECK`
   (`<Base directory of this skill>/../solution-brainstorm/comment-check.sh`). Session chính không tự chạy lệnh
   kiểm, chỉ chép kết quả agent trả. Rút gọn theo `Story size`: `story-size.md`.
2. Ghi lần chạy vào `05-verify.md` ngay khi agent trả về: `HEAD` lúc chạy, từng lệnh, exit code, dòng tóm tắt chép
   từ output, dòng lỗi của lệnh đỏ, và kết quả comment check (exit code, số hit, các dòng hit). Agent ghi
   `no check commands` thì nói rõ trong báo cáo cuối là chưa có lần chạy nào.
3. Có lệnh đỏ: không sang B6, không báo xong. Sửa theo `Fix loop` với file của bước là `05-verify.md`,
   dòng đầu `KIND: verify`,
   `STEP` là các lệnh đỏ (mỗi mục kèm exit code và dòng lỗi). Agent trả `error`: xử lý theo `Fix loop`.
