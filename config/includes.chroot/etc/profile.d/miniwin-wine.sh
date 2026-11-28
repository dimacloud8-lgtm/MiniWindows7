# Wine: менше логування, esync/fsync, 64-бітний префікс за замовчуванням на amd64
export WINEDEBUG=-all
export WINEESYNC=1
export WINEFSYNC=1
export STAGING_SHARED_MEMORY=1
if [ -r /etc/miniwin-arch ] && [ "$(cat /etc/miniwin-arch)" = "i386" ]; then
    export WINEARCH=win32
fi
export WINEPREFIX="${WINEPREFIX:-$HOME/.wine}"
