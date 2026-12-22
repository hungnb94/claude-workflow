Phần của skill `feature-workflow`. B1 tới B7 là các mục của `SKILL.md` cùng thư mục.

## Đổi kỳ vọng của test có sẵn

Luật cho mọi đề xuất đổi assertion hay expected value của một test có sẵn, hoặc hành vi production mà test
đó kiểm:

1. Tra history bằng `git log -S '<code hoặc literal chính>'` và/hoặc `git log -L <range>:<file>`, chạy
   trên code bị test và trên test; `fw-0-blocker` chạy việc này (`## Quyết định khi bị chặn` của
   `blocker-decision.md`), session chính không chạy.
2. Dòng `failed existing test needs a new expectation` của agent code: không hỏi người dùng ngay, xử lý theo
   `## Quyết định khi bị chặn` của `blocker-decision.md` với history ở bước 1.
3. Câu hỏi gửi người dùng trích các commit tìm được (hash + subject) và nói hành vi hiện tại có được đặt có
   chủ ý không; không có commit nào thì ghi "no related commit found".
4. History cho thấy hành vi được đặt có chủ ý thì đề xuất mặc định là giữ, trừ khi story nói khác.
5. Người dùng đồng ý đổi kỳ vọng thì ghi dòng `Đổi kỳ vọng được đồng ý: <test>` vào `Các quyết định` của
   `01-requirements.md`, rồi giao lại như bước 3 của `## Quyết định khi bị chặn` của `blocker-decision.md`.
