#!/usr/bin/env bash
set -euo pipefail

# Test mode (T1): BMK_INSTALL_ROOT names a temporary root directory marked
# with a .bmk-test-root file; every target path gets it as a prefix, and
# the steps that touch the real system (sudo, pacman, the download, the
# icon and desktop databases) are skipped. Without the variable the steps
# and the paths are the real ones. An invalid root stops the script before
# anything is written or removed.
ROOT=""
if [[ -n "${BMK_INSTALL_ROOT:-}" ]]; then
    candidate="${BMK_INSTALL_ROOT%/}"
    if [[ "$candidate" != /* || -z "$candidate" || -L "$candidate" || ! -d "$candidate" ]] \
        || [[ "$(realpath -e -- "$candidate")" != "$candidate" ]] \
        || [[ -L "$candidate/.bmk-test-root" || ! -f "$candidate/.bmk-test-root" ]]; then
        echo "Érvénytelen BMK_INSTALL_ROOT: abszolút, létező, szimbolikus link nélküli könyvtár kell, benne .bmk-test-root jelzőfájllal. Semmit nem írtam és nem töröltem." >&2
        exit 2
    fi
    ROOT="$candidate"
fi

# The installed application directory; new files are prepared in APP_DIR
# (a staging directory next to it) and then renamed into place, so an
# upgrade replaces the whole set at once and leaves no obsolete module.
APP_FINAL_DIR="$ROOT/usr/lib/bootmediakit"
APP_DIR="$APP_FINAL_DIR.new"
APP_OLD_DIR="$APP_FINAL_DIR.old"
BIN_PATH="$ROOT/usr/bin/bootmediakit"
DESKTOP_PATH="$ROOT/usr/share/applications/bootmediakit.desktop"
ICON_PATH="$ROOT/usr/share/icons/hicolor/scalable/apps/bootmediakit.svg"
LIBEXEC_DIR="$ROOT/usr/libexec/bootmediakit"
WRAPPER_PATH="$LIBEXEC_DIR/bootmediakit-worker"
POLICY_PATH="$ROOT/usr/share/polkit-1/actions/org.bootmediakit.policy"

if [[ -z "$ROOT" && ${EUID:-$(id -u)} -ne 0 ]]; then
    exec sudo bash "$0" "$@"
fi

if [[ -n "$ROOT" && ${EUID:-$(id -u)} -ne 0 ]]; then
    # Test mode without root: owners cannot be set; the modes still are.
    install() {
        local args=()
        while (($#)); do
            case "$1" in
                -o | -g) shift 2 ;;
                *) args+=("$1"); shift ;;
            esac
        done
        command install "${args[@]}"
    }
    chown() { :; }
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if [[ -z "$ROOT" ]]; then
if ! command -v pacman >/dev/null 2>&1; then
    echo "Ez a telepítő Arch-alapú Linux rendszerekhez készült." >&2
    exit 1
fi

printf '\nA BootMediaKit működéséhez szükséges csomagok telepítése…\n'
pacman -S --needed pyside6 util-linux parted ntfs-3g ntfsprogs dosfstools polkit 7zip grub
# Keep the packages even when another package that pulled them in is
# removed: --needed skips installed packages without changing their install
# reason, so they could become orphans (docs/LESSONS.md, woeusb).
pacman -D -q --asexplicit pyside6 util-linux parted ntfs-3g ntfsprogs dosfstools polkit 7zip grub
printf '\nA grub csomagból a BootMediaKit csak a grub-install eszközt és az i386-pc modulokat használja,\n'
printf 'kizárólag a kiválasztott pendrive-ra (Windows Legacy BIOS mód). A gép saját rendszerbetöltőjét\n'
printf 'a csomag telepítése nem módosítja. Ha a pacman a grub-install / grub-mkconfig futtatását javasolja,\n'
printf 'az a gép saját rendszerbetöltőjére vonatkozik; a BootMediaKit-hez nem kell lefuttatni.\n'
printf 'A fenti csomagok kifejezetten telepítettként maradnak meg (pacman -D --asexplicit), így egy másik\n'
printf 'csomag eltávolítása után sem válnak árvává. Az eltávolító ezt nem vonja vissza.\n'
fi

UEFI_DIR="$ROOT/usr/share/bootmediakit/uefi"
install -d -m 0755 "$UEFI_DIR"
if [[ -z "$ROOT" ]]; then
printf '\nA hivatalos, verzióhoz rögzített UEFI:NTFS indítókép letöltése és ellenőrzése…\n'
# -B: no root-owned __pycache__ in the source directory.
/usr/bin/python3 -B "$SCRIPT_DIR/fetch_uefi_ntfs.py" "$UEFI_DIR/uefi-ntfs.img"
fi

# Leftovers of an interrupted run.
rm -rf -- "$APP_DIR" "$APP_OLD_DIR"
install -d -o root -g root -m 0755 "$APP_DIR" "$LIBEXEC_DIR"
install -d -o root -g root -m 0755 "$(dirname "$ICON_PATH")" "$(dirname "$DESKTOP_PATH")" "$(dirname "$POLICY_PATH")"
install -m 0755 "$SCRIPT_DIR/app.py" "$APP_DIR/app.py"
install -m 0755 "$SCRIPT_DIR/worker.py" "$APP_DIR/worker.py"
install -m 0644 "$SCRIPT_DIR/iso_utils.py" "$APP_DIR/iso_utils.py"
install -m 0644 "$SCRIPT_DIR/ui_helpers.py" "$APP_DIR/ui_helpers.py"
install -m 0644 "$SCRIPT_DIR/theme.py" "$APP_DIR/theme.py"
install -m 0644 "$SCRIPT_DIR/diagnostics.py" "$APP_DIR/diagnostics.py"
install -m 0644 "$SCRIPT_DIR/version.py" "$APP_DIR/version.py"
install -d -o root -g root -m 0755 "$APP_DIR/bmk_gui"
install -m 0644 "$SCRIPT_DIR/bmk_gui/__init__.py" "$APP_DIR/bmk_gui/__init__.py"
install -m 0644 "$SCRIPT_DIR/bmk_gui/devices.py" "$APP_DIR/bmk_gui/devices.py"
install -m 0644 "$SCRIPT_DIR/bmk_gui/dialogs.py" "$APP_DIR/bmk_gui/dialogs.py"
install -m 0644 "$SCRIPT_DIR/bmk_gui/widgets.py" "$APP_DIR/bmk_gui/widgets.py"
install -m 0644 "$SCRIPT_DIR/bmk_gui/texts.py" "$APP_DIR/bmk_gui/texts.py"
install -m 0644 "$SCRIPT_DIR/bmk_gui/device_controller.py" "$APP_DIR/bmk_gui/device_controller.py"
install -m 0644 "$SCRIPT_DIR/bmk_gui/operation_controller.py" "$APP_DIR/bmk_gui/operation_controller.py"
install -m 0644 "$SCRIPT_DIR/bootmediakit.svg" "$APP_DIR/bootmediakit.svg"
chown -R root:root "$APP_DIR"
chmod -R go-w "$APP_DIR"
# Swap the prepared directory in: the old set moves aside, the new one takes
# its place, then the old one goes. Between the two renames the directory
# is briefly missing, and the wrapper then fails instead of running a
# mixed set (fail-closed).
if [[ -e "$APP_FINAL_DIR" || -L "$APP_FINAL_DIR" ]]; then
    mv -T -- "$APP_FINAL_DIR" "$APP_OLD_DIR"
fi
mv -T -- "$APP_DIR" "$APP_FINAL_DIR"
rm -rf -- "$APP_OLD_DIR"
install -m 0644 "$SCRIPT_DIR/bootmediakit.svg" "$ICON_PATH"
install -m 0644 "$SCRIPT_DIR/bootmediakit.desktop" "$DESKTOP_PATH"
install -o root -g root -m 0755 "$SCRIPT_DIR/bootmediakit-worker" "$WRAPPER_PATH"
install -o root -g root -m 0644 "$SCRIPT_DIR/org.bootmediakit.policy" "$POLICY_PATH"
chown root:root "$WRAPPER_PATH" "$POLICY_PATH"
chmod 0755 "$WRAPPER_PATH"
chmod 0644 "$POLICY_PATH"

if [[ -n "$ROOT" ]]; then
    install -d -m 0755 "$(dirname "$BIN_PATH")"
fi
cat > "$BIN_PATH" <<'WRAPPER'
#!/usr/bin/env sh
exec /usr/bin/python3 /usr/lib/bootmediakit/app.py "$@"
WRAPPER
chmod 0755 "$BIN_PATH"

if [[ -z "$ROOT" ]]; then
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
fi

printf '\nA BootMediaKit telepítése kész.\n'
printf 'Indítás: bootmediakit\n'
printf 'A program az alkalmazásmenüben is megjelenik.\n\n'
printf 'A lemezírás a saját org.bootmediakit.write Polkit-akción és root tulajdonú worker-wrapperen át fut.\n'
printf 'Ehhez a polkit szolgáltatás és a grafikus munkamenetben futó polkit hitelesítési ügynök kell\n'
printf '(ez jeleníti meg a jelszókérő ablakot). A legtöbb asztali környezet elindít ilyet; minimális\n'
printf 'ablakkezelőnél vagy távoli munkamenetben a disztribúció ügynökét neked kell elindítanod.\n'
