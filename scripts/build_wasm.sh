#!/usr/bin/env bash
# Builds packages/wasm/bloodparse.wasm, one WebAssembly module with PDFium in it. Needs clang, wasm-ld and llvm-ar
# (on Ubuntu: apt install clang lld llvm) besides what scripts/setup.sh installs.
#
# Blood's runtime and PDFium's own C library both define functions such as strtod. So PDFium, its C and C++ libraries
# and the wrappers that Blood calls are linked into one object first, and all names in it but the wrappers' are made
# local. Only the allocator is shared: both use Blood's.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.blood/bin:$PATH"
work=$PWD/vendor/wasm
mkdir -p "$work"
if [ ! -f "$work/lib/libpdfium.a" ]; then
  # the build that LiteParse uses
  curl -fsSL --retry 5 "https://github.com/run-llama/pdfium-binaries/releases/download/chromium%2F8193/pdfium-wasi-wasm.tgz" -o "$work/pdfium.tgz"
  got=$(python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$work/pdfium.tgz")
  [ "$got" = 5d9d26b5aec930f8ed22a5275f3b426f8a04faab1a108f890ba5994b24e99e49 ] || { echo "PDFium checksum mismatch" >&2; exit 1; }
  tar -xzf "$work/pdfium.tgz" -C "$work"
  rm "$work/pdfium.tgz"
fi

python3 wasm/gen_shim.py src/pdf/pdfium.blood > "$work/shim.c"
for name in shim libc_stubs save_copy no_font_subsets; do
  source=wasm/$name.c
  [ -f "$source" ] || source=$work/$name.c
  clang --target=wasm32 -O2 -Wall -Werror -c "$source" -o "$work/$name.o"
done
mkdir -p "$work/own"
cp "$work/lib/libc.a" "$work/own/libc.a"
llvm-ar d "$work/own/libc.a" dlmalloc.o
wasm-ld -r --fatal-warnings -o "$work/all.o" "$work/shim.o" "$work/libc_stubs.o" "$work/save_copy.o" "$work/no_font_subsets.o" -L"$work/own" -L"$work/lib" \
  -lpdfium -lc++ -lc++abi -lc -lwasi-emulated-mman -lwasi-emulated-signal -lsetjmp
python3 wasm/hide_symbols.py "$work/all.o" 'blood$' "$work/pdfium.o"

# The stack is 4 MB in place of 1, as PDFium and the layout call themselves for nested objects.
# Blood links again only when the linker changed, so the linker's text has to change with the object.
hash=$(python3 -c 'import hashlib, sys; print(hashlib.sha256(b"".join(open(p, "rb").read() for p in sys.argv[1:])).hexdigest())' "$work/pdfium.o" wasm/imports.txt)
cat > "$work/ld.sh" <<EOF
#!/bin/sh
# $hash
exec wasm-ld --fatal-warnings "\$@" -z stack-size=4194304 "$work/pdfium.o" --allow-undefined-file="$PWD/wasm/imports.txt"
EOF
chmod +x "$work/ld.sh"
BLOOD_WASM_LD="$work/ld.sh" blood build bloodparse.wasm_request --target wasm32-unknown-unknown --emit cdylib -o packages/wasm/bloodparse.wasm
# those of what is linked into the module: PDFium with its libraries, the C and C++ libraries, and Blood's runtime
rm -rf packages/wasm/licenses
cp -r "$work/licenses" packages/wasm/licenses
cp wasm/licenses/* packages/wasm/licenses/
blood=$HOME/.blood/toolchains/v$(blood --version | awk '{print $2}')
cp "$blood/LICENSE" packages/wasm/licenses/blood.txt
cp "$blood/THIRD-PARTY-NOTICES.md" "$blood/UNICODE-LICENSE.txt" packages/wasm/licenses/
cp LICENSE NOTICE DIFFERENCES.md packages/wasm/
ls -l packages/wasm/bloodparse.wasm
