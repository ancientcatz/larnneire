#!/usr/bin/env bash
# For authorized Quark shares on Linux x86-64. Use one private directory per share.
set +x
set -euo pipefail
umask 077
unset QUARK_COOKIE
[[ $(uname -sm) == 'Linux x86_64' ]] || { echo 'Linux x86-64 required' >&2; exit 1; }
archive=quarkpan-linux-x86_64.tar.gz
digest=8f26cd5b4ed41cd4f7074cf63ddad48150464ecdb95f1458859bde10b47b96f7
tools=$(mktemp -d)
trap 'rm -rf "$tools"' EXIT
if [[ ! -f $archive ]]; then
  curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 \
    "https://github.com/deepinfan/quarkpan-cli/releases/download/v0.1.0/$archive" -o "$tools/client"
  mv "$tools/client" "$archive"
fi
echo "$digest  $archive" | sha256sum -c -
tar -xzf "$archive" -C "$tools" quarkpan
cli="$tools/quarkpan"
if [[ ${1:-} == --check ]]; then
  "$cli" share-download --help
  exit
fi
read -rp 'Authorized Quark share URL: ' url
url=${url%%#*}
[[ $url =~ ^https://pan\.quark\.cn/s/[a-zA-Z0-9]+$ ]] || { echo 'Use the base share URL without query parameters.' >&2; exit 1; }
read -rp 'Single filename (empty downloads entire share): ' name
args=(share-download "$url" --chunk-size 16777216)
if [[ -n $name ]]; then
  args+=(--file "$name" -o sample.apk)
else
  args+=(-o downloads)
fi
(
  read -rsp 'Quark Cookie header value (hidden): ' QUARK_COOKIE
  echo
  export QUARK_COOKIE
  "$cli" check-login >/dev/null
  "$cli" "${args[@]}"
)
if [[ -n $name ]]; then
  stat -c '%s bytes' sample.apk
  sha256sum sample.apk
else
  find downloads -type f -iname '*.apk' -exec stat -c '%s bytes' {} \; -exec sha256sum {} \;
fi
