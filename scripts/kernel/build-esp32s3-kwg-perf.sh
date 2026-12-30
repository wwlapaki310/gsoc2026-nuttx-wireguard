#!/bin/bash
# Build esp32s3-devkit:wifi with the in-kernel WireGuard driver (pr-2612/*)
# plus iperf, CPU load and stack coloration, for Step 3/4 measurements.
# Console on USB-Serial/JTAG (the DevKit's COM7). No Wi-Fi credentials are
# built in: join with nsh_wifi.py --save (/data/wapi.conf).
#
# Environment (all optional):
#   NUTTX_BRANCH  nuttx branch to build      (default pr-2612/doc-system-wg)
#   APPS_BRANCH   apps branch                 (default pr-2612/system-wg)
#   OUT           output dir under /work/output (default esp32s3-kwg-perf)
#   BENCH         1 = add scripts/kernel/wgbench (crypto micro-benchmark)
#   EXTRA         extra kconfig-tweak arguments, applied last, e.g.
#                 "--enable NETDEV_STATISTICS --set-val IOB_NBUFFERS 200"
set -euo pipefail
NUTTX_BRANCH=${NUTTX_BRANCH:-pr-2612/doc-system-wg}
APPS_BRANCH=${APPS_BRANCH:-pr-2612/system-wg}
OUT=${OUT:-esp32s3-kwg-perf}
EXTRA=${EXTRA:-}
BENCH=${BENCH:-0}
git config --global --add safe.directory '*'
rm -rf /opt/nuttx /opt/apps
git clone -q --shared -b "$NUTTX_BRANCH" /src/nuttx /opt/nuttx
git clone -q --shared -b "$APPS_BRANCH"  /src/apps  /opt/apps
echo "nuttx $(git -C /opt/nuttx rev-parse --short HEAD)  apps $(git -C /opt/apps rev-parse --short HEAD)"
if [ "$BENCH" = 1 ]; then cp -r /work/scripts/kernel/wgbench /opt/apps/examples/wgbench; fi

B=/opt/nuttx/boards/xtensa/esp32s3/esp32s3-devkit/src
mkdir -p $B/etc/init.d
cp /work/docker/esp32s3-kernel-wg-etc/init.d/rcS /work/docker/esp32s3-kernel-wg-etc/init.d/rc.sysinit $B/etc/init.d/
grep -q RCSRCS $B/Make.defs || printf '\nifeq ($(CONFIG_ETC_ROMFS),y)\nRCSRCS = etc/init.d/rc.sysinit etc/init.d/rcS\nendif\n' >> $B/Make.defs

cd /opt/nuttx
./tools/configure.sh -a ../apps esp32s3-devkit:wifi >/dev/null
t() { kconfig-tweak "$@"; }
t --enable ALLOW_BSD_COMPONENTS; t --enable CRYPTO; t --enable CRYPTO_RANDOM_POOL
t --enable DEV_URANDOM; t --disable DEV_URANDOM_ARCH; t --enable DEV_URANDOM_RANDOM_POOL
t --enable NET_SOCKOPTS
make olddefconfig >/dev/null
t --enable NET_WIREGUARD; t --set-val NET_WIREGUARD_MAX_PEERS 4
make olddefconfig >/dev/null
t --enable SYSTEM_WG; t --enable NETINIT_DHCPC; t --enable SYSTEM_PING
t --enable NETUTILS_CJSON
make olddefconfig >/dev/null
t --enable WIRELESS_WAPI_INITCONF
t --enable SYSTEM_NTPC
t --set-str NETUTILS_NTPCLIENT_SERVER "216.239.35.12"
t --set-val NETUTILS_NTPCLIENT_NUM_SAMPLES 1
t --set-val NETUTILS_NTPCLIENT_TIMEOUT_MS 3000
t --enable FS_ROMFS; t --enable ETC_ROMFS; t --enable BOARDCTL_ROMDISK
t --enable NETUTILS_TELNETD; make olddefconfig >/dev/null
t --enable SYSTEM_TELNETD;   make olddefconfig >/dev/null
t --enable NSH_TELNET
t --set-val SYSTEM_TELNETD_STACKSIZE 4096
t --set-val SYSTEM_TELNETD_SESSION_STACKSIZE 4096
t --set-val NSH_LINELEN 160; t --set-val LINE_MAX 160
t --set-val ESP32S3_SPIFLASH_OP_TASK_STACKSIZE 3072
# console on USB-Serial/JTAG
t --disable ESP32S3_UART0; t --disable UART0_SERIAL_CONSOLE; t --enable ESP32S3_USBSERIAL
# measurement tools
t --enable NETUTILS_IPERF; t --set-val NETUTILS_IPERF_STACKSIZE 4096
t --enable SCHED_CPULOAD_SYSCLK
t --enable STACK_COLORATION
t --enable FS_PROCFS
if [ "$BENCH" = 1 ]; then
  t --enable EXAMPLES_WGBENCH
fi
if grep -q '^CONFIG_SYSTEM_NXINIT=y' .config; then
  t --disable SYSTEM_NXINIT; t --set-str INIT_ENTRYPOINT nsh_main
fi
make olddefconfig >/dev/null
if [ -n "$EXTRA" ]; then
  # shellcheck disable=SC2086
  t $EXTRA; make olddefconfig >/dev/null
  # an --enable whose dependencies are off is silently dropped by olddefconfig
  for c in $(echo "$EXTRA" | grep -oE -- '--enable [A-Z0-9_]+' | cut -d' ' -f2); do
    grep -q "^CONFIG_$c=y" .config || { echo "FAIL: EXTRA --enable $c did not stick"; exit 1; }
  done
fi

fail=0
for c in BUILD_FLAT NET_WIREGUARD SYSTEM_WG CRYPTO_RANDOM_POOL DEV_URANDOM_RANDOM_POOL \
         WIRELESS_WAPI_INITCONF NETINIT_DHCPC SYSTEM_NTPC ETC_ROMFS NSH_TELNET \
         ESP32S3_USBSERIAL NETUTILS_IPERF STACK_COLORATION FS_PROCFS; do
  grep -q "^CONFIG_$c=y" .config || { echo "FAIL: missing CONFIG_$c"; fail=1; }
done
for c in NET_TUN UART0_SERIAL_CONSOLE SYSTEM_NXINIT; do
  ! grep -q "^CONFIG_$c=y" .config || { echo "FAIL: CONFIG_$c must be off"; fail=1; }
done
grep -E '^CONFIG_(NETDEV_STATISTICS|SCHED_CPULOAD[A-Z_]*|NET_WIREGUARD[A-Z_]*|SYSTEM_WG[A-Z_]*|INIT_ENTRYPOINT|NET_TCP_RECVWNDO|IOB_NBUFFERS|IOB_BUFSIZE)=' .config
if [ "$BENCH" = 1 ] && ! grep -q '^CONFIG_EXAMPLES_WGBENCH=y' .config; then
  echo "FAIL: missing CONFIG_EXAMPLES_WGBENCH"; fail=1
fi
[ $fail = 0 ]

make -j"$(nproc)" >/tmp/build.log 2>&1 || { tail -60 /tmp/build.log; exit 1; }
echo "warnings: $(grep -ci 'warning:' /tmp/build.log || true)"
mkdir -p "/work/output/$OUT"
cp nuttx.bin .config "/work/output/$OUT/"
git -C /opt/nuttx log -1 --format='nuttx %h %s' > "/work/output/$OUT/source.txt"
git -C /opt/apps  log -1 --format='apps  %h %s' >> "/work/output/$OUT/source.txt"
ls -l "/work/output/$OUT/nuttx.bin"
