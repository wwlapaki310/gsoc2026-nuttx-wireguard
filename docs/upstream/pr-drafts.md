# Upstream PR description drafts (English)

Ready-to-paste PR bodies, laid out exactly as the official PR template
(apache/nuttx `CONTRIBUTING.md` §2.3 and `.github/PULL_REQUEST_TEMPLATE.md`,
read at upstream `4bc1ab2fd7` on 2026-10-12): **Summary / Impact / Testing /
PR verification Self-Check**. These are drafts: the author opens the PRs.

Last updated: 2026-12-31 (rebased onto upstream `c00567aab3` / apps `da8fe2368` as `pr-2701/*`, signed; follows the crypto library split upstream; ESP32-S3 hardware log on the rebased SHAs in [evidence/rebase-2701](evidence/rebase-2701/README.md); the earlier `pr-2612s/*` on `cc6d5de3c5` stay as they were). Branches, SHAs, CI reproduction and the rules each
section answers are in [submission-checklist.md](submission-checklist.md)
§6 「公式ルールとの照合 (2026-10-12)」.

How to use:

- Every `<...>` is a placeholder the author fills in. `<HW LOG>` blocks are
  required (CONTRIBUTING 1.3 / 1.7.2 / 1.9: build **and runtime logs on at
  least one real hardware target**; sim/QEMU do not count). No hardware log
  has been taken on the signed SHAs: ESP32-S3 on 2026-12-31
  ([evidence/g5-2026-12-31](evidence/g5-2026-12-31/esp32s3-g5.log)).
- The PR title is the first commit's topic (CONTRIBUTING 2.2). Keep the
  `area: Capitalised context.` form.
- Dependencies are declared with **line-anchored `depends-on:` lines outside
  any code block** (`.github/scripts/depends_on.py`). CI cherry-picks the named
  PRs before building. `#1234` or "Depends on #1234" is **not** parsed.
  Use `depends-on: apache/nuttx/pull/<N>` or the full URL.
- The AI disclosure paragraph at the end of each Summary is **optional**.
  The mandatory disclosure is the `Assisted-by:` trailer on every commit
  (CONTRIBUTING 1.5). The paragraph is offered because the ASF guidance asks
  contributors to indicate tool use. The author decides whether to include it
  and keeps it identical to the trailers. The signed branches `pr-2701/*` (and the earlier `pr-2612s/*`)
  carry, as in the author's merged NXDoom commits (apache/nuttx-apps#3869):
  `Assisted-by: Claude:claude-opus-5-5` then `Signed-off-by: satoru akita <...>`,
  and **no `Co-Authored-By:`** (a reviewer asked for it to be removed there).
  Older records also mention Codex: if it was used, add
  `Assisted-by: Codex:<MODEL_VERSION>` before submitting.
- Do not paste `.config`, keys, PSKs, Wi-Fi credentials or public endpoint
  addresses into any log (checklist §3 (b)).

Order and dependencies (merge-strategy.md §2, owner's decision 2026-12-30:
small independent fixes first):
PR-K0 (RTC), PR-L (USB console) and PR-R (netdev_default) any time ; PR-C → (dev@) → PR-K1 ; PR-N ;
then PR-A (nuttx-apps) paired with PR-D.

---

## PR-C — `crypto/chachapoly: Place the 64-bit nonce in the last eight bytes.`

Target: apache/nuttx, branch `pr-2701/crypto-chachapoly` (2 signed commits, `5db5be654a` / `4e4748a2e2` on `c00567aab3`). Since the upstream crypto split, `chachapoly.c` is built only with `CONFIG_CRYPTO_SW_CHACHAPOLY`, so the new tests are under that option as well.

