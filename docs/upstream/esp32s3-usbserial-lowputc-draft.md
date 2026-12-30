# ESP32-S3: no low-level output on a USB-Serial/JTAG console: PR draft for apache/nuttx

Found while preparing the long run of the WireGuard driver on an ESP32-S3
DevKit (Step 4 of #23). Not specific to WireGuard. Status: **draft, not
filed** (2026-12-30). Patch: [`patches/esp32s3-usbserial-lowputc.patch`](patches/esp32s3-usbserial-lowputc.patch),
branch `esp32s3/usbserial-lowputc` on `cc6d5de3c5`, pushed to the fork (unsigned; the
owner adds `Signed-off-by` and decides `Assisted-by`).

Suggested title: `arch/xtensa/esp32s3: Print low-level output on the
USB-Serial/JTAG console.`

## Problem

With `CONFIG_ESP32S3_USBSERIAL=y` as the console (the DevKit's native USB
port, `/dev/ttyACM0`), `CONSOLE_UART` is not defined, and
`xtensa_lowputc()` in `arch/xtensa/src/esp32s3/esp32s3_lowputc.c` does
nothing. `up_putc()` calls it, so everything that goes through `up_putc()`
is lost:

- the default syslog channel (`CONFIG_SYSLOG_DEFAULT`), so `syslog()` from
  the kernel and drivers prints nothing;
- assertion and panic output: a board that crashes is silent;
- procfs commands that report through syslog, e.g.
  `echo info > /proc/mempool` printed nothing.

The RISC-V Espressif chips already handle this case: `esp_lowputc.c`
(and the legacy `esp32c3_lowputc.c`) send the character through
`esp_usbserial_write()` when the USB serial is the console. ESP32-S3 has
the same helper, `esp32s3_usbserial_write()` ("used mainly for early
debugging"), but nothing calls it.

## Change

```c
   esp32s3_lowputc_send_byte(priv, ch);
+#elif defined(CONFIG_ESP32S3_USBSERIAL)
+  esp32s3_usbserial_write(ch);
 #endif /* CONSOLE_UART */
```

plus the include of `esp32s3_usbserial.h` under the same option.

## Testing

`esp32s3-devkit:wifi` with the console moved to USB-Serial/JTAG
(`ESP32S3_USBSERIAL=y`, `UART0_SERIAL_CONSOLE` off), on `cc6d5de3c5` +
the WireGuard series:

- Before: `echo info > /proc/mempool` prints nothing.
- After: it prints the pool table (`g_iob1`, `g_wrbuffer`, ...) on the
  console, interleaved correctly with NSH.
- Boot, Wi-Fi, NSH and the tunnel work as before. A 37-minute run on this
  image (three load cycles with TCP both ways and UDP into the board, one
  Wi-Fi drop) had no hang, no reboot and no lost USB console
  (`docs/measurements/soak-2026-12-30/`). The planned 12-hour run was cut
  short by the owner's decision.
- `tools/checkpatch.sh -g HEAD~1..HEAD`: all checks pass.

## Review points

- `esp32s3_usbserial_write()` waits until the endpoint has room, as the
  RISC-V version does. If no host reads the port, low-level output can
  block once the FIFO is full. This is the same trade-off the RISC-V chips
  already make; say so in the PR.
- Watch for: in the first soak attempt on this image the host lost the
  USB serial port once (Windows: "device does not recognise the command"),
  3 s after a syslog burst (`echo info > /proc/mempool`) while the console
  driver was also printing iperf output. The board kept running (pings over
  wg0 and wlan0 answered). A 10-minute targeted stress of exactly that mix
  (145 rounds) did not reproduce it, and earlier serial timeouts happened
  on images without this change, so it is not attributed to the patch. The
  soak now logs such events as SERIAL_LOST; check its count before filing.
  Polled writes from `up_putc()` and interrupt-driven writes from the
  driver share the endpoint without a lock, as on the RISC-V chips.
- Not tested: a panic in interrupt context (no crash happened during the
  run). The path is the same `up_putc()`.
