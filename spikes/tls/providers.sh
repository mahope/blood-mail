#!/usr/bin/env bash
# Which mail and login endpoints speak TLS 1.3? All probes run at once, 8 s limit each.
# Reports the certificate's key type too, since the client must be able to verify it.
probe() { # host port [starttls protocol]
  local o v k
  o=$(timeout 8 openssl s_client -connect "$1:$2" -servername "$1" -tls1_3 ${3:+-starttls "$3"} </dev/null 2>/dev/null)
  v=$(grep -m1 -oE 'TLSv1\.[0-9]' <<<"$o")
  k=$(openssl x509 -noout -text <<<"$o" 2>/dev/null | grep -m1 -oE 'Public-Key: \([0-9]+ bit' | grep -oE '[0-9]+')
  if [[ $v == TLSv1.3 ]]; then printf 'yes  %-34s key %s bit\n' "$1:$2" "${k:-?}"; return; fi
  o=$(timeout 8 openssl s_client -connect "$1:$2" -servername "$1" -tls1_2 ${3:+-starttls "$3"} </dev/null 2>/dev/null)
  if grep -q 'Cipher is [A-Z]' <<<"$o"; then printf 'NO   %-34s TLS 1.2 only\n' "$1:$2"; else printf '??   %-34s no answer\n' "$1:$2"; fi
}
{
  for h in imap.gmail.com:993 smtp.gmail.com:465 outlook.office365.com:993 imap.hostinger.com:993 \
    smtp.hostinger.com:465 imap.fastmail.com:993 imap.mail.me.com:993 imap.mail.yahoo.com:993 \
    imap.one.com:993 imap.simply.com:993 gmail.googleapis.com:443 oauth2.googleapis.com:443 \
    accounts.google.com:443 login.microsoftonline.com:443 graph.microsoft.com:443 "$@"; do
    probe "${h%:*}" "${h#*:}" &
  done
  probe smtp.office365.com 587 smtp &
  probe smtp.gmail.com 587 smtp &
  probe smtp.mail.me.com 587 smtp &
  wait
} | sort
