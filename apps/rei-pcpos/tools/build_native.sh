#!/bin/sh
set -eu
rei_root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$rei_root"
if [ -n "${REI_RUST_TOOLCHAIN:-}" ]; then
  PATH="$REI_RUST_TOOLCHAIN/bin:$PATH"
  export PATH
fi
cargo build --offline --locked --release -p rei-pcpos --target x86_64-unknown-none
mkdir -p build
cp target/x86_64-unknown-none/release/rei-pcpos build/REI.ELF
printf '%s\n' "$rei_root/build/REI.ELF"
