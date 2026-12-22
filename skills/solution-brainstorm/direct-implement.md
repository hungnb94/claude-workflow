# Direct implementation

Nguồn duy nhất của luật "implement trực tiếp trong session này". Đọc bởi `solution-brainstorm` (lựa chọn `1` của
phần 7) và `requirements-interview` (lựa chọn `3` của `## Chuyển tiếp`). Sửa luật ở đây, không chép lại vào skill.

Nguồn để code là phương án đã chọn (brainstorm) hoặc bản yêu cầu đã xác nhận cùng `Applied standards` (interview).

## Before code

1. Session đang ở plan mode: ghi kế hoạch vào plan file rồi gọi `ExitPlanMode` trước khi sửa file.
2. Đang ở nhánh chính (`main`, `master` hoặc nhánh mặc định của repo): tạo nhánh `feature/<slug>` trước khi code.
   `<slug>` lấy từ tên task, chữ thường, ngăn bằng dấu `-`. Nhánh trùng tên đã có thì hỏi người dùng, không đoán.

## Code

- Làm theo nguồn ở trên, các chuẩn đã đọc và `comment-policy.md` (cùng thư mục với file này).
- Viết test trước rồi mới code. Code cũ chưa có test thì viết characterization test cho phần chạm tới trước.

## Commit, build, and test

1. Commit bằng skill `atomic-commit` (người dùng duyệt kế hoạch commit).
2. Sau commit, chạy build và test của repo.
3. Build hoặc test đỏ: sửa, chạy lại. Xanh thì commit bản sửa bằng `atomic-commit` dưới dạng commit mới, không amend.
4. Sửa 2 lần vẫn đỏ: dừng và báo lỗi kèm output của lệnh đỏ.
