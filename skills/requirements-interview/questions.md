# Interview questions

Đọc bởi `requirements-interview` trước câu hỏi đầu tiên. Con số, luật lựa chọn và khung câu hỏi của cuộc phỏng
vấn chỉ nằm ở đây; sửa ở đây, không chép vào `SKILL.md`.

Write the question cards, the column headers, the answer syntax line, and the `Handoff` block in
the user's language. Keep `Q1`, `T1`, `(a)`,
`Low`/`Mid`/`High`, `yes`, the symbols, and skill names.

## Counts

- 6 lựa chọn mỗi câu.
- Chỉ được 2 lựa chọn khi câu thật sự chỉ có 2 lựa chọn, và phải nói vì sao ngay trong câu.
- Tối đa 5 câu mỗi vòng.

## Required branches

Mỗi story đi qua đủ 7 nhánh sau, kể cả khi story trông nhỏ:

1. Luồng chính: người dùng làm gì và thấy gì khi mọi thứ chạy đúng.
2. Trường hợp biên: giá trị rỗng, rất lớn, rất nhiều, lần đầu dùng, thao tác lặp lại.
3. Lỗi và trạng thái rỗng: mất mạng, server lỗi, không có dữ liệu, thao tác bị huỷ giữa chừng.
4. Quyền hoặc người dùng khác: ai được thấy hay làm gì, nhiều người hoặc nhiều thiết bị cùng lúc.
5. Dữ liệu cũ và tương thích: dữ liệu, cấu hình hay phiên bản đang có thì sao sau khi đổi.
6. Out of scope: phần nào cố ý không làm trong story này.
7. Cách đo thành công: dấu hiệu nào cho biết story đã xong và đúng.

Mỗi nhánh đóng bằng đúng một cách:

- Tự tra code trả lời được: ghi điều tra được kèm file:line vào khối `Looked up`.
- Người dùng phải quyết định: hỏi bằng một câu theo `## Question card`.
- Story không chạm nhánh đó: ghi `not applicable: <reason>`.

## Choice rules

- Các lựa chọn khác nhau về hướng, không chỉ về mức. Sáu điểm trên cùng một trục (gọn hơn, bền hơn) chỉ
  nhìn một khung hẹp và hay bỏ sót lựa chọn tốt nhất.
- Luôn có ít nhất 1 lựa chọn theo chuẩn đã đọc (chuẩn nền tảng và convention của repo). Hàng đó ghi rõ
  nó theo chuẩn hay convention nào (tên chuẩn hoặc file:line).
- Luôn có ít nhất 1 lựa chọn ngoài khung: đặt lại vấn đề, tách story, không làm, hoặc hướng khác hẳn
  cách câu hỏi đang đặt. Lựa chọn ngoài khung trả lời khác câu hỏi đang đặt, không phải thêm một biến
  thể của cùng câu trả lời.
- Hai luật "ít nhất 1" trên áp dụng cho câu 6 lựa chọn. Câu chỉ có 2 lựa chọn thì một trong hai là
  lựa chọn theo chuẩn, và câu đó nói vì sao không có hướng ngoài khung.
- Không có hai lựa chọn chỉ khác nhau ở chi tiết. Hai hàng chỉ khác nhau ở một chi tiết người dùng thấy
  (một dòng in, một nhãn, một tên cột) là cùng một hướng: gộp lại và tìm một hướng khác; và không có
  hai hàng cùng nội dung ở cột What the user sees.
- Mỗi hàng tự đứng được: không ô nào mô tả bằng tham chiếu tới hàng khác ("Như (x)", "giống (x)").
- Lựa chọn nói về yêu cầu (người dùng thấy gì, làm tới đâu), không về cách code: việc đó của
  `solution-brainstorm`. Câu mà các lựa chọn chỉ khác nhau ở cách code thì không hỏi ở đây.
- Lựa chọn của mọi câu chỉ hiện dưới dạng bảng 5 cột
  `Choice | Level | What the user sees | Impact on code and bug risk | When to choose`, kể cả câu 2 lựa chọn và câu
  viết lại sau `<question>?`; không viết lựa chọn thành bullet hay văn xuôi.
- Hàng xếp theo Level từ Low tới High, kể cả hàng ngoài khung. Level là phạm vi và công sức của lựa chọn:
  Low, Mid hoặc High.
- Đúng 1 hàng có ⭐, là lựa chọn trong dòng `➡️ Suggestion`.

