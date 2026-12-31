# netdev_default(): before and after on the ESP32-S3 (2026-12-31)

The change: `pr-2612s/netdev-default-router` (`8157cf04da` on `cc6d5de3c5`), `net/netdev: Prefer a device with a default router in netdev_default().`

Board: ESP32-S3-DevKitC with Wi-Fi.
- `wlan0` gets its address and the router 192.168.0.1 from DHCP.
- `wg0` has 10.10.0.2/24 and no router. Its peer is the PC (10.10.0.1).
- `CONFIG_NET_ROUTE` is not set, as in `esp32s3-devkit:wifi`.

| Image | nuttx | 8.8.8.8 with wg0 up | 8.8.8.8 with wg0 down |
|---|---|---|---|
| before: the signed G5 image | `c963ad98c5` (`pr-2612s/doc-system-wg`) | **0/5** | 5/5 |
| after | `c963ad98c5` + `8157cf04da` | **5/5** | 5/5 |

The router (192.168.0.1, on the `wlan0` subnet) answered 5/5 in both images. After the change the tunnel still answered 5/5 (`ping 10.10.0.1`).

The two logs, MAC address masked:
- [before-esp32s3.txt](before-esp32s3.txt)
- [after-esp32s3.txt](after-esp32s3.txt)

`uname` shows `-dirty` for two reasons. The ROMFS `rcS` of this board setup is added to the board directory. In the after image the change itself is also in the working tree.

Effect seen before the change:
- While `wg0` was up, the NTP client could not reach its server.
- In the G5 image it ran out of retries and exited. It was missing from `ps` after 8.7 hours.
- A board that starts at 1970 then never gets the time. Its handshakes are refused by a peer that has seen a later timestamp. See [esp32s3-clock-2026-12-31](../../../measurements/esp32s3-clock-2026-12-31/README.md).

The sim suite (`scripts/kernel/verify-sim-wg-suite.sh`) passed on `pr-2612s/doc-system-wg` + this change, with apps `pr-2612s/system-wg`: `PASS: complete sim suite`. nxstyle reports nothing for the changed file.