```markdown
## Summary

  * Why: chacha20poly1305_encrypt()/_decrypt() expand their 64-bit counter
    nonce into the 96-bit IETF ChaCha20 nonce by copying it into bytes 0..7.
    RFC 8439 and WireGuard put it in bytes 4..11 with the first four bytes
    zero (wireguard-go: PutUint64(nonce[4:], counter)). The two layouts agree
    only for counter 0, so a standard peer accepts the first message of a
    session and rejects every later one.
  * What: crypto/chachapoly.c (the fix) and crypto/testmngr.c/.h (new
    known-answer tests).
  * How: copy the counter to le_nonce_array + 4. xchacha20poly1305_*() pass
    their 64-bit nonce remainder to the same functions and are fixed by the
    same change. A second commit adds ChaCha20-Poly1305 vectors for
    counters 0, 1 and 2 (a misplaced nonce fails from counter 1), a
    decryption round trip, a forged-tag rejection, and an
    XChaCha20-Poly1305 vector that also covers HChaCha20. They run from
    crypto_test() under CONFIG_CRYPTO_ALGTEST.
  * Related: needed by the WireGuard network device (a later PR). No issue.
  * <optional> Generative AI tooling (Claude, claude-opus-5-5) assisted
    with this change; every commit carries an Assisted-by: trailer. I have
    reviewed and tested all of it and take responsibility for it.

## Impact

  * Is new feature added? Is existing feature changed? YES: the output of
    chacha20poly1305_*() and xchacha20poly1305_*() changes for every nonce
    other than 0, to the RFC 8439 layout. New KATs under CRYPTO_ALGTEST.
  * Impact on user (will user need to adapt to change)? NO. There is no
    in-tree caller of these functions.
  * Impact on build (will build process change)? NO.
  * Impact on hardware (will arch(s) / board(s) / driver(s) change)? NO.
  * Impact on documentation (is update required / provided)? NO.
  * Impact on security (any sort of implications)? YES: makes the AEAD
    interoperate with standard implementations. No key handling changes.
  * Impact on compatibility (backward/forward/interoperability)? YES: data
    sealed by the old code with a nonzero counter no longer opens. No
    in-tree user is known to have stored any.
  * Anything else to consider or add? No.

## Testing

  I confirm that changes are verified on local setup and works as intended:
  * Build Host(s): Linux x86_64 (Ubuntu 24.04 container on Windows 11), GCC 13.3.0.
  * Target(s): sim:nsh + CONFIG_CRYPTO + CONFIG_CRYPTO_ALGTEST (+ crypto
    debug output), built with -Wno-cpp -Werror; <HW board:config>.

  Testing logs before change (the new vectors with the chachapoly.c of the
  base commit cc6d5de3c5, sim):

  ```
  test_chacha20poly1305: ERROR: Failed chacha20poly1305 encrypt #1
  up_cryptoinitialize: ERROR: crypto test failed
  ```

  Testing logs after change (ce01673bdc):

  ```
  up_cryptoinitialize: crypto test OK
  ```

  On hardware the fix is exercised by the WireGuard tunnel of
  apache/nuttx#<PR-K1>: ESP32-S3 against WireGuard for Windows, every data
  packet after the first of a session (counter >= 1) decrypts on both
  sides (log in that PR).

## PR verification Self-Check

  * [x] This PR introduces only one functional change.
  * [x] I have updated all required description fields above.
  * [x] My PR adheres to Contributing [Guidelines](https://github.com/apache/nuttx/blob/master/CONTRIBUTING.md) and [Documentation](https://nuttx.apache.org/docs/latest/contributing/index.html) (git commit title and message, coding standard, etc).
  * [ ] My PR is still work in progress (not ready for review).
  * [x] My PR is ready for review and can be safely merged into a codebase.
```

---

## PR-N — `tools/nxstyle: Skip the vendored X25519 in system/wg.`

Target: apache/nuttx, branch `pr-2701/nxstyle-wg` (1 signed commit, `4e980f70d6` on `c00567aab3`).

