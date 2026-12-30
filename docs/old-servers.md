# A mail server that is too old

Blood Mail talks to servers with TLS 1.3 only. When a server does not have it, the account cannot be added, or it stops getting mail, and the program says so.
No setting makes it use anything older.

**If the server is not yours,** send whoever runs it the message that the program has for you. In the form for a new account it is
"Copy a message to whoever runs the server". For an account that is here it is "Copy what has to be done" in the settings, beside its server. On the command line,
`mail account add` prints it.

**If you run the server,** this is what it takes:

- **TLS 1.3 at the ports for mail**: 993 for IMAP, and 465 or 587 for SMTP. TLS 1.2 can stay on beside it, so other mail programs notice nothing.
- **OpenSSL 1.1.1 or newer**, or Windows Server 2022 or newer. `openssl version` says which one there is.
- **Dovecot** takes it from OpenSSL by itself. `ssl_min_protocol` says the oldest version that is allowed, and `TLSv1.2` is fine.
- **Postfix** does too, unless `smtpd_tls_protocols` or `smtpd_tls_mandatory_protocols` has `!TLSv1.3` in it.
- **Anything in front** that takes the connection first, such as a proxy, a mail filter or a firewall, has to have it too.

This shows whether it works. It should say `TLSv1.3`:

```sh
openssl s_client -connect mail.example.org:993 -servername mail.example.org -tls1_3
openssl s_client -connect mail.example.org:587 -servername mail.example.org -tls1_3 -starttls smtp
```

Some servers only hang up, and do not say why. Then the program says that it can be this, and that it can be another port or a server that is out of order for now.
