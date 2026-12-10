# Xử lý review kế hoạch

Đọc bởi `/feature-workflow` ở bước 6 của B3, khi `fw-3-plan-review` trả về. Review kế hoạch chạy đúng một
vòng, không có checker.

## Ghi kết quả

Ghi vào mục `## Review kế hoạch` của `03-plan.md` ngay khi agent trả về, trước khi sửa, theo bảng:

```markdown
| # | Mức | Dòng kế hoạch hoặc AC | Vấn đề | Bằng chứng | Trạng thái |
|---|---|---|---|---|---|
| 1 | Major | <dòng `#` của Bảng bước hoặc AC> | <vấn đề> | <file:line hoặc trích dòng> | mở |
```

Phát hiện thiếu bằng chứng hoặc thiếu dòng kế hoạch hoặc AC thì hạ thành Minor, ghi lý do hạ vào cột
`Vấn đề`.

## Xử lý theo Mức

- Blocker và Major: sửa `03-plan.md` (`Bảng bước`, `Số lô`, thiết kế) rồi ghi `đã sửa: <thay đổi>` vào
  cột `Trạng thái`.
- Blocker không sửa được: dừng và hỏi người dùng, không sang B4.
- Minor: ghi `không sửa` hoặc sửa nếu rẻ và ghi `đã sửa: <thay đổi>`.

Không chạy vòng 2, không spawn checker. Sửa xong không gọi lại `fw-3-plan-review`.

## Kết thúc

Ghi `Trạng thái: xong` vào dòng đầu của `03-plan.md` chỉ khi không còn Blocker hay Major ở trạng thái
`mở`. Không có phát hiện thì ghi `Không có phát hiện` vào `## Review kế hoạch`.
