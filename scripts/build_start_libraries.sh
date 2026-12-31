#!/usr/bin/env bash
# Makes the libraries in vendor/start/lib, for Linux. Programs built here are linked with them in place of the usual ones, so
# that they start about a millisecond faster, which is a third of the time that a small Office file takes:
# - libpdfium.a and libm.a load libpdfium.so and libm.so.6 when one of their functions is first called (start/late_library.S, or
#   late_library_arm64.S)
# - libtesseract.a and libstdc++.a prepare themselves when Tesseract is first used (start/tesseract_start.c)
# - libstdc++.a and libgcc_s.a are in the program, and not files that the system loads
# Needs GCC's libraries and binutils, which a C++ compiler brings.
set -euo pipefail
cd "$(dirname "$0")/.."
cpp=$(g++ -print-file-name=libstdc++.a) # only its name if there is none
unwind=$(gcc -print-file-name=libgcc_eh.a)
for library in "$cpp" "$unwind"; do
  [ -f "$library" ] || { rm -rf vendor/start; echo "there is no $library to link with (on Fedora, install libstdc++-static)" >&2; exit 1; }
done
key=$(cat scripts/build_start_libraries.sh scripts/start/* vendor/tesseract/lib/libtesseract.a vendor/lib/libpdfium.so \
  "$cpp" "$unwind" "$(gcc -print-file-name=libm.so.6)" "$(gcc -print-file-name=libc.so.6)" | cksum)
[ "$(cat vendor/start/done 2>/dev/null)" = "$key" ] && exit 0
rm -rf vendor/start
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
to=$work/made/lib # moved to vendor/start when all of it is there
mkdir -p "$to"
cflags="-O2 -fPIC -Wall -Wextra -Werror"

case "$(uname -m)" in aarch64) jumps=late_library_arm64.S ;; *) jumps=late_library.S ;; esac
cp "scripts/start/$jumps" "$work/jumps.S"
nm -D --defined-only vendor/lib/libpdfium.so | awk '$2 == "T" && $3 ~ /^(FPDF|FORM_)/ { print "LATER 0, " $3 }' >>"$work/jumps.S"
# functions that the C library has too, such as frexp, are taken from there
libc() { nm -D --defined-only "$(gcc -print-file-name="$1")" | awk '$2 ~ /^[TWi]$/ && sub(/@@.*/, "", $3) { print $3 }' | LC_ALL=C sort -u; }
LC_ALL=C comm -23 <(libc libm.so.6) <(libc libc.so.6) | sed 's/^/LATER 1, /' >>"$work/jumps.S"
grep -q '^LATER 1, sin$' "$work/jumps.S" || { echo "libm.so.6 has no sin" >&2; exit 1; }
gcc -c "$work/jumps.S" -o "$work/jumps.o"
gcc $cflags -c scripts/start/late_library.c -o "$work/find.o"
for library in libpdfium.a libm.a; do ar rcs "$to/$library" "$work/jumps.o" "$work/find.o"; done

# Takes the function that each object of the library $1 has run before `main` out of that list, and names it in the header.
count=0
later() {
  local dir="$work/$(basename "$1")" object section sections
  mkdir "$dir"
  (cd "$dir" && ar x "$1")
  [ "$(ls "$dir" | wc -l)" = "$(ar t "$1" | wc -l)" ] || { echo "$1 has two objects of one name" >&2; exit 1; }
  # one that has to come first has a number in the name of its section
  for object in $(cd "$dir" && for o in *.o; do
      sections=$(readelf -SW "$o" | sed -n 's/.* \(\.init_array[.0-9]*\) *INIT_ARRAY *[0-9a-f]* [0-9a-f]* \([0-9a-f]*\) .*/\1:\2/p')
      [ -z "$sections" ] || echo $sections $o | tr ' ' ':'
    done | LC_ALL=C sort); do
    IFS=: read -r section size name <<<"$object"
    [ "$size" = 000008 ] && [ "${name%.o}" != "$name" ] || { echo "$1: $object runs more than one function before main" >&2; exit 1; }
    # without flags: with them, binutils 2.38 (Ubuntu 22.04) and older drop the section's relocation, which leaves a call to 0
    objcopy --rename-section "$section=bloodparse_start" "$dir/$name"
    objcopy --add-symbol "bloodparse_start_$count=bloodparse_start:0,global,object" "$dir/$name"
    echo "START($count)" >>"$work/tesseract_starts.h"
    count=$((count + 1))
  done
}
later "$cpp"
later "$PWD/vendor/tesseract/lib/libtesseract.a"
objcopy --redefine-sym TessBaseAPICreate=bloodparse_tess_create "$work/libtesseract.a/capi.cpp.o"
gcc $cflags -I"$work" -c scripts/start/tesseract_start.c -o "$work/libtesseract.a/start.o"
for library in libstdc++.a libtesseract.a; do ar rcs "$to/$library" "$work/$library"/*.o; done
cp "$unwind" "$to/libgcc_s.a"
echo "$key" >"$work/made/done"
mv "$work/made" vendor/start
