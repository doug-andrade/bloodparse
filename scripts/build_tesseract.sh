#!/usr/bin/env bash
# Builds Tesseract and Leptonica into vendor/tesseract, in the versions and with the settings LiteParse uses (those of
# the Rust crate tesseract-rs 0.5.1), so that both read the same text. tesseract_lines.patch makes Tesseract read
# several lines of a page at once, tesseract_pictures.patch makes it go faster over the white of a page,
# tesseract_loading.patch makes it load a language faster, tesseract_network.patch speeds up the steps between its
# matrix products, and tesseract_scripts.patch lets it tell the script of a page in half the time and with less memory,
# all with the same results to the last bit. tesseract_covered.patch lets it leave out lines that the page's own text
# covers. tesseract_quiet.patch keeps it from printing messages that tell a user nothing, and tesseract_languages.patch
# keeps the settings of one language from changing how pages in another are read. Needs Git, CMake and a C++17 compiler.
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD/vendor/tesseract"
work="$PWD/vendor/tesseract-build"
# a change to this script or a patch calls for another build
key=$(cat scripts/build_tesseract.sh scripts/tesseract_lines.patch scripts/tesseract_pictures.patch scripts/tesseract_loading.patch \
  scripts/tesseract_network.patch scripts/tesseract_covered.patch scripts/tesseract_quiet.patch \
  scripts/tesseract_languages.patch scripts/tesseract_scripts.patch | cksum)
[ "$(cat "$root/done" 2>/dev/null)" = "$key" ] && exit 0
command -v cmake >/dev/null || { echo "CMake is needed to build Tesseract" >&2; exit 1; }
rm -rf "$root" "$work" vendor/start # which has a copy that programs are linked with; scripts/setup.sh makes it again
mkdir -p "$root" "$work"

# name, address, tag, commit
fetch() {
  git -c advice.detachedHead=false clone -q --depth 1 --branch "$3" "$2" "$work/$1"
  [ "$(git -C "$work/$1" rev-parse HEAD)" = "$4" ] || { echo "$1 $3 is not the commit it was" >&2; exit 1; }
}
fetch leptonica https://github.com/DanBloomberg/leptonica 1.87.0 13275a278eb55b5746e33f95fbf5a2c8f604b3ab
fetch tesseract https://github.com/tesseract-ocr/tesseract 5.5.2 6e1d56a847e697de07b38619356550e5cf4e8633
git -C "$work/tesseract" apply "$PWD/scripts/tesseract_lines.patch" "$PWD/scripts/tesseract_pictures.patch" \
  "$PWD/scripts/tesseract_loading.patch" "$PWD/scripts/tesseract_network.patch" \
  "$PWD/scripts/tesseract_covered.patch" "$PWD/scripts/tesseract_quiet.patch" "$PWD/scripts/tesseract_languages.patch" \
  "$PWD/scripts/tesseract_scripts.patch"

# without a number, make starts every compiler at once, which takes 20 GB
jobs=$(getconf _NPROCESSORS_ONLN)
# name, more settings; one log for each, shown when it fails
build() {
  local name=$1; shift
  { cmake -S "$work/$name" -B "$work/$name-out" -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_BUILD_TYPE=Release \
      -DBUILD_SHARED_LIBS=OFF -DBUILD_PROG=OFF -DSW_BUILD=OFF -DENABLE_LTO=OFF -DCMAKE_INSTALL_PREFIX="$root" \
      -DCMAKE_INSTALL_LIBDIR=lib "$@" &&
    cmake --build "$work/$name-out" --parallel "$jobs" --target install; } >"$work/$name.log" 2>&1 ||
    { tail -40 "$work/$name.log" >&2; echo "building $name failed" >&2; exit 1; }
}
# the last one keeps the folders of whoever builds it, and so their account, out of the program
pic="-ffunction-sections -fdata-sections -fPIC \"-ffile-prefix-map=$PWD=\""
build leptonica -DCMAKE_C_FLAGS="$pic -DNO_CONSOLE_IO" -DENABLE_ZLIB=OFF -DENABLE_PNG=OFF -DENABLE_JPEG=OFF -DENABLE_TIFF=OFF \
  -DENABLE_WEBP=OFF -DENABLE_OPENJPEG=OFF -DENABLE_GIF=OFF -DHAVE_LIBZ=0
build tesseract \
  -DCMAKE_CXX_FLAGS="$pic -std=c++17 -DUSE_STD_NAMESPACE -DTESSERACT_IMAGEDATA_AS_PIX -DTESSERACT_DISABLE_DEBUG_FONTS" \
  -DBUILD_TRAINING_TOOLS=OFF -DBUILD_TESTS=OFF -DDISABLE_ARCHIVE=ON -DDISABLE_CURL=ON -DDISABLE_TIFF=ON \
  -DGRAPHICS_DISABLED=ON -DOPENMP_BUILD=OFF -DCMAKE_PREFIX_PATH="$root" -DLeptonica_DIR="$root/lib/cmake/leptonica"
rm -rf "$work"
echo "$key" >"$root/done"
