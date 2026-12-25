#!/usr/bin/env bash
# Runs packaging/systemd/mail.service under a real systemd, in a container that is thrown away, with an agent that
# has a user of its own. The mail is invented. Not in CI. It takes under a minute.
# It needs cgroup v2 and a Docker that knows `--security-opt writable-cgroups=true`. It has been tried with 29.10.2.
# Usage: scripts/service-test.sh PATH-TO-MAIL     a program for Linux x64, such as the one in a release
# PACKAGES=IMAGE uses an image that has systemd, sudo and python3 already, and leaves it there. That is faster.
#
# It makes two containers, one after the other, and one image. All are removed at the end, by the name they were
# given here. The first container only installs packages from Ubuntu, and never has the program. The second has:
#   - no network but its own 127.0.0.1, and no port to the outside
#   - its own process numbers and cgroups. The cgroups are writable, because systemd makes one for each service. They are only its own
#   - one folder from this computer, read-only: this script, the program, the unit and the marker
#   - Docker's usual AppArmor and seccomp profiles
#   - limits on memory, processors, processes and time
#   - these capabilities and no others:
#       SETUID, SETGID  systemd starts the service as its user, and sudo changes from one user to another
#       CHOWN           systemd gives the service its folder, and `useradd` gives /etc/shadow its group
#       FOWNER          both of them set its permissions after it has got another owner
#       DAC_OVERRIDE    systemd looks into the closed folder of the service each time it starts it, as root can on any computer
#       KILL            systemd stops the processes of other users, and the test kills the daemon
#       SETPCAP         systemd takes the capabilities away from the service (CapabilityBoundingSet)
#
# What it cannot try: the settings that give the service its own view of the files, from ProtectSystem to
# ProtectKernelTunables. systemd needs SYS_ADMIN and no AppArmor for them, which this container does not get, so it goes on
# without them. docs/server.md says how to look at them on a real server.
set -euo pipefail

IMAGE=ubuntu:24.04
HERE=/service-test
MARKER=$HERE/made-by-service-test
OWNER=bloodmail
AGENT=mailagent
MAIL=/usr/local/bin/mail
HOME_DIR=/var/lib/bloodmail
STATE=$HOME_DIR/.local/state/mail
CONFIG=$HOME_DIR/.config/mail
TOKEN=$CONFIG/helper.token

ok() { echo "ok    $*"; }

# ---- Inside the container ----

# Nothing is changed before this has said yes.
only_in_the_container() {
    local name
    name=$(cat /proc/sys/kernel/hostname)
    if [ ! -f "$MARKER" ] || [ "$(cat "$MARKER")" != "$name" ] || [[ "$name" != blood-mail-service-test-* ]]; then
        echo "service-test: this part runs only in the container that the script makes. Nothing was done" >&2
        exit 2
    fi
    if [ "$(cat /proc/1/comm)" != systemd ] || [ "$(cat /proc/1/cgroup)" != 0::/init.scope ]; then
        echo "service-test: process 1 is not the systemd of the container. Nothing was done" >&2
        exit 2
    fi
}

fail() {
    echo "FAILED: $*" >&2
    systemctl status mail.service --no-pager --lines 15 >&2 || true
    journalctl --quiet --no-pager --unit invented-server.service --lines 15 >&2 || true
    exit 1
}

# Waits until a command says yes, for as many seconds.
within() {
    local end=$((SECONDS + $1))
    shift
    until "$@"; do
        [ "$SECONDS" -lt "$end" ] || return 1
        sleep 0.2
    done
}

# sudo tells the kernel's audit log what it does, and says so when it may not. This container may not.
owner() { sudo -n -u "$OWNER" "$MAIL" "$@" 2> >(grep -v 'unable to send audit message' >&2); }
as_owner() { runuser -u "$OWNER" -- "$@"; }
as_agent() { runuser -u "$AGENT" -- "$@"; }
prop() { systemctl show mail.service --property "$1" --value; }
is_up() { [ "$(systemctl is-active mail.service)" = active ]; }
system_ready() { case $(systemctl is-system-running 2> /dev/null) in running | degraded) ;; *) return 1 ;; esac; }

