#!/bin/sh
# Installs the program bloodparse from the newest release on GitHub, or an update of it, for one user and without root:
#   curl -fsSL https://github.com/doug-andrade/bloodparse/releases/latest/download/install.sh | sh
# It goes to ~/.bloodparse, with a link in ~/.local/bin. To remove it, delete both.
# BLOODPARSE_VERSION=0.1.0 picks a version, BLOODPARSE_DIR and BLOODPARSE_BIN other folders. BLOODPARSE_DOWNLOADS is the
# address of a folder with the files of a release, to try them before they are out (file:///... works too).
set -eu

fail() { echo "bloodparse wasn't installed: $1" >&2; exit 1; }

# $1 as a full path, without a slash at its end
full() {
  path=$1
  while [ "${path%/}" != "$path" ]; do path=${path%/}; done
  case $path in "") fail "$1 can't be its folder" ;; /*) echo "$path" ;; *) echo "$PWD/$path" ;; esac
}

# removes the download, and puts the old installation back if the new one didn't get to its place
clean_up() {
  if [ -e "$new/old" ] && [ ! -e "$dir" ]; then
    mv "$new/old" "$dir" || { echo "The installation from before is in $new/old" >&2; return; }
  fi
  rm -rf "$new"
}

main() {
  dir=$(full "${BLOODPARSE_DIR:-$HOME/.bloodparse}")
  bin=$(full "${BLOODPARSE_BIN:-$HOME/.local/bin}")
  releases=https://github.com/doug-andrade/bloodparse/releases
  if [ -n "${BLOODPARSE_DOWNLOADS:-}" ]; then from=$BLOODPARSE_DOWNLOADS
  elif [ -n "${BLOODPARSE_VERSION:-}" ]; then from=$releases/download/v${BLOODPARSE_VERSION#v}
  else from=$releases/latest/download; fi

  case "$(uname -sm)" in
    "Linux x86_64")
      system=linux-x64
      glibc=$(getconf GNU_LIBC_VERSION 2>/dev/null) || fail "it needs a Linux with glibc, and this one, such as Alpine, has another C library"
      minor=${glibc#glibc 2.}
      [ "${minor%%.*}" -ge 28 ] || fail "it needs glibc 2.28 or later, and this system has $glibc"
      [ ! -r /proc/cpuinfo ] || grep -qw avx2 /proc/cpuinfo || fail "it needs a processor with AVX2"
      ;;
    "Darwin arm64")
      system=darwin-arm64
      macos=$(sw_vers -productVersion)
      [ "${macos%%.*}" -ge 15 ] || fail "it needs macOS 15 or later, and this is $macos"
      ;;
    "Darwin x86_64") fail "it needs a Mac with Apple Silicon. If this is one, start the terminal without Rosetta" ;;
    *) fail "there is no program for $(uname -sm), only for Linux on x86-64 and macOS on Apple Silicon" ;;
  esac
  for tool in curl tar gzip; do command -v $tool >/dev/null || fail "it needs $tool"; done
  # an older one of this script is replaced, but nothing else
  if [ -e "$dir" ] && [ ! -e "$dir/licenses/blood.txt" ]; then fail "$dir is there and has something else in it"; fi
  if [ -e "$bin/bloodparse" ] || [ -L "$bin/bloodparse" ]; then
    [ "$(readlink "$bin/bloodparse")" = "$dir/bloodparse" ] ||
      fail "$bin/bloodparse is there and isn't from this script. If pipx or uv put it there, update it with them, or remove it first"
  fi

  mkdir -p "$(dirname "$dir")" "$bin"
  new=$(mktemp -d "$dir.new.XXXXXX")
  trap clean_up EXIT
  trap 'exit 1' HUP INT TERM
  file=bloodparse-$system.tar.gz
  echo "Downloading $file"
  for name in "$file" SHA256SUMS; do
    curl -fsSL --retry 3 "$from/$name" -o "$new/$name" || fail "$from/$name couldn't be downloaded"
  done
  grep " [ *]\{0,1\}$file\$" "$new/SHA256SUMS" >"$new/sum" || fail "SHA256SUMS doesn't name $file"
  if command -v sha256sum >/dev/null; then sum="sha256sum"; else sum="shasum -a 256"; fi
  (cd "$new" && $sum -c sum >/dev/null 2>&1) || fail "$file isn't the file that was released"
  tar -xzf "$new/$file" -C "$new"
  version=$("$new/bloodparse/bloodparse" --version) || fail "the program doesn't start on this system"

  # the old one goes last: until the new one is there, clean_up can put it back
  if [ -e "$dir" ]; then mv "$dir" "$new/old"; fi
  mv "$new/bloodparse" "$dir" || fail "$dir couldn't be written"
  ln -sf "$dir/bloodparse" "$bin/bloodparse"
  echo "Installed $version in $dir, with a link in $bin"
  case ":$PATH:" in
    *":$bin:"*) echo "Try: bloodparse parse document.pdf" ;;
    *) echo "Your shell doesn't look for programs in $bin yet. Add this to its settings, such as ~/.zshrc or ~/.bashrc:"
       echo "  export PATH=\"$bin:\$PATH\"" ;;
  esac
}

main # at the end, so that a download that was cut short does nothing