```markdown
## Summary

  * Why: the nuttx-apps system/wg command (apache/nuttx-apps PR to follow)
    carries an X25519 implementation taken from the STROBE project under the
    MIT license. Its algorithm body keeps the upstream formatting so that it
    can still be diffed against the STROBE source. nuttx-apps CI runs the
    nxstyle of nuttx master, which rejects that formatting.
  * What: tools/nxstyle.c, g_white_files[].
  * How: add wg_x25519.c and wg_x25519.h to g_white_files[], the way other
    vendored sources are listed.
  * Related: apache/nuttx-apps#<PR-A> (needs this to pass its check job).
  * <optional> AI disclosure paragraph (see top of file).

## Impact

  * Is new feature added? Is existing feature changed? NO.
  * Impact on user? NO.
  * Impact on build? NO (style checker only).
  * Impact on hardware? NO.
  * Impact on documentation? NO.
  * Impact on security? NO.
  * Impact on compatibility? NO.
  * Anything else to consider or add? Only these two file names are skipped.

## Testing

  I confirm that changes are verified on local setup and works as intended:
  * Build Host(s): Linux x86_64 (Ubuntu 24.04 container), GCC 13.3.0.
  * Target(s): none (host tool). Checked with tools/checkpatch.sh of
    cc6d5de3c5 with and without this commit, on the apps branch of
    apache/nuttx-apps#<PR-A> (ef381fa27..359a94fb1).

  Testing logs before change (checkpatch.sh -c -u -m -g ef381fa27..359a94fb1
  in the apps tree, tools of cc6d5de3c5):

  ```
  system/wg/wg_x25519.c:71:50: error: Left bracket not on separate line
  system/wg/wg_x25519.c:71:62: error: Right bracket not on separate line
  ...  (448 errors, all in wg_x25519.c and wg_x25519.h)
  ```

  Testing logs after change (same command, tools of ad33cca335):

  ```
  no errors ("All checks pass" with the signed apps commits)
  ```

## PR verification Self-Check

  (same five boxes as PR-C)
```

---

## PR-K1 — `drivers/net/wireguard: Add the WireGuard device.`

Target: apache/nuttx, branch `pr-2701/wireguard-driver` (6 signed commits on top of
PR-C, upstream base `c00567aab3`; `746d653506` .. `630c8150fe`, driver `fadce2b109`).
The rebase added one commit at the front, `crypto: Add a CRYPTO_SW_BLAKE2S library
option.`: since the upstream crypto split builds `blake2s.c` only with the entropy
pool, the driver could not get BLAKE2s on a board with a hardware RNG. NET_WIREGUARD
now selects `CRYPTO_SW_BLAKE2S`, `CRYPTO_SW_CHACHAPOLY` and `CRYPTO_SW_CURVE25519`
(was `CRYPTO_CURVE25519`, removed upstream). One conflict in
`netdev_register.c` with `c33c453645` (removal of `d_llhdrlen`) was resolved by
dropping the line upstream dropped.
Compared with `pr-2612b`, the driver commit no longer carries the three
test-only Kconfig options and their code (kept on the fork branch
`pr-2612c/test-hooks` for the regression tests), and it calls
`explicit_bzero()` / `timingsafe_bcmp()` directly instead of through
one-line wrappers. Open it after
PR-C is merged and the branch is rebased; until then, add
`depends-on: apache/nuttx/pull/<PR-C>` so CI builds with the fix.

