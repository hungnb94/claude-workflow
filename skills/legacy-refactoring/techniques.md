# Legacy refactoring techniques

Catalog kỹ thuật của skill `legacy-refactoring`; luật dùng chúng nằm trong `SKILL.md`.

## Contents

- Kỹ thuật: Sprout Method, Sprout Class, Wrap Method, Wrap Class, Parameterize Constructor, Extract Interface,
  Extract and Override Call, Branch by Abstraction, Strangler Fig, Mikado Method

## Techniques

### Sprout Method

- Rung: 1
- Hat: feature
- Use when: hành vi mới độc lập và class cũ khởi tạo được trong test.
- Climb when: phải sửa logic đang có, hoặc class cũ không khởi tạo được (sang Sprout Class).
- Steps: viết test fail cho method mới (happy/edge/error); viết method mới dùng bảng tra thay vì nhánh;
  chèn MỘT lời gọi không điều kiện trong method cũ.
- Required tests: unit test happy/edge/error cho method mới; characterization test cho điểm gọi
  nếu đưa vào harness được.
- Remaining debt: code cũ vẫn chưa test.

Ví dụ (pseudo-Python), không dùng `if type ==` trong method cũ:

```python
RATE_BY_REGION = {"eu": 0.2, "us": 0.07}

def tax_for(region, amount):
    return amount * RATE_BY_REGION[region]

def legacy_invoice(order):
    ...
    order.tax = tax_for(order.region, order.amount)
```

Test: `test_tax_for_known_region`, `test_tax_for_zero_amount`, `test_tax_for_unknown_region_raises`.

### Sprout Class

- Rung: 1
- Hat: feature
- Use when: class cũ không đưa vào harness được; class mới là class cụ thể, không interface.
- Climb when: hành vi mới buộc sửa logic cũ, hoặc cần thay thế thành phần có ≥2 implementation hoặc ≥2 consumer.
- Steps: viết test fail cho class mới; viết class mới; chèn MỘT điểm gọi không điều kiện tại code cũ.
- Required tests: unit test happy/edge/error cho class mới; ghi untested debt cho điểm gọi nếu không đưa vào
  harness được.
- Remaining debt: code cũ vẫn chưa test.

### Wrap Method

- Rung: 1
- Hat: feature
- Use when: hành vi mới phải chạy ngay trước/sau mọi lời gọi method cũ.
- Climb when: hành vi mới phải xen vào giữa logic cũ.
- Steps: đổi tên method cũ; tạo method cùng tên cũ gọi hành vi mới (test-first) và method đã đổi tên.
- Required tests: unit test happy/edge/error cho hành vi mới; kiểm thứ tự gọi trước/sau.
- Remaining debt: code cũ vẫn chưa test; tên method dễ gây hiểu lầm.

### Wrap Class

- Rung: 1
- Hat: feature
- Use when: như Wrap Method nhưng không muốn làm to class cũ, hoặc nhiều nơi gọi cần cùng lớp bọc (decorator).
- Climb when: lớp bọc buộc phải dựng interface mới khi chỉ có 1 implementation, hoặc phải sửa logic cũ.
- Steps: viết test fail cho lớp bọc; dùng lại kiểu sẵn có của class cũ; thay chỗ khởi tạo bằng lớp bọc.
- Required tests: unit test happy/edge/error cho lớp bọc; ghi untested debt cho class cũ.
- Remaining debt: code cũ vẫn chưa test.

### Parameterize Constructor

- Rung: 2
- Hat: any
- Use when: constructor tự tạo dependency cứng nên không khởi tạo được trong test.
- Climb when: dependency có ≥2 implementation hoặc ≥2 consumer cần thay song song.
- Steps: thêm tham số dependency vào constructor; giữ constructor cũ truyền giá trị mặc định;
  viết characterization test.
- Required tests: characterization test chốt hành vi hiện tại trước khi sửa.
- Remaining debt: constructor cũ còn tồn tại để tương thích.

### Extract Interface

- Rung: 2
- Hat: any
- Use when: cần thay dependency bằng fake trong test, hoặc task cần nguồn dữ liệu thứ 2 (implementation thứ 2).
- Climb when: đường cũ/mới phải cùng tồn tại qua nhiều commit trong lúc chuyển dần các consumer.
- Steps: trích interface chỉ gồm phương thức được dùng; cho class cũ implement; truyền fake trong test.
- Required tests: characterization test dùng fake; fake là implementation thứ 2, nên seam không phải
  abstraction 1 implementation.
- Remaining debt: interface chỉ có fake trong test thì là seam, cần gỡ khi không còn cần;
  interface có implementation thứ 2 mà task cần lúc build hoặc runtime không phải nợ.

### Extract and Override Call

- Rung: 2
- Hat: any
- Use when: một lời gọi phụ thuộc ngoài (I/O, thời gian) chặn việc kiểm thử method.
- Climb when: nhiều lời gọi ngoài cần thay, hoặc subclass test không đủ.
- Steps: trích lời gọi thành method riêng; override trong subclass dùng cho test; viết characterization test.
- Required tests: characterization test trên subclass test.
- Remaining debt: subclass test và method trích còn tồn tại.

### Branch by Abstraction

- Rung: 3
- Hat: any
- Use when: thay thành phần có ≥2 implementation hoặc ≥2 consumer, đường cũ/mới cùng tồn tại qua nhiều commit.
  Parallel Change (expand, migrate, contract) là biến thể nhỏ.
- Climb when: thay cả hệ thống con qua ranh giới ngoài (sang Strangler Fig).
- Steps: dựng abstraction trên đường cũ; chuyển từng consumer sang abstraction;
  thêm đường mới sau abstraction; chuyển hẳn rồi xoá đường cũ.
- Required tests: characterization test đường cũ; unit test happy/edge/error đường mới; mỗi bước giữ test xanh.
- Remaining debt: hai đường cùng tồn tại cho tới bước xoá.

### Strangler Fig

- Rung: 4
- Hat: any
- Use when: thay hệ thống con qua ranh giới ngoài, chuyển dần từng chức năng.
- Climb when: không có - đề nghị chẻ story.
- Steps: đặt lớp định tuyến ở ranh giới; chuyển từng chức năng sang hệ thống mới; gỡ chức năng cũ khi không còn traffic.
- Required tests: characterization test ở ranh giới cho cả hai đường; unit test happy/edge/error cho phần mới.
- Remaining debt: hệ thống cũ chạy song song cho tới khi gỡ.

### Mikado Method

- Rung: overlay
- Hat: any
- Use when: một bước làm vỡ nhiều chỗ ngoài vùng dự kiến.
  Quy trình: đặt goal, thử đổi ngây thơ, nếu vỡ (build/test đỏ ngoài dự kiến) thì revert toàn bộ lần thử
  và ghi prerequisite làm node con, lặp lại, làm từ lá về goal, mỗi lá xanh.
- Climb when: không áp dụng, Mikado đi kèm bậc đã chọn.
- Steps: ghi graph dạng checklist lồng `- [ ] Goal` / `- [ ] Prereq` / `- [x] ... (xanh)`;
  revert theo cách hoàn tác của workflow; fw ghi graph ở `04-plan.md` mục `### Mikado graph`;
  graph phát hiện thêm khi thực thi ghi ở output impl.
- Required tests: mỗi lá xanh trước khi sang lá kế;
  review kiểm qua diff không còn sửa dở của lần thử hỏng (call site nửa cũ nửa mới, code chết, TODO tạm).
- Remaining debt: không có nếu mọi lá xanh.
