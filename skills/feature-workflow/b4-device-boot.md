# Early device boot

Read by B4 of `/feature-workflow` right after the branch exists, so B7 does not wait for a cold boot.

## When to boot

- Only when `UI evidence` is not `none` (a missing field counts as `none`), `UI` is Android or iOS, and
  `Run environment` names an emulator or simulator and its name. No name: no boot; B7 works as without it.
- `UI evidence` `none` or missing: no boot, no `Device` line, even when `UI` is Android or iOS.
- Real device, Web, CLI/TUI or `UI: none`: no boot, no `Device` line.
- Redoing B4 with a `Device` line already in `04-implementation.md`: keep it, do not reboot; `fw-7-evidence` checks
  that the device is still online.

## How to boot

1. The device already runs (`adb devices` lists an emulator, `xcrun simctl list devices booted` a simulator): record
   its id only.
2. Otherwise run one Bash command with `run_in_background: true`, do not wait for the boot or block B4, and go on.
   The command times the seconds from start until the device is ready (`date +%s`) and prints them.
   - Android: `emulator -avd <avd> -port <port>` detached (`nohup ... &`, `<port>` a free even number, id
     `emulator-<port>`), then `adb -s emulator-<port> wait-for-device` and wait until `sys.boot_completed` is `1`.
   - iOS: `xcrun simctl boot <udid>`, then `xcrun simctl bootstatus <udid>`; the id is `<udid>`.
3. Note the id and start time (`date +%H:%M:%S`). Write `Device: <id>, boot <start time>` just under the `BASE` line,
   together with `BASE` at step 4 of B4, when `04-implementation.md` is first written
   (`${CLAUDE_SKILL_DIR}/b4-code.md`); for a device already running in step 1, write `Device: <id>, already running`.
   When the command succeeds, append `ready after <s>s` to that line (or include it if it reports first); if it
   fails, append `boot error: <error line>` and do not stop B4.
