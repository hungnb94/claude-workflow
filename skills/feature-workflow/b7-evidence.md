Đọc bởi B7 của `/feature-workflow` khi vào bước này. Bước 6 B4 nằm ở `${CLAUDE_SKILL_DIR}/b4-code.md`.

## B7. Bằng chứng

1. Chỉ chạy khi lần verify mới nhất (`## Verify sau sửa` của `06-review.md` nếu có, không thì `05-verify.md`) không
   có lệnh đỏ và có `HEAD` bằng `git rev-parse --short HEAD`. Không thì verify lại: có `## Verify sau sửa` thì bằng một
   `fw-5-verify` mới ghi vào đó (sửa theo `Vòng sửa` với file `06-review.md` nếu đỏ), không có thì làm B5 trước (run
   bố cục cũ: theo `legacy-resume.md`), không lấy bằng chứng trên code chưa qua build và test.
2. `Bằng chứng UI` lấy từ `07-evidence.md`, không có thì từ `01-requirements.md`, thiếu là `không`; bước này không
   sửa `01-requirements.md`. Yêu cầu video hay ảnh sau B1: ghi `Bằng chứng UI: <video|ảnh>` vào `07-evidence.md`,
   và `Môi trường chạy` là `không cần` thì hỏi các câu `Môi trường chạy` của B1, ghi vào `07-evidence.md`.
   `Bằng chứng UI` là `không`: không spawn agent, không hỏi `UI`, trạng thái `không có UI` nếu `UI: không` đã ghi
   sẵn, còn lại `không yêu cầu bằng chứng`. Khác `không`: `01-requirements.md` không có trường `UI` thì hỏi người
   dùng giá trị `UI` theo định dạng của B1, ghi `UI: <giá trị>` vào `07-evidence.md` thay trường đó (đã có thì dùng
   lại). `UI` (trong `01-requirements.md` hoặc ghi ở bước này) là `UI: không`: không spawn agent, trạng thái
   `không có UI`. Không spawn thì ghi lần chạy vào `07-evidence.md` với `HEAD` và trạng thái đó, rồi xong bước.
3. Còn lại: spawn một `fw-7-evidence` mới (trong plugin: `workflow:fw-7-evidence`), không dùng `subagent_type: "fork"`,
   truyền `REQUIREMENTS`, `BASE`, `EVIDENCE_DIR` = `DIR/evidence/`, `EVIDENCE_KIND` = giá trị `Bằng chứng UI` ở bước 2,
   `UI` nếu lấy ở bước 2, `DEVICE` = id trong dòng `Thiết bị` mà B4 ghi, nếu có (bước 4 chép cả thời gian boot của dòng
   đó). Session chính không tự quay hay chụp, chỉ chép kết quả agent trả. `lỗi working tree bẩn`: liệt kê thay đổi, đề
   nghị stash hoặc bỏ (không commit), chạy agent mới khi đã sạch. `lỗi không có UI`: hỏi `UI` như bước 2 rồi làm lại
   bước 2. Lỗi khác: thử lại một lần bằng agent mới; vẫn lỗi thì ghi vào `07-evidence.md`, dừng, báo người dùng.
4. Ghi lần chạy vào `07-evidence.md`: `HEAD`, `RUN_DIR` agent trả, trạng thái chép nguyên (`video: <file>`,
   `chỉ có ảnh: <lý do>` hoặc `chưa kiểm: <lý do>`) và các file, dòng `Thời gian` agent trả. File không nằm trong
   `RUN_DIR` của lần chạy này (kiểm bằng `ls`) thì bỏ; không còn file nào thì ghi `chưa kiểm: không có file bằng chứng`.
   `chưa kiểm` không chặn và không mở vòng sửa, chỉ đổi lời báo cuối. Trạng thái B7 chỉ ghi vào `07-evidence.md` và báo
   cáo cuối, không ghi vào `01-requirements.md`; file đó không đổi sau B1, trừ dòng `Sửa tại chỗ được đồng ý` của bước 6
   B4 (kể cả khi hỏi ở B6, `Làm tiếp` hay `Vòng sửa`), dòng `Đổi kỳ vọng được đồng ý` của `test-expectation-change.md`
   và dòng `Tự quyết qua brainstorm` của `blocker-decision.md`.
