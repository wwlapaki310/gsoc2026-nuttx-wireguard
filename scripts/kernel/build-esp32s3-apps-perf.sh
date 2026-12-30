#!/bin/bash
# Build esp32s3-devkit:wifi with the apps (v0.1.x, lwIP-derived, NET_TUN)
# WireGuard from nuttx_port/, on the same upstream base as the pr-2612/*
# kernel series, with the same measurement tools as
# build-esp32s3-kwg-perf.sh. Used to compare the apps and kernel
# implementations under identical conditions (Step 3, issue #23).
#
# Console on USB-Serial/JTAG. No Wi-Fi credentials or keys are built in:
# the board's /data/wapi.conf and /data/wg0.conf are used (the wg(8) file
# written by the kernel version loads unchanged; Address is ignored and
# wg0's address comes from CONFIG_NET_WIREGUARD_LOCAL_IPADDR = 10.10.0.2).
#
# Environment (all optional):
#   NUTTX_REF   nuttx commit (default cc6d5de3c5, base of pr-2612/*)
#   APPS_REF    apps commit  (default ef381fa27,  base of pr-2612/*)
#   OUT         output dir under /work/output (default esp32s3-apps-perf)
#   NUTTX_URL   clone nuttx from this URL (shallow) instead of /src/nuttx
#   APPS_URL    clone apps from this URL (shallow, APPS_REF must be a tag
#               or branch) instead of /src/apps, e.g. when /src/apps lacks
#               the objects of an older release
#   EXTRA       extra kconfig-tweak arguments, applied last
#
# The apps implementation does not build on current master (it uses the
# struct pollfd arg/cb fields that upstream removed); use nuttx-13.0.1:
#   NUTTX_REF=nuttx-13.0.1 APPS_REF=nuttx-13.0.1 \
#   NUTTX_URL=https://github.com/apache/nuttx.git \
#   APPS_URL=https://github.com/apache/nuttx-apps.git
set -euo pipefail
NUTTX_REF=${NUTTX_REF:-cc6d5de3c5}
APPS_REF=${APPS_REF:-ef381fa27}
OUT=${OUT:-esp32s3-apps-perf}
EXTRA=${EXTRA:-}
git config --global --add safe.directory '*'
rm -rf /opt/nuttx /opt/apps
if [ -n "${NUTTX_URL:-}" ]; then
  git clone -q --depth 1 -b "$NUTTX_REF" "$NUTTX_URL" /opt/nuttx 2>/dev/null
else
  git clone -q --shared /src/nuttx /opt/nuttx && git -C /opt/nuttx checkout -q "$NUTTX_REF"
fi
if [ -n "${APPS_URL:-}" ]; then
  git clone -q --depth 1 -b "$APPS_REF" "$APPS_URL" /opt/apps 2>/dev/null
else
  git clone -q --shared /src/apps /opt/apps && git -C /opt/apps checkout -q "$APPS_REF"
fi
cp -r /work/nuttx_port/apps/netutils/wireguard /opt/apps/netutils/
WGVER=$(git -C /work log -1 --format=%h -- nuttx_port/apps/netutils/wireguard)
echo "nuttx $(git -C /opt/nuttx rev-parse --short HEAD)  apps $(git -C /opt/apps rev-parse --short HEAD)  wireguard(apps) $WGVER"

B=/opt/nuttx/boards/xtensa/esp32s3/esp32s3-devkit/src
mkdir -p $B/etc/init.d
# Silent start-up, as in docker/esp32s3-kernel-wg-etc (USB-Serial/JTAG
# blocks once its buffer fills with no reader).
cat > $B/etc/init.d/rcS <<'EOF'
#include <nuttx/config.h>
#ifdef CONFIG_SYSTEM_NTPC
sleep 5
ntpcstart > /dev/null
sleep 5
#endif
#ifdef CONFIG_NET_WIREGUARD
if [ -f CONFIG_NET_WIREGUARD_CONFIG_PATH ]; then
  wg setconf CONFIG_NET_WIREGUARD_CONFIG_PATH > /dev/null
  wg up > /dev/null