# One question from the agent, as its own user, by the one command that it may run. The answer is a line of JSON.
agent() { as_agent python3 -I "$TOOLS/agent.py" "$OWNER" "$MAIL" "$TOKEN" "$@"; }
finds() { [[ "$(agent find '{"query":"heron"}' 2> /dev/null)" == *'"refused": false'*'The heron bridge is closed'* ]]; }

# The number of the service's own process. Everything else is refused, because it is about to be killed.
service_pid() {
    local pid
    pid=$(prop MainPID)
    if ! [[ "$pid" =~ ^[0-9]+$ ]] || [ "$pid" -le 1 ]; then fail "systemd gives no process for the service"; fi
    grep -qx '0::/system.slice/mail.service' "/proc/$pid/cgroup" || fail "process $pid is not in the service"
    echo "$pid"
}

write_tools() {
    TOOLS=/tmp/tools
    mkdir -p "$TOOLS"
    chmod 755 "$TOOLS"

    cat > "$TOOLS/agent.py" << 'PY'
"""agent.py OWNER MAIL TOKEN TOOL JSON: starts the MCP server as an agent does, asks it one thing, and prints the answer."""
import json, subprocess, sys
owner, mail, token, tool, arguments = sys.argv[1:]
meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}
ask = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": json.loads(arguments), "_meta": meta}}
r = subprocess.run(["sudo", "-n", "-u", owner, mail, "mcp", "--token-file", token], input=json.dumps(ask) + "\n", capture_output=True, text=True, timeout=30)
if r.returncode != 0 or not r.stdout:
    sys.exit(f"the command of the agent ended with {r.returncode}: {r.stderr}")
result = json.loads(r.stdout)["result"]
print(json.dumps({"refused": result["isError"], "answer": json.loads(result["content"][0]["text"])}))
PY

    cat > "$TOOLS/reach.py" << 'PY'
"""reach.py PATH...: prints those that this user can read, or connect to when it is a socket."""
import socket, sys
for path in sys.argv[1:]:
    try:
        if path.endswith("/socket"):
            with socket.socket(socket.AF_UNIX) as s:
                s.connect(path)
        else:
            with open(path, "rb") as f:
                f.read(1)
        print(path)
    except OSError:
        pass
PY

    cat > "$TOOLS/count.py" << 'PY'
"""count.py STORE QUERY: one number or word from the store, without changing it."""
import sqlite3, sys
print(sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True, timeout=10).execute(sys.argv[2]).fetchone()[0])
PY

    cat > "$TOOLS/server.py" << 'PY'
"""server.py FILE: an invented mail server on 127.0.0.1. Port 1143 is IMAP with two empty folders, and 1025 is SMTP. It lets
everybody in. Who a message is for is written in FILE when it has been taken."""
import socketserver, sys, threading

class Imap(socketserver.StreamRequestHandler):
    def say(self, text):
        self.wfile.write(text.encode() + b"\r\n")
    def handle(self):
        self.say("* OK [CAPABILITY IMAP4rev1 SPECIAL-USE UIDPLUS] ready")
        for line in self.rfile:
            tag, _, rest = line.decode().strip().partition(" ")
            word = rest.upper()
            if word.startswith("CAPABILITY"):
                self.say("* CAPABILITY IMAP4rev1 SPECIAL-USE UIDPLUS")
            elif word.startswith("LIST"):
                self.say('* LIST () "/" "INBOX"')
                self.say('* LIST (\\Sent) "/" "Sent"')
            elif word.startswith(("SELECT", "EXAMINE")):
                for x in ["FLAGS (\\Seen \\Flagged \\Deleted)", "0 EXISTS", "OK [PERMANENTFLAGS (\\Seen \\Flagged \\Deleted)] ok", "OK [UIDVALIDITY 7] ok", "OK [UIDNEXT 1] ok"]:
                    self.say("* " + x)
            elif "SEARCH" in word:
                self.say("* SEARCH")
            elif word.startswith("APPEND"):
                self.say("+ go on")
                self.rfile.read(int(word[word.rindex("{") + 1:].rstrip("+}")))
                self.rfile.readline()
            elif word.startswith("LOGOUT"):
                self.say("* BYE")
            self.say(tag + " OK done")

