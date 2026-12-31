#!/usr/bin/env bash
# Builds what people install into packages/dist, around ./bp as it is now: an archive to download, a Python wheel, and two
# Node packages, of which `@bloodparse/linux-x64` (or linux-arm64 or darwin-arm64) has the program and `bloodparse` depends on it,
# but for linux-arm64, which isn't released. Run scripts/build_portable.sh first on Linux on x86-64 and scripts/build_release.sh
# elsewhere, or `blood build -o ./bp` to try something out. For the system it runs on: Linux on x86-64 or arm64, or macOS
# on Apple Silicon. Publishes nothing.
# With "engine" it stops after putting the program into the source trees of both packages, which is enough to run their
# tests there. With "publishable" it leaves out the marks that keep npm and PyPI from taking an upload by mistake.
set -euo pipefail
cd "$(dirname "$0")/.."
case "$(uname -sm)" in
  "Linux x86_64") system=linux-x64; pdfium=libpdfium.so; patchelf=patchelf==0.19.3.0 ;;
  "Linux aarch64") system=linux-arm64; pdfium=libpdfium.so; patchelf=patchelf==0.19.3.0 ;;
  "Darwin arm64") system=darwin-arm64; pdfium=libpdfium.dylib; patchelf= ;;
  *) echo "the packages are only built on Linux x86-64, Linux arm64 and macOS arm64" >&2; exit 1 ;;
esac
[ -x bp ] || { echo "there is no ./bp: run scripts/build_portable.sh, or scripts/build_release.sh on arm64 or a Mac" >&2; exit 1; }
tools=vendor/.packaging # with a dot: Blood refuses the links of a venv elsewhere
if [ "$(cat $tools/done 2>/dev/null)" != 1 ]; then
  rm -rf $tools
  python3 -m venv $tools
  $tools/bin/pip install -q --disable-pip-version-check $patchelf build==1.6.1 hatchling==1.33.0 pytest==9.2.0 mypy==2.5.0
  echo 1 >$tools/done
fi

# the program, the library it loads from its own folder, and the licenses of what is in them
blood="${BLOOD_HOME:-$HOME/.blood}/toolchains/v0.0.28"
for package in packages/python/bloodparse packages/node; do
  engine=$package/engine
  rm -rf "$engine"
  mkdir -p "$engine/licenses/pdfium"
  cp bp "$engine/bloodparse"
  cp "vendor/lib/$pdfium" "$engine/"
  if [ -n "$patchelf" ]; then
    $tools/bin/patchelf --set-rpath '$ORIGIN' "$engine/bloodparse"
  else
    built_with=$(otool -L "$engine/bloodparse" | awk -v name="$pdfium" 'NR > 1 && index($0, name) { sub(/^[ \t]+/, ""); sub(/ \(compatibility.*/, ""); print }')
    if [ -n "$built_with" ]; then # without vendor/start
      # it says nothing when there is no such path to change, so look at both sides of it
      install_name_tool -change "$built_with" "@loader_path/$pdfium" "$engine/bloodparse"
      [ "$(otool -L "$engine/bloodparse" | grep -F "$pdfium" | sed 's/ (compatibility.*//' | tr -d '\t')" = "@loader_path/$pdfium" ] ||
        { echo "$engine/bloodparse would load PDFium from elsewhere" >&2; exit 1; }
    else
      # it looks beside itself first, and then where it was built, which is taken out (start_mac/late_library.c)
      python3 - "$engine/bloodparse" <<'PYTHON'
import re, sys
program = open(sys.argv[1], "rb").read()
mark = rb"(bloodparse looks for PDFium in:)(/[^\0]*/libpdfium\.dylib)\0"
program, count = re.subn(mark, lambda m: m[1] + bytes(len(m[2]) + 1), program)
if count != 1:
    sys.exit(f"{sys.argv[1]} says {count} times where PDFium is, not once")
with open(sys.argv[1], "r+b") as file:
    file.write(program)
