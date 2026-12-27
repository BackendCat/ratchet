#!/bin/bash
# Applies each patch of `code/PACKAGE/` to a copy of that package, and passes only if the proved build refuses it with
# every text that the patch names behind `Refused:`. The copy as it is has to build, or a refusal would say nothing.
# RATTLE_BUILD is the command that builds a label, and MODULE goes before the label if another workspace builds it.
# Give each run its own package paths and log.
set -euo pipefail
unset CDPATH
cd "$(dirname "$0")/../.."

build=${RATTLE_BUILD:-bazel build --noshow_progress}
mkdir -p tests/refused/work
work=$(mktemp -d tests/refused/work/run_XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
log=$work/log

# A patch only changes files, so copying over them undoes it.
copy() { mkdir -p "$work/$1" && cp -r "$1/." "$work/$1"; }

builds() { $build "${MODULE:-}//$work/$1:${1##*/}" > "$log" 2>&1; }

failed=0
count=0
patches=tests/refused/code
found=$(cd "$patches" && find . -name '*.patch' -printf '%h\n' | sed 's|^\./||' | sort -u)
[ -n "$found" ] || { echo "no patches in $patches" >&2; exit 1; }
mapfile -t packages <<< "$found"
for package in "${packages[@]}"; do
  copy "$package"
  builds "$package" || { cat "$log" >&2; echo "$package doesn't build without a patch" >&2; exit 1; }

  for patch in "$patches/$package"/*.patch; do
    count=$((count + 1))
    texts=$(awk '/^Refused:/ { if (!/^Refused: [^[:space:]]/) exit 1; print substr($0,10); seen=1 }
                 END { if (!seen) exit 1 }' "$patch") || {
      echo "$patch: missing or invalid Refused: diagnostic" >&2
      exit 1
    }
    copy "$package"
    patch --batch --fuzz=0 --quiet --no-backup-if-mismatch -d "$work/$package" -p1 < "$patch"
    if builds "$package"; then
      echo "accepted: $patch" >&2
      failed=1
      continue
    fi
    while read -r text; do
      grep -qF -- "$text" "$log" || { cat "$log" >&2; echo "$patch: refused, but not with: $text" >&2; failed=1; }
    done <<< "$texts"
  done
done
[ "$failed" = 0 ] && echo "all $count patches are refused where they say"
exit "$failed"
