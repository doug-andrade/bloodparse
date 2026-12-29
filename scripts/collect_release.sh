#!/usr/bin/env bash
# Puts the files of a release into the new folder OUT, out of the packages/dist of each system, checks that they belong
# together, and adds SHA256SUMS, install.sh, the Homebrew formula and its bottle for Macs. Publishes nothing: docs/releasing.md has the steps.
# Usage: scripts/collect_release.sh OUT DIST...
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# -ge 2 ] || { echo "usage: scripts/collect_release.sh OUT DIST..." >&2; exit 2; }
out=$1
shift
[ ! -e "$out" ] || { echo "$out is there already" >&2; exit 1; }
mkdir -p "$out/github" "$out/npm" "$out/pypi"
for dist in "$@"; do
  cp "$dist"/*.tar.gz "$out/github/"
  cp "$dist"/*.whl "$out/pypi/"
  cp "$dist"/*.tgz "$out/npm/" # the package `bloodparse` is the same from each system
done
version=$(sed -n 's/^version = "\(.*\)"$/\1/p' packages/python/pyproject.toml)
systems="linux-x64 darwin-arm64"
for file in $(for s in $systems; do echo "github/bloodparse-$s.tar.gz npm/bloodparse-$s-$version.tgz"; done) npm/bloodparse-"$version".tgz; do
  [ -f "$out/$file" ] || { echo "$file is missing" >&2; exit 1; }
done
[ "$(ls "$out/pypi" | grep -c "^bloodparse-$version-")" = "$(echo $systems | wc -w)" ] || { echo "there should be one wheel of $version for each system" >&2; exit 1; }
for package in "$out"/npm/*.tgz; do
  if tar -xzOf "$package" package/package.json | grep -q '"private"'; then
    echo "$package can't be published: build it with scripts/build_packages.sh publishable" >&2
    exit 1
  fi
done
cp scripts/install.sh "$out/github/"
if command -v sha256sum >/dev/null; then sum=(sha256sum); else sum=(shasum -a 256); fi
(cd "$out/github" && "${sum[@]}" *.tar.gz >SHA256SUMS)
sum_of() { awk -v name="bloodparse-$1.tar.gz" '$2 == name { print $1 }' "$out/github/SHA256SUMS"; }
sed -e "s/VERSION/$version/g" -e "s/SUM_MAC/$(sum_of darwin-arm64)/" -e "s/SUM_LINUX/$(sum_of linux-x64)/" \
  packages/homebrew/bloodparse.rb >"$out/bloodparse.rb"
scripts/make_bottle.py "$out/github/bloodparse-darwin-arm64.tar.gz" "$out/bloodparse.rb" "$out/github"
find "$out" -type f | sort
