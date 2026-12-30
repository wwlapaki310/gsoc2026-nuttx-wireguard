# PR-K0: Spresense cold boot before and after the fix (2026-12-30)

Board: Spresense main board + iS110B v1.0C. Image: stock `spresense:wifi`
with `CONFIG_WIFI_BOARD_IS110B_HARDWARE_VERSION_10C`, arm-none-eabi-gcc 13.2.1.
Written with flash_writer, then the USB cable was pulled and plugged back in
(power off 7.4 s and 3.3 s). The serial port was opened with DTR/RTS low, so
opening it did not reset the board. After 25 s a newline was sent.

| Log | NuttX | Result |
|---|---|---|
| [control-unpatched.log](control-unpatched.log) | `cc6d5de3c5` (upstream, unpatched) | stops after the two `cxd56_farapiinitialize` lines; no NSH, no answer to the newline |
| [patched.log](patched.log) | `74ec7f8670` (`fix/rtc-hires-tick-fallback`) | `NuttShell (NSH) NuttX-13.1.1`, prompt answers |

The two `cxd56_farapiinitialize` lines are the usual old-loader warning.
A warm reboot after flashing booted both images; only a power cycle shows the
difference. Capture script: `coldcap.py` (kept outside the repo; it waits for
the COM port to vanish and come back, then records 40 s).
