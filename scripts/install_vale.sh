#!/usr/bin/env bash
# Install the Vale release that scripts/vale-pin.env pins into the directory given as $1.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dest="${1:?usage: install_vale.sh DIR}"
# shellcheck source=vale-pin.env
source "$here/vale-pin.env"
archive="$(mktemp)"
trap 'rm -f "$archive"' EXIT
curl --fail --silent --show-error --location \
  "https://github.com/errata-ai/vale/releases/download/v${VALE_VERSION}/vale_${VALE_VERSION}_Linux_64-bit.tar.gz" --output "$archive"
echo "${VALE_SHA256}  $archive" | sha256sum --check
mkdir -p "$dest"
tar -xzf "$archive" -C "$dest" vale