fi
#endif
EOF
printf '#include <nuttx/config.h>\n' > $B/etc/init.d/rc.sysinit
grep -q RCSRCS $B/Make.defs || printf '\nifeq ($(CONFIG_ETC_ROMFS),y)\nRCSRCS = etc/init.d/rc.sysinit etc/init.d/rcS\nendif\n' >> $B/Make.defs

cd /opt/nuttx
./tools/configure.sh -a ../apps esp32s3-devkit:wifi >/dev/null
t() { kconfig-tweak "$@"; }
t --enable ALLOW_BSD_COMPONENTS; t --enable CRYPTO; t --enable CRYPTO_RANDOM_POOL
t --enable DEV_URANDOM; t --disable DEV_URANDOM_ARCH; t --enable DEV_URANDOM_RANDOM_POOL
t --enable NET_SOCKOPTS; t --enable NET_TUN; t --set-val NET_TUN_PKTSIZE 1420
make olddefconfig >/dev/null
t --enable NET_WIREGUARD; t --set-val NET_WIREGUARD_MAX_PEERS 4
t --enable NETINIT_DHCPC; t --enable SYSTEM_PING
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
t --disable ESP32S3_UART0; t --disable UART0_SERIAL_CONSOLE; t --enable ESP32S3_USBSERIAL
t --enable NETUTILS_IPERF; t --set-val NETUTILS_IPERF_STACKSIZE 4096
t --enable SCHED_CPULOAD_SYSCLK
t --enable STACK_COLORATION
t --enable FS_PROCFS
if grep -q '^CONFIG_SYSTEM_NXINIT=y' .config; then
  t --disable SYSTEM_NXINIT; t --set-str INIT_ENTRYPOINT nsh_main
fi
make olddefconfig >/dev/null
if [ -n "$EXTRA" ]; then
  # shellcheck disable=SC2086
  t $EXTRA; make olddefconfig >/dev/null
  for c in $(echo "$EXTRA" | grep -oE -- '--enable [A-Z0-9_]+' | cut -d' ' -f2); do
    grep -q "^CONFIG_$c=y" .config || { echo "FAIL: EXTRA --enable $c did not stick"; exit 1; }
  done
fi

fail=0
for c in BUILD_FLAT NET_TUN NET_WIREGUARD CRYPTO_RANDOM_POOL DEV_URANDOM_RANDOM_POOL \
         WIRELESS_WAPI_INITCONF NETINIT_DHCPC SYSTEM_NTPC ETC_ROMFS NSH_TELNET \
         ESP32S3_USBSERIAL NETUTILS_IPERF STACK_COLORATION FS_PROCFS; do
  grep -q "^CONFIG_$c=y" .config || { echo "FAIL: missing CONFIG_$c"; fail=1; }
done
for c in UART0_SERIAL_CONSOLE SYSTEM_NXINIT SYSTEM_WG; do
  ! grep -q "^CONFIG_$c=y" .config || { echo "FAIL: CONFIG_$c must be off"; fail=1; }
done
grep -E '^CONFIG_(NETDEV_STATISTICS|NET_TUN_PKTSIZE|NET_WIREGUARD[A-Z_]*|INIT_ENTRYPOINT|IOB_NBUFFERS|IOB_BUFSIZE)=' .config
[ $fail = 0 ]

make -j"$(nproc)" >/tmp/build.log 2>&1 || { tail -60 /tmp/build.log; exit 1; }
echo "warnings: $(grep -ci 'warning:' /tmp/build.log || true)"
mkdir -p "/work/output/$OUT"
cp nuttx.bin .config "/work/output/$OUT/"
git -C /opt/nuttx log -1 --format='nuttx %h %s' > "/work/output/$OUT/source.txt"
git -C /opt/apps  log -1 --format='apps  %h %s' >> "/work/output/$OUT/source.txt"
echo "wireguard (apps implementation) from gsoc repo $WGVER, nuttx_port/apps/netutils/wireguard" >> "/work/output/$OUT/source.txt"
ls -l "/work/output/$OUT/nuttx.bin"
