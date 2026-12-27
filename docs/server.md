# Running it on a Linux server

This sets up the daemon as a systemd service with a user of its own, and lets an agent with another user in through one command.
Both users are on the same computer. What an agent may do with your mail is said in the [README](../README.md#agents), and why it is made like this in
[ADR 8](adr/0008-agents.md).

You need Linux on x64 with systemd and `sudo`, and to be an administrator there. It has been tried with Ubuntu 24.04. The warning at the top of the README
holds here too: this is an early experiment.

| | Here |
|---|---|
| The program | `/usr/local/bin/mail` |
| The user of the service | `bloodmail`, with the home `/var/lib/bloodmail` |
| The mail, not encrypted | `/var/lib/bloodmail/.local/state/mail` |
| The key for passwords, and the tokens | `/var/lib/bloodmail/.config/mail` |
| The user of the agent | `mailagent` |

## 1. The program

In an empty folder, get the [release](https://github.com/mahope/blood-mail/releases/latest) for Linux, the description that is signed, and the public keys:

```sh
curl -fLO https://github.com/mahope/blood-mail/releases/latest/download/update.txt
curl -fLO https://raw.githubusercontent.com/mahope/blood-mail/main/update/release.keys
version=$(sed -n 's/.*"version":"\([0-9.]*\)".*/\1/p' update.txt)
curl -fLO "https://github.com/mahope/blood-mail/releases/latest/download/mail-$version-linux-x64.tar.gz"
```

The first line of `update.txt` is the signature of the rest. This checks it with the second key in the file, which is the one that signs releases now, and needs `openssl` 3 and `xxd`:

```sh
head -n 1 update.txt | tr -d '\n' | xxd -r -p > signature
{ printf 'mail release 1\n'; tail -n +2 update.txt; } > signed
{ printf 302a300506032b6570032100; tail -n 1 release.keys; } | tr -d '\n' | xxd -r -p > key
openssl pkeyutl -verify -pubin -keyform DER -inkey key -rawin -in signed -sigfile signature
grep -q "$(sha256sum "mail-$version-linux-x64.tar.gz" | cut -d ' ' -f 1)" signed && echo "The file is the one that was signed"
```

Go on only if it says `Signature Verified Successfully` and that the file is the one that was signed. Then:

```sh
tar -xf "mail-$version-linux-x64.tar.gz"
sudo install -m 755 mail /usr/local/bin/mail
```

Only an administrator can write there, and that matters: whoever can change the program can read the mail.

## 2. The service

[The unit](../packaging/systemd/mail.service) has no secrets in it.

```sh
curl -fLO https://raw.githubusercontent.com/mahope/blood-mail/main/packaging/systemd/mail.service
sudo useradd --system --user-group --home-dir /var/lib/bloodmail --shell /usr/sbin/nologin bloodmail
sudo install -m 644 mail.service /etc/systemd/system/mail.service
sudo systemctl daemon-reload
sudo systemctl enable --now mail.service
systemctl status mail.service
```

It starts with the computer, and again five seconds after it has died. `sudo systemctl stop mail.service` stops it until you or the next
start of the computer starts it. What it says is in `journalctl -u mail.service`.

## 3. Your accounts

You are the owner when you run the program as `bloodmail`. All commands in the README work like this:

```sh
sudo -u bloodmail /usr/local/bin/mail account add post imaps://mail.example.com me@example.com --read-only
sudo -u bloodmail /usr/local/bin/mail status
```

If you do not know the servers of an address, ask first. It needs no password, adds nothing, and says when it can only guess:

```sh
sudo -u bloodmail /usr/local/bin/mail account servers me@example.org
```

The password is asked for by `account add`. Do not put one in the command, in the unit or in a file for it: commands can be seen by other users and end in the log.

Whoever can use `sudo` like this can read all the mail. A file that you give the program, such as one to `import`, must be one that `bloodmail` can read.

## 4. An agent with a user of its own

The daemon answers only its own user, and that stays so. The agent gets one command that it may run as `bloodmail`, and that command
speaks the [Model Context Protocol](https://modelcontextprotocol.io) with the agent's token. So the agent has two ends of a pipe, and
cannot open the mail, the key, the token or the socket.

Make the agent, and say what it may do. `1` is the account, from `account list`:

```sh
sudo -u bloodmail mkdir -p -m 700 /var/lib/bloodmail/.config/mail
sudo -u bloodmail /usr/local/bin/mail agent add helper --out /var/lib/bloodmail/.config/mail/helper.token
sudo -u bloodmail /usr/local/bin/mail agent allow helper 1 read
```

Always use `--out`. Without it the token is shown on the screen.

Make its user. If the agent has one already, use that, but look at its groups with `id` first. One that is in `sudo`, `docker` or
`bloodmail`, or that may run other commands with `sudo`, may be able to get at everything:

```sh
sudo useradd --create-home mailagent
sudo visudo -f /etc/sudoers.d/blood-mail-agent
```

Write this one line in the file. Without a `*` in it, the agent cannot choose another command, token or store:

```
mailagent ALL=(bloodmail) NOPASSWD: /usr/local/bin/mail mcp --token-file /var/lib/bloodmail/.config/mail/helper.token
```

`sudo -l -U mailagent` shows what it may do. Then tell the agent's program, which runs as `mailagent`, to start this:

```json
{"mcpServers": {"mail": {"command": "sudo", "args": ["-n", "-u", "bloodmail", "/usr/local/bin/mail", "mcp", "--token-file", "/var/lib/bloodmail/.config/mail/helper.token"]}}}
```

The agent cannot send, also not with the level `draft`, until you open it as the README says. `agent pause helper` stops it at once.

## Another folder

The unit uses `/var/lib/bloodmail`, the home of the user. For another one, here `/srv/post`, stop the service, move the folder and say so in two places:

```sh
sudo systemctl stop mail.service
sudo mv /var/lib/bloodmail /srv/post
sudo usermod --home /srv/post bloodmail
sudo systemctl edit mail.service
```

In the editor, write this. The empty line takes away the folder that systemd would make:

```ini
[Service]
StateDirectory=
ReadWritePaths=/srv/post
```

Then start it again, and change the path of the token in the rule for `sudo` and in the agent's settings. The folder must belong to `bloodmail` and be
closed to others (`chmod 700`). For a folder in `/home`, `ProtectHome=no` is needed too.

## A new version

`mail update` leaves a program in `/usr` alone, so it does not work here. Do step 1 again, and then `sudo systemctl restart mail.service`.

## What has been tried

[`scripts/service-test.sh`](../scripts/service-test.sh) does steps 2 to 4 in a container with systemd and invented mail, with a small mail server
that was made up for it. It kills the daemon, stops it, starts the system again, and tries what the agent's user can reach. It has not been tried for a long time on a real server.

Not all the settings in the unit that keep the service down have been tried. This is with version 0.1.3:

- **Tried in that container, and none broke it:** no capabilities, `NoNewPrivileges`, the filters for system calls and kinds of connection, `MemoryDenyWriteExecute`, and
  the rest of the last group in the unit. Reading, sending, looking up a name in `/etc/hosts` and TLS worked with them.
- **Not tried as systemd does it:** the group from `ProtectSystem` to `ProtectKernelTunables`. A container without more rights cannot give a service its own view of
  the files, and systemd goes on without. Instead the daemon was run by hand in a container where only its own folder and a `/tmp` of its own could be
  written, and `/home` was closed. That is like `ProtectSystem`, `ProtectHome` and `PrivateTmp`, and in part `PrivateDevices`, and it worked.
- **Not tried at all**, though they are in that group: `ProtectProc`, `ProtectClock`, `ProtectControlGroups`, `ProtectHostname`, `ProtectKernelLogs`,
  `ProtectKernelModules` and `ProtectKernelTunables`. One of them could stop the daemon.

So look at that group on your server.

This says `ro` when the service cannot write outside its folder:

```sh
sudo awk '$5 == "/" { print substr($6, 1, 2) }' "/proc/$(systemctl show mail.service --property MainPID --value)/mountinfo"
```

If a setting stops the service, the reason is in `journalctl -u mail.service`, and `sudo systemctl edit mail.service` can turn that one off.