PYTHON
    fi
    # Apple's linker notes for debuggers which files the parts came from, with their folders. strip warns that it ends the
    # signature, which is made again below, so what it says is shown only if it fails.
    said=$(strip -S "$engine/bloodparse" 2>&1) || { echo "strip failed: $said" >&2; exit 1; }
    install_name_tool -id "@loader_path/$pdfium" "$engine/$pdfium"
    codesign --force --sign - "$engine/$pdfium" "$engine/bloodparse" # only so that they start: signed by nobody
  fi
  cp vendor/LICENSE "$engine/licenses/pdfium/LICENSE"
  cp vendor/licenses/* "$engine/licenses/pdfium/"
  cp packages/licenses/leptonica.txt "$engine/licenses/"
  # a Mac has a C++ library of its own, which the program loads
  [ "$(uname -s)" = Darwin ] || cp packages/licenses/gcc-runtime.txt "$engine/licenses/"
  cp vendor/resvg/licenses.txt "$engine/licenses/resvg.txt"
  cp LICENSE "$engine/licenses/tesseract.txt" # Apache-2.0, like bloodparse
  cp "$blood/LICENSE" "$engine/licenses/blood.txt"
  cp "$blood/THIRD-PARTY-NOTICES.md" "$blood/UNICODE-LICENSE.txt" "$engine/licenses/"
done
cp LICENSE NOTICE packages/python/
cp LICENSE NOTICE packages/node/
[ "${1:-}" = engine ] && exit 0

dist=$PWD/packages/dist
rm -rf "$dist"
mkdir -p "$dist"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export COPYFILE_DISABLE=1 # keeps files named ._* of a Mac out of the archives

# the archive, without the version in its name, so that the address of the newest never changes
cp -R packages/node/engine "$work/bloodparse"
cp LICENSE NOTICE "$work/bloodparse/"
if [ "$(uname -s)" = Darwin ]; then nobody=(--uid 0 --gid 0 --uname '' --gname ''); else nobody=(--owner=0 --group=0 --numeric-owner); fi
tar -C "$work" "${nobody[@]}" -czf "$dist/bloodparse-$system.tar.gz" bloodparse

# the wheel
cp -R packages/python "$work/python"
[ "${1:-}" != publishable ] || sed -i.old '/"Private :: Do Not Upload"/d' "$work/python/pyproject.toml"
$tools/bin/python -m build --wheel --no-isolation --outdir "$dist" "$work/python" >/dev/null

# the Node packages
(cd packages/node && npm ci --no-audit --no-fund --silent && npm run --silent build)
mkdir "$work/node" "$work/program"
(cd packages/node && cp -R bin dist README.md LICENSE NOTICE package.json "$work/node/")
cp -R packages/node/engine LICENSE NOTICE "$work/program/"
node - "$work" "$system" "${1:-}" <<'JS'
const { readFileSync, writeFileSync } = require("node:fs");
const [work, system, mode] = process.argv.slice(2);
const main = JSON.parse(readFileSync(`${work}/node/package.json`, "utf8"));
if (mode === "publishable") delete main.private;
// Not in the source tree, where `npm ci` would look for them. All versions are the same. Only the systems of a release:
// for linux-arm64, install both files.
main.optionalDependencies = {};
for (const name of ["linux-x64", "darwin-arm64"]) main.optionalDependencies[`@bloodparse/${name}`] = main.version;
delete main.scripts;
delete main.devDependencies;
const [os, cpu] = system.split("-");
const { version, license, homepage, repository, bugs } = main;
const program = {
  name: `@bloodparse/${system}`, version, private: main.private,
  description: `The program of the package bloodparse for ${system}`,
  os: [os], cpu: [cpu], libc: os === "linux" ? ["glibc"] : undefined,
  files: ["engine", "README.md", "LICENSE", "NOTICE"], preferUnplugged: true,
  license, homepage, repository, bugs,
};
const write = (folder, value) => writeFileSync(`${work}/${folder}/package.json`, JSON.stringify(value, null, 2) + "\n");
write("node", main);
write("program", program);
writeFileSync(`${work}/program/README.md`, `# @bloodparse/${system}\n
The program that [bloodparse](https://www.npmjs.com/package/bloodparse) runs on this system. Install that one: it brings this.\n`);
JS
for folder in node program; do (cd "$work/$folder" && npm pack --silent --pack-destination "$dist" >/dev/null); done

# Nothing in them may name the folders of whoever builds them, and so their account.
python3 - "$dist" "$HOME" "$PWD" "$(id -un)" <<'PYTHON'
import pathlib, re, sys, tarfile, zipfile
dist, home, here, account = sys.argv[1:]
places = re.compile(b"|".join(re.escape(place.encode()) for place in (home, here)) + rb"|/(?:home|Users)/[\w.-]+/|/bloodparse/vendor/")
bad = []
for path in sorted(pathlib.Path(dist).iterdir()):
    if path.suffix == ".whl":
        with zipfile.ZipFile(path) as file:
            files = [(name, file.read(name)) for name in file.namelist()]
    else:
        with tarfile.open(path) as file:
            entries = file.getmembers()
            files = [(entry.name, file.extractfile(entry).read()) for entry in entries if entry.isfile()]
            if account != "root" and any(account in (entry.uname, entry.gname) for entry in entries):
                bad.append(f"{path.name}: its files belong to {account}")
    for name, data in files:
        found = places.findall(data)
        if found:
            bad.append(f"{path.name}: {name} names {len(found)} times a folder such as {found[0].decode()}")
if bad:
    sys.exit("\n".join(["these can't be given to others:", *bad]))
PYTHON
ls -l "$dist"
