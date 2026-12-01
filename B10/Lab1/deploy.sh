#!/usr/bin/env bash
set -Eeuo pipefail

local_image=0
if [[ $# -eq 2 && "$1" == "--local-image" && "$2" =~ ^sha256:[a-f0-9]{64}$ ]]; then
    local_image=1
    image="$2"
elif [[ $# -eq 1 && "$1" =~ ^ghcr\.io/[a-z0-9._/-]+@sha256:[a-f0-9]{64}$ ]]; then
    image="$1"
else
    echo "Usage: deploy.sh ghcr.io/owner/image@sha256:<digest>" >&2
    echo "       deploy.sh --local-image sha256:<local-image-id>" >&2
    exit 2
fi

name=b10-lab1
backup="${name}-previous"
old_renamed=0
candidate_attempted=0

exec 9>"$(dirname "$0")/.deploy.lock"
if ! flock -n 9; then
    echo "A deployment is already running." >&2
    exit 1
fi

if docker container inspect "$backup" >/dev/null 2>&1; then
    echo "Inspect existing backup $backup before deploying again." >&2
    exit 1
fi
if (( local_image )); then
    docker image inspect "$image" >/dev/null
else
    docker pull "$image"
fi

wait_for_health() {
    local status attempt
    for ((attempt = 1; attempt <= 15; attempt++)); do
        if status=$(curl --noproxy '*' -s --max-time 2 -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/healthz) &&
           [[ "$status" == 200 ]]; then
            return 0
        fi
        sleep 2
    done
    return 1
}

rollback() {
    local code=$?
    trap - EXIT
    if (( code == 0 )); then
        return
    fi

    if (( candidate_attempted )) && docker container inspect "$name" >/dev/null 2>&1; then
        docker logs --tail 30 "$name" >&2 || true
        if ! docker rm -f "$name"; then
            echo "Candidate cleanup failed. Inspect $name and $backup on the VM." >&2
            exit "$code"
        fi
    fi
    if (( old_renamed )); then
        if docker rename "$backup" "$name" && docker start "$name" >/dev/null && wait_for_health; then
            echo "Previous container restored and healthy." >&2
        else
            echo "Rollback failed. Inspect $name and $backup on the VM." >&2
        fi
    fi
    exit "$code"
}
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if docker container inspect "$name" >/dev/null 2>&1; then
    docker rename "$name" "$backup"
    old_renamed=1
    if [[ "$(docker inspect -f '{{.State.Running}}' "$backup")" == true ]]; then
        docker stop "$backup"
    fi
fi

candidate_attempted=1
docker run -d --name "$name" --restart unless-stopped \
    -p 127.0.0.1:8000:8000 "$image"
if ! wait_for_health; then
    echo "Candidate did not return HTTP 200 on /healthz." >&2
    exit 1
fi

trap - EXIT INT TERM
if (( old_renamed )) && ! docker rm "$backup"; then
    echo "New container is healthy, but remove $backup before the next deploy." >&2
    exit 1
fi
echo "Deployment is healthy: $image"
