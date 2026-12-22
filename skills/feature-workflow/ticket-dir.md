# Ticket folder

Ticket nằm ngoài repo, gom mọi project về một chỗ:

- `ROOT` = `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/.workflows/`.
- `PROJECT` = `<owner>/<repo>` lấy từ `git remote get-url origin`, bỏ host và đuôi `.git`; hỗ trợ dạng
  `git@host:owner/repo.git` và `https://host/owner/repo.git`. Không có `origin` thì
  `local/<repo root folder name>`.
- `DIR` = `<ROOT><PROJECT>/<SLUG>/`, luôn dùng đường dẫn tuyệt đối.

## Moving an old ticket

`DIR` không có file mà `<repo root>/.workflows/<SLUG>/` (chỗ lưu cũ) có file: hỏi người dùng có chuyển
sang `DIR` không. Không tự chuyển, không đọc song song hai chỗ; người dùng không chuyển thì đi tiếp như `DIR` trống
(ticket mới ở `DIR`), không đọc chỗ cũ.