```markdown
## Summary

  * Why: NuttX has no VPN. This adds WireGuard as a virtual network device,
    wg0, so a NuttX device can join a WireGuard network with any standard
    peer (Linux kernel module, wireguard-go, boringtun, another NuttX).
    Closes #9362.
  * What: drivers/net/wireguard/ (new), drivers/net/netdev_upperhalf.c,
    net/netdev/netdev_ioctl.c, include/nuttx/net/ioctl.h and wireguard.h
    (new ABI), net/Kconfig, drivers/drivers_initialize.c, LICENSE,
    boards/sim (sim:wireguard), Documentation/os/drivers/special/net/
    wireguard.rst.
  * How: wg0 is a NET_LL_TUN netdev_lowerhalf driver. It owns a kernel UDP
    socket and an RX kernel thread; outbound datagrams are queued as
    immutable buffers and sent only outside the device lock, so it works on
    buffered UDP, unbuffered UDP and usrsock. When that queue is full,
    transmit returns -EBUSY before encrypting and the upper half retries
    after netdev_lower_txdone(), so a fast sender is held back instead of
    losing packets. Keys and peers are set at run time through five flat,
    pointer-free ioctls (0x0049..0x004d); the private key is write-only.
    The numbers carry no size on purpose: net_ioctl_arglen() returns
    _IOC_SIZE(), and a sized number would be forwarded to a usrsock daemon
    instead of reaching wg0. Cryptography is NuttX's crypto/ (BLAKE2s,
    ChaCha20-Poly1305, Curve25519). The protocol core (wg_noise.c:
    Noise_IKpsk2, key schedule, anti-replay, cookies) is derived from
    wireguard-lwip under BSD-3-Clause, hence ALLOW_BSD_COMPONENTS and the
    LICENSE entry.
  * Commits: (1) a CRYPTO_SW_BLAKE2S option, so BLAKE2s can be built
    without the entropy pool; (2) netdev_upperhalf passes NET_LL_TUN
    packets to ip_input() and skips the VLAN walk for non-Ethernet devices;
    (3) the ioctl ABI; (4) the device; (5) sim:wireguard, the configuration
    that compiles the driver in CI; (6) documentation. Each commit builds.
  * Bundling (CONTRIBUTING 1.7.9): the protocol core has no use and no way
    to be tested without the device, so they are one PR. This is not a
    breaking change: everything is under CONFIG_NET_WIREGUARD (default n).
  * Related: the userspace command is apache/nuttx-apps#<PR-A>, documented
    by #<PR-D>. Design thread: <dev@ archive URL>.
  * <optional> AI disclosure paragraph (see top of file).

depends-on: apache/nuttx/pull/<PR-C>

## Impact

  * Is new feature added? Is existing feature changed? YES: new
    CONFIG_NET_WIREGUARD device. netdev_upperhalf changes only for
    NET_LL_TUN lower halves.
  * Impact on user? NO for existing configurations.
  * Impact on build? YES: new Kconfig options under NET_WIREGUARD.
  * Impact on hardware? NO arch or board code changes (new sim config only).
  * Impact on documentation? YES: wireguard.rst added in this PR. It also
    states that on a usrsock board (Spresense + GS2200M) application
    sockets go to the daemon, so only kernel-answered traffic such as ICMP
    uses the tunnel there.
  * Impact on security? YES: adds an encrypted tunnel. The private key is
    write-only through the ioctl ABI; session keys are zeroed on down.
    Known limitation: TAI64N after a reboot on boards without reliable
    time (documented in wireguard.rst).
  * Impact on compatibility? NO. The ioctl numbers 0x0049..0x004d do not
    overlap existing ones (checked against cc6d5de3c5; CAN took
    0x0046..0x0048).
  * Anything else to consider or add? BUILD_PROTECTED: builds and runs on
    rv-virt:pnsh64 (QEMU MPU model only, not on silicon). There the
    configuration ioctls run on the wg task's user stack, so
    apache/nuttx-apps#<PR-A> sets a larger default wg stack for protected
    builds.

## Testing

  I confirm that changes are verified on local setup and works as intended:
  * Build Host(s): Linux x86_64 (Ubuntu 24.04 container on Windows 11),
    GCC 13.3; RISC-V xPack riscv-none-elf-gcc 14.3.0; Xtensa
    xtensa-esp32s3-elf-gcc esp-12.2.0_20230208; ARM arm-none-eabi-gcc 13.2.1.
  * Target(s): sim:wireguard; rv-virt:knetnsh64 / knetnsh64_smp
    (BUILD_KERNEL); rv-virt:pnsh64 (BUILD_PROTECTED, QEMU);
    esp32s3-devkit:wifi + CONFIG_NET_WIREGUARD (real Wi-Fi);
    spresense:wifi + iS110B v1.0C (real Wi-Fi, usrsock).
  * Peers: Linux kernel WireGuard (sim, QEMU); WireGuard for Windows
    (hardware).

  Testing logs before change: not applicable (new device).

  Testing logs after change:

  ```
  ESP32-S3 DevKit, esp32s3-devkit:wifi + CONFIG_NET_WIREGUARD and
  CONFIG_SYSTEM_WG, this series on c00567aab3 (+ the netdev_default()
  change, sent separately) + apache/nuttx-apps#<PR-A>, peer WireGuard for
  Windows over the same access point:

  nsh> uname -a
  NuttX  13.2.0-RC0 b402b0e5e6-dirty Dec 31 2026 03:49:54 xtensa esp32s3-devkit
  nsh> ifconfig wg0
  wg0     Link encap:UNSPEC at RUNNING mtu 1420
          inet addr:10.10.0.2 DRaddr:0.0.0.0 Mask:255.255.255.0
  nsh> wg show
  interface: wg0
    listening port: 51820
  peer: [PC public key]
    endpoint: 192.168.0.216:51820
    latest handshake: 21 seconds ago
    transfer: 576 B received, 608 B sent
  nsh> ping -c 5 10.10.0.1
  5 packets transmitted, 5 received, 0% packet loss, time 5050 ms
  rtt min/avg/max/mdev = 10.000/12.000/20.000/4.000 ms

  PC> ping -n 5 10.10.0.2
  Packets: Sent = 5, Received = 5, Lost = 0 (0% loss), average 8 ms

  ("-dirty": the build adds a headless rcS to the board directory.)
  sim suite (verify-sim-wg-suite.sh): PASS: complete sim suite
  per-commit sim build, -Wno-cpp -Werror: PASS (9/9)
  rv-virt:knetnsh64 / knetnsh64_smp (BUILD_KERNEL) against Linux kernel
  WireGuard, rv-virt:pnsh64 (BUILD_PROTECTED) 5/5, CMake sim:nsh: PASS
  ```

  Reference figures, one ESP32-S3 DevKit, one access point, one PC, three
  runs (docs: <link to the measurement README>). They describe this set-up,
  not WireGuard on NuttX in general:

  | | wlan0 | wg0 |
  |---|---|---|
  | TCP board -> PC, default config | 1.65 Mbit/s | 0.95 Mbit/s |
  | TCP board -> PC, CONFIG_NET_SEND_BUFSIZE=16384 | 2.95 Mbit/s | 1.59 Mbit/s |
  | UDP board -> PC, received | 3.7 Mbit/s | 2.0 Mbit/s (3 % loss) |

  With the default send buffer both paths are limited by the per-connection
  TCP buffer limit of #22089 (3000 bytes with this board's IOB pool), not by
  the tunnel. ChaCha20-Poly1305 on the board takes 370 us per 1420-byte
  packet (about 31 Mbit/s), so crypto uses 5-7 % of the CPU at these rates.

## PR verification Self-Check

  (same five boxes as PR-C)
```

