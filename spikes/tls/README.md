# TLS spike

**Question.** Can the client use Blood's own TLS 1.3 (`tls.io`) for mail, with certificate checks that
cannot be turned off?

**Answer (Blood 0.0.19, Linux x86-64, 2026-12-22): yes, technically.** All 30 cases below gave the right
verdict, and the binary links only libc. This shows that the checks work. It is not a security audit.

```sh
blood pkg lock && blood build tlsprobe.main -o tlsprobe
./matrix.sh ./tlsprobe     # certificate cases on loopback, then public hosts
./providers.sh             # which mail and sign-in endpoints speak TLS 1.3 (uses openssl)
```

- Refused: wrong host, expired, not yet valid, self-signed, unknown issuer, partial wildcard, two-label
  wildcard, IP address missing from the certificate, TLS 1.2 only, and a private root nobody opted into.
- Accepted: IMAP at Gmail, Microsoft 365, Hostinger, Fastmail and iCloud; SMTP with STARTTLS at Gmail and
  Microsoft 365; the Google and Microsoft API and sign-in hosts.
- badssl.com only speaks TLS 1.2, so its cases end at the version check. The certificate cases that matter
  are the local ones.

**Limits to carry into the design**

- TLS 1.3 only. Every provider we probed offers it, but an old self-hosted server may not.
- No revocation checking: a revoked certificate is accepted until it expires.
- `nettls` has no parameter that skips verification. A self-hosted server with a private root adds that root.
- STARTTLS replies are read one byte at a time before the upgrade, so injected plaintext cannot leak into the
  encrypted session. Prefer ports with TLS from the start.
