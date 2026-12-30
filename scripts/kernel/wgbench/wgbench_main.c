/****************************************************************************
 * scripts/kernel/wgbench/wgbench_main.c
 *
 * SPDX-License-Identifier: Apache-2.0
 *
 * Micro-benchmark of the crypto primitives the in-kernel WireGuard driver
 * (drivers/net/wireguard) uses, on the target itself: ChaCha20-Poly1305
 * encrypt and decrypt at 64 / 512 / 1420 bytes (1420 = wg0 MTU), BLAKE2s
 * at 64 / 1420 bytes and one X25519 scalar multiplication.
 *
 * Each case runs for at least WGBENCH_MIN_MS of wall time measured with
 * CLOCK_MONOTONIC, so the tick resolution does not dominate. Run it with
 * the network idle; anything else running is included in the time.
 *
 * FLAT build only: it calls kernel crypto directly.
 *
 ****************************************************************************/

#include <nuttx/config.h>

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include <crypto/chachapoly.h>
#include <crypto/curve25519.h>
#include <nuttx/crypto/blake2s.h>

#define WGBENCH_MIN_MS 2000
#define WGBENCH_MAXLEN 1420

static uint8_t g_src[WGBENCH_MAXLEN];
static uint8_t g_dst[WGBENCH_MAXLEN + 16];
static uint8_t g_key[32];

static uint64_t now_us(void)
{
  struct timespec ts;

  clock_gettime(CLOCK_MONOTONIC, &ts);
  return (uint64_t)ts.tv_sec * 1000000 + ts.tv_nsec / 1000;
}

/* Run fn(len) in batches until WGBENCH_MIN_MS has passed; report the
 * per-call time and the byte rate.
 */

static void bench(const char *name, size_t len,
                  void (*fn)(size_t len))
{
  uint64_t start = now_us();
  uint64_t elapsed;
  unsigned long n = 0;
  unsigned long batch = 16;
  int i;

  do
    {
      for (i = 0; i < batch; i++)
        {
          fn(len);
        }

      n += batch;
      elapsed = now_us() - start;
    }
  while (elapsed < WGBENCH_MIN_MS * 1000ull);

  printf("%-22s %5zu B  %8lu calls  %9.1f us/call  %7.3f MB/s\n",
         name, len, n, (double)elapsed / n,
         len ? (double)len * n / elapsed : 0.0);
}

static void do_encrypt(size_t len)
{
  static uint64_t nonce;

  chacha20poly1305_encrypt(g_dst, g_src, len, NULL, 0, nonce++, g_key);
}

static void do_decrypt(size_t len)
{
  /* g_dst holds a valid ciphertext+tag of len bytes, made in main() for
   * this len with nonce 0, so the tag check passes and the full decrypt
   * path (MAC then ChaCha20) is timed.
   */

  if (chacha20poly1305_decrypt(g_src, g_dst, len + 16, NULL, 0, 0,
                               g_key) == 0)
    {
      printf("decrypt: tag check failed\n");
      exit(1);
    }
}

static void do_blake2s(size_t len)
{
  uint8_t out[32];

  blake2s(out, sizeof(out), g_src, len, NULL, 0);
}

static void do_x25519(size_t len)
{
  uint8_t out[32];

  (void)len;
  curve25519(out, g_key, g_src);
}

int main(int argc, FAR char *argv[])
{
  static const size_t sizes[] = { 64, 512, 1420 };
  int i;

  for (i = 0; i < sizeof(g_src); i++)
    {
      g_src[i] = (uint8_t)(i * 7 + 1);
    }

  for (i = 0; i < sizeof(g_key); i++)
    {
      g_key[i] = (uint8_t)(i + 0x80);
    }

  printf("wgbench: min %d ms per case\n", WGBENCH_MIN_MS);

  for (i = 0; i < 3; i++)
    {
      bench("chachapoly encrypt", sizes[i], do_encrypt);
    }

  for (i = 0; i < 3; i++)
    {
      uint8_t plain[WGBENCH_MAXLEN];

      memcpy(plain, g_src, sizes[i]);
      chacha20poly1305_encrypt(g_dst, plain, sizes[i], NULL, 0, 0, g_key);
      bench("chachapoly decrypt", sizes[i], do_decrypt);
      memcpy(g_src, plain, sizes[i]);
    }

  bench("blake2s", 64, do_blake2s);
  bench("blake2s", 1420, do_blake2s);
  bench("x25519 (one scalarmult)", 0, do_x25519);
  printf("wgbench: done\n");
  return 0;
}
