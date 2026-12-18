#!/bin/sh
i=0
while [ "$i" -lt 30 ]; do
    if [ -S /tmp/.X11-unix/X0 ] && DISPLAY=:0 xset q >/dev/null 2>&1; then
        break
    fi
    i=$((i + 1))
    sleep 1
done
if [ ! -S /tmp/.X11-unix/X0 ]; then
    echo "Xorg display :0 is not ready" >&2
    exit 1
fi
python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:1111/healthz', timeout=2)" >/dev/null 2>&1 || exit 1
exit 0