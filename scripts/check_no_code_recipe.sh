#!/usr/bin/env bash
# Exercise the published standalone recipe with the package from this checkout.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
bin="$(mktemp -d)"
example_root="$(mktemp -d)"
trap 'rm -rf "$bin" "$example_root"' EXIT
cue_version=0.12.1
vale_version=3.9.1
curl --fail --silent --show-error --location \
  "https://github.com/cue-lang/cue/releases/download/v${cue_version}/cue_v${cue_version}_linux_amd64.tar.gz" --output "$bin/cue.tgz"
echo "40ef0a84594494c953945fb297842d3168c92170694928c9565cc0b581235ac5  $bin/cue.tgz" | sha256sum --check
tar -xzf "$bin/cue.tgz" -C "$bin" cue
curl --fail --silent --show-error --location \
  "https://github.com/errata-ai/vale/releases/download/v${vale_version}/vale_${vale_version}_Linux_64-bit.tar.gz" --output "$bin/vale.tgz"
echo "fbc2eb47d0b8c50220ed1a2c5c611fbe0904ed567d638143d482016a18fd2db0  $bin/vale.tgz" | sha256sum --check
tar -xzf "$bin/vale.tgz" -C "$bin" vale
# Install into a private environment: pip into the ambient interpreter would replace its editable install.
python -m venv "$bin/venv"
export PATH="$bin/venv/bin:$bin:$PATH"
python -m pip install --quiet "$root" pre-commit==4.6.0  # the version pyproject.toml pins
cp -a "$root/examples/no-code-checks/." "$example_root/"
cd "$example_root"
# The release sets this pin to a tag that it creates only in its last step, and a tagged
# hook is not this source. Take the ubiq hook from the commit of this checkout instead.
head="$(git -C "$root" rev-parse HEAD)"
sed -e "s|^  - repo: https://github.com/Ltilak13/ubiq\$|  - repo: $root|" \
  -e "s|^    rev: v[0-9][0-9.]*\$|    rev: $head|" "$root/examples/no-code-checks/.pre-commit-config.yaml" \
  > .pre-commit-config.yaml
if ! grep -qxF "  - repo: $root" .pre-commit-config.yaml || ! grep -qxF "    rev: $head" .pre-commit-config.yaml; then
  echo "No ubiq pin to replace in the example's .pre-commit-config.yaml." >&2
  exit 1
fi
npm ci
ubiq check
cue vet -d '#Limits' limits/limits.cue limits/limits.yaml
vale --config .vale.ini specs
npm run cucumber
git -C "$example_root" init --quiet
git -C "$example_root" add .
cd "$example_root"
pre-commit run --all-files

# The caller supplies a fresh path; write only after every recipe check passed.
if [[ -n "${UBIQ_NO_CODE_RECEIPT:-}" ]]; then
  printf 'passed\n' > "$UBIQ_NO_CODE_RECEIPT"
fi
