#!/usr/bin/env bash
# Install the study's compaction extensions, as the factory had them:
#   vendor/node_modules/@foliox/transparent-compact-pi   TC 0.11.1 at commit edbb8ba of
#       github.com/felixwoolford/transparent-compact-pi, packed with `npm pack` (no scripts), which is exactly what the
#       study installed. (The repo's 0.11.1 tag is one commit later, 6a48ed8, a README rewrite only; we pin edbb8ba.)
#   vendor-vcc/node_modules/@sting8k/pi-vcc   pi-vcc 0.11.1 from npm, the exact tree in vendor-vcc/package-lock.json
#   vendor-tc-noguidance/node_modules/@foliox/transparent-compact-pi   TC-noguidance (H4): edbb8ba + pcc/patches/tc-noguidance.diff
#   $TC_NOREASON/@foliox/transparent-compact-pi   TC-noreason (H5, H6): edbb8ba + pcc/patches/tc-noreason.diff, at
#       /opt/vendor/node_modules by default, its path in the study (the dev's system prompt names it; see the README)
# Each patched package is checked against the sha256 of the archive the study installed.
# The pi default arm needs nothing: it is pi's own compaction.
#   pcc/install_compactors.sh              all of them
#   pcc/install_compactors.sh tc vcc       only these (tc, vcc, tc-noguidance, tc-noreason)
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
TC_REPO=https://github.com/felixwoolford/transparent-compact-pi
TC_COMMIT=edbb8ba416bef674b69d8d6da9cf22b20010ed14
TC_NOREASON=${TC_NOREASON:-/opt/vendor/node_modules}
WANT=${*:-tc vcc tc-noguidance tc-noreason}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL "$TC_REPO/archive/$TC_COMMIT.tar.gz" -o "$tmp/tc.tar.gz"

# tc_install <dest node_modules> <patch|-> <expected sha256|->
tc_install() {
  local nm=$1 patch=$2 sha=$3 w
  w=$(mktemp -d -p "$tmp")
  tar -xzf "$tmp/tc.tar.gz" -C "$w"
  local src; src=$(echo "$w"/transparent-compact-pi-*)
  [ "$patch" = - ] || (cd "$src" && git apply "$ROOT/pcc/patches/$patch")
  (cd "$src" && npm pack --ignore-scripts --silent --pack-destination "$w" >/dev/null)
  local tgz; tgz=$(echo "$w"/foliox-transparent-compact-pi-*.tgz)
  if [ "$sha" != - ] && [ "$(sha256sum "$tgz" | cut -d' ' -f1)" != "$sha" ]; then
    echo "$patch: the packed archive's sha256 is not the study's ($sha)" >&2; exit 1
  fi
  local dst=$nm/@foliox/transparent-compact-pi
  rm -rf "$dst"; mkdir -p "$dst"
  tar -xzf "$tgz" -C "$dst" --strip-components=1
  echo "TC $(python3 -c "import json;print(json.load(open('$dst/package.json'))['version'])") @ ${TC_COMMIT:0:7}$([ "$patch" = - ] || echo " + $patch") in $dst"
}

for w in $WANT; do
  case $w in
    tc) tc_install "$ROOT/vendor/node_modules" - - ;;
    tc-noguidance) tc_install "$ROOT/vendor-tc-noguidance/node_modules" tc-noguidance.diff \
                     479401a632512fa8a8501772bd1c4cbb8220588c399fd0ed3deaf1eedf712cc5 ;;
    tc-noreason) tc_install "$TC_NOREASON" tc-noreason.diff \
                   a18d3c6c0a7dc29e880a48387fc84a6362a628b9d2f8c2a5c91944303084ad43 ;;
    vcc) (cd "$ROOT/vendor-vcc" && npm ci --no-audit --no-fund >/dev/null)
         echo "pi-vcc $(python3 -c "import json;print(json.load(open('$ROOT/vendor-vcc/node_modules/@sting8k/pi-vcc/package.json'))['version'])") in $ROOT/vendor-vcc" ;;
    *) echo "unknown compactor: $w" >&2; exit 1 ;;
  esac
done
