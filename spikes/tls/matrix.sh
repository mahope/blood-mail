#!/usr/bin/env bash
# Certificate matrix for tlsprobe: a private CA on loopback plus public known-bad and mail hosts.
# Every case is independent, so all of them run at once. Usage: matrix.sh path/to/tlsprobe
set -uo pipefail
P=$(realpath "$1")
D=$(mktemp -d)
trap 'kill $(cat "$D"/*.pid 2>/dev/null) 2>/dev/null; rm -rf "$D"' EXIT

q() { openssl "$@" >/dev/null 2>&1; }
key() { q genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$D/$1.key"; }
ca() { key "$1"; q req -x509 -new -key "$D/$1.key" -out "$D/$1.pem" -days 30 -subj "/CN=$1"; }
leaf() { # name ca san not_before not_after
  key "$1"; q req -new -key "$D/$1.key" -out "$D/$1.csr" -subj "/CN=mail.test"
  printf 'subjectAltName=%s\n' "$3" >"$D/$1.ext"
  q x509 -req -in "$D/$1.csr" -CA "$D/$2.pem" -CAkey "$D/$2.key" -set_serial "$RANDOM" -out "$D/$1.pem" -extfile "$D/$1.ext" -not_before "$4" -not_after "$5"
}
at() { date -u -d "$1" +%Y%m%d%H%M%SZ; }
now=$(at '-1 hour'); fut=$(at '+20 days')
ca root; ca other
leaf good root DNS:mail.test "$now" "$fut" &
leaf wrong root DNS:evil.test "$now" "$fut" &
leaf expired root DNS:mail.test "$(at '-40 days')" "$(at '-10 days')" &
leaf future root DNS:mail.test "$fut" "$(at '+30 days')" &
leaf untrusted other DNS:mail.test "$now" "$fut" &
leaf partial root 'DNS:m*.test' "$now" "$fut" &
leaf wild root 'DNS:*.mail.test' "$now" "$fut" &
leaf ip root IP:127.0.0.1 "$now" "$fut" &
for ca_flag in FALSE TRUE; do { key "self$ca_flag"; q req -x509 -new -key "$D/self$ca_flag.key" -out "$D/self$ca_flag.pem" -days 30 -subj /CN=mail.test -addext subjectAltName=DNS:mail.test -addext "basicConstraints=critical,CA:$ca_flag"; } & done
wait

line() { # verdict label output
  local r=ok; [[ $3 == $1* ]] || r=WRONG
  printf '%-6s %-32s %s\n' "$r" "$2" "$3"; }
n=0
t() { # verdict label cert name ca [server args]
  local port=$((21400 + ++n)) id=$n
  { openssl s_server -quiet -accept "127.0.0.1:$port" -cert "$D/$3.pem" -key "$D/$3.key" "${@:6}" </dev/null >/dev/null 2>&1 & echo $! >"$D/$id.pid"
    for _ in $(seq 60); do (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null && break; sleep 0.1; done
    line "$1" "$2" "$(timeout 15 "$P" 127.0.0.1 "$port" "$4" ${5:+"$D/$5.pem"})" >"$D/$(printf %03d "$id").out"; } &
}
o() { # verdict host port [name]
  local id=$((++n))
  line "$1" "$2:$3${4:+ as $4}" "$(timeout 20 "$P" "$2" "$3" "${4:-$2}")" >"$D/$(printf %03d "$id").out" &
}

t ACCEPT "trusted, right name" good mail.test root
t REJECT "wrong host" wrong mail.test root
t REJECT "expired" expired mail.test root
t REJECT "not valid yet" future mail.test root
t REJECT "self-signed leaf" selfFALSE mail.test root
t REJECT "self-signed CA as leaf" selfTRUE mail.test root
t REJECT "unknown CA" untrusted mail.test root
t REJECT "partial wildcard" partial mail.test root
t ACCEPT "wildcard, one label" wild imap.mail.test root
t REJECT "wildcard, two labels" wild a.imap.mail.test root
t ACCEPT "IP address in SAN" ip 127.0.0.1 root
t REJECT "IP address not in SAN" good 127.0.0.1 root
t REJECT "TLS 1.2 only" good mail.test root -tls1_2
t REJECT "private CA without opting in" good mail.test ""
if [[ ${ONLINE:-1} == 1 ]]; then
  # badssl.com speaks TLS 1.2 at most, so these end at the version check, not the certificate.
  for h in expired wrong.host self-signed untrusted-root; do o REJECT "$h.badssl.com" 443; done
  o REJECT imap.gmail.com 993 imap.fastmail.com
  for h in imap.gmail.com outlook.office365.com imap.hostinger.com imap.fastmail.com imap.mail.me.com "${@:2}"; do o ACCEPT "$h" 993; done
  for h in smtp.gmail.com smtp.office365.com; do o ACCEPT "$h" 587; done
  for h in gmail.googleapis.com oauth2.googleapis.com graph.microsoft.com login.microsoftonline.com; do o ACCEPT "$h" 443; done
fi
while [[ $(find "$D" -name '*.out' -size +0 | wc -l) -lt $n ]] && ((SECONDS < 50)); do sleep 0.2; done
cat "$D"/*.out
wrong=$(cat "$D"/*.out | grep -vc '^ok'); done_n=$(cat "$D"/*.out | wc -l)
echo "cases: $done_n of $n, wrong verdicts: $wrong, ${SECONDS}s"
[[ $wrong == 0 && $done_n == "$n" ]]