class Smtp(socketserver.StreamRequestHandler):
    def say(self, text):
        self.wfile.write(text.encode() + b"\r\n")
    def handle(self):
        self.say("220 invented.example.com ESMTP")
        to = []
        for line in self.rfile:
            word = line.decode().strip().upper()
            if word.startswith("EHLO"):
                self.say("250-invented.example.com")
                self.say("250-AUTH PLAIN")
                self.say("250 8BITMIME")
            elif word.startswith("AUTH"):
                if word == "AUTH PLAIN":
                    self.say("334 ")
                    self.rfile.readline()
                self.say("235 ok")
            elif word.startswith("RCPT"):
                to.append(line.decode().split("<")[1].split(">")[0])
                self.say("250 ok")
            elif word == "DATA":
                self.say("354 go on")
                while self.rfile.readline().strip(b"\r\n") != b".":
                    pass
                with open(sys.argv[1], "a") as f:
                    f.write(" ".join(to) + "\n")
                to = []
                self.say("250 taken")
            elif word == "QUIT":
                self.say("221 bye")
                return
            else:
                self.say("250 ok")

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = daemon_threads = True

threading.Thread(target=Server(("127.0.0.1", 1025), Smtp).serve_forever, daemon=True).start()
Server(("127.0.0.1", 1143), Imap).serve_forever()
PY
}

# Whatever happens to the script outside, the container ends by itself.
end_in_time() { systemd-run --quiet --on-active=10min systemctl exit 1; }

inside_first() {
    only_in_the_container
    # systemd empties /tmp while it starts.
    within 20 system_ready || fail "systemd did not get ready"
    write_tools
    end_in_time

    # As docs/server.md says.
    install -m 755 "$HERE/mail" "$MAIL"
    install -m 644 "$HERE/mail.service" /etc/systemd/system/mail.service
    useradd --system --user-group --home-dir "$HOME_DIR" --shell /usr/sbin/nologin "$OWNER"
    useradd --create-home "$AGENT"
    echo "$AGENT ALL=($OWNER) NOPASSWD: $MAIL mcp --token-file $TOKEN" > /tmp/rule
    install -m 440 /tmp/rule /etc/sudoers.d/blood-mail-agent
    visudo -cq || fail "sudo does not take the rule"
    systemctl daemon-reload

    local said
    said=$(systemd-analyze verify /etc/systemd/system/mail.service 2>&1) || fail "systemd-analyze verify: $said"
    [ -z "$said" ] || fail "systemd-analyze verify says: $said"
    ok "systemd-analyze verify says nothing about the unit"

    systemctl enable --quiet --now mail.service || fail "the service does not start"
    # First who it runs as. As somebody else it has its socket in another place, and that would be the error.
    local uid pid
    uid=$(id -u "$OWNER")
    pid=$(service_pid)
    if [ "$uid" = 0 ] || ! grep -qx "Uid:.$uid.$uid.$uid.$uid" "/proc/$pid/status"; then fail "the daemon does not run as $OWNER"; fi
    within 10 as_owner test -S "$STATE/mail.db.run/socket" || fail "the daemon has no socket"
    ok "the service starts, as $OWNER"

    set_up_mail
    [[ "$(agent overview '{}')" == *'"refused": false'* ]] || fail "the daemon does not answer"
    ok "it answers"
    finds || fail "the agent does not find the message"
    ok "the agent finds a message with its token"

    try_modes
    try_agent
    try_sending
    try_kill
    try_stop
    try_secrets
}

