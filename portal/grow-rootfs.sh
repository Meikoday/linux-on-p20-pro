#!/bin/sh
DEV=/dev/sdd64
if [ ! -b "$DEV" ]; then
    echo "grow-rootfs: $DEV not found" >&2
    exit 0
fi
echo "grow-rootfs: before: $(df -h / | awk 'NR==2 {print $2 " total, " $3 " used, " $4 " avail"}')"
/usr/sbin/resize2fs -p "$DEV"
rc=$?
echo "grow-rootfs: resize2fs rc=$rc"
echo "grow-rootfs: after: $(df -h / | awk 'NR==2 {print $2 " total, " $3 " used, " $4 " avail"}')"
exit $rc