#!/usr/bin/env bash
set -euo pipefail
source scripts/env.sh
stage=$(mktemp -d "$PWD/out/dist.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
cp out/larnneire LICENSE notices/pflag.txt "$stage/"
cp "$TOOLS/go/LICENSE" "$stage/Go-LICENSE"
git rev-parse HEAD > "$stage/BUILD"
go version -m out/larnneire >> "$stage/BUILD"
tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner --mode='u+rwX,go+rX' \
  -C "$stage" -cf out/larnneire-linux-amd64.tar .
(cd out && sha256sum larnneire-linux-amd64.tar > larnneire-linux-amd64.tar.sha256 && sha256sum -c larnneire-linux-amd64.tar.sha256)