## Question card

Mỗi câu đủ để trả lời mà không phải đi tìm thêm thông tin. Người trả lời có thể mới vào dự án, chưa biết bối
cảnh và gần như không biết gì về code, nên viết bằng lời thường.

Mỗi vòng mở đầu bằng khối `Looked up`, một lần, trước câu đầu tiên: những gì bạn tự trả lời từ code trong vòng này, để
người dùng gạt đi nếu sai. Vòng không tự trả lời được gì thì bỏ khối này.

```markdown
🔎 **Looked up** (say so if one is wrong, like `T2 wrong: ...`)

- T1: <điều tra được, bằng lời thường> (<file:line>)
```

Sau khối `Looked up` (nếu có) là Q1 ngay, không có bảng tóm tắt các câu.

```markdown
❓ **Q1** - **<tiêu đề>**

- Decision to settle: <một câu>
- Why it matters: chọn sai thì người dùng thấy hỏng gì
- Context: <1-2 câu cho người mới vào dự án: story hay tính năng này là gì, ai dùng, vì sao đổi>; <1-2 câu lời
  thường tả cái người dùng thấy hôm nay>; phần nào của hệ thống, hiện đang chạy ra sao (dẫn file:line hoặc màn hình).

| Choice | Level | What the user sees | Impact on code and bug risk | When to choose |
|---|---|---|---|---|
| (a) ... | <Low/Mid/High> | ... | ... | ... |
| (b) ... | <Low/Mid/High> | ... | ... | ... |
| (c) ⭐ ... | <Low/Mid/High> | ... | ... | ... |
| (d) ... | <Low/Mid/High> | ... | ... | ... |
| (e) ... | <Low/Mid/High> | ... | ... | ... |
| (f) ... | <Low/Mid/High> | ... | ... | ... |

➡️ Suggestion: <choice>, because <reason>.
```

⭐ đặt ở hàng được đề xuất, hàng nào cũng được; khung đặt nó ở (c) chỉ làm ví dụ. Số hàng ở mỗi Level tuỳ
câu, không cần đều.

Luật lời thường: mỗi thuật ngữ dự án (class, module, flag, tên màn hình) giải thích ở lần đầu xuất hiện hoặc thay bằng
cái người dùng thấy. Mỗi ô trong bảng chỉ nói một ý, ngắn. Trong bảng, cột `What the user sees` bắt buộc có ví dụ cụ
thể (màn hình, giá trị hoặc kịch bản).

Câu chỉ có 2 lựa chọn thì bảng có 2 hàng (a), (b), và dòng `Decision to settle` nói vì sao chỉ có 2.

Trước khi gửi vòng, soát từng câu theo các luật ở `## Choice rules` và khung card trên, rồi soát thêm: card còn
thuật ngữ dự án chưa giải thích, người mới vào dự án đọc card mà không trả lời được, hoặc người mới không phân biệt
được các lựa chọn, hoặc lựa chọn không hiện dưới dạng bảng, thì viết lại câu đó.

## Answer

Ghi cú pháp trả lời một lần mỗi vòng, sau câu cuối của vòng, không lặp trong từng câu:

```markdown
Answer: `yes` (take every suggestion), `<question><letter>` như `1c 2a` (chọn theo câu), `<question>?` như `2?`
(chưa hiểu, giải thích thêm), hoặc trả lời tự do.
```

Câu có `<question>?` được viết lại đơn giản hơn, không lặp nguyên văn, lựa chọn vẫn là bảng 5 cột, rồi hỏi lại ở
vòng sau.

## Handoff

Chỉ dùng khi chạy riêng. Bản tóm tắt kết thúc bằng khối này, để người dùng xác nhận và chọn bước kế trong một lượt:

```markdown
Pick one to go on:

- `1`: xác nhận rồi chạy `solution-brainstorm` (xem và so các cách làm, chưa code)
- `2`: xác nhận rồi chạy `feature-workflow` (làm trọn quy trình tới commit local)
- `3`: xác nhận rồi implement trực tiếp trong session này
- `4`: sửa yêu cầu hoặc grill thêm

Or answer freely.
```

Đúng 1 lựa chọn trong `1`, `2`, `3` có ⭐ ngay sau số, kèm lý do một câu trên cùng dòng:

- `3` khi thay đổi nhỏ và cách làm đã rõ.
- `1` khi còn nhiều cách giải đáng so trước khi code.
- `2` còn lại.
