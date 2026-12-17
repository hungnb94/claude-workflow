# Xử lý review kế hoạch

Đọc bởi `/feature-workflow` ở bước 4 của B3: ghi `03-plan.md`, chia lô, review kế hoạch và xử lý phát hiện.
Review kế hoạch chạy đúng một vòng, không có checker.

Plan mode: mọi đường dẫn `REQUIREMENTS`, `SOLUTION`, `PLAN` dưới đây là plan file kèm heading, `fw-3-plan` nhận thêm
`TRẢ: text`, và session chính ghi text agent trả vào mục `## 03-plan.md` của plan file
(`${CLAUDE_SKILL_DIR}/plan-mode.md`).

## Ghi 03-plan.md

Giao `fw-3-plan` (trong plugin: `workflow:fw-3-plan`) ghi vào `03-plan.md` (chưa có dòng trạng thái); truyền
`REQUIREMENTS`, `SOLUTION`, `PLAN` và `STANDARDS`, không truyền `FINDINGS`. Agent ghi: phương án đã chọn,
đánh giá, thiết kế ở bước 3 nếu có (mục `## Thiết kế`), dòng `Số lô`, `Bảng bước` và `Việc phát sinh` theo
khung dưới. Chia các dòng thành lô và ghi
vào cột `Lô` và dòng `Số lô`. Mặc định số lô = số dòng / 9 làm tròn tới số nguyên gần nhất, tối thiểu 1:
9-13 dòng ra 1 lô, 14 dòng ra 2 lô mỗi lô 7, 18 dòng ra 2 lô mỗi lô 9. Dưới 9 dòng thì 1 lô, không tách hay
gộp dòng để đủ 9: mỗi dòng vẫn là một thay đổi một commit. Chia đều các dòng giữa các lô; dòng phụ thuộc
nhau hoặc cùng file nằm cùng lô hoặc ở lô trước. Chỉ được tăng số lô, không giảm, khi một lô ước tính quá
nặng context (nhiều file phải đọc, chuẩn dài); khi đó `<lý do>` nêu nguồn context gây nặng. Không có trần số lô.

```markdown
Số lô: <n> - <lý do>

## Bảng bước

| # | Mục tiêu | File dự kiến | Lô | Trạng thái |
|---|---|---|---|---|
| 1 | <một thay đổi, một commit> | <file> | 1 | chưa |

## Việc phát sinh

- <việc ngoài phạm vi thấy trong lúc code, chưa làm>
```

## Spawn reviewer

Review kế hoạch theo `Quy mô`: `nhỏ` thì không spawn, ghi `bỏ qua: nhỏ, review kế hoạch không cần` vào
`03-plan.md` (`story-size.md`). Còn lại spawn một agent `fw-3-plan-review` mới (trong plugin:
`workflow:fw-3-plan-review`), không dùng `subagent_type: "fork"`. Chỉ truyền `REQUIREMENTS` (đường dẫn
tuyệt đối tới `01-requirements.md`), `SOLUTION` (`02-solution.md`), `PLAN` (`03-plan.md`) và `STANDARDS`
(các đường dẫn trong `Chuẩn áp dụng`, hoặc `không có`); không truyền gì khác.

## Ghi kết quả

Khi `fw-3-plan-review` trả về, ghi vào mục `## Review kế hoạch` của `03-plan.md` ngay, trước khi sửa, theo bảng:

```markdown
| # | Mức | Dòng kế hoạch hoặc AC | Vấn đề | Bằng chứng | Trạng thái |
|---|---|---|---|---|---|
| 1 | Major | <dòng `#` của Bảng bước hoặc AC> | <vấn đề> | <file:line hoặc trích dòng> | mở |
```

Phát hiện thiếu bằng chứng hoặc thiếu dòng kế hoạch hoặc AC thì hạ thành Minor, ghi lý do hạ vào cột
`Vấn đề`.

## Xử lý theo Mức

- Blocker và Major: giao `fw-3-plan` mới sửa `03-plan.md` (`Bảng bước`, `Số lô`, thiết kế), truyền như
  trên kèm `FINDINGS` là bảng phát hiện (không có cột `Trạng thái`), rồi ghi `đã sửa: <thay đổi>` vào cột
  `Trạng thái`.
- Blocker không sửa được: dừng và hỏi người dùng, không sang B4.
- Minor: ghi `không sửa` hoặc sửa nếu rẻ và ghi `đã sửa: <thay đổi>`.

Không chạy vòng 2, không spawn checker. Sửa xong không gọi lại `fw-3-plan-review`.

## Kết thúc

Ghi `Trạng thái: xong` vào dòng đầu của `03-plan.md` chỉ khi không còn Blocker hay Major ở trạng thái
`mở`. Không có phát hiện thì ghi `Không có phát hiện` vào `## Review kế hoạch`.
