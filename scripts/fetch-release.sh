#!/usr/bin/env bash
#
# Download a release archive, refuse it unless it is the one we recorded, and unpack one file.
#
#   scripts/fetch-release.sh <url> <sha256> <member> <destination>
#
# `make` calls this for Hugo and gitleaks, so CI and a developer run the same verified binary.
set -euo pipefail

if [ $# -ne 4 ]; then
  echo "usage: fetch-release.sh <url> <sha256> <member> <destination>" >&2
  exit 2
fi
url=$1 want=$2 member=$3 dest=$4

if [ "$(uname -sm)" != "Linux x86_64" ]; then
  echo "the pinned release is for Linux x86_64, this is $(uname -sm)." >&2
  echo "Install the same version yourself and name it, e.g. make build HUGO=hugo" >&2
  exit 1
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 3 -o "$tmp/archive.tar.gz" "$url"
got=$(sha256sum "$tmp/archive.tar.gz")
got=${got%% *}
if [ "$got" != "$want" ]; then
  echo "checksum mismatch for $url" >&2
  echo "  expected $want" >&2
  echo "  got      $got" >&2
  exit 1
fi
tar -xzf "$tmp/archive.tar.gz" -C "$tmp" "$member"
mkdir -p "$(dirname "$dest")"
install -m 755 "$tmp/$member" "$dest.part"
mv "$dest.part" "$dest"
echo "installed $dest"
