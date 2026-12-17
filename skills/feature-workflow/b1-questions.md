# Câu hỏi B1

Đọc bởi B1 của `/feature-workflow` trước câu hỏi đầu tiên. Con số, luật lựa chọn và khung câu hỏi của B1
chỉ nằm ở đây; sửa ở đây, không chép vào `SKILL.md`.

## Counts

- 6 lựa chọn mỗi câu.
- Chỉ được 2 lựa chọn khi câu thật sự chỉ có 2 lựa chọn, và phải nói vì sao ngay trong câu.
- Tối đa 5 câu mỗi vòng.

## Luật lựa chọn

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
  hai hàng cùng nội dung ở cột Người dùng thấy gì.
- Mỗi hàng tự đứng được: không ô nào mô tả bằng tham chiếu tới hàng khác ("Như (x)", "giống (x)").
- Lựa chọn nói về yêu cầu (người dùng thấy gì, làm tới đâu), không về cách code: việc đó của B2. Câu
  mà các lựa chọn chỉ khác nhau ở cách code thì không hỏi ở B1.
- Hàng xếp theo Mức từ Low tới High, kể cả hàng ngoài khung. Mức là phạm vi và công sức của lựa chọn:
  Low, Mid hoặc High.
- Đúng 1 hàng có ⭐, là lựa chọn trong dòng `➡️ Đề xuất`.

## Question card

Mỗi câu đủ để trả lời mà không phải đi tìm thêm thông tin. Người trả lời có thể gần như không biết gì về
code, nên viết bằng lời thường.

```markdown
❓ **Q1** - **<tiêu đề>**

- Quyết định cần chốt: <một câu>
- Vì sao quan trọng: chọn sai thì người dùng thấy hỏng gì
- Bối cảnh: <1-2 câu lời thường tả cái người dùng thấy hôm nay>; phần nào của hệ thống, hiện đang chạy ra
  sao (dẫn file:line hoặc màn hình).

| Lựa chọn | Mức | Người dùng thấy gì | Impact lên code và rủi ro bug | Khi nào chọn |
|---|---|---|---|---|
| (a) ... | <Low/Mid/High> | ... | ... | ... |
| (b) ... | <Low/Mid/High> | ... | ... | ... |
| (c) ⭐ ... | <Low/Mid/High> | ... | ... | ... |
| (d) ... | <Low/Mid/High> | ... | ... | ... |
| (e) ... | <Low/Mid/High> | ... | ... | ... |
| (f) ... | <Low/Mid/High> | ... | ... | ... |

➡️ Đề xuất: <lựa chọn>, vì <lý do>.
```

⭐ đặt ở hàng được đề xuất, hàng nào cũng được; khung đặt nó ở (c) chỉ làm ví dụ. Số hàng ở mỗi Mức tuỳ
câu, không cần đều.

Luật lời thường: `Bối cảnh` mở bằng 1-2 câu lời thường tả cái người dùng thấy hôm nay. Mỗi thuật ngữ dự án
(class, module, flag, tên màn hình) giải thích ở lần đầu xuất hiện hoặc thay bằng cái người dùng thấy. Trong bảng,
cột `Người dùng thấy gì` bắt buộc có ví dụ cụ thể (màn hình, giá trị hoặc kịch bản).

Câu chỉ có 2 lựa chọn thì bảng có 2 hàng (a), (b), và dòng `Quyết định cần chốt` nói vì sao chỉ có 2.

Trước khi gửi vòng, soát từng câu theo các luật ở `## Luật lựa chọn` và khung card trên, rồi soát thêm: card còn
thuật ngữ dự án chưa giải thích, hoặc người mới không phân biệt được các lựa chọn, thì viết lại câu đó.

## Trả lời

Ghi cú pháp trả lời một lần mỗi vòng, sau câu cuối của vòng, không lặp trong từng câu:

```markdown
Trả lời: `yes` (nhận mọi đề xuất), `<số câu><chữ>` như `1c 2a` (chọn theo câu), `<số câu>?` như `2?`
(chưa hiểu, giải thích thêm), hoặc trả lời tự do.
```

Câu có `<số câu>?` được viết lại đơn giản hơn, không lặp nguyên văn, rồi hỏi lại ở vòng sau.
