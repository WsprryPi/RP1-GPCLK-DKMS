#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu

# Prepare a fresh host-side fixture or check its read-only container mount.
prepare=false
if [ "$1" = --prepare ]; then
    [ "$#" -eq 3 ] || exit 2
    prepare=true
    shift
fi
case "$1" in
    pi5) model='Raspberry Pi 5 Model B Rev 1.0'; board=5-model-b; soc=bcm2712 ;;
    cm5) model='Raspberry Pi Compute Module 5 Rev 1.0'; board=5-compute-module; soc=bcm2712 ;;
    aplus) model='Raspberry Pi Model A Plus Rev 1.1'; board=model-b-plus; soc=bcm2835 ;;
    pi4) model='Raspberry Pi 4 Model B Rev 1.5'; board=4-model-b; soc=bcm2711 ;;
    *) exit 2 ;;
esac
shift

board_model() { printf '%s\0' "$model"; }
board_compatible() { printf 'raspberrypi,%s\0brcm,%s\0' "$board" "$soc"; }

if [ "$prepare" = true ]; then
    case "$1" in /*) ;; *) exit 2 ;; esac
    umask 022
    mkdir "$1"
    tree=$1/devicetree/base
    mkdir -p "$tree"
    board_model > "$tree/model"
    board_compatible > "$tree/compatible"
    chmod 0444 "$tree/model" "$tree/compatible"
    exit 0
fi

# Docker's default security profile can deny writes under /sys/firmware
# even on tmpfs. Never write there or accept the host's sysfs.
[ -f /.dockerenv ]
[ "$(stat -f -c %T /sys)" = tmpfs ]
awk '$5 == "/rp1-board" && $6 ~ /^ro(,|$)/ { found=1 } END { exit !found }' /proc/self/mountinfo
[ ! -e /sys/firmware ]
[ ! -L /sys/firmware ]
for path in devicetree devicetree/base devicetree/base/model devicetree/base/compatible; do
    [ ! -L "/rp1-board/$path" ]
done
[ -f /rp1-board/devicetree/base/model ]
[ -f /rp1-board/devicetree/base/compatible ]
ln -sT /rp1-board /sys/firmware
tree=/sys/firmware/devicetree/base
board_model | cmp - "$tree/model"
board_compatible | cmp - "$tree/compatible"
exec "$@"
