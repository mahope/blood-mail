#!/usr/bin/env bash
# Makes the signed and encrypted messages that the tests of `seal` read, with OpenSSL 3 and GnuPG 2.4 as the other programs.
# Everybody in them is invented, and the keys are made here and used for nothing else. Run it only to add a case: each run makes new keys.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
export GNUPGHOME=$work/gnupg
mkdir -m 700 "$GNUPGHOME"
trap 'gpgconf --kill all; rm -rf "$work"' EXIT
cd "$work"

# What is signed: a part of a message with its own headers, and the ends of lines that mail has.
printf 'Content-Type: text/plain; charset=utf-8\r\n\r\nHello Bo,\r\n\r\nthe meeting is on Friday at 10.\r\n' > part.txt

# ---- certificates: a root, one between, and those of people
ca() { # name, subject, issuer or "", extensions, kind of key, days
    openssl req -new -newkey "$5" ${7:+-pkeyopt "$7"} -nodes -keyout "$1.k" -subj "$2" -out "$1.csr" 2>/dev/null
    printf '%s\n' "$4" > "$1.ext"
    if [ -z "$3" ]; then openssl x509 -req -in "$1.csr" -signkey "$1.k" -days "$6" -extfile "$1.ext" -out "$1.c" 2>/dev/null
    else openssl x509 -req -in "$1.csr" -CA "$3.c" -CAkey "$3.k" -CAcreateserial -days "$6" -extfile "$1.ext" -out "$1.c" 2>/dev/null; fi
}
nl=$'\n'
ca root "/O=Example Trust/CN=Example Root" "" "basicConstraints=critical,CA:TRUE${nl}keyUsage=critical,keyCertSign,cRLSign${nl}subjectKeyIdentifier=hash" rsa:2048 36500
ca mid "/O=Example Trust/CN=Example Mail CA" root "basicConstraints=critical,CA:TRUE,pathlen:0${nl}keyUsage=critical,keyCertSign,cRLSign${nl}subjectKeyIdentifier=hash" ec 36500 ec_paramgen_curve:P-256
mail="basicConstraints=CA:FALSE${nl}extendedKeyUsage=emailProtection${nl}subjectKeyIdentifier=hash"
ca ann "/CN=Ann Berg" mid "$mail${nl}keyUsage=critical,digitalSignature,keyEncipherment${nl}subjectAltName=email:ann@example.com" rsa:2048 36500
ca bo "/CN=Bo Dahl/emailAddress=bo@example.org" mid "$mail${nl}keyUsage=critical,digitalSignature,keyAgreement${nl}subjectAltName=email:bo@example.org" ec 36500 ec_paramgen_curve:P-256
ca web "/CN=www.example.com" mid "basicConstraints=CA:FALSE${nl}extendedKeyUsage=serverAuth${nl}subjectAltName=DNS:www.example.com" ec 36500 ec_paramgen_curve:P-256
ca short "/CN=Ann Berg" "" "$mail${nl}subjectAltName=email:ann@example.com" rsa:1024 36500
ca self "/CN=Ann Berg" "" "$mail${nl}subjectAltName=email:ann@example.com" ec 36500 ec_paramgen_curve:P-384

for n in root mid ann bo; do openssl x509 -in $n.c -outform DER -out "$here/$n.crt"; done
sign() { out=$1; shift; openssl cms -sign -binary -in part.txt -outform DER -out "$here/$out" "$@"; }
sign rsa.p7s -signer ann.c -inkey ann.k -certfile mid.c -md sha256
sign pss.p7s -signer ann.c -inkey ann.k -certfile mid.c -md sha256 -keyopt rsa_padding_mode:pss
sign curve.p7s -signer bo.c -inkey bo.k -certfile mid.c -md sha384
sign named-by-key.p7s -signer bo.c -inkey bo.k -certfile mid.c -md sha256 -keyid
sign bare.p7s -signer ann.c -inkey ann.k -certfile mid.c -md sha512 -noattr
sign two.p7s -signer ann.c -inkey ann.k -signer bo.c -inkey bo.k -certfile mid.c -md sha256
sign sha1.p7s -signer ann.c -inkey ann.k -certfile mid.c -md sha1
sign no-certificate.p7s -signer ann.c -inkey ann.k -nocerts -md sha256
sign website.p7s -signer web.c -inkey web.k -certfile mid.c -md sha256
sign short.p7s -signer short.c -inkey short.k -md sha256
sign self.p7s -signer self.c -inkey self.k -md sha384
# In pieces and without lengths, as programs write it that do not keep the message in memory.
openssl cms -sign -binary -stream -indef -nodetach -in part.txt -outform DER -out "$here/inside.p7m" -signer ann.c -inkey ann.k -certfile mid.c -md sha256

