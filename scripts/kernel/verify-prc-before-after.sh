#!/usr/bin/env bash
# PR-C before/after on sim: boot sim:nsh + CRYPTO + ALGTEST with the KAT
# commit, once with the fixed chachapoly.c and once with the base one.
#
#   verify-prc-before-after.sh [NUTTX_DIR] [APPS_DIR] [BASE] [TIP]
#
# NUTTX_DIR must be a scratch clone: it is checked out and reset.

set -eu
NX=${1:-/opt/pr-nuttx}
APPS=${2:-../pr-apps}   # relative to NUTTX_DIR: configure.sh -a rejects some absolute paths
BASE=${3:-cc6d5de3c5}
TIP=${4:-pr-2612b/crypto-chachapoly}
OUT=${OUT:-/tmp/prc}
mkdir -p "$OUT"

cd "$NX"
orig=$(git rev-parse --abbrev-ref HEAD)
git checkout -q --detach "$TIP"

build_run() {
  local tag=$1
  make distclean >/dev/null 2>&1 || true
  ./tools/configure.sh -l -a "$APPS" sim:nsh >/dev/null
  kconfig-tweak --enable CONFIG_CRYPTO
  kconfig-tweak --enable CONFIG_CRYPTO_ALGTEST
  # Since upstream split the software crypto by library (0e6a2d3759),
  # chachapoly.c and its KATs build only with this; older trees ignore it.
  kconfig-tweak --enable CONFIG_CRYPTO_SW_CHACHAPOLY
  kconfig-tweak --enable CONFIG_DEBUG_FEATURES
  kconfig-tweak --enable CONFIG_DEBUG_ERROR
  kconfig-tweak --enable CONFIG_DEBUG_INFO
  kconfig-tweak --enable CONFIG_DEBUG_CRYPTO
  kconfig-tweak --enable CONFIG_DEBUG_CRYPTO_ERROR
  kconfig-tweak --enable CONFIG_DEBUG_CRYPTO_INFO
  make olddefconfig >/dev/null
  make -j"$(nproc)" EXTRAFLAGS="-Wno-cpp -Werror" >"$OUT/build-$tag.log" 2>&1 \
    || { echo "BUILD FAIL $tag"; tail -20 "$OUT/build-$tag.log"; return 1; }
  timeout 30 ./nuttx <<<"poweroff" >"$OUT/run-$tag.log" 2>&1 || true
  echo "== $tag ($(git rev-parse --short HEAD), chachapoly.c from $2)"
  grep -E 'chacha|crypto test|ERROR' "$OUT/run-$tag.log" || echo "(no crypto line)"
}

build_run after "$TIP"
git checkout -q "$BASE" -- crypto/chachapoly.c
build_run before "$BASE"
git checkout -q HEAD -- crypto/chachapoly.c
make distclean >/dev/null 2>&1 || true
git checkout -q "$orig"
