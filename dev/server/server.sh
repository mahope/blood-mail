#!/usr/bin/env bash
# A mail server for tests: Stalwart in a container, with the accounts alice, bob, carol,
# dave, erin and frank at example.test. It listens on 127.0.0.1 only, on a free port, and cannot look up names. The
# server is a separate program that is only talked to: none of its code is used or stored here.
# Mail to anybody outside example.test is refused, before it is queued.
# Usage: dev/server/server.sh start|reset|stop|env
#   start  starts it, and makes the accounts the first time
#   reset  throws all its data away and starts again
#   stop   removes the container and its data
#   env    prints MAIL_TEST_URL and the name of the file with the passwords
# Everything it makes is in build/server. BLOOD_MAIL_SERVER=NAME gives a second, separate server. The name is letters,
# digits and hyphens.
# With BLOOD_MAIL_PORTS=1 it also listens for IMAP and SMTP on 127.0.0.1, and `env` prints those ports, the name of
# the file with its certificate, and as MAIL_TEST_IMAP and MAIL_TEST_SEND addresses for reading and for sending without
# encryption, which are only for this computer.
# BLOOD_MAIL_PROGRAM=FILE runs that file, which is the server too, and no container. scripts/closed.sh does it, with a version of its
# own, and says with BLOOD_MAIL_FOLDER where everything is made then. There `env` prints only the ports without encryption. The program is refused where
# there is any network but this computer's own, because the server then listens on every address.
# BLOOD_MAIL_LIMITS=1 keeps its limit for how much mail one person can get, to see what happens then.
set -euo pipefail
cd "$(dirname "$0")/../.."

IMAGE=stalwartlabs/stalwart:v1.3.1@sha256:da0483a0799aee8ceba5233e85c89ca7aff26ad07c4b14aeab4c56a2e37d402a
label=${BLOOD_MAIL_SERVER:-default}
name="blood-mail-test-$(printf '%s' "$PWD/$label" | sha256sum | cut -c1-10)"
program=${BLOOD_MAIL_PROGRAM:-}
# Ports under 1024 are not for an ordinary program, so 143 is 1143 there.
up=0; [ -z "$program" ] || up=1000
# The other place only counts where the program runs, because this folder is removed.
dir=$PWD/build/server/$label
[ -z "$program" ] || dir=${BLOOD_MAIL_FOLDER:-$PWD/build/server}/$label

# How the server is set up. Count it up when `make` does something else, so that nobody goes on with an older one.
SETUP=2

fail() { echo "server: $*" >&2; exit 1; }
# It is part of the name of a folder that is removed.
case $label in "" | -* | *[!ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-]*) fail "BLOOD_MAIL_SERVER can only have letters, digits and hyphens" ;; esac
# The process that this script started, and no other with the same number.
alive() { [ -s "$dir/process" ] && [ "$(readlink "/proc/$(cat "$dir/process")/exe" 2> /dev/null)" = "$(readlink -f "$program")" ]; }
port_of() {
    if [ -n "$program" ]; then if alive; then echo "$(($1 + up))"; fi; return; fi
    docker port "$name" "$1/tcp" 2> /dev/null | sed -n 's/^127\.0\.0\.1://p'
}
port_now() { if [ -n "$program" ]; then if alive; then echo 8080; fi; else port_of 8080; fi; }
# Ends it, and keeps its data.
end() {
    if [ -z "$program" ]; then docker rm -f "$name" > /dev/null 2>&1 || true; return; fi
    alive || return 0
    # It can end by itself meanwhile.
    kill "$(cat "$dir/process")" 2> /dev/null || true
    for _ in $(seq 100); do alive || return 0; sleep 0.1; done
    kill -KILL "$(cat "$dir/process")" 2> /dev/null || true
    for _ in $(seq 50); do alive || return 0; sleep 0.1; done
    fail "it does not end"
}
secret() { sed -n "s/^$1=//p" "$dir/passwords"; }

wait_ready() {
    local at p
    at=$((SECONDS + 60))
    while [ "$SECONDS" -lt "$at" ]; do
        p=$(port_now || true)
        if [ -n "$p" ] && curl -fs -m 2 -o /dev/null "http://127.0.0.1:$p/healthz/live"; then return 0; fi
        sleep 0.1
    done
    if [ -n "$program" ]; then tail -n 20 "$dir/log" >&2 || true; else docker logs --tail 20 "$name" >&2 || true; fi
    fail "it did not answer within a minute"
}

# The server writes its own address in what it answers, so the port is chosen before it starts.
free_port() {
    local p
    for _ in $(seq 50); do
        p=$((20000 + RANDOM % 12000))
        if ! (exec 3<> "/dev/tcp/127.0.0.1/$p") 2> /dev/null; then echo "$p"; return; fi
    done
    fail "no free port"
}

