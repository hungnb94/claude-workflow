# Boot thiết bị sớm

Đọc bởi B4 của `/feature-workflow` ngay sau khi có nhánh. Emulator hay simulator cold boot mất vài phút; boot chạy
nền từ B4 thì tới B7 thiết bị đã sẵn sàng thay vì bắt `fw-7-evidence` chờ (issue #92).

## Khi nào boot

- Chỉ khi `Bằng chứng UI` khác `không` (trường thiếu tính là `không`), `UI` là Android hoặc iOS và
  `Môi trường chạy` ghi emulator hoặc simulator kèm tên AVD hay simulator.
  Không ghi tên thì không boot: B7 làm như khi không có thiết bị boot sớm.
- `Bằng chứng UI` là `không` hoặc thiếu: không boot, không ghi dòng `Thiết bị`, kể cả khi `UI` là Android hay iOS.
- Thiết bị thật, Web, CLI/TUI hay `UI: không`: không boot, không ghi dòng `Thiết bị`.
- Làm lại B4 mà `04-implementation.md` đã có dòng `Thiết bị`: giữ dòng đó, không boot lại; `fw-7-evidence` tự
  kiểm thiết bị còn online.

## Cách boot

1. Thiết bị đó đã chạy (`adb devices` có emulator, `xcrun simctl list devices booted` có simulator): chỉ ghi id,
   không boot.
2. Chưa chạy: chạy một lệnh Bash với `run_in_background: true`, không chờ boot xong, không chặn B4, rồi làm tiếp B4.
   Lệnh đo giây từ lúc bắt đầu tới lúc thiết bị sẵn sàng (`date +%s`) và in số đó.
   - Android: `emulator -avd <avd> -port <port>` tách khỏi lệnh (`nohup ... &`, `<port>` chẵn còn trống, id là
     `emulator-<port>`), rồi `adb -s emulator-<port> wait-for-device` và chờ tới khi `sys.boot_completed` là `1`.
   - iOS: `xcrun simctl boot <udid>`, rồi `xcrun simctl bootstatus <udid>`; id là `<udid>`.
3. Nhớ id và giờ bắt đầu (`date +%H:%M:%S`), rồi ghi dòng `Thiết bị: <id>, boot <giờ bắt đầu>` ngay dưới dòng `BASE`,
   cùng lúc với `BASE` ở bước 4 của B4, khi ghi `04-implementation.md` lần đầu (`${CLAUDE_SKILL_DIR}/b4-code.md`); thiết
   bị đã chạy ở bước 1 thì
   `Thiết bị: <id>, đã chạy`. Lệnh nền báo xong thì thêm `sẵn sàng sau <s>s` vào cuối dòng đó (báo trước khi file có
   dòng đó thì ghi luôn khi ghi dòng); lệnh nền lỗi thì thêm `boot lỗi: <dòng lỗi>` và không dừng B4.
