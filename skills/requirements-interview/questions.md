# Câu hỏi phỏng vấn

Đọc bởi `requirements-interview` trước câu hỏi đầu tiên. Con số, luật lựa chọn và khung câu hỏi của cuộc phỏng
vấn chỉ nằm ở đây; sửa ở đây, không chép vào `SKILL.md`.

## Counts

- 6 lựa chọn mỗi câu.
- Chỉ được 2 lựa chọn khi câu thật sự chỉ có 2 lựa chọn, và phải nói vì sao ngay trong câu.
- Tối đa 5 câu mỗi vòng.

## Nhánh bắt buộc

Mỗi story đi qua đủ 7 nhánh sau, kể cả khi story trông nhỏ:

1. Luồng chính: người dùng làm gì và thấy gì khi mọi thứ chạy đúng.
2. Trường hợp biên: giá trị rỗng, rất lớn, rất nhiều, lần đầu dùng, thao tác lặp lại.
3. Lỗi và trạng thái rỗng: mất mạng, server lỗi, không có dữ liệu, thao tác bị huỷ giữa chừng.
4. Quyền hoặc người dùng khác: ai được thấy hay làm gì, nhiều người hoặc nhiều thiết bị cùng lúc.
5. Dữ liệu cũ và tương thích: dữ liệu, cấu hình hay phiên bản đang có thì sao sau khi đổi.
6. Ngoài phạm vi: phần nào cố ý không làm trong story này.
7. Cách đo thành công: dấu hiệu nào cho biết story đã xong và đúng.

Mỗi nhánh đóng bằng đúng một cách:

- Tự tra code trả lời được: ghi điều tra được kèm file:line vào khối `Tự tra`.
- Người dùng phải quyết định: hỏi bằng một câu theo `## Question card`.
- Story không chạm nhánh đó: ghi `không áp dụng: <lý do>`.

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
- Lựa chọn nói về yêu cầu (người dùng thấy gì, làm tới đâu), không về cách code: việc đó của
  `solution-brainstorm`. Câu mà các lựa chọn chỉ khác nhau ở cách code thì không hỏi ở đây.
- Lựa chọn của mọi câu chỉ hiện dưới dạng bảng 5 cột `Lựa chọn | Mức | Người dùng thấy gì | Impact lên code và rủi ro
  bug | Khi nào chọn`, kể cả câu 2 lựa chọn và câu viết lại sau `<số câu>?`; không viết lựa chọn thành bullet hay văn
  xuôi.
- Hàng xếp theo Mức từ Low tới High, kể cả hàng ngoài khung. Mức là phạm vi và công sức của lựa chọn:
  Low, Mid hoặc High.
- Đúng 1 hàng có ⭐, là lựa chọn trong dòng `➡️ Đề xuất`.

## Question card

Mỗi câu đủ để trả lời mà không phải đi tìm thêm thông tin. Người trả lời có thể mới vào dự án, chưa biết bối
cảnh và gần như không biết gì về code, nên viết bằng lời thường.

Mỗi vòng mở đầu bằng khối `Tự tra`, một lần, trước câu đầu tiên: những gì bạn tự trả lời từ code trong vòng này, để
người dùng gạt đi nếu sai. Vòng không tự trả lời được gì thì bỏ khối này.

```markdown
🔎 **Tự tra** (sai thì nói, ví dụ `T2 sai: ...`)

- T1: <điều tra được, bằng lời thường> (<file:line>)
```

Mỗi vòng có ít nhất 1 câu thì có bảng tổng quan, một lần, sau khối `Tự tra` (nếu có) và trước Q1: một hàng mỗi câu,
cột `Level` là Mức của lựa chọn được đề xuất.

```markdown
| # | Question | Decision to make | ⭐ Recommendation | Level |
|---|---|---|---|---|
| Q1 | <tiêu đề> | <một câu> | (c) <lựa chọn> | <Low/Mid/High> |
```

```markdown
❓ **Q1** - **<tiêu đề>**

- Quyết định cần chốt: <một câu>
- Vì sao quan trọng: chọn sai thì người dùng thấy hỏng gì
- Bối cảnh: <1-2 câu cho người mới vào dự án: story hay tính năng này là gì, ai dùng, vì sao đổi>; <1-2 câu lời
  thường tả cái người dùng thấy hôm nay>; phần nào của hệ thống, hiện đang chạy ra sao (dẫn file:line hoặc màn hình).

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

Luật lời thường: mỗi thuật ngữ dự án (class, module, flag, tên màn hình) giải thích ở lần đầu xuất hiện hoặc thay bằng
cái người dùng thấy. Mỗi ô trong bảng chỉ nói một ý, ngắn. Trong bảng, cột `Người dùng thấy gì` bắt buộc có ví dụ cụ
thể (màn hình, giá trị hoặc kịch bản).

Câu chỉ có 2 lựa chọn thì bảng có 2 hàng (a), (b), và dòng `Quyết định cần chốt` nói vì sao chỉ có 2.

Trước khi gửi vòng, soát từng câu theo các luật ở `## Luật lựa chọn` và khung card trên, rồi soát thêm: card còn
thuật ngữ dự án chưa giải thích, người mới vào dự án đọc card mà không trả lời được, hoặc người mới không phân biệt
được các lựa chọn, hoặc lựa chọn không hiện dưới dạng bảng, thì viết lại câu đó.

## Trả lời

Ghi cú pháp trả lời một lần mỗi vòng, sau câu cuối của vòng, không lặp trong từng câu:

```markdown
Trả lời: `yes` (nhận mọi đề xuất), `<số câu><chữ>` như `1c 2a` (chọn theo câu), `<số câu>?` như `2?`
(chưa hiểu, giải thích thêm), hoặc trả lời tự do.
```

Câu có `<số câu>?` được viết lại đơn giản hơn, không lặp nguyên văn, lựa chọn vẫn là bảng 5 cột, rồi hỏi lại ở vòng sau.

## Chuyển tiếp

Chỉ dùng khi chạy riêng. Bản tóm tắt kết thúc bằng khối này, để người dùng xác nhận và chọn bước kế trong một lượt:

```markdown
Chọn để đi tiếp:

- `1`: xác nhận rồi chạy `solution-brainstorm` (xem và so các cách làm, chưa code)
- `2`: xác nhận rồi chạy `feature-workflow` (làm trọn quy trình tới commit local)
- `3`: xác nhận rồi implement trực tiếp trong session này
- `4`: sửa yêu cầu hoặc grill thêm

Hoặc trả lời tự do.
```

Đúng 1 lựa chọn trong `1`, `2`, `3` có ⭐ ngay sau số, kèm lý do một câu trên cùng dòng:

- `3` khi thay đổi nhỏ và cách làm đã rõ.
- `1` khi còn nhiều cách giải đáng so trước khi code.
- `2` còn lại.
