#!/usr/bin/env bash
# Installs the pinned Blood compiler, the checksum-verified PDFium build LiteParse uses, Tesseract, resvg, and ONNX
# Runtime for a check. With --wasm, only what scripts/build_wasm.sh needs, which downloads a PDFium of its own.
# With --libraries DIR, only builds PDFium, Tesseract and resvg and copies them and their licenses to DIR, for a project
# that uses bloodparse as a Blood package (packages/blood/README.md).
set -euo pipefail
libraries=
if [ "${1:-}" = --libraries ]; then
  [ -n "${2:-}" ] || { echo "usage: scripts/setup.sh --libraries DIR" >&2; exit 2; }
  mkdir -p "$2"
  libraries=$(cd "$2" && pwd)
fi
cd "$(dirname "$0")/.."
BLOOD=0.0.28
export PATH="$HOME/.blood/bin:$PATH"
mkdir -p vendor
if [ -z "$libraries" ] && [ "$(blood --version 2>/dev/null | awk '{print $2}')" != "$BLOOD" ]; then
  # Through git, not raw.githubusercontent.com, which Claude's cloud sessions may block.
  if [ ! -d vendor/blood-installer ]; then
    git clone -q --depth 1 --filter=blob:none --sparse --branch "v$BLOOD" https://github.com/anomalyco/blood vendor/blood-installer
    git -C vendor/blood-installer sparse-checkout set tools/install
  fi
  sh vendor/blood-installer/tools/install/install.sh --version "$BLOOD"
fi
if [ "${1:-}" = --wasm ]; then
  blood pkg fetch
  exit
fi
case "$(uname -sm)" in
  "Linux x86_64") a=pdfium-linux-x64; sum=710f32f225a40161fe08d0abadb900661a85a7995ce618d7e56825ec6521df75; lib=libpdfium.so ;;
  "Linux aarch64") a=pdfium-linux-arm64; sum=fd2706a65384f997619e02f11c2689bc5624ca66803e019b400d540b7e7d4f75; lib=libpdfium.so ;;
  "Darwin arm64") a=pdfium-mac-arm64; sum=aa30b19e440283100ca716ed3f9cd920a2069e52de0dfbcfc614ab3f21df6ff8; lib=libpdfium.dylib ;;
  *) echo "unsupported platform: $(uname -sm)" >&2; exit 1 ;;
esac
if [ ! -f "vendor/lib/$lib" ]; then
  curl -fsSL --retry 5 "https://github.com/run-llama/pdfium-binaries/releases/download/chromium%2F8193/$a.tgz" -o vendor/pdfium.tgz
  if command -v sha256sum >/dev/null; then got=$(sha256sum vendor/pdfium.tgz); else got=$(shasum -a 256 vendor/pdfium.tgz); fi
  [ "${got%% *}" = "$sum" ] || { echo "PDFium checksum mismatch" >&2; exit 1; }
  tar -xzf vendor/pdfium.tgz -C vendor
fi
if [ "$(uname -s)" = Darwin ]; then
  # Programs look for it where it says it is. As downloaded that is the folder they are started from, whoever's that is.
  # The tests run in a folder of their own, without DYLD_LIBRARY_PATH.
  [ "$(otool -D "vendor/lib/$lib" | tail -1)" = "$PWD/vendor/lib/$lib" ] || install_name_tool -id "$PWD/vendor/lib/$lib" "vendor/lib/$lib"
  export MACOSX_DEPLOYMENT_TARGET=15.0 # what Blood builds for
  # Cargo strips the libraries it builds for its own use, and macOS 27 refuses some of them after that ("mis-aligned
  # LINKEDIT string pool"), so that resvg didn't build
  export CARGO_PROFILE_RELEASE_STRIP=false
fi
scripts/build_tesseract.sh # takes a few minutes the first time
scripts/build_resvg.sh
if [ -z "$libraries" ] && [ "$(uname -s)" = Linux ]; then
  scripts/build_start_libraries.sh || echo "Going on without vendor/start: programs built here work, but start about a millisecond later" >&2
elif [ -z "$libraries" ]; then
  scripts/build_start_library_mac.sh || echo "Going on without vendor/start: programs built here work, but start about 2 milliseconds later" >&2
