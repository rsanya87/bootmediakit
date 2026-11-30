English | [Magyar](README.hu.md)

# BootMediaKit

BootMediaKit is an open-source Linux desktop application for creating bootable USB media from ISO and raw disk-image files. The interface is built with Python and PySide6. Disk-writing operations are delegated to a dedicated root-owned worker wrapper through a BootMediaKit-specific Polkit action. The GUI itself remains unprivileged.

**Version:** `0.5.0` (stable release, 2026-11-28)  
**Current platform target:** Arch Linux family (initial development and testing on CachyOS)  
**Application license:** GNU GPL-3.0-only  
Copyright (C) 2026 rsanya87

> 0.5.0 checks the Windows 7 and Windows 8.1 installers on their own and promises only what was measured (see [Tested Windows versions](#tested-windows-versions)): Windows 7 SP1 in Legacy BIOS mode only, Windows 8.1 with Update x64 in Legacy BIOS and UEFI mode, Windows 8.1 x86 in Legacy BIOS mode only. The interface reads the ISO before the password prompt and does not offer the UEFI mode for Windows 7, 32-bit Windows or an ISO without `efi/boot/bootx64.efi`; a split install image (`install.swm`) is recognised. The three write modes (Linux DD/RAW, Windows UEFI, Windows Legacy BIOS) are unchanged, as the writer fingerprint tests show. The automated GitHub Actions checks passed (418 unit, packaging and offscreen GUI tests; 10 loop-device integration tests as root, including QEMU/SeaBIOS boots of Legacy media), and the unit tests passed on the maintainer's CachyOS system. Physically checked for 0.5.0 on the main computer: Linux Mint DD/RAW media (UEFI and Legacy BIOS), Windows UEFI (Windows 10/11) and Windows Legacy media, and the GUI at the 880×550 minimum; the Windows 7 and 8.1 results come from a virtual machine and two physical computers. These results describe the tested configurations, not universal compatibility. BootMediaKit is not a full Rufus feature replacement.

## Current capabilities

- Dedicated root-owned worker wrapper and Polkit action; the GUI itself never runs as root.
- Cooperative cancellation at safe write boundaries, without killing the privileged worker during I/O.
- Source/target physical-disk collision checks and a second target-identity validation immediately before destructive writes.
- Protection of system and active swap backing devices; refusal of targets containing LUKS, LVM, RAID or swap layers.
- Partition/filesystem/label details in the destructive confirmation, plus a second confirmation for large or non-removable USB devices.


- Responsive PySide6 interface that uses the system font and Qt's own high-DPI scaling: one column on tall screens, two columns with compact spacing on short ones. The minimum window size is 880×550 logical pixels (it fits at 1024×640 logical pixels, the size of a 1280×800 screen at 125 %, with the window frame and a panel under XFCE, and at 1280×720 with 125 % under KDE Plasma; not checked on a real laptop screen); at or above it the page has no scrollbar and only the log scrolls inside its box. Below it (for example with a very large system font) the page scrolls instead of hiding a control. This is checked by offscreen tests with two fonts. On real desktops it was checked on KDE Plasma (Wayland, CachyOS) and, in virtual machines, on GNOME (Wayland), XFCE, Cinnamon and MATE (X11) and LXQt (see [docs/history/0.4.0.md](docs/history/0.4.0.md) and [docs/TESTING.md](docs/TESTING.md)).
- Light/dark appearance that follows the system (dark when it cannot be determined), with a sun/moon quick switch at the top right; its menu restores the system mode.
- Live elapsed-time display for the actual USB creation operation.
- Original BootMediaKit application icon for the window, taskbar and application menu.
- Device details are readable in both light and dark mode (checked on KDE Plasma, GNOME, XFCE, Cinnamon, MATE and LXQt); the full partition list appears in a tooltip when the mouse pointer rests on the small `i` information icon.

- Write ISO, IMG, BIN, and RAW images directly to a selected USB drive.
- Optional full read-back verification for raw image writes.
- Detect common Windows installation ISOs to help prevent accidental raw writing.
- Prepare x64 UEFI Windows installation media using a GPT disk with:
  - a large NTFS Basic Data partition containing the original Windows ISO files;
  - a 1 MiB FAT `BMK_EFI` UEFI:NTFS helper partition at the end of the drive. Its GPT type is Microsoft Basic Data (not EFI System), with NoDriveLetter (GUID-specific bit 63); its GPT partition name and FAT volume label are both `BMK_EFI`.
- Prepare Windows installation media for **Legacy BIOS/CSM** boot, selected with the "Indítási mód" (boot mode) control: an MBR disk with one active NTFS partition holding the original Windows ISO files, and the GNU GRUB i386-pc boot loader, which starts the ISO's own Windows `bootmgr`. See [Windows Legacy BIOS/MBR workflow](#windows-legacy-biosmbr-workflow).
- Keep `install.esd`, `install.wim`, and all other Windows setup files unchanged. No ESD-to-WIM conversion or SWM splitting is needed in this mode; an already split image (`install.swm`, `install2.swm`, …) is recognised and copied unchanged.
- Verify the upstream UEFI:NTFS image before use and verify the written helper partition by reading it back.
- Preserve the source Windows ISO volume label on the large NTFS partition; reserve `BMK_EFI` for the small helper partition.
- Prefer the in-kernel NTFS3 driver for Windows ISO file copying, with ntfs-3g as a compatibility fallback.
- Use best-effort in-kernel `copy_file_range`, then `sendfile`, when full SHA-256 verification is disabled; fall back to streaming copies when the source/destination filesystems do not support either fast path.
- Throttle progress events and flush only the USB filesystem rather than calling a host-wide sync.
- Copy Windows files with batched disk flushing rather than forcing an fsync after every file.
- Optionally read back every copied Windows setup file and compare its SHA-256 hash. To keep Windows USB creation faster, this extra full read-back is off by default in Windows mode and can be enabled in the GUI.
- Show progress and operation logs in the GUI.
- Use polkit elevation only for the destructive disk-writing worker.

## Windows UEFI:NTFS workflow

The application follows the same general layout described by the UEFI:NTFS project and used by Rufus: a large NTFS data partition, then a small FAT helper partition at the very end of the USB device. On GPT, Rufus marks that helper partition as Microsoft Basic Data (not EFI System Partition) and sets the NoDriveLetter attribute (GUID-specific bit 63). This avoids a documented Windows Setup failure when a second ESP is present. UEFI first runs the FAT-side UEFI:NTFS loader; that loader loads its NTFS UEFI driver, locates the NTFS partition on the same device and starts the Windows x64 EFI bootloader there.

The pristine helper image is downloaded during installation from the official Rufus repository at a pinned commit and verified by exact size, Git blob SHA-1 and SHA-256. When preparing a USB, BootMediaKit copies that verified image to a temporary file and changes only its FAT volume label from the upstream `RUFUS_BOOT` to `BMK_EFI` using `fatlabel`; the signed EFI binaries are not modified. The temporary image is SHA-256 checked against a read-back of the written helper partition, and the partition label is read back as `BMK_EFI`.

The Windows files are copied without converting the install image. This avoids the FAT32 4 GiB file-size limit and avoids changing Microsoft's ESD/WIM payload. The kernel NTFS3 driver is preferred on CachyOS/Linux kernels that provide it; ntfs-3g remains a fallback for compatibility. When the extra SHA-256 pass is disabled, BootMediaKit attempts Linux `copy_file_range`, then `sendfile`, for kernel-assisted file copies; filesystems that do not support either cross-filesystem path transparently fall back to regular streaming copy. Progress output is throttled and only the USB filesystem is synced, not every filesystem on the host. A second SHA-256 read-back pass is optional because it reads the full USB payload again and can significantly increase time on low-end USB 2.0 sticks.

**Important:** a drive made in the Windows UEFI (GPT) mode starts only in UEFI mode; a computer that starts it in Legacy BIOS/CSM mode does not boot from it. The UEFI mode clears the BIOS boot code area of the drive's first sector, including what an earlier Legacy write left there. On the one computer measured (a Lenovo G565 in BIOS mode, 2026-11-29) the computer waited a few seconds without a message and then started from its internal disk; other firmware may behave differently (for example stop or restart). For a Legacy BIOS computer, use the Legacy BIOS (MBR) mode.

### Secure Boot

The upstream UEFI:NTFS helper image contains Secure Boot-signed x64 UEFI:NTFS components. This does **not** guarantee that every machine will boot it with Secure Boot enabled: firmware trust databases, Microsoft third-party UEFI CA settings, and revocation lists vary. A firmware may require third-party UEFI certificates to be enabled, or may reject a revoked signature. BootMediaKit does not disable Secure Boot or alter firmware settings.

Measured with the official Windows 11 26H2 x64 ISO in Windows UEFI mode with Secure Boot active: on an ASRock B550M Phantom Gaming 4 (UEFI P3.90, standard Secure Boot mode), with a BootMediaKit 0.6.0 development build, Windows Setup started from the drive and reached disk selection (2026-11-29); on a Gigabyte AX370-Gaming K5 (BIOS F54e, user mode), with the 0.6.0 release candidate build, the drive started and Windows Setup loaded (2026-11-30). On the same Gigabyte machine a full installation from a drive written with the release candidate build finished and the installed Windows starts in UEFI mode, but a firmware update had left the firmware in setup mode, so Secure Boot was not active during that installation (2026-11-30). Other firmware, other keys or a later revocation can behave differently; only these machines and dates are measured.

## Windows Legacy BIOS/MBR workflow

For computers without UEFI, or with UEFI in CSM (legacy) mode, choose the Windows mode and set **Indítási mód** to **Legacy BIOS (MBR)**. The selector is active only for a recognised Windows installation ISO; UEFI (GPT) stays the default. For a Windows 7 ISO, a 32-bit (x86) Windows ISO or an ISO without `efi/boot/bootx64.efi`, UEFI (GPT) cannot be selected: Legacy BIOS (MBR) is chosen automatically when the ISO is selected, and the mode description says why.

BootMediaKit then creates an MBR partition table with a single active NTFS partition (type `7`) from 1 MiB to the end of the drive, copies the original Windows ISO files to it, and runs `grub-install` from the `grub` package installed on your computer. The BIOS loads GRUB's boot code from the MBR, GRUB's core image from the gap before the partition, and its modules and `grub.cfg` from the `/grub` directory on the NTFS partition. `grub.cfg` starts the Windows Boot Manager with `ntldr /bootmgr`, and Windows Setup continues from there. The SHA-256 verification covers the ISO files only; `/grub` is added afterwards.

- **No bundled boot code.** BootMediaKit neither contains nor downloads boot code for this mode, and it does not copy Microsoft MBR/boot-sector code from any project. The boot code is written by your system's own `grub-install`.
- **The host stays untouched.** `grub-install` runs only with `--target=i386-pc`, with `--boot-directory` pointing at the USB drive's own NTFS mountpoint, and with the re-validated USB device as its last argument. BootMediaKit never runs an EFI `grub-install`, `grub-mkconfig` or `efibootmgr`, and it refuses the computer's root directory, `/boot`, `/efi` and anything below them as the boot directory; the boot directory must be the USB partition's own mountpoint.
- **Made for Legacy boot.** The drive is made for Legacy BIOS/CSM boot. It does **not** boot on UEFI firmware without an NTFS driver (for example QEMU's OVMF). The ISO's own `efi/boot/bootx64.efi` is copied too, however, so on a computer whose UEFI firmware reads NTFS it may also start in UEFI mode. Do not rely on that: for UEFI computers use the UEFI (GPT) boot mode where the ISO allows it; for Windows 7 and 32-bit Windows, which are Legacy only, enable CSM (Legacy) boot instead. The confirmation dialog repeats this.
- **Older computers.** The mode is meant for older machines. Newer Windows installers check hardware requirements and may refuse to install on an old computer; that is Windows Setup's decision, not a problem of the USB drive.
- Requirements and refusals: drives of 2 TiB or more are refused (MBR limit); 512-byte logical sectors are required, as in the UEFI mode; Windows XP/Server 2003-style ISOs (an `i386` directory without `bootmgr`) are not supported; an ISO that already has a `grub` entry in its root is refused rather than overwritten. Without `grub-install` and `/usr/lib/grub/i386-pc` the Legacy option is disabled in the GUI.
- Testing: automated tests write the media to a loop device with the production writer and boot it in QEMU/SeaBIOS up to a test `bootmgr`. Physical tests with real Windows ISOs and computers are tracked in [docs/progress.md](docs/progress.md) for the current version and in [docs/history/](docs/history/) for earlier ones.

### Current scope and limitations

- Windows target: **UEFI x64 (GPT)** or **Legacy BIOS/CSM (MBR)**, one mode per drive; a combined BIOS+UEFI Windows drive is not implemented. Linux ISOHybrid/DD images can boot in Legacy BIOS and UEFI when the source image supports those modes.
- Windows To Go, FreeDOS, Linux persistence and Windows 11 setup customization are not implemented.
- The current layout requires a 512-byte logical-sector USB device.
- The current installer targets Arch-based distributions only. Debian/Ubuntu and Fedora support are future work.
- Physical UEFI installation tests for Windows 10 and Windows 11 IoT Enterprise LTSC x64 completed successfully on the tested system(s). With Secure Boot active, the official Windows 11 26H2 x64 ISO reached Windows Setup on the two machines listed under [Secure Boot](#secure-boot); a full installation of it finished on one of them with Secure Boot not active (2026-11-29 and 2026-11-30).
- USB file verification checks file sizes and SHA-256 hashes after copying. It does not validate the Windows ISO publisher signature or the authenticity of the ISO itself.
- The automatic light/dark mode follows what Qt reports. Under GNOME, Qt may take it from the GTK theme name: with a dark GTK theme (for example `adw-gtk3-dark`) the automatic mode is dark even when GNOME Settings select the light appearance (measured on GNOME 51.1). The manual light or dark mode in the menu overrides it.

### Tested Windows versions

Windows support covers only the combinations below. They were measured by the maintainer with Hungarian-language installer images; other languages were not tested separately. "Disk selection" means that Windows Setup loaded and reached its disk-selection screen; on physical machines the installation was not continued from there.

- **Windows 7 SP1:** Legacy BIOS (MBR) mode only; the UEFI mode is not supported, and the program does not offer it for a Windows 7 ISO. Measured with the official x64 and x86 images (in a virtual machine the installation finished and the desktop started; on a physical machine Setup reached disk selection) and with a third-party integrated x64 image (on two physical machines Setup reached disk selection; in a virtual machine the file copy reached Setup's first restart). The official Windows 7 media contains no USB 3 driver, so on a USB 3 port Setup may not find the drive or may ask for a driver (seen on one machine even with the integrated image); use a USB 2 port. This is a known Windows 7 limitation, not a BootMediaKit fault.
- **Windows 8.1 with Update x64:** Legacy BIOS and UEFI mode. UEFI: in a virtual machine the installation finished and Windows started; on a physical machine Setup reached disk selection. Legacy: in a virtual machine and on a physical machine Setup reached disk selection; in the virtual machine the file copy reached Setup's first restart.
- **Windows 8.1 with Update x86:** Legacy BIOS mode only (Setup reached disk selection in a virtual machine and on a physical machine). 32-bit UEFI is not supported for any image.
- **Windows 8 (without 8.1):** not tried.
- **Secure Boot:** not tested with Windows 7 or Windows 8.1 media.

The detailed records are in [docs/history/0.5.0.md](docs/history/0.5.0.md) (in Hungarian) and the ISO list in [docs/TESTING.md](docs/TESTING.md).

## Install on Arch-based systems

The installer requires an internet connection to retrieve the pinned UEFI:NTFS helper image from the official Rufus repository and verify it.

```bash
chmod +x install.sh
./install.sh
```

Launch from the desktop menu or run:

```bash
bootmediakit
```

Arch dependencies:

- `pyside6` — graphical interface
- `util-linux` — `lsblk`, `blockdev`, `sfdisk`, `wipefs`, `mount`, and `umount`
- `parted` — `partprobe` to notify the kernel about the new partition table
- `ntfs-3g` — mounting NTFS volumes from Linux
- `ntfsprogs` — `mkfs.ntfs` formatter (Arch split package)
- `dosfstools` — `fatlabel` to set and verify the `BMK_EFI` FAT volume label
- `polkit` — narrowly scoped privilege elevation
- `7zip` — Windows ISO detection
- `grub` — `grub-install` and the i386-pc modules for the Windows Legacy BIOS mode. BootMediaKit uses only these, and runs `grub-install` exclusively on the selected USB drive. Installing the package does **not** change your computer's own boot loader. Its post-install message suggests running `grub-install` and `grub-mkconfig`; that refers to your computer's own boot loader and is not needed for BootMediaKit.

The full table of runtime, test and CI dependencies, with the program each package provides, is in [docs/TESTING.md](docs/TESTING.md#dependencies).

Writing needs the polkit service and a running polkit authentication agent in your graphical session; the agent shows the password dialog. Most desktop environments start one (on Arch for example `polkit-kde-agent`, `polkit-gnome`, `lxqt-policykit` or `mate-polkit`); with a minimal window manager or a remote session you may have to start your distribution's agent yourself. BootMediaKit brings no agent, starts none and never falls back to `sudo`. Without an agent the authentication fails (pkexec exit code 127) and BootMediaKit shows what to check; the target drive is not touched.

The installer marks the packages above as explicitly installed (`pacman -D --asexplicit`), also the ones that were already on your computer as a dependency of another package. Otherwise removing that other package could leave them as orphans (`pacman -S --needed` skips installed packages without changing their install reason). The uninstaller does not change this.

## Uninstall

```bash
./uninstall.sh
```

The script asks for the administrator password itself (`sudo`). If the file is not executable, for example in an older copy, run `bash uninstall.sh` instead. It removes what the installer put on the system: `/usr/lib/bootmediakit`, the worker wrapper under `/usr/libexec/bootmediakit`, the polkit action, the menu entry, the icon, the `bootmediakit` command and the UEFI:NTFS helper image under `/usr/share/bootmediakit`.

It keeps your settings (`~/.config/BootMediaKit`, for example the appearance choice) and the packages listed above, which stay explicitly installed. If you no longer need one of them, the decision is yours: for example, mark it as a dependency again, then list the packages that nothing needs any more:

```bash
sudo pacman -D --asdeps 7zip
pacman -Qdtq
```

Remove a package only after checking that nothing else on your computer uses it.

## Run the automated tests

```bash
python3 -m py_compile app.py worker.py iso_utils.py ui_helpers.py theme.py diagnostics.py fetch_uefi_ntfs.py version.py
bash -n install.sh uninstall.sh bootmediakit-worker
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v
```

The GUI tests (`tests/test_app.py`) need `PySide6`; CI additionally runs `shellcheck -S warning install.sh uninstall.sh bootmediakit-worker`.

The unit tests cover target safety, source/target collision detection, GPT partition layout, partition naming, sfdisk type declarations, ISO structure scanning, file-copy manifests, SHA-256 verification, cancellation and packaging. Optional loop-device integration tests run the real RAW, Windows UEFI and Windows Legacy BIOS writers against a disk image as root; with `BMK_QEMU=1` the Legacy BIOS media is also booted in QEMU/SeaBIOS:

```bash
sudo -E env BMK_INTEGRATION=1 QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests/integration -v
```

They are skipped without `BMK_INTEGRATION=1`, root and the required tools; see [docs/TESTING.md](docs/TESTING.md). Neither level replaces real USB, firmware or Windows Setup tests.

## Development direction

The immediate priority is to make the Arch/CachyOS implementation reliable before adding other distributions. Debian/Ubuntu packages are planned after the Arch-family workflow is validated; Fedora is not part of 1.0.0. See [ROADMAP.md](ROADMAP.md), [CHANGELOG.md](CHANGELOG.md), and [CONTRIBUTING.md](CONTRIBUTING.md). Rules every change must keep, lessons from earlier mistakes and the pre-release physical checklist are in [docs/INVARIANTS.md](docs/INVARIANTS.md), [docs/LESSONS.md](docs/LESSONS.md) and [docs/REGRESSION_CHECKLIST.md](docs/REGRESSION_CHECKLIST.md) (in Hungarian).

## Windows Setup with multiple internal drives

A Windows Setup log containing `GetMachineInfo: Couldn't find info for boot disk`, `CanBeSystemVolume`, or `The selected disk is not the computer's boot disk` can indicate that Windows PE has misidentified the boot/system disk when several internal HDDs or SSDs are connected. This is a Windows Setup disk-selection issue, not proof that the USB source is corrupt. Verify the disk numbers and capacities with `diskpart` / `list disk`; for diagnosis, temporarily disconnect non-target internal drives and leave only the intended Windows target disk connected. Do not run `clean` on a disk unless you intend to erase it. For UEFI Windows installation, the target disk must use GPT. See [Microsoft's UEFI/GPT partition guidance](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/configure-uefigpt-based-hard-drive-partitions?view=windows-11).

## Diagnostics for bug reports

The **Diagnosztika…** (Diagnostics) button next to the log opens a read-only window with a short report for a bug report: the program version and whether it runs from the installed copy, the kernel and distribution, the Python, PySide6 and Qt versions, the desktop and session type, the versions of `grub-install`, `sfdisk`, `wipefs`, `lsblk`, `mkfs.ntfs`, `ntfs-3g`, `7z` and, if installed, `qemu-system-x86_64` (from the programs themselves, with `LC_ALL=C`), whether the kernel's `ntfs3` driver is available, and the last operation (mode, result, the worker's message identifiers, the NTFS driver used, the drive's size, transport and logical sector size).

The report leaves out the image path and name, device and partition names, model, serial number, WWN, by-id names, volume labels, UUIDs, mount points, the user name, the host name and the home directory; the error message of the last operation is filtered, and a line that would still hold such a value is replaced by `<removed>`. BootMediaKit sends nothing and saves nothing: you read the report and copy it with **Másolás a vágólapra** (Copy to clipboard).

## Safety

Writing to a USB device erases its contents. Always check the selected device path, model and capacity before confirming a write. Use a drive with no data you need. The application validates the target again immediately before writing and refuses the system disk, but software cannot eliminate the risk of selecting the wrong device.

If the graphical interface is closed or its connection to the worker is lost while writing, the worker stops safely at the next write boundary, but the USB drive may be left partially written. In that case the device must be written again before use.

## Third-party components

BootMediaKit does not contain copied Rufus application source code. It downloads a separately licensed UEFI:NTFS helper image from the pinned upstream Rufus repository at install time; that image contains third-party UEFI bootloader and filesystem-driver binaries. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for attribution, source repositories and license references.

BootMediaKit is an independent project; it is not affiliated with the Rufus project or with Microsoft. Windows is a trademark of Microsoft.