run() {
    local port more=() volume
    if [ -n "$program" ]; then
        # What is after --env-file, as for a container.
        [ -z "${2:-}" ] || mapfile -t more < "$2"
        env "STALWART_PUBLIC_URL=http://127.0.0.1:8080" "${more[@]}" "$program" --config "$dir/config/config.json" >> "$dir/log" 2>&1 < /dev/null &
        echo $! > "$dir/process"
        wait_ready
        return
    fi
    port=$(free_port)
    if [ -n "${BLOOD_MAIL_PORTS:-}" ]; then more=(-p 127.0.0.1::993 -p 127.0.0.1::143 -p 127.0.0.1::465 -p 127.0.0.1::25 -p 127.0.0.1::587); fi
    # The labels say that this is a test that can be made again, and which job of the queue it belongs to, so what is left
    # after a test that was cut off can be removed. Outside the queue there is no job, and nothing removes it.
    volume=(--label "dk.mahope.genskab=dev/server/server.sh start")
    if [[ "${KOE_JOB_ID:-}" =~ ^[A-Za-z0-9._-]+$ ]]; then volume+=(--label "dk.mahope.job=$KOE_JOB_ID"); fi
    docker volume create "${volume[@]}" "$name" > /dev/null
    # There is no route to this address, so looking up a name fails at once instead of after 15 seconds.
    docker run -d --name "$name" --label dk.mahope.engangs=true --dns 2001:db8::1 --memory 1g -e "STALWART_PUBLIC_URL=http://127.0.0.1:$port" \
        -v "$name:/var/lib/stalwart" -v "$dir/config:/etc/stalwart:ro" \
        -p "127.0.0.1:$port:8080" "${more[@]}" "$@" "$IMAGE" > /dev/null
    wait_ready
}

# One management call. The password goes through a file descriptor, not an argument.
manage() {
    local out
    out=$(curl -fsS -m 20 -K <(printf 'user = "admin:%s"\n' "$(secret admin)") -H 'Content-Type: application/json' \
        -d @- "http://127.0.0.1:$(port_now)/jmap/")
    if grep -qE '"(notCreated|notUpdated)":\{"|"error"' <<< "$out"; then fail "setup was refused: $out"; fi
    printf '%s' "$out"
}

calls() { printf '{"using":["urn:ietf:params:jmap:core","urn:stalwart:jmap"],"methodCalls":[%s]}' "$1"; }

web_interface() { calls '["x:Application/query",{},"0"]' | manage | sed -n 's/.*"ids":\["\([^"]*\)".*/\1/p'; }