fi
if [ -n "$libraries" ]; then
  cp "vendor/lib/$lib" vendor/tesseract/lib/libtesseract.a vendor/tesseract/lib/libleptonica.a vendor/resvg/lib/libresvg.a "$libraries"
  # a program looks for it where it says it is, which must not be this checkout
  if [ "$(uname -s)" = Darwin ]; then install_name_tool -id "$libraries/$lib" "$libraries/$lib"; fi
  mkdir -p "$libraries/licenses/pdfium"
  cp vendor/LICENSE vendor/licenses/* "$libraries/licenses/pdfium"
  cp packages/licenses/leptonica.txt "$libraries/licenses"
  cp vendor/resvg/licenses.txt "$libraries/licenses/resvg.txt"
  cp LICENSE "$libraries/licenses/tesseract.txt" # Apache-2.0, like bloodparse
  cp LICENSE "$libraries/licenses/bloodparse.txt"
  cp NOTICE "$libraries/licenses/bloodparse-NOTICE.txt"
  echo "The libraries are in $libraries"
  exit
fi
# For the tests and scripts/compare_tesseract.py. bp itself downloads what it needs; see docs/usage.md.
eng=vendor/tessdata/eng.traineddata
if [ ! -f "$eng" ]; then
  mkdir -p vendor/tessdata
  curl -fsSL --retry 5 https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/e12c65a915945e4c28e237a9b52bc4a8f39a0cec/eng.traineddata -o "$eng.part"
  if command -v sha256sum >/dev/null; then got=$(sha256sum "$eng.part"); else got=$(shasum -a 256 "$eng.part"); fi
  [ "${got%% *}" = 8280aed0782fe27257a68ea10fe7ef324ca0f8d85bd2fd145d1c2b560bcb66ba ] || { echo "eng.traineddata checksum mismatch" >&2; exit 1; }
  mv "$eng.part" "$eng"
fi
# For scripts/compare_ocria.py. bp uses the one that ORT_DYLIB_PATH names; see docs/usage.md.
ort=1.31.1
case "$(uname -sm)" in
  "Linux x86_64") a=onnxruntime-linux-x64-$ort; sum=c849e36a1ef3e22d4ff217b9d1ce4a3cf5b9467b975610913ae959ad5b16bdc9; from=libonnxruntime.so.$ort; to=libonnxruntime.so ;;
  "Linux aarch64") a=onnxruntime-linux-aarch64-$ort; sum=5317505e2da99be65f8e2775ba3c2afd6d2961fd78aba1bd8f56159f48820c78; from=libonnxruntime.so.$ort; to=libonnxruntime.so ;;
  "Darwin arm64") a=onnxruntime-osx-arm64-$ort; sum=2e1344a1926ee50eb25b38153cb6992c3567515aef0e677a1a520a1798896d6f; from=libonnxruntime.$ort.dylib; to=libonnxruntime.dylib ;;
  *) a= ;;
esac
if [ -n "$a" ] && [ ! -f "vendor/onnxruntime/$to" ]; then
  mkdir -p vendor/onnxruntime
  curl -fsSL --retry 5 "https://github.com/microsoft/onnxruntime/releases/download/v$ort/$a.tgz" -o vendor/onnxruntime.tgz
  if command -v sha256sum >/dev/null; then got=$(sha256sum vendor/onnxruntime.tgz); else got=$(shasum -a 256 vendor/onnxruntime.tgz); fi
  [ "${got%% *}" = "$sum" ] || { echo "ONNX Runtime checksum mismatch" >&2; exit 1; }
  tar -xzf vendor/onnxruntime.tgz -C vendor/onnxruntime --strip-components=1 "$a/LICENSE" "$a/lib/$from"
  mv "vendor/onnxruntime/lib/$from" "vendor/onnxruntime/$to"
  rmdir vendor/onnxruntime/lib
  rm vendor/onnxruntime.tgz
fi
blood pkg fetch # the packages in package.lock
echo 'Ready. Add Blood to your PATH: export PATH="$HOME/.blood/bin:$PATH"'