---

## PR-D — `Documentation: Add the system/wg command.`

Target: apache/nuttx, branch `pr-2701/doc-system-wg` (1 signed commit, `98b968fe32`, on top of
PR-K1). CONTRIBUTING 1.8: documentation for nuttx-apps code goes in a separate
nuttx PR. Open it together with PR-A and link the two. A Documentation-only PR
runs only the docs job (`doc.yml`; `build.yml` and `check.yml` ignore
`Documentation/**`), which builds the branch as it is and does not read
`depends-on:`. So PR-D must already contain PR-K1's `wireguard.rst`: open it
after PR-K1 is merged and the branch is rebased.

```markdown
## Summary

  * Why: documentation for the wg command added by apache/nuttx-apps#<PR-A>
    (CONTRIBUTING 1.8).
  * What: Documentation/applications/system/wg/index.rst (new) and a link
    from Documentation/os/drivers/special/net/wireguard.rst.
  * How: describes the configuration options, the subcommands, how the
    private key is kept in the configuration file, and an example session.
  * Related: apache/nuttx-apps#<PR-A>, #<PR-K1>.

## Impact

  * Is new feature added? Is existing feature changed? NO (documentation only).
  * Impact on user / build / hardware / security / compatibility? NO.
  * Impact on documentation? YES: new page.
  * Anything else to consider or add? No.

## Testing

  * Build Host(s): Linux x86_64, python 3.10, pipenv sync (Documentation/Pipfile.lock).
  * `pipenv sync && pipenv run make html` (SPHINXOPTS includes -W), as in
    doc.yml, on 32282699ad: build succeeded (rerun on the rebased branch).

## PR verification Self-Check

  (same five boxes as PR-C)
```

---

## PR-A — `system/wg: Add a WireGuard configuration command.`

Target: apache/nuttx-apps, branch `pr-2701/system-wg` (2 signed commits, `df143f3ec` / `3d1b0560a` on `da8fe2368`). Its check
job uses the nxstyle of nuttx master, so PR-N must be merged first. Its build
job applies the `depends-on:` PRs.

