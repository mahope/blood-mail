#pragma once
#include <stddef.h>
#include <stdint.h>

/* The few functions of libsodium that this package uses, with the sizes written once. A size that is wrong here is a mistake in this
   program and nothing that came from outside, and a library that does not start can do nothing safely. Both end the program, as
   libsodium itself does. What can go wrong with something from outside is in the answer: 1 is done, and 0 is that nothing was
   given out. */

void mail_share_sha256(const uint8_t *in, size_t length, uint8_t *out, size_t room);

/* HKDF-SHA-256, both steps, to a key of 32 bytes. */
void mail_share_hkdf(const uint8_t *salt, size_t salt_length, const uint8_t *secret, size_t secret_length, const uint8_t *purpose, size_t purpose_length, uint8_t *out,
                     size_t room);

/* Argon2id, version 1.3, with one lane. 0 is that there is not memory enough, or that libsodium does not take so much or so little. */
int32_t mail_share_stretch(const uint8_t *password, size_t length, const uint8_t *salt, size_t salt_length, uint32_t memory_kib, uint32_t rounds, uint8_t *out, size_t room);

/* XChaCha20-Poly1305 with a nonce of 24 bytes. What is sealed is 16 bytes longer than the text. */
void mail_share_seal(const uint8_t *key, size_t key_length, const uint8_t *nonce, size_t nonce_length, const uint8_t *place, size_t place_length, const uint8_t *text,
                     size_t length, uint8_t *out, size_t room);
/* 0 is that it does not open. */
int32_t mail_share_open(const uint8_t *key, size_t key_length, const uint8_t *nonce, size_t nonce_length, const uint8_t *place, size_t place_length, const uint8_t *sealed,
                        size_t length, uint8_t *out, size_t room);

/* X25519. */
void mail_share_public(const uint8_t *secret, size_t length, uint8_t *out, size_t room);
/* 0 is that it would be the same for every secret. */
int32_t mail_share_met(const uint8_t *secret, size_t length, const uint8_t *other, size_t other_length, uint8_t *out, size_t room);

/* Ed25519. The secret is the seed of 32 bytes. */
void mail_share_signer(const uint8_t *secret, size_t length, uint8_t *out, size_t room);
void mail_share_sign(const uint8_t *secret, size_t length, const uint8_t *message, size_t message_length, uint8_t *out, size_t room);
/* 0 is that this key did not sign it. */
int32_t mail_share_signed(const uint8_t *by, size_t length, const uint8_t *message, size_t message_length, const uint8_t *signature, size_t signature_length);

/* Whether they are the same, in a time that depends on how long they are and on nothing else. */
int32_t mail_share_same(const uint8_t *a, size_t a_length, const uint8_t *b, size_t b_length);
