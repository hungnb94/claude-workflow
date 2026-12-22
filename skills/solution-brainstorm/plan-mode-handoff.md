# Handoff in plan mode

Nguồn duy nhất của luật "chọn bước kế khi session ở plan mode". Đọc bởi `requirements-interview` và
`solution-brainstorm` khi chạy riêng, trước khi trình khối `Chuyển tiếp`. Sửa luật ở đây, không chép lại vào skill.

Chế độ caller hoặc ngoài plan mode: bỏ qua file này.

Plan mode đòi mỗi lượt kết thúc bằng `AskUserQuestion` hoặc `ExitPlanMode`. Bản yêu cầu hay danh sách phương án chưa
phải là kế hoạch để duyệt: người dùng còn phải chọn bước kế. Vì vậy, trước khi người dùng chọn, không gọi
`ExitPlanMode` và không ghi plan file.

## Ask for the next step

1. In đủ bản tóm tắt hoặc output brainstorm trong chat trước, trừ khối `Chuyển tiếp`.
2. Trong cùng lượt, gọi `AskUserQuestion` với một câu hỏi, chọn một. Mỗi bước của khối `Chuyển tiếp` là một lựa chọn,
   giữ nguyên số, thứ tự và ⭐; lý do của ⭐ nằm trong mô tả của lựa chọn đó.
   - `requirements-interview`: đủ 4 bước `1` tới `4`.
   - `solution-brainstorm`: các bước cho phương án được đề xuất, và câu hỏi nêu nhãn của phương án đó. Câu hỏi nói
     thêm: muốn phương án khác thì gõ `<nhãn> <số>`, như `B 2`, vào ô trả lời tự do. Bước `3` bị ẩn thì menu cũng
     không có.
3. Không có `AskUserQuestion` trong session: in khối `Chuyển tiếp` dạng chữ rồi dừng chờ trả lời, vẫn không gọi
   `ExitPlanMode`.

## After the answer

- Người dùng chọn: làm bước đã chọn ngay trong lượt đó, theo luật của skill cho bước đó. Trả lời tự do cũng theo luật
  của skill. Bước kế tự lo plan file và `ExitPlanMode` của nó.
- Người dùng đóng menu mà không chọn: dừng, không tự chọn bước kế, không gọi `ExitPlanMode`.