# ---- S/MIME that is encrypted
seal() { out=$1; shift; openssl cms -encrypt -binary -in part.txt -outform DER -out "$here/$out" "$@"; }
seal cbc.p7m -aes-256-cbc ann.c
seal cbc128-stream.p7m -aes-128-cbc -stream -indef ann.c
seal gcm.p7m -aes-256-gcm ann.c
seal oaep.p7m -aes-256-cbc -recip ann.c -keyopt rsa_padding_mode:oaep -keyopt rsa_oaep_md:sha256
seal agreed.p7m -aes-256-cbc -recip bo.c -keyopt ecdh_kdf_md:sha256
openssl cms -encrypt -binary -in "$here/inside.p7m" -outform DER -out "$work/both.p7m" -aes-256-cbc ann.c
{ printf 'Content-Type: application/pkcs7-mime; smime-type=signed-data; name=smime.p7m\r\nContent-Transfer-Encoding: base64\r\n\r\n'; base64 -w 76 "$here/inside.p7m" | sed 's/$/\r/'; } > both.txt
openssl cms -encrypt -binary -in both.txt -outform DER -out "$here/signed-inside.p7m" -aes-256-cbc ann.c
openssl pkcs12 -export -inkey ann.k -in ann.c -certfile mid.c -name "Ann Berg" -passout pass:correct-horse -out "$here/ann.p12"
openssl pkcs12 -export -inkey bo.k -in bo.c -certfile mid.c -name "Bo Dahl" -passout pass:correct-horse -out "$here/bo.p12"

# ---- OpenPGP
gpg() { command gpg --batch --quiet --yes --no-tty --pinentry-mode loopback --passphrase "${PASS-}" --trust-model always "$@"; }
gpg --quick-generate-key "Ann Berg <ann@example.com>" ed25519 sign never
ann=$(gpg --list-keys --with-colons ann@example.com | awk -F: '/^fpr/ { print $10; exit }')
gpg --quick-add-key "$ann" cv25519 encr never
gpg --quick-generate-key "Bo Dahl <bo@example.org>" rsa2048 cert never
bo=$(gpg --list-keys --with-colons bo@example.org | awk -F: '/^fpr/ { print $10; exit }')
gpg --quick-add-key "$bo" rsa2048 sign never
gpg --quick-add-key "$bo" rsa2048 encr never
gpg --quick-generate-key "Cai Lund <cai@example.net>" nistp256 sign never
for n in ann bo cai; do gpg --armor --export $n@ > "$here/$n.asc"; done
mark() { gpg --armor --detach-sign --local-user "$2" --digest-algo "$3" --output "$here/$1" "${@:4}" part.txt; }
mark ann.sig ann@ SHA256
mark bo.sig bo@ SHA512
mark cai.sig cai@ SHA384
mark text.sig ann@ SHA256 --textmode
mark sha1.sig bo@ SHA1 --allow-weak-digest-algos
hide() { gpg --armor --encrypt --recipient "$2" --output "$here/$1" "${@:3}" part.txt; }
hide ann.pgp ann@ --cipher-algo AES256 --rfc4880
hide bo.pgp bo@ --cipher-algo AES128 --rfc4880
hide ocb.pgp ann@ --force-ocb
hide signed.pgp ann@ --sign --local-user bo@ --rfc4880
hide loose.pgp ann@ --rfc4880 --compress-algo none --disable-mdc 2>/dev/null || true
gpg --export-secret-keys ann@ | base64 -w 76 > "$here/ann.secret"
PASS=correct-horse
export PASS
gpg --passwd bo@ 2>/dev/null || true
gpg --export-secret-keys bo@ | base64 -w 76 > "$here/bo.secret"
# ---- an authority between that may only make certificates for sites, and one that may make them for mail
between="basicConstraints=critical,CA:TRUE${nl}keyUsage=critical,keyCertSign${nl}subjectKeyIdentifier=hash"
p256=ec_paramgen_curve:P-256
ca top "/O=Example Trust/CN=Example Second Root" "" "$between" ec 36500 $p256
ca sites "/O=Example Trust/CN=Example Site CA" top "$between${nl}extendedKeyUsage=serverAuth" ec 36500 $p256
ca letters "/O=Example Trust/CN=Example Letter CA" top "$between${nl}extendedKeyUsage=serverAuth,emailProtection" ec 36500 $p256
ca by-sites "/CN=Ann Berg" sites "$mail${nl}keyUsage=critical,digitalSignature${nl}subjectAltName=email:ann@example.com" ec 36500 $p256
ca by-letters "/CN=Ann Berg" letters "$mail${nl}keyUsage=critical,digitalSignature${nl}subjectAltName=email:ann@example.com" ec 36500 $p256
for n in top sites letters by-sites by-letters; do openssl x509 -in $n.c -outform DER -out "$here/$n.crt"; done

# ---- a code to sign in with, in a message that was put in a file to be signed
printf 'Content-Type: text/plain; charset=utf-8\r\n\r\nYour code is 482913.\r\n' > code.txt
ca one "/CN=Ann Berg" "" "$mail${nl}subjectAltName=email:ann@example.com" ec 36500 $p256
openssl cms -sign -binary -nodetach -in code.txt -outform DER -out "$here/code.p7m" -signer one.c -inkey one.k -md sha256

cp part.txt "$here/part.txt"
ls -la "$here"
