#!/bin/sh
# Starts the image like the server does and checks that it works: sh tools/smoke_image.sh <image>
set -eu
name=sous-chef-smoke-$$
trap 'docker rm -fv $name >/dev/null 2>&1 || true' EXIT
docker run -d --name $name --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp --tmpfs /data:uid=10001,gid=10001 \
  --memory 384m -e SOUS_CHEF_HOSTS=kitchen.example -p 127.0.0.1::8017 "$1" >/dev/null
url=http://$(docker port $name 8017/tcp | head -1)
for i in $(seq 30); do curl -fs "$url/healthz" >/dev/null 2>&1 && break; sleep 1; done
status() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
want() { [ "$2" = "$3" ] || { echo "WRONG: $1: $2, expected $3"; docker logs $name | tail -20; exit 1; }; echo "ok: $1"; }
want health "$(status "$url/healthz")" 200
for p in / '/cook?q=zalm' /learn /learn/ingredients/salmon /exact/baguette /shopping /sources /week /me /read/catalogue/safety.md; do want "$p" "$(status -H 'Host: kitchen.example' "$url$p")" 200; done
want "another name" "$(status -H 'Host: other.example' "$url/")" 403
want "change from another site" "$(status -H 'Host: kitchen.example' -H 'Origin: http://other.example' -d name=zalm "$url/stock")" 403
want "add salmon" "$(status -H 'Host: kitchen.example' -H 'Origin: http://kitchen.example' -d name=zalm "$url/stock")" 303
want "nothing personal in the image" "$(docker exec $name sh -c 'ls /srv/private /srv/.git 2>/dev/null | wc -l' | tr -d ' ')" 0
docker stats --no-stream --format 'memory: {{.MemUsage}}' $name