```markdown
## Summary

  * Why: the WireGuard device (apache/nuttx#<PR-K1>) is configured through
    ioctls; this is its userspace client.
  * What: system/wg/ (new) and LICENSE.
  * How: the wg NSH command configures wg0 over the ioctl ABI and reads and
    writes wg(8)-format configuration files. Subcommands: up, down, show,
    showconf, setconf, saveconf, set, genkey, pubkey. The driver never
    returns the private key, so the configuration file is its only copy:
    persistence failures are reported instead of ignored, and saving first
    reserves an exclusive recovery copy of the old file, because a NuttX VFS
    rename may unlink the destination before the new file is in place.
    genkey/pubkey work without the device; pubkey uses wg_x25519.c, taken
    from the STROBE project under the MIT license (recorded in LICENSE by
    the second commit), instead of cryptodev, which would pull the whole
    software cipher suite in for one scalar multiplication.
  * Related: apache/nuttx#<PR-K1> (ABI), apache/nuttx#<PR-N> (nxstyle
    exclusion), documentation apache/nuttx#<PR-D>.
  * <optional> AI disclosure paragraph (see top of file).

depends-on: apache/nuttx/pull/<PR-K1>
depends-on: apache/nuttx/pull/<PR-N>

## Impact

  * Is new feature added? Is existing feature changed? YES: new
    CONFIG_SYSTEM_WG command.
  * Impact on user? NO for existing configurations.
  * Impact on build? NO (new Kconfig option, default n).
  * Impact on hardware? NO.
  * Impact on documentation? YES: apache/nuttx#<PR-D>.
  * Impact on security? YES: handles the private key; the configuration
    file is written with mode 0600 through exclusive temporary files.
  * Impact on compatibility? NO. Configuration files are wg(8) format.
  * Anything else to consider or add? wg_x25519.c keeps the STROBE body
    unchanged; the adaptation block defines X25519_SUPPORT_VERIFY 0 and
    silences a GCC -Wstringop-overread false positive so it builds with
    -Werror. The base64 code for keys is local on purpose: the
    base64_decode() of netutils/codecs turns an invalid character into zero
    bits, and a mistyped key must be refused, not silently changed (stated
    in a comment in wg_main.c).

## Testing

  I confirm that changes are verified on local setup and works as intended:
  * Build Host(s): Linux x86_64 (Ubuntu 24.04 container), GCC 13.3.0;
    RISC-V xPack riscv-none-elf-gcc 14.3.0; Xtensa xtensa-esp32s3-elf-gcc
    esp-12.2.0_20230208; ARM arm-none-eabi-gcc 13.2.1.
  * Target(s): sim:wireguard (each commit with -Wno-cpp -Werror, and the
    sim test suite against Linux kernel WireGuard); rv-virt:knetnsh64 (wg as
    a separate ELF); rv-virt:pnsh64 (BUILD_PROTECTED, QEMU);
    esp32s3-devkit:wifi and spresense:wifi + iS110B v1.0C, both with
    CONFIG_NET_WIREGUARD and CONFIG_SYSTEM_WG, peer WireGuard for Windows.
  * BUILD_PROTECTED: a system call runs on the caller's user stack, so the
    wg stack must also hold the driver's ioctl path (an X25519 scalar
    multiplication when a private key or a peer is set) and the trap and
    interrupt frames. CONFIG_SYSTEM_WG_STACKSIZE therefore defaults to 6144
    when BUILD_PROTECTED (4096 otherwise). With 4096, repeated runs of the
    rv-virt:pnsh64 test failed 7 to 9 of 10 times (stack overflow); with
    6144, 20 of 20 runs passed. Not tested on PROTECTED hardware.

  Testing logs after change:

  ```
  ESP32-S3 (esp32s3-devkit:wifi), apps 3c83e663b, nuttx
  apache/nuttx#<PR-K1>:

  nsh> wg genkey | wg pubkey
  [a 44-character public key]
  nsh> wg show
  interface: wg0
    public key: [board public key]
    listening port: 51820
  peer: [PC public key]
    latest handshake: 9 seconds ago
  nsh> ping -c 5 10.10.0.1
  5 packets transmitted, 5 received, 0% packet loss
  ```

  The configuration was loaded at boot from /data/wg0.conf by wg setconf.

## PR verification Self-Check

  (same five boxes as PR-C)
```

---

## PR-K0 — `sched/clock: Report the tick counter until the RTC is enabled.`