# Nobody can send to another domain, not even with a password. And if that ever failed, the way out is a port where nobody answers.
keep_inside() {
    calls "[\"x:MtaRoute/set\",{\"create\":{\"r\":{\"@type\":\"Relay\",\"name\":\"nowhere\",\"host\":\"127.0.0.1\",\"port\":1,\"protocol\":\"smtp\",\"implicitTls\":false}}},\"0\"],
        [\"x:MtaStageRcpt/set\",{\"update\":{\"singleton\":{\"allowRelaying\":{\"match\":{},\"else\":\"false\"}}}},\"1\"],
        [\"x:MtaOutboundStrategy/set\",{\"update\":{\"singleton\":{\"route\":{\"match\":{\"0\":{\"if\":\"is_local_domain(rcpt_domain)\",\"then\":\"'local'\"}},\"else\":\"'nowhere'\"}}}},\"2\"]" | manage > /dev/null
}

account() {
    printf '"%s":{"@type":"User","name":"%s","domainId":"#d","credentials":{"0":{"@type":"Password","secret":"%s"}}}' "$1" "$1" "$(secret "$1")"
}

# There are 25 an hour from one place to one person.
no_limits() {
    local ids off
    ids=$(calls "[\"x:MtaInboundThrottle/get\",{\"ids\":null},\"0\"]" | manage | grep -o "\"id\":\"[^\"]*\"" | cut -d: -f2)
    [ -n "$ids" ] || fail "it has no limits for mail to switch off"
    off=$(for id in $ids; do printf "%s:{\"enable\":false}," "$id"; done)
    calls "[\"x:MtaInboundThrottle/set\",{\"update\":{${off%,}}},\"0\"]" | manage > /dev/null
}

make() {
    local data=/var/lib/stalwart/
    mkdir -p "$dir/config"; chmod 700 "$dir"; chmod 755 "$dir/config"
    if [ -n "$program" ]; then data=$dir/data/; mkdir "$data"; fi
    printf '{"@type":"RocksDb","path":"%s"}\n' "$data" > "$dir/config/config.json"
    (umask 077; for who in admin alice bob carol dave erin frank; do echo "$who=$(head -c 18 /dev/urandom | base64 | tr '+/' 'xy')"; done > "$dir/passwords")
    (umask 077; printf 'STALWART_RECOVERY_MODE=1\nSTALWART_RECOVERY_ADMIN=admin:%s\n' "$(secret admin)" > "$dir/setup.env")
    # In this mode only the management part runs.
    run --env-file "$dir/setup.env"
    # A first sync is far more traffic than one person makes. These limits are for the public.
    # The web interface is switched off, because it is downloaded.
    calls "[\"x:Domain/set\",{\"create\":{\"d\":{\"name\":\"example.test\"}}},\"0\"],
        [\"x:Account/set\",{\"create\":{$(account alice),$(account bob),$(account carol),$(account dave),$(account erin),$(account frank)}},\"1\"],
        [\"x:Application/set\",{\"update\":{\"$(web_interface)\":{\"enable\":false}}},\"2\"],
        [\"x:Http/set\",{\"update\":{\"singleton\":{\"rateLimitAuthenticated\":null,\"rateLimitAnonymous\":null}}},\"3\"],
        [\"x:Jmap/set\",{\"update\":{\"singleton\":{\"uploadQuota\":1000000000,\"maxUploadCount\":100000}}},\"4\"]" | manage > /dev/null
    end
    # It makes its limits for mail, and the ports it listens on, when it starts the usual way.
    sed -i "/MODE/d" "$dir/setup.env"
    run --env-file "$dir/setup.env"
    keep_inside
    [ -n "${BLOOD_MAIL_LIMITS:-}" ] || no_limits
    # IMAP and SMTP without encryption, which the program takes only from this computer.
    if [ -n "${BLOOD_MAIL_PORTS:-}" ]; then
        calls '["x:NetworkListener/set",{"create":{"i":{"name":"imap-here","bind":{"[::]:'$((143 + up))'":true},"protocol":"imap","useTls":false,"implicitTls":false},
                "s":{"name":"smtp-here","bind":{"[::]:'$((587 + up))'":true},"protocol":"smtp","useTls":false,"implicitTls":false}}},"0"],
            ["x:MtaStageAuth/set",{"update":{"singleton":{"saslMechanisms":{"match":{"0":{"if":"local_port != 25","then":"[plain, login]"}},"else":"false"}}}},"2"],
            ["x:Imap/set",{"update":{"singleton":{"allowPlainTextAuth":true,"rateLimit":null,"maxConcurrentConnections":64}}},"1"]' | manage > /dev/null
    fi
    end
    rm "$dir/setup.env"
    run
    echo "$SETUP" > "$dir/ready"
}

# The certificate is read inside the container, so nobody else can have answered.
certificate() {
    docker exec "$name" sh -c 'openssl s_client -connect 127.0.0.1:993 < /dev/null 2> /dev/null | openssl x509 -outform DER' > "$dir/certificate.der"
    [ -s "$dir/certificate.der" ] || fail "it has no certificate"
}

stop() {
    end
    [ -n "$program" ] || docker volume rm "$name" > /dev/null 2>&1 || true
    rm -rf "$dir"
}

# Whether what `make` made is still there.
made() { [ -e "$dir/ready" ] && if [ -n "$program" ]; then [ -d "$dir/data" ]; else docker volume inspect "$name" > /dev/null 2>&1; fi; }

if [ -n "$program" ]; then
    [ -x "$program" ] || fail "$program is not a program"
    # Two lines of names, and then one for each network there is.
    [ "$(tail -n +3 /proc/net/dev | cut -d: -f1 | tr -d ' ')" = lo ] || fail "there is a network here. Use scripts/closed.sh"
fi

case "${1:-}" in
    start)
        [ -n "$program" ] || docker info > /dev/null 2>&1 || fail "Docker does not run here"
        if made; then
            [ "$(cat "$dir/ready")" = "$SETUP" ] || fail "this server was set up by another version of this script. \`$0 reset\` throws it and its mail away and makes a new one"
            if [ -z "$(port_now || true)" ]; then end; run; fi
            wait_ready
        else stop; make; fi
        "$0" env ;;
    reset) stop; make; "$0" env ;;
    stop) stop ;;
    env)
        [ -n "$(port_now || true)" ] || fail "it is not running"
        echo "MAIL_TEST_URL=http://127.0.0.1:$(port_now)"
        echo "MAIL_TEST_PASSWORDS=$dir/passwords"
        if [ -n "${BLOOD_MAIL_PORTS:-}" ]; then
            # Those with encryption are ports under 1024, and only scripts/imap-test.sh needs them.
            if [ -z "$program" ]; then
                certificate
                echo "MAIL_TEST_CERTIFICATE=$dir/certificate.der"
                echo "MAIL_TEST_IMAPS=$(port_of 993)"
                echo "MAIL_TEST_SMTPS=$(port_of 465)"
                echo "MAIL_TEST_SMTP=$(port_of 25)"
            fi
            echo "MAIL_TEST_IMAP=imap://127.0.0.1:$(port_of 143)"
            echo "MAIL_TEST_SEND=smtp://127.0.0.1:$(port_of 587)"
        fi ;;
    *) sed -n '2,/^set /p' "$0" | sed '/^set /d; s/^# \{0,1\}//' >&2; exit 2 ;;
esac
