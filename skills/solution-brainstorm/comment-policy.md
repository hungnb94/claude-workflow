# Comment policy

Nguồn duy nhất cho quy tắc comment trong code do workflow viết hoặc sửa.
Đọc bởi `/solution-brainstorm` (skeleton và bước implement ngay sau brainstorm), `/feature-workflow` (B3),
agent `fw-3-implement`, agent `fw-4-review` và agent `fw-4-review-check`.
Sửa quy tắc ở đây, không chép lại vào skill hay agent.

## Mặc định

Không comment. Trước khi định viết comment: đổi tên biến/hàm, tách hàm, đơn giản hoá logic để code tự
giải thích. Chỉ khi vẫn còn điều code không thể hiện được thì mới comment.

## Thay comment WHY

Trước khi giữ một comment WHY, thử lần lượt từng cách dưới đây; cách đầu tiên chứa được điều cần nói thì
dùng nó và bỏ comment:

1. Đặt tên: đổi tên hoặc tách hàm, hằng, biến để tên nói ra ràng buộc.
2. Viết test fail khi ràng buộc bị vỡ, đặt tên test theo ràng buộc đó.
3. Ghi lý do vào commit message của thay đổi.

Chỉ khi cả ba không chứa được thì mới giữ comment, và comment phải thuộc mục "Được giữ".

## Được giữ (chỉ WHY)

- Giới hạn ẩn của API/thiết bị mà tên và test không thể hiện được.
- Workaround: kèm link issue và điều kiện gỡ bỏ.
- License header.
- Doc API công khai khi convention của dự án đích yêu cầu.
- `TODO` kèm issue (`TODO(#123)`, mã issue hoặc URL).
- Marker `// pseudo` trong skeleton của `/solution-brainstorm` khi không chắc API.

## Không viết

- Comment lặp lại code (`// increment i`, `// return result`, `// constructor`).
- Nhãn, banner, phân đoạn (`// ===== Helpers =====`, `// region`).
- Changelog trong code (`// fixed ...`, `// sửa lỗi ...`, `// added for ...`) - lịch sử đã có ở git.
- Tên tác giả, ngày tháng.
- Commented-out code.
- TODO không có issue đi kèm.
- Doc comment chỉ nhắc lại tên hàm và tham số trên code nội bộ.

## Ví dụ

```kotlin
// Xấu: lặp code
// Check if user is adult
if (user.age >= 18) { ... }

// Tốt: tên tự giải thích, không cần comment
if (user.isAdult) { ... }

// Tốt: WHY mà code không thể hiện
// Firmware v2 drops packets under 20 ms apart (issue #312)
delay(MIN_PACKET_GAP)
```

## Phạm vi

Áp dụng cho code bạn viết hoặc sửa, gồm cả comment có sẵn trong mọi function/block mà diff đổi: đọc lại
chúng, xoá hoặc sửa comment không còn đúng với code sau thay đổi. Không xoá comment có sẵn ngoài các
function/block đó. Không áp dụng cho báo cáo markdown trong `.workflows/`.

## Mức độ khi review

| Mức | Khi nào |
|---|---|
| Major | Commented-out code, hoặc comment thừa lặp lại có hệ thống (từ 3 chỗ trong diff) |
| Major | Comment sai sự thật (stale) trong code bị đổi |
| Minor | Comment thừa lẻ tẻ |

Comment WHY đúng mục "Được giữ" thì không phải finding.

## Kiểm máy

`comment-check.sh` (cùng thư mục với file này) liệt kê mọi dòng comment được thêm trong `BASE..HEAD`:
chạy `sh <đường dẫn tuyệt đối tới comment-check.sh> <BASE>` trong repo đích. Mỗi hit là một dòng
`<file>:<line>: <comment>` kèm gợi ý; exit 0 khi không có hit, 1 khi có hit, 2 khi sai cách gọi.
Script bỏ qua các dòng nó nhận ra chắc chắn là được giữ (license, `TODO` kèm issue, `pseudo`, directive
của tool, shebang); các hit còn lại vẫn được đánh giá theo file này. Script không thấy comment stale:
phần đó vẫn kiểm bằng cách đọc theo mục "Phạm vi".
