#!/usr/bin/env bash
# Start one disposable native guest. stdout/stdin belong to QMP, not a shell.
# Usage: run_guest.sh BOOT_DIRECTORY NEW_STATE_DIRECTORY [QEMU [OVMF_CODE [OVMF_VARS]]]
# Environment alternatives: REI_QEMU, REI_OVMF_CODE, REI_OVMF_VARS.
set -euo pipefail

if (( $# < 2 || $# > 5 )); then
    printf '%s\n' 'Usage: run_guest.sh BOOT_DIRECTORY NEW_STATE_DIRECTORY [QEMU [OVMF_CODE [OVMF_VARS]]]' >&2
    exit 2
fi
if [[ -e "$2" || -L "$2" ]]; then
    printf 'State directory must not already exist: %s\n' "$2" >&2
    exit 2
fi
rei_boot=$(realpath -- "$1")
rei_state=$(realpath -m -- "$2")
rei_qemu=${3:-${REI_QEMU:-qemu-system-x86_64}}
rei_code=${4:-${REI_OVMF_CODE:-}}
rei_vars=${5:-${REI_OVMF_VARS:-}}

if [[ -z "$rei_code" || -z "$rei_vars" ]]; then
    printf '%s\n' 'Supply matching unsigned OVMF CODE and VARS template paths as arguments or REI_OVMF_CODE/REI_OVMF_VARS.' >&2
    exit 2
fi
rei_code=$(realpath -- "$rei_code")
rei_vars=$(realpath -- "$rei_vars")
rei_qemu=$(command -v -- "$rei_qemu")
rei_qemu=$(realpath -- "$rei_qemu")
for rei_file in "$rei_code" "$rei_vars" "$rei_boot/EFI/BOOT/BOOTX64.EFI" "$rei_boot/EFI/BOOT/grub.cfg" "$rei_boot/PCPOS/KERNEL.ELF" "$rei_boot/PCPOS/REI.ELF"; do
    if [[ ! -f "$rei_file" || ! -r "$rei_file" ]]; then
        printf 'Missing readable input: %s\n' "$rei_file" >&2
        exit 2
    fi
done
case "$rei_boot$rei_state" in
    *','*|*$'\n'*) printf '%s\n' 'Boot and state paths must not contain commas or newlines (QEMU option syntax).' >&2; exit 2 ;;
esac
if [[ -e "$rei_state" || -L "$rei_state" ]]; then
    printf 'State directory must not already exist: %s\n' "$rei_state" >&2
    exit 2
fi
if [[ "$rei_state/" == "$rei_boot/"* ]]; then
    printf '%s\n' 'State directory must be outside the read-only boot directory.' >&2
    exit 2
fi

# No shared firmware variables or logs are reused. Existing paths fail closed.
mkdir -- "$rei_state"
cp -- "$rei_code" "$rei_state/code.fd"
cp -- "$rei_vars" "$rei_state/vars.fd"
cd -- "$rei_state"
sha256sum code.fd vars.fd > initial-firmware.sha256
rei_args=(
    "$rei_qemu" -name Rei-PCP-OS -machine q35 -accel tcg -cpu max -m 1024
    -drive if=pflash,unit=0,format=raw,readonly=on,file=code.fd
    -drive if=pflash,unit=1,format=raw,file=vars.fd
    -drive "if=virtio,file=fat:$rei_boot,format=raw,readonly=on"
    -boot order=c -nic none -no-reboot -vga std -display none -monitor none
    -serial file:serial.log -qmp stdio -pidfile qemu.pid
)
printf '%q ' "${rei_args[@]}" > command.sh
printf '\n' >> command.sh
printf 'Starting Rei guest; state: %s; QMP on stdin/stdout. Keep boot files unchanged while running.\n' "$rei_state" >&2
exec "${rei_args[@]}"