Target: apache/nuttx, branch `pr-2701/rtc-tick-fallback` (1 signed commit,
`ff61561868` on `c00567aab3`; rebased without change from `pr-2612s`, whose cold-boot logs are below). Independent of WireGuard. Issue
text and evidence: [rtc-hires-wdog-regression-draft.md](rtc-hires-wdog-regression-draft.md).

```markdown
## Summary

  * Why: since 4a51c21afce (#15139) the kernel's clock_systime_ticks() is
    derived from clock_systime_timespec(). With CONFIG_RTC_HIRES that
    returns 0 until the RTC is enabled, so before then no timer expires.
    cxd56 with CONFIG_CXD56_RTC_LATEINIT enables the RTC from a watchdog
    that retries every 200 ms until the 32 kHz clock is stable; that
    watchdog never expires, and spresense:wifi hangs before NSH after a
    cold boot on nuttx-13.0.1 and on master. It boots on nuttx-12.7.0.
  * What: sched/clock/clock_systime_timespec.c only.
  * How: while the RTC is not enabled, report the scheduler tick counter
    instead of 0. cxd56_rtc_initialize() already computes its offset as if
    the uptime before the RTC were available this way.
  * Open point for review: when the RTC becomes enabled, system time
    switches from the tick clock to the RTC and can step back once (0.7 s
    in our run). Unpatched, the same switch is a step forward from 0.
    Whether cxd56_rtc_initialize() should keep time continuous is a
    question for the RTC maintainers.
  * <optional> AI disclosure paragraph.

## Impact

  * Is new feature added? Is existing feature changed? Changed: the
    system time before the RTC is enabled, only with CONFIG_RTC_HIRES.
  * Impact on user? YES for RTC_HIRES boards that enable the RTC late:
    they boot again. NO for others.
  * Impact on build? NO.
  * Impact on hardware? Affects RTC_HIRES boards (cxd56).
  * Impact on documentation? NO.
  * Impact on security? NO.
  * Impact on compatibility? See the open point above.

## Testing

  * Build Host: Linux x86_64 container (Ubuntu 24.04), arm-none-eabi-gcc 13.2.1.
  * Target: spresense:wifi with CONFIG_WIFI_BOARD_IS110B_HARDWARE_VERSION_10C
    (the default 10A does not match this add-on board).

  Testing logs before change (cold boot, power cycled):

  Unpatched cc6d5de3c5; the boot stops here, and NSH does not answer a
  newline sent 25 s later:

  ```
  cxd56_farapiinitialize: Mismatched version: loader(20585) != Self(20596)
  cxd56_farapiinitialize: Please update loader and gnssfw firmwares!!
  ```

  Testing logs after change (cold boot, power cycled):

  ```
  cxd56_farapiinitialize: Mismatched version: loader(20585) != Self(20596)
  cxd56_farapiinitialize: Please update loader and gnssfw firmwares!!

  NuttShell (NSH) NuttX-13.1.1
  nsh>
  ```

  A warm reset (for example the reboot after flash_writer) does not
  reproduce the hang: the backup-RAM magic is already written and the RTC
  is enabled without the retry. Both images boot after flashing; the logs
  above were taken after pulling the USB cable (the board's only power).
  The farapi lines are the usual warning about an old loader.

## PR verification Self-Check

  (same five boxes as PR-C)
```

---

## PR-R — `net/netdev: Prefer a device with a default router in netdev_default().`

Target: apache/nuttx, branch `pr-2701/netdev-default-router` (1 signed commit,
`600ab95513` on `c00567aab3`; logs below on `cc6d5de3c5`, rechecked on the rebase). Independent of WireGuard, but found with it.
Evidence: [evidence/netdev-default-2026-12-31](evidence/netdev-default-2026-12-31/README.md).

