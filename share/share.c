#include "share.h"
#include <stdlib.h>
#include "crypto_aead_xchacha20poly1305.h"
#include "crypto_hash_sha256.h"
#include "crypto_kdf_hkdf_sha256.h"
#include "crypto_pwhash.h"
#include "crypto_scalarmult.h"
#include "crypto_sign.h"
#include "core.h"
#include "utils.h"

#define KEY 32
#define NONCE crypto_aead_xchacha20poly1305_ietf_NPUBBYTES
#define TAG crypto_aead_xchacha20poly1305_ietf_ABYTES

_Static_assert(crypto_aead_xchacha20poly1305_ietf_KEYBYTES == KEY && NONCE == 24 && TAG == 16, "XChaCha20-Poly1305");
_Static_assert(crypto_kdf_hkdf_sha256_KEYBYTES == KEY && crypto_hash_sha256_BYTES == KEY, "SHA-256");
_Static_assert(crypto_scalarmult_BYTES == KEY && crypto_scalarmult_SCALARBYTES == KEY, "X25519");
_Static_assert(crypto_sign_SEEDBYTES == KEY && crypto_sign_PUBLICKEYBYTES == KEY && crypto_sign_BYTES == 64, "Ed25519");
_Static_assert(crypto_pwhash_SALTBYTES == 16, "Argon2id");

/* It may be asked any number of times, by several threads. */
static void start(int sizes_are_right) {
    if (!sizes_are_right || sodium_init() < 0) { abort(); }
}

static void done(int answer) {
    if (answer != 0) { abort(); }
}

void mail_share_sha256(const uint8_t *in, size_t length, uint8_t *out, size_t room) {
    start(room == KEY);
    done(crypto_hash_sha256(out, in, length));
}

void mail_share_hkdf(const uint8_t *salt, size_t salt_length, const uint8_t *secret, size_t secret_length, const uint8_t *purpose, size_t purpose_length, uint8_t *out,
                     size_t room) {
    unsigned char middle[crypto_kdf_hkdf_sha256_KEYBYTES];
    start(room == KEY);
    done(crypto_kdf_hkdf_sha256_extract(middle, salt, salt_length, secret, secret_length));
    done(crypto_kdf_hkdf_sha256_expand(out, room, (const char *)purpose, purpose_length, middle));
    sodium_memzero(middle, sizeof(middle));
}

int32_t mail_share_stretch(const uint8_t *password, size_t length, const uint8_t *salt, size_t salt_length, uint32_t memory_kib, uint32_t rounds, uint8_t *out, size_t room) {
    start(room == KEY && salt_length == crypto_pwhash_SALTBYTES);
    return crypto_pwhash(out, room, (const char *)password, length, salt, rounds, (size_t)memory_kib * 1024, crypto_pwhash_ALG_ARGON2ID13) == 0;
}

void mail_share_seal(const uint8_t *key, size_t key_length, const uint8_t *nonce, size_t nonce_length, const uint8_t *place, size_t place_length, const uint8_t *text,
                     size_t length, uint8_t *out, size_t room) {
    start(key_length == KEY && nonce_length == NONCE && room >= TAG && room - TAG == length);
    done(crypto_aead_xchacha20poly1305_ietf_encrypt(out, NULL, text, length, place, place_length, NULL, nonce, key));
}

int32_t mail_share_open(const uint8_t *key, size_t key_length, const uint8_t *nonce, size_t nonce_length, const uint8_t *place, size_t place_length, const uint8_t *sealed,
                        size_t length, uint8_t *out, size_t room) {
    start(key_length == KEY && nonce_length == NONCE && length >= TAG && length - TAG == room);
    return crypto_aead_xchacha20poly1305_ietf_decrypt(out, NULL, NULL, sealed, length, place, place_length, nonce, key) == 0;
}

void mail_share_public(const uint8_t *secret, size_t length, uint8_t *out, size_t room) {
    start(length == KEY && room == KEY);
    done(crypto_scalarmult_base(out, secret));
}

int32_t mail_share_met(const uint8_t *secret, size_t length, const uint8_t *other, size_t other_length, uint8_t *out, size_t room) {
    start(length == KEY && other_length == KEY && room == KEY);
    if (crypto_scalarmult(out, secret, other) == 0) { return 1; }
    sodium_memzero(out, room);
    return 0;
}

void mail_share_signer(const uint8_t *secret, size_t length, uint8_t *out, size_t room) {
    unsigned char both[crypto_sign_SECRETKEYBYTES];
    start(length == KEY && room == KEY);
    done(crypto_sign_seed_keypair(out, both, secret));
    sodium_memzero(both, sizeof(both));
}

void mail_share_sign(const uint8_t *secret, size_t length, const uint8_t *message, size_t message_length, uint8_t *out, size_t room) {
    unsigned char public[crypto_sign_PUBLICKEYBYTES], both[crypto_sign_SECRETKEYBYTES];
    start(length == KEY && room == crypto_sign_BYTES);
    done(crypto_sign_seed_keypair(public, both, secret));
    done(crypto_sign_detached(out, NULL, message, message_length, both));
    sodium_memzero(both, sizeof(both));
}

int32_t mail_share_signed(const uint8_t *by, size_t length, const uint8_t *message, size_t message_length, const uint8_t *signature, size_t signature_length) {
    start(length == KEY);
    return signature_length == crypto_sign_BYTES && crypto_sign_verify_detached(signature, message, message_length, by) == 0;
}

int32_t mail_share_same(const uint8_t *a, size_t a_length, const uint8_t *b, size_t b_length) {
    start(1);
    return a_length == b_length && sodium_memcmp(a, b, a_length) == 0;
}
