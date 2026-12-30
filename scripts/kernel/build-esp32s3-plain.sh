#!/bin/bash
# esp32s3-devkit:wifi + iperf + cpuload, no WireGuard: the plain wlan0 TCP
# baseline used by esp32s3-tcp-bisect.py.  Runs inside the build container.
# Args: NAME NUTTX_REF APPS_REF [url|bis]
#   (none) clone from /src/{nuttx,apps};  url: shallow clone from GitHub;
#   bis: build in place in /opt/bisrc/{nuttx,apps} (partial clones, see
#        esp32s3-tcp-bisect.py), nuttx already checked out at the commit.
# EXTRA="OPT=VAL ..." sets more Kconfig values. Output: /work/output/NAME.
set -euo pipefail
NAME=$1 NR=$2 AR=$3 URL=${4:-}
if [ "$URL" = bis ]; then
  # in-place in the bisect tree: nuttx is already at the commit to test
  cd /opt/bisrc/nuttx && git clean -xdfq && git checkout -q -- . && cd - >/dev/null
  git -C /opt/bisrc/apps clean -xdfq; git -C /opt/bisrc/apps checkout -q -f "$AR"
  rm -rf /opt/nuttx /opt/apps; ln -s /opt/bisrc/nuttx /opt/nuttx; ln -s /opt/bisrc/apps /opt/apps
  N=/opt/bisrc/nuttx
elif [ -n "$URL" ]; then
  rm -rf /opt/nuttx /opt/apps
  git clone -q --depth 1 -b "$NR" https://github.com/apache/nuttx.git /opt/nuttx 2>/dev/null
  git clone -q --depth 1 -b "$AR" https://github.com/apache/nuttx-apps.git /opt/apps 2>/dev/null
else
  rm -rf /opt/nuttx /opt/apps
  git clone -q --shared /src/nuttx /opt/nuttx; git -C /opt/nuttx checkout -q "$NR"
  git clone -q --shared /src/apps /opt/apps;   git -C /opt/apps checkout -q "$AR"
fi
echo "nuttx $(git -C /opt/nuttx rev-parse --short HEAD) apps $(git -C /opt/apps rev-parse --short HEAD)"
cd "$(readlink -f /opt/nuttx)"
./tools/configure.sh -a ../apps esp32s3-devkit:wifi >/dev/null
t() { kconfig-tweak "$@"; }
t --enable NETINIT_DHCPC; t --enable WIRELESS_WAPI_INITCONF; t --enable SYSTEM_PING
t --disable ESP32S3_UART0; t --disable UART0_SERIAL_CONSOLE; t --enable ESP32S3_USBSERIAL
t --enable NETUTILS_IPERF; t --set-val NETUTILS_IPERF_STACKSIZE 4096
t --enable SCHED_CPULOAD_SYSCLK; t --enable FS_PROCFS
t --set-val NSH_LINELEN 160; t --set-val LINE_MAX 160
# EXTRA="NAME=VAL ..." sets more int options (e.g. NET_SEND_BUFSIZE=16384)
for kv in ${EXTRA:-}; do t --set-val "${kv%%=*}" "${kv#*=}"; done
make olddefconfig >/dev/null
if grep -q '^CONFIG_SYSTEM_NXINIT=y' .config; then t --disable SYSTEM_NXINIT; t --set-str INIT_ENTRYPOINT nsh_main; make olddefconfig >/dev/null; fi
grep -E '^CONFIG_(IOB_NBUFFERS|IOB_BUFSIZE|IOB_THROTTLE|NET_SEND_BUFSIZE|NET_RECV_BUFSIZE|NET_TCP_RECVWNDO|NET_TCP_SEND|ESP32S3_WIFI_[A-Z_]*BUF[A-Z_]*|NETUTILS_IPERF|WIRELESS_WAPI_INITCONF|NETINIT_DHCPC)=' .config
make -j"$(nproc)" >/tmp/build.log 2>&1 || { grep -E ' error' /tmp/build.log | head; exit 1; }
mkdir -p /work/output/$NAME; cp nuttx.bin .config /work/output/$NAME/
ls -l /work/output/$NAME/nuttx.bin