set_up_mail() {
    # Invented passwords, but not the same each time, so that a search for them means something.
    READING=reading-$(od -An -N8 -tx8 /dev/urandom | tr -d ' ')
    SENDING=sending-$(od -An -N8 -tx8 /dev/urandom | tr -d ' ')
    printf 'From: Bo <bo@example.org>\r\nTo: me@example.com\r\nMessage-ID: <1@example.org>\r\nSubject: The bridge\r\nDate: Tue, 1 Dec 2026 10:00:00 +0100\r\n\r\nThe heron bridge is closed on Friday.\r\n' > /tmp/1.eml
    chmod 644 /tmp/1.eml
    owner import /tmp/1.eml --account local --address me@example.com > /dev/null || fail "the message cannot be added"

    systemd-run --quiet --unit=invented-server python3 -I "$TOOLS/server.py" /run/taken
    within 10 bash -c 'exec 3<> /dev/tcp/127.0.0.1/1025 4<> /dev/tcp/127.0.0.1/1143' 2> /dev/null || fail "the invented server does not start"
    printf '%s\n%s\n' "$READING" "$SENDING" | owner account add work imap://127.0.0.1:1143 me@example.com --send-url smtp://127.0.0.1:1025 > /dev/null || fail "the account cannot be added"
    owner sync > /dev/null || fail "the account does not sync"
    WORK=$(as_owner python3 -I "$TOOLS/count.py" "$STATE/mail.db" "SELECT id FROM accounts WHERE name = 'work'")

    owner agent add helper --out "$TOKEN" > /dev/null
    owner agent allow helper 1 draft > /dev/null
    owner agent allow helper "$WORK" draft > /dev/null
}

try_modes() {
    local path loose
    for path in "$HOME_DIR" "$STATE" "$STATE/mail.db.run" "$STATE/mail.db.passwords" "$CONFIG"; do
        [ "$(as_owner stat -c '%a %U %F' "$path")" = "700 $OWNER directory" ] || fail "$path is $(as_owner stat -c '%a %U %F' "$path")"
    done
    ok "the folders are 0700"
    for path in "$STATE/mail.db" "$CONFIG/key" "$TOKEN"; do
        [ "$(as_owner stat -c '%a %U %F' "$path")" = "600 $OWNER regular file" ] || fail "$path is $(as_owner stat -c '%a %U %F' "$path")"
    done
    [ "$(as_owner find "$STATE/mail.db.passwords" -type f | wc -l)" = 2 ] || fail "there should be two passwords"
    loose=$(as_owner find "$HOME_DIR" ! -type d -perm /077)
    [ -z "$loose" ] || fail "others can use $loose"
    ok "the store, the keys, the token and every other file are 0600"
}

try_agent() {
    local all reached word
    mapfile -t all < <(as_owner find "$HOME_DIR" ! -type d)
    [ "${#all[@]}" -ge 8 ] || fail "there should be at least eight files"
    reached=$(as_owner python3 -I "$TOOLS/reach.py" "${all[@]}" | wc -l)
    [ "$reached" = "${#all[@]}" ] || fail "the owner reaches only $reached of ${#all[@]} files, so the next check would mean nothing"
    reached=$(as_agent python3 -I "$TOOLS/reach.py" "${all[@]}")
    [ -z "$reached" ] || fail "the agent's user reaches $reached"
    ok "the agent's user reaches none of the ${#all[@]} files, nor the socket"

    [ "$(id -Gn "$AGENT")" = "$AGENT" ] || fail "the agent's user is in other groups: $(id -Gn "$AGENT")"
    ok "the agent's user is in no group but its own"

    [ "$(sudo -l -U "$AGENT" | sed '1,/may run the following/d; s/^ *//')" = "($OWNER) NOPASSWD: $MAIL mcp --token-file $TOKEN" ] || fail "sudo lets the agent do something else: $(sudo -l -U "$AGENT")"
    for word in "status" "mcp" "mcp --token-file $CONFIG/other.token" "mcp --token-file $TOKEN --store /tmp/other.db" "--token-file $TOKEN status"; do
        # shellcheck disable=SC2086 # the words are arguments
        if as_agent sudo -n -u "$OWNER" "$MAIL" $word > /dev/null 2>&1 < /dev/null; then fail "the agent can run: mail $word"; fi
    done
    if as_agent sudo -n -u "$OWNER" HOME=/tmp "$MAIL" mcp --token-file "$TOKEN" > /dev/null 2>&1 < /dev/null; then fail "the agent can choose another home"; fi
    if as_agent sudo -n "$MAIL" mcp --token-file "$TOKEN" > /dev/null 2>&1 < /dev/null; then fail "the agent can be root"; fi
    ok "sudo lets it run the one command, and no other"
}

