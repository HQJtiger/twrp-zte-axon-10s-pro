#!/bin/bash
set -o pipefail
cd /home/user/twrp-p865a02/src
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
export LC_ALL=C
export GOMEMLIMIT=5600MiB
export GOGC=100
export OUT_DIR="${OUT_DIR:-/tmp/user/twrp-out}"
export TMPDIR="${TMPDIR:-/tmp/user/tmp}"
mkdir -p "$OUT_DIR" "$TMPDIR"
source build/envsetup.sh
lunch twrp_p865a02-eng
m -j12 recoveryimage "$@"
