#!/usr/bin/env bash
set -euo pipefail

# Test mode (T1): the same BMK_INSTALL_ROOT rules as install.sh; an invalid
# root stops the script before anything is removed.
ROOT=""
if [[ -n "${BMK_INSTALL_ROOT:-}" ]]; then
    candidate="${BMK_INSTALL_ROOT%/}"
    if [[ "$candidate" != /* || -z "$candidate" || -L "$candidate" || ! -d "$candidate" ]] \
        || [[ "$(realpath -e -- "$candidate")" != "$candidate" ]] \
        || [[ -L "$candidate/.bmk-test-root" || ! -f "$candidate/.bmk-test-root" ]]; then
        echo "Érvénytelen BMK_INSTALL_ROOT: abszolút, létező, szimbolikus link nélküli könyvtár kell, benne .bmk-test-root jelzőfájllal. Semmit nem töröltem." >&2
        exit 2
    fi
    ROOT="$candidate"
fi

if [[ -z "$ROOT" && ${EUID:-$(id -u)} -ne 0 ]]; then
    exec sudo bash "$0" "$@"
fi
rm -rf "$ROOT/usr/lib/bootmediakit"
rm -rf "$ROOT/usr/lib/bootmediakit.new" "$ROOT/usr/lib/bootmediakit.old"
rm -rf "$ROOT/usr/share/bootmediakit"
rm -f "$ROOT/usr/bin/bootmediakit"
rm -f "$ROOT/usr/libexec/bootmediakit/bootmediakit-worker"
rmdir "$ROOT/usr/libexec/bootmediakit" 2>/dev/null || true
rm -f "$ROOT/usr/share/polkit-1/actions/org.bootmediakit.policy"
rm -f "$ROOT/usr/share/applications/bootmediakit.desktop"
rm -f "$ROOT/usr/share/icons/hicolor/scalable/apps/bootmediakit.svg"
if [[ -z "$ROOT" ]]; then
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
fi
echo "A BootMediaKit eltávolítva. A telepítéskor használt csomagok érintetlenek maradtak (kifejezetten telepítettként)."
echo "A felhasználói beállítások (~/.config/BootMediaKit) megmaradtak."
