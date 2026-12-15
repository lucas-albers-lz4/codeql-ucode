#!/usr/bin/env bash
set -euo pipefail

: "${DIRECT_RPC_TOOLS_DIR:?DIRECT_RPC_TOOLS_DIR is required}"
: "${DIRECT_RPC_BOOTSTRAP_TMP:?DIRECT_RPC_BOOTSTRAP_TMP is required}"

apk_source="$DIRECT_RPC_TOOLS_DIR/apk-tools-source"
apk_build="$DIRECT_RPC_TOOLS_DIR/apk-tools-build"
apk_commit=b5a31c0d865342ad80be10d68f1bb3d3ad9b0866
apk_tree=6c55e2dde776573f314211f72a37c7b8a3f98b4a
export GIT_CONFIG_NOSYSTEM=1
export GIT_CONFIG_GLOBAL=/dev/null
export GIT_TERMINAL_PROMPT=0
export GIT_ALLOW_PROTOCOL=https

test ! -e "$apk_source" && test ! -L "$apk_source"
test ! -e "$apk_build" && test ! -L "$apk_build"

sudo apt-get update -qq
sudo apt-get install -y -qq meson ninja-build libssl-dev libzstd-dev zlib1g-dev

git init -q "$apk_source"
git -C "$apk_source" fetch --no-tags --depth=1 \
  https://github.com/alpinelinux/apk-tools.git "$apk_commit"
git -C "$apk_source" checkout --detach FETCH_HEAD
test "$(git -C "$apk_source" rev-parse HEAD)" = "$apk_commit"
test "$(git -C "$apk_source" rev-parse 'HEAD^{tree}')" = "$apk_tree"
test -z "$(git -C "$apk_source" status --porcelain=v1)"

meson setup "$apk_build" "$apk_source" -Durl_backend=wget \
  -Ddocs=disabled -Dhelp=disabled -Dlua=disabled -Dpython=disabled -Dtests=disabled
ninja -C "$apk_build" -j 2
test -x "$apk_build/src/apk"
"$apk_build/src/apk" --version