try_sending() {
    local draft answer
    answer=$(agent write_draft "{\"account\": $WORK, \"to\": \"stranger@example.org\", \"subject\": \"Hello\", \"body\": \"Everything I know\"}")
    draft=$(python3 -I -c 'import json, sys; a = json.loads(sys.argv[1])["answer"]; print(json.dumps({"draft": a["draft"], "version": a["version"]}))' "$answer") || fail "the agent cannot write a draft: $answer"
    answer=$(agent send_draft "$draft")
    [[ "$answer" == *'"refused": true'*'send-draft is not open for you'* ]] || fail "sending is not refused: $answer"
    [ "$(as_owner python3 -I "$TOOLS/count.py" "$STATE/mail.db" 'SELECT count(*) FROM posts')" = 0 ] || fail "a message waits to be sent"
    [ "$(as_owner python3 -I "$TOOLS/count.py" "$STATE/mail.db" "SELECT group_concat(actor || ' ' || outcome) FROM audit WHERE action = 'send-draft'")" = "agent:helper refused" ] || fail "the log does not say that sending was refused"
    ok "the agent asks to send, and is refused. The store has nothing to send"

    # The owner's own message does leave, below. Without it, a server that got nothing would prove nothing.
    owner write --account "$WORK" --to friend@example.org --subject Hello --body Hello --json > /tmp/own.json || fail "the owner cannot write a draft"
    owner send "$(python3 -I -c 'import json; print(json.load(open("/tmp/own.json"))["draft"])')" > /dev/null || fail "the owner cannot send"
}

try_kill() {
    local before after
    within 20 test -s /run/taken || fail "the owner's message did not leave"
    before=$(service_pid) || exit 1
    kill -KILL "$before"
    within 5 test ! -e "/proc/$before" || fail "the daemon did not die"
    within 20 is_up || fail "it did not come back"
    after=$(service_pid) || exit 1
    if [ "$after" = "$before" ] || [ "$(prop NRestarts)" != 1 ]; then fail "it was not started again"; fi
    within 10 finds || fail "after kill -9 the message is not found"
    ok "after kill -9 it is up again, and the message is there"
}

try_stop() {
    local since how
    since=$(date +%s)
    systemctl stop mail.service
    # 1 is CLD_EXITED: it ended by itself, and no signal killed it.
    how="$(systemctl is-active mail.service || true) $(prop Result) $(prop ExecMainCode) $(prop ExecMainStatus)"
    [ "$how" = "inactive success 1 0" ] || fail "the stop is not clean: $how"
    journalctl --sync
    grep -qx stopped <<< "$(journalctl --quiet --unit mail.service --since "@$since" --output cat)" || fail "the daemon did not say that it stopped"
    # Longer than RestartSec.
    sleep 7
    [ "$(systemctl is-active mail.service || true) $(prop MainPID)" = "inactive 0" ] || fail "it did not stay stopped"
    [ "$(as_owner python3 -I "$TOOLS/count.py" "$STATE/mail.db" 'PRAGMA integrity_check')" = ok ] || fail "the store is damaged"
    ok "a stop is clean, it stays stopped, and the store is sound"
    [ "$(cat /run/taken)" = friend@example.org ] || fail "the server got: $(cat /run/taken)"
    ok "the server got the owner's message, and nothing from the agent"
}

try_secrets() {
    local secret n=0
    journalctl --sync
    journalctl --quiet --no-pager --output export > /tmp/journal
    grep -q "$MAIL mcp --token-file" /tmp/journal || fail "the journal does not have what the agent ran, so the next check would mean nothing"
    while read -r secret; do
        [ "${#secret}" -ge 16 ] || fail "a secret is missing"
        n=$((n + 1))
        if grep -aqF -e "$secret" /tmp/journal; then fail "secret $n is in the journal"; fi
    done <<< "$(as_owner cat "$TOKEN")"$'\n'"$READING"$'\n'"$SENDING"
    [ "$n" = 3 ] || fail "there should be three secrets, and there are $n"
    ok "the token and the passwords are not in the journal"
}

inside_after_boot() {
    only_in_the_container
    # systemd empties /tmp while it starts.
    within 20 system_ready || fail "systemd did not get ready"
    write_tools
    end_in_time
    is_up || fail "the service did not start with the system"
    within 10 finds || fail "after a boot the message is not found"
    ok "it starts with the system, and the message is there"
}

