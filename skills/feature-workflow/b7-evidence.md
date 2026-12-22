Đọc bởi B7 của `/feature-workflow` khi vào bước này. Step 6 of B4 nằm ở `${CLAUDE_SKILL_DIR}/b4-code.md`.

## B7. Evidence

1. Chỉ chạy khi lần verify mới nhất (`## Verify after fixes` của `06-review.md` nếu có, không thì `05-verify.md`) không
   có lệnh đỏ và có `HEAD` bằng `git rev-parse --short HEAD`. Không thì verify lại: có `## Verify after fixes` thì bằng
   một
   `fw-5-verify` mới ghi vào đó (sửa theo `Fix loop` với file `06-review.md` nếu đỏ), không có thì làm B5 trước,
   không lấy bằng chứng trên code chưa qua build và test.
2. `UI evidence` lấy từ `07-evidence.md`, không có thì từ `01-requirements.md`, thiếu là `none`; bước này không
   sửa `01-requirements.md`. Yêu cầu video hay ảnh sau B1: ghi `UI evidence: <video|screenshots>` vào `07-evidence.md`,
   và `Run environment` là `not needed` thì hỏi các câu `Run environment` của B1, ghi vào `07-evidence.md`.
   `UI evidence` là `none`: không spawn agent, không hỏi `UI`, trạng thái `no UI` nếu `UI: none` đã ghi
   sẵn, còn lại `no evidence requested`. Khác `none`: `01-requirements.md` không có trường `UI` thì hỏi người
   dùng giá trị `UI` theo định dạng của B1, ghi `UI: <value>` vào `07-evidence.md` thay trường đó (đã có thì dùng
   lại). `UI` (trong `01-requirements.md` hoặc ghi ở bước này) là `UI: none`: không spawn agent, trạng thái
   `no UI`. Không spawn thì ghi lần chạy vào `07-evidence.md` với `HEAD` và trạng thái đó, rồi xong bước.
3. Còn lại: spawn một `fw-7-evidence` mới (trong plugin: `workflow:fw-7-evidence`), không dùng `subagent_type: "fork"`,
   truyền `REQUIREMENTS`, `BASE`, `EVIDENCE_DIR` = `DIR/evidence/`, `EVIDENCE_KIND` = giá trị `UI evidence` ở bước 2,
   `UI` nếu lấy ở bước 2, `DEVICE` = id trong dòng `Device` mà B4 ghi, nếu có (bước 4 chép cả thời gian boot của dòng
   đó). Session chính không tự quay hay chụp, chỉ chép kết quả agent trả. `error dirty working tree`: liệt kê thay đổi,
   đề
   nghị stash hoặc bỏ (không commit), chạy agent mới khi đã sạch. `error no UI`: hỏi `UI` như bước 2 rồi làm lại
   bước 2. Lỗi khác: thử lại một lần bằng agent mới; vẫn lỗi thì ghi vào `07-evidence.md`, dừng, báo người dùng.
4. Ghi lần chạy vào `07-evidence.md`: `HEAD`, `RUN_DIR` agent trả, trạng thái chép nguyên (`video: <file>`,
   `screenshots only: <reason>` hoặc `unchecked: <reason>`) và các file, dòng `Timing` agent trả. File không nằm trong
   `RUN_DIR` của lần chạy này (kiểm bằng `ls`) thì bỏ; không còn file nào thì ghi `unchecked: no evidence file`.
   `unchecked` không chặn và không mở vòng sửa, chỉ đổi lời báo cuối. Trạng thái B7 chỉ ghi vào `07-evidence.md` và báo
   cáo cuối, không ghi vào `01-requirements.md`; file đó không đổi sau B1, trừ dòng `In-place fix agreed` của step 6
   of B4 (kể cả khi hỏi ở B6, `Resume` hay `Fix loop`), dòng `Expectation change agreed` của
   `test-expectation-change.md`
   và dòng `Auto-decided by brainstorm` của `blocker-decision.md`.