```markdown
## Summary

  * Why: without CONFIG_NET_ROUTE, traffic for an address outside every
    local subnet goes to netdev_default(), which returned the first device
    that is up. A device without a router that was registered first takes
    that traffic: a tunnel such as tun0 or wg0, registered at start-up,
    comes before a Wi-Fi device that registers late. On an ESP32-S3 with
    wg0 up, pings to 8.8.8.8 and the NTP client's requests went into wg0
    and were dropped; with wg0 down they went out of wlan0.
  * What: net/netdev/netdev_default.c only.
  * How: return the first up device that has a default router (IPv4
    d_draddr or IPv6 d_ipv6draddr). Only if no up device has one, return
    the first up device, as before. Loopback and CAN are still skipped.
  * <optional> AI disclosure paragraph.

## Impact

  * Is new feature added? Is existing feature changed? Changed: which
    device netdev_default() returns when more than one is up.
  * Impact on user? YES for boards with more than one device up where the
    first one has no router: traffic without a route now leaves through
    the device that has one. NO for boards with one device, or where the
    first up device already has a router.
  * Impact on build? NO.
  * Impact on hardware? NO.
  * Impact on documentation? NO.
  * Impact on security? NO.
  * Impact on compatibility? A setup that relied on a device without a
    router getting the traffic (for example a point-to-point link meant
    as the default) now needs CONFIG_NET_ROUTE and a route for that.

## Testing

  * Build Host: Linux x86_64 container (Ubuntu 24.04), xtensa-esp32s3-elf-gcc.
  * Target: esp32s3-devkit:wifi, plus a WireGuard device wg0
    (10.10.0.2/24, no router). wlan0 gets 192.168.0.152/24 and the
    router 192.168.0.1 from DHCP. CONFIG_NET_ROUTE is not set.

  Testing logs before change (wg0 up and running):

  ```
  nsh> ping -c 5 8.8.8.8
  5 packets transmitted, 0 received, 100% packet loss, time 5010 ms
  nsh> ifdown wg0
  ifdown wg0...OK
  nsh> ping -c 5 8.8.8.8
  5 packets transmitted, 5 received, 0% packet loss, time 5000 ms
  ```

  Testing logs after change (wg0 up and running):

  ```
  nsh> ping -c 5 8.8.8.8
  5 packets transmitted, 5 received, 0% packet loss, time 5000 ms
  nsh> ping -c 5 10.10.0.1
  5 packets transmitted, 5 received, 0% packet loss, time 5000 ms
  ```

  sim:wireguard with the WireGuard series: the regression suite passes.

## PR verification Self-Check

  (same five boxes as PR-C)
```

---

## PR-L — `arch/xtensa/esp32s3: Print low-level output on the USB-Serial/JTAG console.`

Target: apache/nuttx, branch `pr-2701/esp32s3-usbserial-lowputc` (1 signed commit,
`24d860ff1e` on `c00567aab3`; rebased without change). Independent of WireGuard. Notes:
[esp32s3-usbserial-lowputc-draft.md](esp32s3-usbserial-lowputc-draft.md).

```markdown
## Summary

  * Why: with CONFIG_ESP32S3_USBSERIAL as the console, CONSOLE_UART is not
    defined and xtensa_lowputc() did nothing. up_putc(), and with it the
    default syslog channel and assertion and panic output, printed nothing:
    a board that crashed was silent.
  * What: arch/xtensa/src/esp32s3/esp32s3_lowputc.c only.
  * How: send the character through esp32s3_usbserial_write() in that
    case, as esp_lowputc.c does for the RISC-V Espressif chips.
  * <optional> AI disclosure paragraph.

## Impact

  * Is new feature added? Is existing feature changed? Changed: low-level
    output now appears on a USB-Serial/JTAG console.
  * Impact on user? YES: syslog and crash output become visible.
  * Impact on build? NO.
  * Impact on hardware? ESP32-S3 with ESP32S3_USBSERIAL only.
  * Impact on documentation? NO.
  * Impact on security? NO.
  * Impact on compatibility? esp32s3_usbserial_write() waits for room in
    the endpoint, as the RISC-V version does: with no host reading the
    port, low-level output can block once the FIFO is full.

## Testing

  * Build Host: Linux x86_64 container (Ubuntu 24.04), xtensa-esp32s3-elf-gcc
    esp-12.2.0_20230208.
  * Target: esp32s3-devkit:wifi with ESP32S3_USBSERIAL=y and UART0 console
    off (the DevKit's native USB port).

  Testing logs before change:

  ```
  nsh> echo info > /proc/mempool
  nsh>
  ```

  Testing logs after change:

  ```
  nsh> echo info > /proc/mempool
                     total    bsize    nused    nfree  nwaiter maxalloc throttle
        g_iob1:      42400      424        0      100        0        0       60
  ...
  ```

## PR verification Self-Check

  (same five boxes as PR-C)
```