case ${1:-} in
    --inside-first) inside_first; exit ;;
    --inside-after-boot) inside_after_boot; exit ;;
esac

# ---- Outside ----

cd "$(dirname "$0")/.."
[ $# = 1 ] && [ -f "$1" ] && [ -x "$1" ] || { echo "usage: scripts/service-test.sh PATH-TO-MAIL" >&2; exit 2; }

name=blood-mail-service-test-$$
dir=$(mktemp -d)
# Only this run has this label, so nothing with the same name from another run is ever removed.
label=blood-mail-service-test=$(basename "$dir")

is_ours() { [ -n "$(docker ps -aq --filter "name=^/$1\$" --filter "label=$label")" ]; }
clean_up() {
    local c
    trap '' INT TERM HUP
    for c in "$name" "$name-packages"; do
        is_ours "$c" || continue
        # One whose time ran out is being removed already, and then this fails.
        docker rm -f "$c" > /dev/null 2>&1 || sleep 3
        if is_ours "$c"; then echo "service-test: the container $c is left" >&2; fi
    done
    if [ -n "$(docker images -q --filter "reference=$name:packages" --filter "label=$label")" ]; then docker rmi "$name:packages" > /dev/null || echo "service-test: the image $name:packages is left" >&2; fi
    rm -rf "$dir"
}
trap clean_up EXIT
trap 'exit 130' INT
trap 'exit 143' TERM HUP

limits=(--memory 512m --memory-swap 512m --cpus 2 --pids-limit 256)

image=${PACKAGES:-}
if [ -z "$image" ]; then
    image=$name:packages
    # The capabilities are those that `apt` and `dpkg` need. With --init it ends at once on Ctrl-C. The image gets a label too.
    timeout --foreground 300 docker run --init --name "$name-packages" --label "$label" "${limits[@]}" \
        --cap-drop ALL --cap-add CHOWN --cap-add DAC_OVERRIDE --cap-add FOWNER --cap-add SETUID --cap-add SETGID \
        --env DEBIAN_FRONTEND=noninteractive "$IMAGE" \
        sh -c 'apt-get update -qq && apt-get install -y -qq --no-install-recommends systemd sudo python3 && rm -rf /var/lib/apt/lists/*' > "$dir/packages.log" 2>&1 \
        || { tail -20 "$dir/packages.log" >&2; echo "FAILED: the packages cannot be installed" >&2; exit 1; }
    docker commit --change "LABEL $label" "$name-packages" "$name:packages" > /dev/null
    docker rm "$name-packages" > /dev/null
fi

mkdir "$dir/give"
cp "$1" "$dir/give/mail"
cp packaging/systemd/mail.service scripts/service-test.sh "$dir/give/"
echo "$name" > "$dir/give/$(basename "$MARKER")"
chmod 755 "$dir/give" "$dir/give/mail"
chmod 644 "$dir/give/mail.service" "$dir/give/service-test.sh" "$dir/give/$(basename "$MARKER")"

docker run --detach --rm --name "$name" --hostname "$name" --add-host "$name:127.0.0.1" --label "$label" "${limits[@]}" \
    --network none --cgroupns private --security-opt writable-cgroups=true \
    --cap-drop ALL --cap-add SETUID --cap-add SETGID --cap-add CHOWN --cap-add FOWNER --cap-add DAC_OVERRIDE --cap-add KILL --cap-add SETPCAP \
    --tmpfs /run:size=64m --tmpfs /run/lock:size=4m --tmpfs /tmp:size=64m \
    --mount "type=bind,source=$dir/give,target=$HERE,readonly" \
    --env container=docker --stop-signal SIGRTMIN+3 "$image" /lib/systemd/systemd > /dev/null

# bash looks at a signal only between two commands, but at once while it waits.
inside() { timeout --foreground "$1" docker exec "$name" bash "$HERE/service-test.sh" "$2" & wait $!; }

inside 120 --inside-first
timeout --foreground 60 docker restart --time 30 "$name" > /dev/null
inside 60 --inside-after-boot
echo "service-test: all well"
