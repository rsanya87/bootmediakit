English | [Magyar](TESTING.hu.md)

# Testing

## BootMediaKit 0.6.5 — Stable release (2026-12-05)

0.6.5 is a maintenance release. The graphical interface's code is split by responsibility out of `app.py` into the `bmk_gui` package, with no change in behaviour, and one deliberate safety fix: while a write runs, Start cannot become active again, so no second write can start on the same drive, and the Diagnostics button is disabled. The three writers, the worker, the root wrapper, the polkit action and the writer fingerprint golden files are byte for byte the same as in 0.6.0. The split of the privileged worker moved to 0.7.0.

### Automated checks

The GitHub Actions suite passed on the last commit before the release commit, whose program files are identical to the release: [run 47531261220](https://github.com/rsanya87/bootmediakit/actions/runs/47531261220) (`14b475c`). The release commit changes only documentation and the version number. The workflow runs:

- 592 unit, packaging, offscreen GUI, theme, layout, pseudo-locale, message identifier, diagnostics, installer and writer fingerprint tests (534 at the start of 0.6.5); none skipped. New: the module boundaries of the `bmk_gui` package, the drive handling and the write operation controllers with a fake host, the life of a write operation in the main window (a characterization that ran unchanged on 0.6.0 and after the split) and the contract that no second worker can start while one runs.
- 15 loop-device integration tests as root with `BMK_INTEGRATION_REQUIRED=1` and `BMK_QEMU=1`, none skipped (unchanged).

The root integration tests passed on the maintainer's CachyOS system on 2026-12-05 on `14b475c` (15 tests, none skipped). An offscreen comparison of 30 window states, with the measurement tool of the maintainer's workspace, found the interface pixel for pixel identical to 0.6.0.

### Physical validation confirmed for 0.6.5

Reported by the maintainer on 2026-12-05. The installed build was the development build `b05a66f`, checked against the repository before the tests; its program files are identical to the release except `version.py`. Disposable drives were used.

- **Installed build (KDE Plasma/Wayland, main computer):** the program starts in one column with its own icon on the window and in the task bar; at the 880×550 minimum it shows two columns without a scroll bar; the light and the dark theme work; the polkit password prompt appears. Cancelling the prompt: pkexec returned 127 with the KDE agent, the program said „A hitelesítés nem sikerült”, did not touch the drive, and Start became active again.
- **Target drive unplugged and plugged in again (KDE):** the selection becomes empty, Start is disabled and a notice appears, with no automatic switch to another drive; plugged in again, the drive is reselected with a notice; Refresh keeps the selection; a drive unplugged during the confirmation stops the write without a password prompt; a drive unplugged during the password prompt stops the worker in its precheck (exit code 1) without touching the drive.
- **The life of a write (KDE, Linux RAW with read-back):** a full RAW write with read-back finished („Sikeres befejezés”). During the write every control except Cancel was disabled, Start and Diagnostics included, all the way; a second drive plugged in during the write appeared in the list only at the end, and the selection did not move to it. Cancel during the write, cancel during the password prompt with the dialog's Cancel (127) and after the password (the worker stopped before changing the drive; one measurement, not a strict guarantee), closing the window during the write (exit code 0, no error dialog) and Ctrl+C in the terminal (exit code 130) behaved as expected; afterwards Start and Diagnostics were active in every case.
- **Desktop environments:** KDE Plasma (Wayland, the checks above), GNOME 51.2 (Wayland), Xfce 4.20, LXQt 2.5.0, MATE 1.28 and Cinnamon 6.8.4 (X11), the last five in one VirtualBox VM with the same installation (PySide6/Qt 6.12.1): start and icon, theme (light, dark, automatic, manual switch), the file dialog, the password prompt with Cancel, a small and a large window. The exit code of Cancel depends on the polkit agent: 127 on KDE Plasma and LXQt („A hitelesítés nem sikerült”), 126 on GNOME, Xfce, MATE and Cinnamon („A hitelesítés megszakítva”); the program handles both as expected.
- **Regression checklist, narrowed to the 0.6.5 changes (maintainer decision):** (1) Linux RAW with read-back on the installed build: covered by the write above. Skipped: (2) Windows UEFI, (3) Windows Legacy and (4) the computer's own boot loader, because the writers, the worker, the root wrapper, the polkit action and the golden files are byte for byte the same as in 0.6.0. (5) The GRUB-less state is covered by unit tests: the exact hint text and the warning dialog (`tests/test_layout.py`, `tests/test_app.py`). (6) The desktop matrix above.

### Release acceptance record

- Decisions D1–D7 closed; D4 (the strategy of the worker split) does not apply: the worker split moved to 0.7.0 (maintainer decision, 2026-12-05).
- Stage gates of the interface split green; writer fingerprint golden files byte for byte the same as 0.6.0; writer behaviour unchanged: passed (CI).
- Interface pixel for pixel the same as 0.6.0 in the measured states; the physical checks above: passed.
- Safety fix (no second worker while one runs): passed (contract tests, and physically in the life-of-a-write check); recorded as invariant B9 in `docs/INVARIANTS.md`.
- CI and the root integration tests without skips: passed. The installed build equals the repository: passed (checked before the physical tests).
- Does not apply, because the worker split moved to 0.7.0: physical writes after a worker split, the negative tests of the worker's self-check, the addition to invariant B2.
- Known issues, the same in 0.6.0, planned for 0.7.0: a long status message does not wrap and widens the right column (in a small window a scroll bar, with a larger font one column with much scrolling); with a 15 px system font the 880×550 minimum window does not fit (measured on LXQt and Cinnamon); the border of an unchecked check box is faint with the Fusion style (GNOME, Xfce, LXQt, MATE, Cinnamon). An observation without effect: the system Qt prints a host portal warning (`qt.qpa.services`) on GNOME, Xfce, MATE and Cinnamon.
- Not tested: Windows UEFI and Windows Legacy writes with 0.6.5 (skipped, see above); booting a drive written with 0.6.5; other languages than Hungarian.

## BootMediaKit 0.6.0 — Stable release (2026-11-30)

0.6.0 closes the reliability and safety regressions before packaging. The Windows UEFI writer clears the boot code area of the protective MBR (a Legacy write's GRUB no longer survives a UEFI write); the Windows progress bar no longer jumps at the start; the selected target drive never moves to another drive; the installer replaces the application as a whole, keeps its packages explicitly installed and has a tested uninstaller; a diagnostics window collects a report without personal data; the GUI stops a Windows-mode write with an ISO that is certainly not a Windows installer before the password prompt. The Linux RAW writer is unchanged (its fingerprint golden files are byte for byte the same).

### Automated checks

The GitHub Actions suite passed on the last commit before the release commit, whose program files are identical to the release: [run 46429545597](https://github.com/rsanya87/bootmediakit/actions/runs/46429545597) (`ac4ff4e`). The release commit changes only documentation and the version number. The workflow runs:

- 534 unit, packaging, offscreen GUI, theme, layout, pseudo-locale, message identifier, target state, terminal interrupt, diagnostics, installer and writer fingerprint tests (418 at the start of 0.6.0); none skipped.
- 15 loop-device integration tests as root with `BMK_INTEGRATION_REQUIRED=1` and `BMK_QEMU=1`, none skipped (10 at the start of 0.6.0); new: the Windows UEFI media boots a test EFI program in QEMU/OVMF without Secure Boot, a UEFI write after a Legacy write leaves the boot code area empty, and the installer's test mode as root.

The root integration tests passed on the maintainer's CachyOS system on 2026-11-30 (15 tests, none skipped), on the release candidate.

### Physical validation confirmed for 0.6.0

Reported by the maintainer; the drives were written with the development build that was installed at the time, checked against the repository before each test. Only the measured machines and dates are stated.

- **Windows 11 26H2, Secure Boot active (release gate):** the official full Hungarian Windows 11 26H2 ISO (not the Media Creation Tool), Windows UEFI (GPT) mode with SHA-256 verification, the release candidate build (program files identical to the release except `version.py`), one drive used on all three machines, no file added to it afterwards; on each machine System Mode "User" and Secure Boot "Active" were checked in the firmware (2026-11-30). Gigabyte AX370-Gaming K5 (BIOS F54e, AGESA ComboAM4v2PI 1.2.0.12, CSM disabled): with the internal disks wiped, the drive started, Windows Setup copied the files, restarted and reached the setup (OOBE) phase, a full installation with Secure Boot active. Secure Boot off is covered by earlier UEFI measurements without Secure Boot (for example 0.5.0, I3 UEFI on a Gigabyte 970A-DS3P).
- **Windows 11 26H2, Secure Boot active, second vendor:** the same drive and build on an ASRock B550M Phantom Gaming 4 and an ASRock B650M-HDV/M.2 (Ryzen 5 7600), System Mode "User" and Secure Boot "Active": with the internal disks disconnected, the drive started and Setup reached disk selection on both (2026-11-30).
- **GRUB leftover on UEFI media:** a Legacy write, then a UEFI write to the same drive: the first 440 bytes are zero, the protective MBR keeps `0x55AA` and `0xEE`, `wipefs` shows `gpt` and `PMBR` and no `dos`; UEFI boot to Setup disk selection; on a Lenovo G565 in BIOS mode the computer went on to its internal disk after a few seconds without a message (2026-11-29).
- **Full Windows installation from a Legacy drive:** Windows 10 IoT LTSC on a Core 2 Duo T7200 laptop, finished (2026-11-29).
- **Target selection:** with two drives of different size, an unplugged selected drive leaves the selection empty and writing disabled with a notice; plugged in again (also under another device name) it is reselected; a manual choice ends the notice; Refresh keeps the selection; a drive unplugged behind the confirmation stops the write before the password prompt; an unplug during the password prompt stops the worker before any change and the log explains it; the automatic-choice rules hold (2026-11-29).
- **Installer:** v0.5.0 installed over the development build, then the upgrade (every package explicitly installed afterwards), an uninstall without leftovers that keeps the settings, and a reinstall (2026-11-29).
- **GUI (KDE Plasma/Wayland only):** the first window on a 2560×1440 monitor is not screen high; the lost-drive notice wraps and the log gives up the height; the cards stay packed at the top in wide windows; the 32-bit UEFI hint (synthetic image); the UEFI confirmation sentence; mode buttons keep their size across theme switches; Windows mode with a non-Windows ISO disables the write before the password prompt, an ISO 7z cannot open shows a note and a started write stops in the worker's pre-check (2026-11-29).
- **Progress bar:** UEFI and Legacy writes no longer jump to about 42 %; the pause at about 95 % at the end of a Windows write is the flush to the drive and depends on the drive (USB 2 and USB 3 measured, 2026-11-29).
- **Regression checklist, narrowed to the 0.6.0 changes:** (1) Linux RAW with read-back, source on the maintainer's Samba server (kernel cifs mount under autofs, so also the network-source check): an MX Linux 25.3 image written in RAW mode with full read-back, without errors; the drive booted in UEFI mode on the main computer (Gigabyte B850M, UEFI only; `/sys/firmware/efi` present in the live system) and in Legacy BIOS mode on a Core 2 Duo T7200 laptop, where the system was also installed; (4) the main computer started as usual after the tests and the boots from the drive; (6) the program started from the installed build on KDE Plasma/Wayland, and the polkit password prompt appeared (2026-11-29). Covered by the measurements above: (2) Windows UEFI, (3) Windows Legacy. Skipped: (5) the GRUB-less state, because the Legacy capability check did not change.
- **`fuseblk` source and source/target collision (release gate decision):** an Alpine Linux ISO on an NTFS partition mounted with ntfs-3g (`findmnt`: `fuseblk`) on drive A, drive B as the target: the write finished. The same ISO with drive A as the target: the confirmation listed the mounted volume for unmounting; after the password the worker stopped in its precheck before any change (status „A művelet nem fejeződött be.”, log „HIBA: A forrásfájl a célmeghajtó egyik kötetén található. A céllemezt nem módosítottam; másold a lemezképet egy másik meghajtóra.”, exit code 1), and the ISO on drive A stayed intact (2026-11-29).
- **Unplug and replug while idle:** the list follows within the 5-second refresh cycle; fast repeated unplugging and replugging caused no freeze, and the program closed normally (2026-11-29).
- **External USB enclosure:** a 160 GB 2.5" HDD in a USB enclosure (`TRAN` `usb`, `RM` 0, `LOG-SEC` 512, `PHY-SEC` 4096) was listed with the `[USB]` label, the second confirmation for large or non-removable drives appeared, an MX Linux 25.3 RAW write with read-back succeeded, and the drive booted on the Core 2 Duo T7200 laptop (2026-11-29). An enclosure with 4096-byte logical sectors was not measured.

### Release acceptance record

- The open physical tests of 0.2.2 and 0.3.0 closed, or deferred or not supported with a reason: passed; not a goal: Secure Boot with Windows 7 and 8.1 media; does not apply: the KDE file dialog's `smb://` path (below).
- Linux RAW, Windows UEFI and Windows Legacy loop integration and QEMU tests green; writer fingerprint golden files changed only through the INVARIANTS A6 gate with the maintainer's approval (progress bar weighting; the UEFI writer's `sfdisk --wipe always`): passed (CI).
- Installation, upgrade, uninstall and reinstall tested with correct permissions: passed (test mode without and with root, physical check).
- CI cannot pass with skipped required tests: passed (T2).
- No known high-priority data-loss or permission bug open: passed.
- GUI checked on KDE Plasma/Wayland only (maintainer decision): the full desktop matrix runs again after the planned GUI split.
- Not tested or deferred: the KDE file dialog's `smb://` path does not apply (the program's file dialog offers no `smb://` location, so no KIO FUSE path reaches it); an external drive with 4096-byte logical sectors; the target selection check with two identical drives (no two identical drives were available); other languages than Hungarian.

## BootMediaKit 0.5.0 — Stable release (2026-11-28)

0.5.0 checks the Windows 7 and Windows 8.1 installers on their own and promises only what was measured. The GUI decides the boot mode from the ISO before the password prompt (Windows 7 and 32-bit Windows: Legacy BIOS only). The three writers are unchanged: the writer fingerprint tests pass unmodified; the only worker change is the text of one informational message.

### Automated checks

The GitHub Actions suite passed on the last commit before the release commit, whose program files are identical to the release: [run 46183090068](https://github.com/rsanya87/bootmediakit/actions/runs/46183090068) (`998cd98`). The release commit changes only documentation and the version number. The workflow runs:

- 418 unit, packaging, offscreen GUI, theme, layout, pseudo-locale, message identifier, target state, terminal interrupt and writer fingerprint tests (390 at the start of 0.5.0); new: GUI-side ISO inspection with fake 7z output, the UEFI restriction of the boot mode selector and a "Legacy only" layout state, the worker's UEFI pre-check on file trees shaped like the test ISOs, and the bilingual document checks.
- The ten loop-device integration tests as root with `BMK_INTEGRATION_REQUIRED=1` and `BMK_QEMU=1`, unchanged; CI has no OVMF boot test (moved to 0.6.0).

The same unit and GUI tests (418, none skipped) passed on the maintainer's CachyOS system on 2026-11-28 (Python 3.14.10, PySide6 6.12.0, Qt 6.12.1), with program files identical to the release; Claude Code ran them there. The root integration tests were not run on that machine for this release (they need root); they passed in CI.

### Physical validation confirmed for 0.5.0

Reported by the maintainer on 2026-11-28. Drives written with the 0.4.0 release (the writers are unchanged in 0.5.0); Hungarian-language images; the ISO list is in [ISO test set (0.5.0)](#iso-test-set-050). VM: QEMU/KVM, drive on USB 2.0 EHCI (`removable=on`), Legacy = SeaBIOS, UEFI = OVMF without Secure Boot. On physical machines Secure Boot was not enabled (the factory default was not checked).

- **I1, Windows 7 SP1 x64, Legacy:** VM: Setup reached disk selection without an edition list or product key, the installation finished and the 64-bit desktop started. Physical (Lenovo G565): Setup reached disk selection.
- **I2, Windows 7 SP1 x86, Legacy:** VM: Setup reached disk selection; the installation finished (after continuing from the target disk) and the desktop started. Physical (Lenovo G565): Setup reached disk selection.
- **I3, Windows 8.1 with Update x64:** Legacy: VM and physical (Lenovo G565): Setup asked for a product key (no edition list) and reached disk selection; in the VM the file copy reached the first restart. UEFI: VM: the full installation finished and Windows 8.1 Pro x64 started from the target after the first restart; physical (Gigabyte 970A-DS3P, UEFI without CSM): Setup reached disk selection.
- **I4, Windows 8.1 with Update x86, Legacy:** VM and physical (Lenovo G565): Setup asked for a product key and reached disk selection; in the VM the file copy reached the first restart.
- **I5, third-party integrated Windows 7 SP1 x64 image, Legacy:** VM: edition list, Setup reached disk selection, and the copy of the large `install.wim` reached the first restart (27 minutes). Physical: on the Gigabyte board's USB 3 port Setup asked for a driver; on its USB 2 port and on the Lenovo G565 (USB 2 only) Setup reached disk selection.
- **I5 in UEFI mode (extra, no support promise):** failed in all three environments (VM: "BlInitializeLibrary failed"; two physical machines stopped at "Starting Windows").
- **UEFI rejection in the GUI (development build, before the password prompt):** for I1, I2, I4 and I5 the UEFI item is greyed out, Legacy BIOS is selected and the description gives the reason; for I3 and a Windows 11 x64 ISO the UEFI mode stays selectable and selected.
- **Observation:** a drive written in UEFI mode after a Legacy write, started on a BIOS-only laptop, stops at a "GRUB" text with a blinking cursor; the first 440 bytes still held the earlier GRUB boot code (handling: 0.6.0).
- **Write regression on the main computer** (`docs/REGRESSION_CHECKLIST.md`, development build), reported 2026-11-28: (1) Linux RAW (Linux Mint XFCE): written with read-back and verification, no error; the drive started in Legacy BIOS and in UEFI mode; a Windows ISO selected in RAW mode showed the "Windows ISO észlelve" warning (expected). (2) Windows UEFI (Windows 10/11): `sfdisk -d` showed GPT with the data partition named after the ISO label and `BMK_EFI` (2048 sectors, `attrs=GUID:63`); on a UEFI computer Setup reached disk selection; UEFI is the default and Legacy can be chosen; during the copy the new `copy_file_range` fallback message appeared once with the new text. (3) Windows Legacy: `wipefs` showed only `dos`; `sfdisk -d`: `dos`, one NTFS partition `type=7`, bootable; a Windows 7 ISO selected Legacy automatically; on a Legacy computer Setup reached disk selection. (4) Every computer started normally after booting from the drive and leaving Setup; nothing changed on the maintainer's computer. (6) GUI at the 880×550 minimum: every text and control in place, nothing cut off or overflowing, no scrollbar (to be checked again after the item 5 fix). (5) Without GRUB, with a Windows 7 ISO: the restriction worked (nothing selectable; "USB elkészítése" gave the "Hiányzó GRUB" dialog without a password prompt), but three things were misleading: the dialog suggested the UEFI mode, which this ISO does not allow; the closed selector looked selectable; the "Legacy nem elérhető: sudo pacman -S grub" hint was elided and easy to miss. Fixed before the release (dialog text for Legacy-only ISOs, disabled selector, the hint on its own line in bold with the warning colour and icon); the maintainer confirmed the fix from screenshots at 880×550 (the new "Hiányzó GRUB" text for a Windows 7 ISO without the UEFI suggestion, the disabled selector, the hint and ISO changes); the dialog text for ISOs that allow UEFI is covered by an automated test, not checked live. Windows Legacy observation: the progress bar jumps to 42 % after partitioning, as in UEFI mode.

### Release acceptance record

- Every Windows version tested in at least one Legacy configuration; Windows 8.1 UEFI documented separately: passed (physical/VM).
- Windows 7 UEFI rejection tested and understandable: passed (GUI, maintainer's check; worker pre-check unit tests).
- ISO hashes and exact versions recorded: passed ([ISO test set (0.5.0)](#iso-test-set-050)).
- Windows 10/11 and Linux RAW paths not regressed; writer fingerprint tests unchanged: passed (regression checklist, CI).
- The READMEs state only proven compatibility: passed (review).
- Approved deviations (T3 OVMF check moved to 0.6.0; the worker's UEFI error text unchanged): see [docs/history/0.5.0.md](history/0.5.0.md).
- Known cosmetic issues, planned for 0.6.0: the blue progress icon in the status area does not animate (a static icon in every phase); the progress bar jumps to about 42 % right after partitioning in the Windows modes and stays near the end while data is flushed. No functional effect.
- Not tested: Secure Boot with Windows 7 / 8.1 media; Windows 8 (without 8.1); other languages than Hungarian; full installations on physical machines; Windows 8.1 x64 full installation in Legacy mode (the VM run stopped at the first restart); the old "Hiányzó GRUB" text for ISOs that allow UEFI, live.

## BootMediaKit 0.4.0 — Stable release (2026-11-27)

0.4.0 makes the GUI independent of the desktop environment (appearance, layout, DPI, polkit agent errors) and adds message identifiers to the worker events. The three writers are unchanged: the writer fingerprint tests, generated with the 0.3.0 code before any other change, pass unmodified on the release.

### Automated checks

The GitHub Actions suite passed on the last commit before the release commit whose program files are identical to the release: [run 46055903239](https://github.com/rsanya87/bootmediakit/actions/runs/46055903239) (`0054196`). The commits after it change only documentation and the version number. The workflow runs:

- 384 unit, packaging, offscreen GUI, theme, layout, pseudo-locale, message identifier, target state, terminal interrupt and writer fingerprint tests (213 in 0.3.0); the layout tests with both DejaVu Sans and Noto Sans; a skipped test fails the step.
- The ten loop-device integration tests as root with `BMK_INTEGRATION_REQUIRED=1` and `BMK_QEMU=1`, unchanged from 0.3.0.

The same unit/GUI tests (384) and the root integration tests (10, none skipped) passed on the maintainer's CachyOS system on 2026-11-27, with program files identical to the release.

### Physical validation confirmed for 0.4.0

Reported by the maintainer on 2026-11-25, 2026-11-26 and 2026-11-27; the details, environments and measured values are in [Desktop test matrix (0.4.0)](#desktop-test-matrix-040) below.

- **Desktops:** KDE Plasma 6.8 (Wayland, main computer, two monitors) and, in virtual machines, GNOME 51.1 (Wayland; GTK themes `adw-gtk3-dark` and `Adwaita`), XFCE 4.20, Cinnamon 6.8 and MATE 1.28 (X11) and LXQt (session type not recorded): start and polkit password prompt, light, dark and automatic appearance and the manual switch without mixed colours, file dialog and icons, 1280×800 and 1366×768 at 100 % and 125 % without a page scrollbar, resolution changes while running. KDE Plasma also: 150 % and 200 % with a larger font, a scale change while running, moving the window to the smaller monitor and unplugging the monitor the window was on.
- **Minimum window 880×550:** XFCE at 1024×640 logical (1280×800 at 125 %): fits with its frame, 29 px to spare, no scrollbar. KDE Plasma: the monitor offers no 1280×800, checked at the stricter 1280×720 with 125 %: fits, no scrollbar.
- **Without a polkit agent** (Openbox): a clear error dialog; the cancel and close texts during the password prompt; Ctrl+C at the password prompt: no crash, exit code 130, the terminal line about the untouched target.
- **Cancel during authentication with a graphical agent** (XFCE, polkit-gnome): Mégse gives pkexec 126 and the "nothing started, target not touched" message; Megszakítás and then the correct password left the disk unchanged (a single measurement, not a guarantee). Under GNOME the polkit dialog is modal, so this check does not apply there (approved).
- **Write regression on the main computer** (`docs/REGRESSION_CHECKLIST.md`, installed release program files): Linux Mint 22.3 XFCE DD/RAW with read-back (boots in UEFI and Legacy BIOS mode); Windows 11 26H2 UEFI and Legacy media with verification (the UEFI drive boots; the Legacy drive boots in Legacy/CSM mode and, on the main computer's NTFS-reading firmware, also in UEFI mode); a faulty drive in RAW mode: the write succeeds and the read-back reports an error; the main computer starts normally afterwards; without the `grub` package the Legacy option is disabled with its hint.

### Release acceptance record

- Writer fingerprints unchanged; no fixed `Noto Sans`, no double scaling; `msg_id`/`msg_args` documented and tested: passed (CI).
- Light/dark readable in every matrix desktop, manual switch and restoring the automatic mode: passed (physical). The dark fallback for a palette that cannot be classified: offscreen tests only, it did not occur physically.
- Minimum window size on 1280×800/1366×768 work areas without a page scrollbar: passed (XFCE measured at 1024×640, KDE Plasma at the stricter 1024×576).
- Missing polkit agent gives a clear error; wrapper and polkit action unchanged: passed.
- Unit, GUI, packaging, loop and QEMU tests in CI and on the maintainer's machine: passed.
- Write regression (RAW, Windows UEFI, Windows Legacy, host boot loader untouched; without GRUB): passed.
- Approved deviations from the work description and the deferred items: see [docs/history/0.4.0.md](history/0.4.0.md).
- Not tested or not recorded: closing the window at the same moment as Ctrl+C; the exit code and the worker's closing message after the cancel with the correct password (XFCE); the Qt work area and frame at the minimum on KDE Plasma; the exact pixels left by the Wayland reserve on KDE Plasma and GNOME; a KDE Plasma X11 session (not installed) and GNOME on X11 (not available in the VM); a high-contrast system theme on a real desktop; two monitors with different scale factors; a real laptop screen; the `sfdisk -d`, `wipefs` and `lsblk` output of this release's writes and how far Windows Setup got; the physical items left open in 0.2.2 and 0.3.0 ([docs/history/](history/)).

Do not treat mocked unit tests or loop-device tests as proof of physical hardware behavior. Destructive tests must use disposable media only. Never use a drive containing the source ISO or user data as a test target.

## BootMediaKit 0.3.0 — Stable release (2026-11-24)

0.3.0 adds the Windows Legacy BIOS/MBR mode. The Linux DD/RAW write sequence and the Windows UEFI GPT layout are unchanged from 0.2.2; their existing unit and integration tests pass unmodified.

### Automated checks

The GitHub Actions suite passed on the final pre-release source commit: [run 45436385317](https://github.com/rsanya87/bootmediakit/actions/runs/45436385317). The release commit after it changes only the version number and documentation. In addition to the 0.2.2 checks, the workflow now runs:

- 213 unit, packaging and offscreen GUI tests (129 in 0.2.2).
- Ten loop-device integration tests as root (three in 0.2.2): the T0 GRUB chainload gate with ntfs3 and ntfs-3g, the production `write_windows_bios` writer, a Legacy write over Windows UEFI media (no primary or backup GPT header left), and the existing RAW and Windows UEFI writer tests.
- With `BMK_QEMU=1`, three QEMU/SeaBIOS boots of Legacy media (T0 ntfs3, T0 ntfs-3g, production writer), each printing `BMK-BOOT-OK` from the test `bootmgr`.

The loop-device integration tests (10/10) also passed on the maintainer's CachyOS system during development (T7).

### Physical validation confirmed for 0.3.0

Reported by the maintainer on 2026-11-11 and 2026-11-24:

- **Windows Legacy BIOS on real hardware:** Windows 10 IoT Enterprise LTSC x64 and Windows 11 IoT Enterprise LTSC (x64; Windows 11 exists only as x64) Legacy media booted on a very old Core 2 Duo laptop; Windows Setup reached the partitioning screen. Installation was not continued.
- **Windows 7 SP1:** `hu_windows_7_professional_with_sp1_vl_build_x64_dvd_u_677833` written in Legacy (MBR) mode; Setup started.
- **Legacy layout:** `sfdisk -d` showed `label: dos`, `sector-size: 512` and one partition `start=2048, type=7, bootable`.
- **Legacy over former GPT media:** after a Legacy write on a drive that carried the Windows UEFI layout, `wipefs` showed only a `dos` entry, no `gpt`.
- **Manual QEMU check:** the finished Legacy drive showed Windows Setup in QEMU/SeaBIOS. With OVMF it did not boot.
- **UEFI-only firmware:** on a Gigabyte B850 D3HP with CSM disabled the Legacy drive was listed with a `UEFI:` prefix and started Windows Setup in UEFI mode (`PEFirmwareType` 0x2), presumably because the firmware's NTFS driver reads the ISO's own `efi/boot/bootx64.efi`. This is not treated as a defect; the GUI, the worker log and the READMEs say that the drive is made for Legacy BIOS/CSM and may start in UEFI only on firmware that reads NTFS.
- **Regression:** Windows UEFI mode (`sfdisk` output as expected, Setup started from UEFI on the maintainer's main computer) and Linux Mint DD/RAW (booted from UEFI and from a Legacy computer).
- **Host boot loader:** after the Windows UEFI test the maintainer's CachyOS system booted normally; the `grub` package was installed and Legacy writes had been made before.
- **Without GRUB:** after removing the `grub` package the Legacy option was greyed out with the correct note and hint; after reinstalling it the option was selectable again.
- **Verification:** SHA-256 verification (Windows) and full read-back (Linux RAW) worked; on a partly failing USB drive both reported a verification error.

### Release acceptance record

- Windows 10/11 IoT Enterprise LTSC x64 Legacy BIOS boot to Setup partitioning: passed.
- Windows 7 SP1 x64 Legacy BIOS, Setup start: passed.
- `sfdisk -d` MBR layout and `wipefs` after a former GPT: passed.
- Manual QEMU/SeaBIOS boot of the finished drive: passed.
- UEFI-only behaviour: does not boot without an NTFS driver (OVMF); started on a Gigabyte B850 with NTFS-reading firmware. Documentation reworded accordingly.
- Regression of Windows UEFI and Linux DD/RAW modes: passed.
- Host boot loader untouched; Legacy option disabled without GRUB: passed.
- Not physically tested: complete Windows installation from Legacy media (Setup was stopped at partitioning or the first screen); the items left open in 0.2.2 (Windows 11 26H2 Secure Boot off/on, the source-filesystem rejection message from a FUSE/network/overlay source, a `fuseblk` source, device refresh during unplug/replug).

Do not treat mocked unit tests or loop-device tests as proof of physical hardware behavior. Destructive tests must use disposable media only. Never use a drive containing the source ISO or user data as a test target.

## BootMediaKit 0.2.2 — Historical release test record (2026-11-10)

0.2.2 is a maintenance release. The write sequence and the Windows-mode GPT layout are unchanged from 0.2.1.

### Automated checks

The GitHub Actions suite passed on the final pre-release source commit: [run 42714445280](https://github.com/rsanya87/bootmediakit/actions/runs/42714445280). The release commit after it changes only the version number and documentation. In addition to the 0.2.1 checks, the workflow now runs:

- `shellcheck -S warning` on the installer, uninstaller and privileged worker wrapper.
- 129 unit, packaging and offscreen GUI tests.
- Three loop-device integration tests as root that run the real RAW and Windows writers against disk images (see [Loop-device integration tests](#loop-device-integration-tests)).

The same unit and integration tests also passed on the maintainer's CachyOS system (Python 3.14, util-linux 2.42).

### Physical validation confirmed for 0.2.2

- **Linux DD/RAW with read-back verification:** Linux Mint 22.3 media booted from physical USB in Legacy BIOS/MBR mode and in UEFI mode.
- **RAW over a former Windows-mode drive:** the same RAW write was made on a drive that carried the Windows-mode two-partition GPT immediately before; the result booted in both modes. On first boot Linux Mint created its own `writable` partition in the free space after the image; this is done by the live system, not by BootMediaKit.
- **Windows 10/11 IoT Enterprise LTSC, UEFI:** the media was created, the first partition carries the ISO volume label and the second is named `BMK_EFI`; the media boots as it did with 0.2.1.
- **Installed application:** `install.sh` installs `version.py`; the application starts and exits cleanly on CachyOS.

### Release acceptance record

- Linux DD/RAW boot in UEFI and Legacy BIOS/MBR modes, read-back enabled: passed.
- RAW write over a previous Windows-mode GPT: passed.
- Windows IoT LTSC media creation, partition names and boot: passed.
- `sfdisk -d` confirmation of the `GUID:63` attribute and Windows Setup up to its first reboot: not reported for 0.2.2 (verified on 0.2.1; covered for the attribute by the integration test).
- Windows 11 26H2 standard ISO with Secure Boot off and on: not repeated for 0.2.2 (verified on 0.2.1 to the disk-selection screen).
- The new source-filesystem rejection message on a FUSE/network/overlay source, an ISO on a `fuseblk` (ntfs-3g) disk, and device refresh during unplug/replug: not physically tested; covered by unit tests only.

Do not treat mocked unit tests or loop-device tests as proof of physical hardware behavior. Destructive tests must use disposable media only. Never use a drive containing the source ISO or user data as a test target.

## BootMediaKit 0.2.1 — Historical release test record (2026-11-05)

### Automated checks

The GitHub Actions suite passed on the final release-candidate source commit: [run 41980736701](https://github.com/rsanya87/bootmediakit/actions/runs/41980736701). The workflow covers:

- Python compilation for the GUI, worker, ISO helpers and UI helpers.
- Shell syntax checks for the installer, uninstaller and privileged worker wrapper.
- Download and hash verification of the pinned UEFI:NTFS helper image.
- A real-tool dry-run of NTFS formatting arguments.
- A test that brands a temporary copy of the UEFI:NTFS helper image `BMK_EFI` while leaving the pristine source unchanged.
- Unit, packaging and offscreen GUI tests for device safety, source/target collision detection, cancellation boundaries, Polkit packaging, GUI lifecycle, ISO metadata and GPT partition handling.

To run the checks locally, see [Running the automated tests](#running-the-automated-tests) below.

### Physical validation confirmed for 0.2.1

- **Linux DD/RAW:** Linux Mint 22.3 Cinnamon media booted successfully from physical USB in UEFI mode and in Legacy BIOS/MBR mode.
- **Windows IoT LTSC:** Windows 10 and Windows 11 IoT Enterprise LTSC x64 installation media completed UEFI installation successfully on the tested system(s).
- **Windows 11 26H2 standard ISO:** Windows Setup reached the disk-selection/partitioning screen with Secure Boot disabled and also with Secure Boot enabled. Installation beyond the partition-selection screen was not completed and is not claimed as a passed full-install test.
- **Secure Boot scope:** the successful 26H2 Setup launch confirms the observed boot path on the test firmware only. It does not establish compatibility with every UEFI implementation, certificate database or revocation state.

### Release acceptance record

- Linux DD/RAW boot in UEFI and Legacy BIOS/MBR modes: passed.
- Windows 10 and Windows 11 IoT Enterprise LTSC UEFI installations: passed.
- Windows 11 26H2 standard ISO, Secure Boot off and on, through Setup disk selection: passed to that stage.
- Windows 11 26H2 installation beyond disk selection: not tested.
- Additional firmware, non-Arch distributions, physical hot-unplug/replug races and source-on-target rejection remain outside this release's verified test matrix.

Do not treat mocked unit tests as proof of physical hardware behavior. Destructive tests must use disposable media only. Never use a drive containing the source ISO or user data as a test target.

## Running the automated tests

### Dependencies

One table for the runtime, test and CI dependencies (T4). The READMEs keep the short runtime list; `install.sh` installs exactly the packages marked `install.sh` below and marks them explicitly installed. The dependency inventory planned in ROADMAP.md takes this table over.

#### Runtime

Each program the code runs or requires (`require_programs`, `worker.WINDOWS_BIOS_PROGRAMS`, the GUI) and its Arch package. Packages marked "base system" are part of the Arch base system and cannot become orphans; `install.sh` neither installs nor marks them. On other distributions the planned runtime capability layer checks the programs themselves.

| Program | Arch package | Source |
|---|---|---|
| `lsblk`, `blockdev`, `findmnt`, `blkid`, `sfdisk`, `wipefs`, `mount`, `umount` | `util-linux` | `install.sh` |
| `partprobe` | `parted` | `install.sh` |
| `mount -t ntfs-3g` | `ntfs-3g` | `install.sh` |
| `mkfs.ntfs` | `ntfsprogs` | `install.sh` |
| `fatlabel` | `dosfstools` | `install.sh` |
| `7z` | `7zip` | `install.sh` |
| `grub-install` | `grub` | `install.sh` |
| `pkexec` | `polkit` | `install.sh` |
| the GUI (PySide6) | `pyside6` | `install.sh` |
| `udevadm` | `systemd` | base system |
| `sync` | `coreutils` | base system |
| `python3` | `python` | base system |

The `7z` command comes from a different package in CI: the workflow asks for `p7zip-full`, and on the ubuntu-26.04 runner apt resolves it to the `7zip` package, already installed as `26.00+dfsg-1` (CI run `46284225711`); the maintainer's Arch system has `7zip` `26.06` (`7z i`: "7-Zip 26.06 (x64)").

#### Tests

| Purpose | Arch package | Ubuntu CI package |
|---|---|---|
| GUI tests | `pyside6` | `PySide6` (pip), `libegl1`, `libgl1` |
| Layout tests: fonts | `ttf-dejavu`, `noto-fonts`, `adwaita-fonts` | `fonts-dejavu-core`, `fonts-noto-core`, `fonts-adwaita-sans`, `fontconfig` |
| Shell script checks | `shellcheck` | `shellcheck` |
| `.desktop` check | `desktop-file-utils` | `desktop-file-utils` |
| Integration tests: `losetup`, `sfdisk`, `wipefs` | `util-linux` | `fdisk` (and the runner's `util-linux`) |
| Integration tests: `mkfs.ext4` | `e2fsprogs` | `e2fsprogs` |
| Integration tests: `mkfs.ntfs`, `fatlabel`, `partprobe`, `7z` | runtime packages above | `ntfs-3g`, `dosfstools`, `parted`, `p7zip-full` |
| Legacy BIOS integration tests | `grub` | `grub-pc-bin`, `grub2-common` |
| QEMU boot checks | `qemu-system-x86` | `qemu-system-x86` |
| OVMF boot check | `edk2-ovmf` | `ovmf` (its firmware files: `ovmf-generic`) |

Not dependencies: `mtools` and `sbsigntools`, which only served manual checks during development.

#### CI

The packages the CI workflow (`.github/workflows/tests.yml`) installs with apt, then PySide6 with pip:

```text
libegl1 libgl1 ntfs-3g dosfstools shellcheck fdisk parted e2fsprogs p7zip-full grub-pc-bin grub2-common qemu-system-x86 ovmf desktop-file-utils fontconfig fonts-dejavu-core fonts-noto-core fonts-adwaita-sans
```

### Static checks, unit tests and offscreen GUI tests

```bash
python3 -m py_compile app.py worker.py iso_utils.py ui_helpers.py theme.py diagnostics.py fetch_uefi_ntfs.py version.py bmk_gui/__init__.py bmk_gui/devices.py bmk_gui/dialogs.py bmk_gui/widgets.py bmk_gui/texts.py bmk_gui/device_controller.py bmk_gui/operation_controller.py
bash -n install.sh uninstall.sh bootmediakit-worker
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v
```

Runtime dependencies (the Arch packages `install.sh` installs, also listed in both READMEs and `CONTRIBUTING.md`): `pyside6`, `util-linux`, `parted`, `ntfs-3g`, `ntfsprogs`, `dosfstools`, `polkit`, `7zip`, `grub`. Test-only: the fonts DejaVu Sans, Noto Sans and Adwaita Sans (Arch: `ttf-dejavu`, `noto-fonts`, `adwaita-fonts`; Ubuntu CI: `fonts-dejavu-core`, `fonts-noto-core`, `fonts-adwaita-sans`, `fontconfig`), `shellcheck`, `desktop-file-utils`, and QEMU for the integration boot checks.

The GUI tests (`tests/test_app.py`) need `PySide6`. The modules of `tests/`, all run by this command without root:

- `test_worker.py`: unit tests of the privileged worker with mocked commands (target and source safety checks, Btrfs multi-device members, ISO labels, the UEFI GPT and Legacy MBR layouts, GRUB chainloader arguments and checks, RAW write and read-back, copy and SHA-256 verification, NTFS mounting, cancel and a broken GUI pipe, the worker modes). Proof level: unit/mock.
- `test_app.py`: offscreen GUI tests (start-up and shutdown stability, closing while the first drive query runs gives no lsblk warning (T12), the GRUB availability check, the boot mode selector and the worker arguments it produces, the verification check box and the mode buttons, the diagnostics button and its read-only window: disabled while an operation runs, the copy puts exactly the shown text on the clipboard, and a report built from the GUI's own state holds no canary value; the target selection with fake lsblk answers: exactly one writable drive at start or after an empty list is selected, several select nothing (placeholder, start button disabled), a selected drive that disappears is never replaced by another one (also when one other drive remains, the list empties or a reused device name appears), a returning drive is reselected only by its stable key (serial number or WWN, size, model, vendor) and only if exactly one present drive has it, a drive without serial number and WWN or with a duplicate key is not reselected, a manual choice ends the notice, the Refresh button keeps the selection, and a drive that disappears behind the confirmation dialog stops the write before pkexec). `test_layout.py` and `test_i18n.py` also check the lost/reselected notices in every mode state at the tested sizes and with the pseudo-locale: the lost notice wraps in its own label (not elided, so the cut-off check covers it) in place of the detail and partition lines, and in the two-column layout the drive card then shares the right column with the progress card, so the log gives up the height; the first window on 2560x1380 and 1920x1020 work areas is not screen high.
- `test_ui_helpers.py`: the pure GUI helper functions (elapsed time).
- `test_desktop_polkit.py`: the GUI's handling of pkexec exit codes 126/127 without starting any process other than `pkexec` with the fixed wrapper and `lsblk`, the unchanged polkit action and wrapper (pinned hashes), and the `.desktop` file (standard keys, `desktop-file-validate`).
- `test_packaging.py`: the installer, the polkit action scope and the root wrapper, the single version source, the documented test commands against CI, that CI cannot pass the integration step or the unit step by skipping, that the GUI quality suites below are discovered, that every test module is described here, and that the installer installs every local module the GUI needs and no test helper. It also checks the project documents: the public `ROADMAP.md`, the internal `docs/progress.md` and the closed release sections in `docs/history/` exist, `ROADMAP.md` and `docs/progress.md` name no file outside the repository (`roadmap/`), and every relative link and anchor in the Markdown files of the repository root and `docs/` resolves (external `http`/`https` links are not checked, no network is needed; fenced code blocks are skipped). The bilingual documents (`BilingualDocumentTests`): README, CONTRIBUTING, ROADMAP and `docs/TESTING` exist in English and in Hungarian (`.hu.md`), each version starts with its language line, both versions have the same heading levels, identical code blocks and the same relative link targets (the `.hu` marker ignored), and the Hungarian versions link the Hungarian pairs; the test commands, the runtime packages, every test module, the minimum window size, the read-only manual QEMU check and the version are checked in both language versions where the English one is checked.
- `test_messages.py`: the worker message identifiers (`docs/MESSAGES.md`): an AST scan of every `emit()` call, `emit()` output with and without the new fields, the identifiers and arguments of every event in the six writer runs and on cancel and failure, and that the GUI ignores the new fields.
- `test_efi_test_app.py`: the headers and the code of the small test EFI program (`tests/integration/efi_test_app.py`) that the OVMF boot test puts where a Windows ISO keeps its x64 UEFI loader; it is built from bytes when the test runs, no binary is stored. Unit level only: whether the firmware runs it is shown by the OVMF integration test.
- `test_ci_test_summary.py`: `tests/ci_test_summary.py`, which turns the verbose unittest log of a CI step into a per-module table (run, passed, skipped, failed, errors) in the job summary, checks its counts against unittest's own totals and, for the integration step, fails on any skip.
- `test_install.py`: `install.sh` and `uninstall.sh` (T1) really run, as the normal user, into a temporary root (`BMK_INSTALL_ROOT`, marked with a `.bmk-test-root` file): exactly the expected files with their modes and the repository's bytes (the UEFI:NTFS image is downloaded only in the real mode), a second installation that removes an obsolete module and the leftovers of an interrupted run (staging directory swap), and an uninstall that removes everything of ours and keeps foreign files and the user's settings. An invalid root (no marker, a symlinked marker, `/`, a relative, symlinked, missing or `..` path) stops both scripts before any write or removal. Fake `sudo`, `pacman` and cache tools record any call: in test mode none runs, and the real system paths do not change. The real mode is checked by its first step (the `sudo` restart, stopped by the fake) and statically: its steps and their order, the install reason set with `pacman -D --asexplicit` for exactly the installed packages after `pacman -S`, and that these steps run only without `BMK_INSTALL_ROOT`. Proof level: script run into a temporary directory; owners are checked by the root run below, a real installation by the maintainer.
- `test_device_controller.py`: the drive handling controller (T3b, `bmk_gui/device_controller.py`) with a fake host instead of the main window, no process is started (`QProcess.start` is patched, a running query is a patched `QProcess.state`): the order of the host calls when the selected drive disappears and comes back, no status message while an operation runs, an exception raised in the host reaches the caller, no second lsblk query while one runs, stopping a query when an operation starts, killing and reaping a running query when the window closes, and that the signals of a killed query warn once (manual refresh) or log once (silent refresh) and later signals call nothing. On the real window: each of the five drive signals has exactly one receiver, emitting it runs the controller's slot, and the lsblk process and its timer belong to the controller. Proof level: unit/mock.
- `test_operation_lifecycle.py`: the life of a write operation in the main window as v0.6.0 has it (T4 characterization; the same file ran unchanged on v0.6.0 and after the operation code moved), and the B1 contract of the T4-fix. A harmless fake worker, a Python child started by the test, stands in for pkexec and the worker; the tests wait by spinning the event loop until a condition holds, a late signal comes through the event queue, and SIGINT is a real signal: cancel right after the start (the line waits in the pipe), cancel twice from code (asked twice, one line to the worker) and with the button (the second click is lost), close requests while the worker finishes (asked again, no second line, no „Elkészült”, the window closes at the end), late output signals after the end change nothing, Ctrl+C without and during an operation and when the worker ends before the poll timer acts on it, and a worker that fails to start (also while closing). After every round of the event loop the combinations the state map calls impossible are checked; since the T4-fix one of them is that the window is busy exactly while an operation's process exists (v0.6.0 never set the busy flag). The contract tests (`OperationContractTests`, they fail on v0.6.0) check that an lsblk reply that was in flight at the start does not enable Start during the operation, that a second start of the controller does not replace a running worker (the button state is not the safety boundary), and that a drive query running at the start is stopped without an error or a new device list. Two ends are recorded as they are and listed as deferred in `docs/progress.md`: a repeated `finished` runs the end again, and a late `FailedToStart` overwrites the status line. A third, cancel then `FailedToStart` leaving the cancel button at „Megszakítás folyamatban…”, is fixed (T12 of 0.7.0): the test now checks that the button is reset, and that the next start offers it with its normal text. Proof level: offscreen Qt with a real child process and real signals.
- `test_operation_controller.py`: the worker process handling controller (T4, `bmk_gui/operation_controller.py`) with a fake host instead of the main window, no process is started (`QProcess.start` is patched, or the process is never started): the order of the host calls at a successful, a cancelled and a failed end, and that a failed end while closing closes without a dialog; an exception raised in the host reaches the caller; a second close request sends no second cancel line; a close request cancels only if the user agrees; the start builds the `pkexec` process with the fixed wrapper and its arguments, as a child of the controller, and makes the window busy; and a start while a process exists changes nothing (T4-fix). On the real window: each of the five operation signals has exactly one receiver, emitting it runs the controller's method, the window has none of these methods, and the process, the elapsed-time timer and the terminal poll timer belong to the controller. Proof level: unit/mock.
- `test_diagnostics.py`: the diagnostic report (`diagnostics.py`, T3) with fake programs and fake system files, no real program is run (a guard fails the test if `subprocess.run` is reached): the fixed keys and their order, the program versions with `LC_ALL=C` as argument lists with a timeout and the states `not found`, `not installed (optional)`, `timeout` and `exit N`, the installed-copy comparison that names files and no path, the NTFS driver from the worker events, and the personal-data filter. A canary test puts a unique marker in every identifying value (user and host name, home, an image path with spaces and accents, model, serial number, WWN, labels, UUID, mount points, a by-id name, device paths) and checks that none of them reaches the report, also in the real error line `lsblk: /dev/disk/by-id/usb-<MODEL>_<SERIAL>-0:0: Nincs ilyen fájl vagy könyvtár` and when the unplugged drive is no longer listed; a line that keeps an identifier is replaced by `<removed>`. Static checks: standard library only, no network module, no package manager, no shell, no file writes. Proof level: unit/mock.
- `test_module_boundaries.py`: the module boundaries of the GUI code split out of `app.py` into the `bmk_gui` package (T2): the package never imports `app.py`, the worker or `bmk_worker`, has no relative or dynamic import and no `sys.path` change, its modules import each other without a cycle, `app.py` imports every `bmk_gui` module and only as a module (`from bmk_gui import devices`, calls qualified as `devices.human_size(...)`), and `bmk_gui/devices.py` uses no Qt. The source guards of the other test modules (no `sudo`, no fixed colours or fonts, the text scan) cover `app.py` and every `bmk_gui` file (`tests/gui_sources.py`). The device controller (T3b, `bmk_gui/device_controller.py`) calls the window only through the methods of its `DeviceHost` protocol, as direct calls, not signals of its own, and the five drive signals (`lsblk_process.finished`, `lsblk_process.errorOccurred`, `lsblk_timeout_timer.timeout`, `device_combo.currentIndexChanged`, `device_combo.activated`) are connected exactly once in the GUI code, in the controller. The operation controller (T4, `bmk_gui/operation_controller.py`) follows the same rules with the methods of its `OperationHost` protocol: its five signals (`process.readyReadStandardOutput`, `process.readyReadStandardError`, `process.finished`, `process.errorOccurred`, `elapsed_timer.timeout`) are connected exactly once, in the controller, to its own methods, and the terminal poll timer once, in `app.py`.
- `test_source_target.py`: the image stored on the selected target drive (T11, `devices.source_on_target`), checked before the password prompt. The detection runs on a fake `/proc/self/mountinfo` and a fake `os.stat`: a filesystem on a partition of the target, on the whole disk or on a LUKS or LVM layer of it, `fuseblk` with the partition's or an anonymous device number, btrfs, a bind mount, a symbolic link in the source path, the mount point chosen at a path component boundary, escaped (`\040`, `\011`, `\012`, `\134`) and accented mount points and sources; stacked mounts, a source given as `UUID=`, network filesystems, a device the lsblk tree does not know and every read error or exception are undecided and never block. The window tests use the real path (drive list refresh, source field, status line, `start_operation`): a certain collision disables the Start button and shows the text in the status line, `start_operation` checks again and never starts pkexec, a source or target change lifts the block, refreshes and other status texts do not, and a lost drive takes the status line. The GUI code does not import the worker.
- `test_window_size.py`: the saved window size and maximized state (T9): saved on an accepted close (not while an operation runs) in the settings file the window is given, with the normal size when maximized, and restored at the next start, also after the deferred fit; a saved size larger than the work area is limited, one below the minimum gives the minimum, missing or invalid values give the fixed start size; other keys of the file, the appearance among them, are kept; a window without a settings object neither reads nor saves (two windows in one process are independent); a size saved on a large screen, then a small and a large work area: always inside the work area and never below the minimum; `main()` gives the window the theme's settings file. Each test uses its own temporary settings file. Proof level: offscreen Qt.
- `test_writer_fingerprint.py`, `test_theme.py`, `test_layout.py`, `test_i18n.py`: see the next section.

In CI the unit step fails if any test is skipped (`OK (skipped=…)`), so a missing tool or font cannot silently weaken the GUI, layout or packaging checks. CI also lints the shell scripts:

```bash
shellcheck -S warning install.sh uninstall.sh bootmediakit-worker
```

### Writer fingerprint, theme, layout and pseudo-locale tests (0.4.0)

All of them run in the normal `unittest discover -s tests` run, without root.

- **Writer fingerprints (`tests/test_writer_fingerprint.py`):** each frozen writer runs through `worker.main()` against files, with a fake command runner; the normalised timeline must match `tests/fixtures/writer_fingerprints/`. See `docs/INVARIANTS.md` A6 before changing a golden file; `BMK_UPDATE_WRITER_FINGERPRINTS=1` rewrites them and fails on purpose. Proof level: unit/mock.
- **Theme (`tests/test_theme.py`):** contrast of every colour-token pair (4.5:1 text, 3:1 large text and indicators) on light, dark, high-contrast and desktop-like palettes; system detection, dark fallback, the quick switch and its `QSettings` persistence (a temporary file, never the user's configuration); the fixed light palette equals Fusion's light palette and stays light under a dark Qt colour scheme (KDE-like and adw-gtk3-dark-like desktops); the switch matrix (`ThemeSwitchMatrixTests`): every mode pair in both directions on a light, a Breeze-like dark and an adw-gtk3-dark-like system, with DejaVu Sans and Noto Sans, gives the same window as a fresh start (grab, every widget's palette, style sheet, tooltip), also after a system scheme change while running; every widget is polished again on every switch; Qt's colour scheme override is never called; the results on a dark KDE-like desktop are unchanged. The check box (T10, `CheckBoxContrastTests`): under the Fusion style its frame and its check mark reach 3:1 against their background with the own light and dark palettes and with a light and a dark system palette, also with keyboard focus, drawn offscreen through the window's own check box; a switch to dark and back gives the frame of a fresh start; under another style (here "Windows") the check box is drawn exactly as that style draws it. The system palettes are simulated; the real gtk3 and KDE platform themes were checked by hand offscreen (`QT_QPA_PLATFORMTHEME=gtk3` with adw-gtk3 6.5 and isolated GNOME settings, `QT_QPA_PLATFORMTHEME=kde`), not in CI.
- **Layout (`tests/test_layout.py`):** offscreen windows at the minimum size and at 1024×600, 1280×720 and 1366×700 logical pixels with 9 and 10 pt fonts, in every visible state (`UI_STATES`: RAW, Windows without ISO, Windows UEFI, Windows Legacy, with and without the "Legacy nem elérhető" hint) and with the real client size checked: no page scrollbar, no cut-off text on any visible button, label or combo box (`cut_off_texts`; elided labels excluded), every key control visible, inside the viewport and not overlapping another; the log scrolls inside; below the minimum (and with a 14 pt font at the minimum) the page scrolls and every control can still be scrolled into view; a run with `QT_SCALE_FACTOR=1.25` gives the same logical result.
- **Translatable texts and pseudo-locale (`tests/test_i18n.py`, helpers `tests/text_scan.py` and `tests/pseudo_locale.py`):** an AST scan of `app.py`, `theme.py` and `ui_helpers.py` fails on any user-visible text literal outside `tr()` unless it is one of the texts from before 0.4.0 listed in `tests/fixtures/legacy_untranslated_texts.json` (142 texts, 145 when the list was made; the list may only shrink, 0.8.0 converts them); every `tr()` argument must be a plain literal. The pseudo-locale makes every text about 40 % longer with accented letters, through a `QTranslator` for `tr()` texts and by replacing the older texts on the widgets, keeping markup and `{placeholders}`. With it, in every UI state and with 9 and 10 pt fonts: from 1024×600 up there is no page scrollbar and the full layout checks pass; at the 880×550 minimum the two columns stay, there is no horizontal scrollbar and no overlap, and every key control can be scrolled fully into view (the vertical scroll fallback is allowed there; approved deviation, see `docs/history/0.4.0.md`). The pseudo-locale is a deliberate exaggeration, not a translation.
- **Target state after the worker ends (`tests/test_target_state.py`):** fail-closed (INVARIANTS B3). The event order of the six writer runs is read from the fingerprint golden files (read only); the worker is made to end after every event (118 points) in five ways (killed by SIGINT, SIGKILL or SIGTERM, exit 1 or 130 without a closing event): the GUI never says that the target was not changed and always shows the "unknown, may be partial" text (`gui.result.target_unknown`), also when the RAW writer dies during `wipefs`, whose event still says `target_modified: false`. A closing event (cancelled or failed) with a normal exit is trusted in both directions; a crash after it is not; a worker that never started is "untouched"; success stays success. The text that the target was not touched because it disappeared (`gui.result.target_gone`) appears only after a regular closing event with `target_modified: false`, a normal exit and a target path that no longer exists; with an existing path, a crash after the closing event, no closing event, a change before the error, a cancellation or a worker that never started it does not. The GUI text identifiers in `docs/MESSAGES.md` and `gui_text()` must match. Proof level: unit (GUI offscreen, events from the golden files, no worker process).
- **Ctrl+C in the terminal (`tests/test_terminal_interrupt.py`):** the real `main()` runs in a separate Python process with a shell in place of pkexec: it prints a password prompt, then the GUI and the shell get SIGINT together, like a terminal's process group. The program must exit with 130 without SIGSEGV or a `KeyboardInterrupt` traceback, the `finished` slot must run, the shell must stop on SIGINT and no dialog may open; also with the window closed at the same moment and without a running operation. The SIGINT handler only sets a flag, and the timer acts on it on the confirmed-close path. After Ctrl+C during an operation one line goes to the terminal (stderr), saying no more than the GUI's fail-closed target state: at the password prompt the worker never started ("a célmeghajtóhoz nem nyúltunk"), after the worker started without a closing event "A célmeghajtó részleges állapotban maradhat."; without an operation nothing is printed. Proof level: offscreen Qt with a real child process and real signals; not a polkit agent or a real pkexec.
- **Wrapping check box (`tests/test_app.py`):** the verification option is a text-less `QCheckBox` with a wrapping buddy label: a click on the label toggles it and gives the box focus, Space works on the box, the accessible name is the full text in both modes, a disabled box disables the label (disabled text colour at least 3:1 against the panel on the light and dark palette), and the setting still reaches the worker argument.

Since T8 of 0.7.0 the minimum window size is no longer fixed: the program measures it at run time on a hidden instance of its window (`measure_minimum` in `app.py`), from the states that lead the worst case, with the current font; with a 15 px Noto Sans font it is 812×605 logical pixels (`MeasuredMinimumTests` and the T8 tests in `tests/test_layout.py`). The rest of this paragraph describes the fixed minimum of 0.4.0. The minimum window size, 880×550 logical pixels (`MIN_WINDOW_WIDTH`/`MIN_WINDOW_HEIGHT` in `app.py`), was measured offscreen for the two-column layout at 880 px width in every visible state of the window: RAW, Windows without a recognised ISO, Windows UEFI, Windows Legacy, RAW and Windows with the "Legacy nem elérhető" hint, always with the danger warning shown. With the compact spacing tightened in T5 they need at most 524 px of height with a 9 pt and a 10 pt font (Noto Sans 524 px, DejaVu Sans 514 px); before that change 548 px. The first value, 880×540, had been measured in the start-up state only; after a mode change the page scrolled at it. The layout tests run in all these states (`UI_STATES` in `tests/test_layout.py`) and check the real client size of the window. 880×550 fits a 1280×800 screen at 125 % scaling (1024×640 logical) with a 44 px panel and a 40 px window frame (at most 556 px), so only 6 px are left; the desktop checks therefore measure it on KDE Plasma and XFCE. Offscreen measurements depend on the fonts of the machine: the layout and pseudo-locale tests therefore run with DejaVu Sans (wider; with it the T5 CI failure could be reproduced exactly) and Noto Sans, both must be installed (Ubuntu: `fonts-dejavu-core`, `fonts-noto-core`, `fontconfig`; Arch: `ttf-dejavu`, `noto-fonts`), and a missing one is an error, not a skip; CI installs and checks them. Desktop checks record the Qt logical work area, the desktop, Qt/PySide6 version, X11/Wayland, theme and scale. On Wayland Qt does not know the panels: `QScreen.availableGeometry()` equals the whole output (measured on GNOME 51.1 by the maintainer and on KDE Plasma on the development machine). When that is the case, the window keeps `WAYLAND_PANEL_RESERVE` = 60 logical px of height free (`ui_helpers.py`). It was 48 px (KDE Plasma's default 44 px panel plus 4 px, an estimate); it became 60 px after the maintainer's KDE log showed that KWin keeps 58 px free (`configure_bounds`, see below), with the maintainer's approval. It also covers GNOME's top bar (about 32 px in the maintainer's log); for other desktops and panel sizes it is still an estimate. Measured offscreen at a 1020×576 logical output (GNOME at 133 %), every UI state, DejaVu Sans and Noto Sans, 9 and 10 pt, at the real client size: with no frame (client 1020×516) the two-column layout stays and scrolls at most 8 px (Noto Sans 9 pt; 1 px with Noto Sans 10 pt, none with DejaVu Sans); with the 33 px frame of the VM (client 987×483) it scrolls at most 7 px with DejaVu Sans 9 pt, 31 px with DejaVu Sans 10 pt, 41 px with Noto Sans 9 pt and 34 px with Noto Sans 10 pt (with 48 px: none, 19, 29 and 22 px). No text is cut off, no horizontal scrollbar. On KDE Plasma at 1280×720 (client 1280×660) and at 120 % (1067×540) there is no scrolling with either font. The maintainer accepted the extra scrolling on GNOME at 133 %. The tests (`WaylandScaleChangeTests`, `UsableWorkAreaTests` in `tests/test_layout.py`) simulate the screen by patching `QScreen` and emit the real signals; the real compositor's answer is checked by the maintainer.

### Desktop test matrix (0.4.0)

The GUI must work the same under KDE Plasma, GNOME, XFCE, Cinnamon, MATE, LXQt and other Qt-capable sessions. The writer does not depend on the desktop, so a desktop needs no full write regression; the mandatory items of `docs/REGRESSION_CHECKLIST.md` are run on the main computer before a release. Only results reported by the maintainer are recorded here; everything else is "not tested".

Record for every check: desktop environment and version, distribution, Qt and PySide6 versions, X11 or Wayland, theme (light, dark, high contrast), display resolution and scale, the Qt logical work area and the system font. The logical work area and font, without root:

```bash
python3 -c 'from PySide6.QtWidgets import QApplication; a=QApplication([]); s=a.primaryScreen(); print(s.availableGeometry(), s.devicePixelRatio(), a.font().family(), a.font().pointSizeF())'
```

What to check: colours and automatic light/dark following, the sun/moon switch and restoring "Rendszer / Automatikus", the polkit dialog, the file dialog, the icon in the window, task bar, menu and window switcher, and at 1280×800 and 1366×768 with 100 % and 125 % scale no page scrollbar (with 150 % and 200 % and a larger font: nothing cut off or covered); the 880×550 minimum on KDE Plasma and XFCE (only 6 px to spare at 1280×800 with 125 %); after start-up: moving the window to a smaller monitor, undocking a laptop, and changing the resolution or scale while the program runs: the window stays inside the screen and "USB elkészítése" and "Megszakítás" stay reachable.

| Desktop | Theme | Session | Status |
|---|---|---|---|
| KDE Plasma (CachyOS, main computer) | light and dark | Wayland | reported: live theme switching (light, dark, automatic, manual light on the dark desktop), resolution/scale changes, moving the window to the smaller monitor, 1280×800 and 1366×768 at 100 % and 125 %, the 880×550 minimum at 1280×800 with 125 % (work area and frame not recorded) *(Later (2026-11-27): the monitor offers no 1280×800; the 880×550 point was measured at the stricter 1280×720 with 125 % (logical 1024×576).)*, polkit dialog, file dialog, icons; 150 % and 200 % with a larger font, the state without GRUB (Legacy disabled, enabled again with GRUB) and a monitor unplugged while the program runs (the maintainer's test table, 2026-11-27). Recorded (2026-11-27, on the main computer at the maintainer's request): Plasma 6.8.3 (KWin 6.8.3, KDE Frameworks 6.32), Breeze Dark, polkit agent polkit-kde, system font Noto Sans 10 pt, Qt colour scheme dark, two outputs 2560×1440 and 1920×1080 whose Qt work area is the whole output; no Plasma X11 session is installed. The 880×550 minimum: the DP-1 monitor offers no 1280×800, so it was checked at the stricter 1280×720 with 125 % (1024×576 logical): the window fits, no page scrollbar; work area and frame not recorded for that setting (maintainer's report, 2026-11-27). The write tests of `docs/REGRESSION_CHECKLIST.md`: reported (see below). Pending: the remaining pixel value |
| GNOME, GTK theme `adw-gtk3-dark` | automatic (`color-scheme` default / prefer-dark / prefer-light), manual light and dark | Wayland only (the GNOME in the VM has no X11 session) | reported: automatic mode with `color-scheme` default, prefer-dark and prefer-light as expected, manual and automatic switching in every pair, the runtime scale change at 1360×768 (100 % → 133 %); cancel during the password prompt: not applicable on GNOME, the agent's dialog is modal, so Megszakítás and closing cannot be pressed during the prompt (approved by the maintainer, 2026-11-27); the correct-password branch was measured on XFCE; the polkit dialog, file dialog and icon in the dock and the overview: reported (the maintainer's test table, 2026-11-27). Recorded (2026-11-27, `6f83a86`): GNOME Shell 51.1, GTK theme `adw-gtk3-dark` with `color-scheme` prefer-dark when recorded, system font Adwaita Sans 11 pt, Qt work area 1964×1103 (the whole output), Qt colour scheme dark; the information script found no separate polkit agent process |
| GNOME, GTK theme `Adwaita` | automatic (`color-scheme` default / prefer-dark / prefer-light), manual light and dark | Wayland only (the GNOME in the VM has no X11 session) | reported: automatic mode with `color-scheme` default, prefer-dark and prefer-light as expected, manual and automatic switching in every pair, the runtime scale change at 1360×768 (100 % → 133 %); cancel during the password prompt: not applicable on GNOME, the agent's dialog is modal, so Megszakítás and closing cannot be pressed during the prompt (approved by the maintainer, 2026-11-27); the correct-password branch was measured on XFCE; the polkit dialog, file dialog and icon in the dock and the overview: reported (the maintainer's test table, 2026-11-27). Recorded (2026-11-27, `6f83a86`): GNOME Shell 51.1, GTK theme `adw-gtk3-dark` with `color-scheme` prefer-dark when recorded, system font Adwaita Sans 11 pt, Qt work area 1964×1103 (the whole output), Qt colour scheme dark; the information script found no separate polkit agent process |
| XFCE 4.20 (xfce4-session 4.20.4), VM | light and dark (GTK theme `adw-gtk3-dark`) | X11 | reported (the maintainer's test table, 2026-11-27): start and polkit password prompt, light and dark system theme with automatic mode, manual light/dark and back to automatic, file dialog and icons, 1280×800 and 1366×768 at 100 % and 125 % without a page scrollbar, the 880×550 minimum at 1024×640 logical (the logical size of 1280×800 at 125 %; measured: work area 1024×613, window 880×550, frame 890×584, 29 px to spare, no scrollbar), resolution change while running; Megszakítás during the password prompt with the graphical agent, then Mégse, and then the correct password (see below). Recorded: polkit agent polkit-gnome, system font Sans 10 pt, Qt work area 1920×1053 at 1920×1080 (y = 27), Qt colour scheme dark |
| Cinnamon 6.8.2, VM | light and dark (GTK theme `Adwaita` when recorded) | X11 | reported (the maintainer's test table, 2026-11-27): start and polkit password prompt, light and dark system theme with automatic mode, manual light/dark and back to automatic, file dialog and icons, 1280×800 and 1366×768 at 100 % and 125 % without a page scrollbar, resolution change while running. Recorded: system font Adwaita Sans 11 pt, Qt work area 1964×1063 at 1964×1103, Qt colour scheme light; the information script found no separate polkit agent process (the password prompt appeared) |
| LXQt | system default | not recorded | reported (the maintainer's test table, 2026-11-26): start and polkit password prompt, light and dark system theme with automatic mode, manual light/dark and back to automatic, file dialog and icons, 1280×800 and 1366×768 at 100 % and 125 % without a page scrollbar, resolution change while running; recorded: system font DejaVu LGC Sans 12 pt, Qt work area 1920×1048 |
| MATE 1.28 (mate-session 1.28.2), VM | light and dark (GTK theme `BlackMATE` when recorded) | X11 | reported (the maintainer's test table, 2026-11-27): start and polkit password prompt, light and dark system theme with automatic mode, manual light/dark and back to automatic, file dialog and icons, 1280×800 and 1366×768 at 100 % and 125 % without a page scrollbar, resolution change while running. Recorded: polkit agent polkit-mate, system font Sans 10 pt, Qt work area 1920×1029 at 1920×1080 (y = 26), Qt colour scheme dark |
| Openbox, no polkit agent (VM, via SDDM) | system default | X11 | reported: clear error dialogs, the cancel and close texts during the password prompt, Ctrl+C handled without a crash, exit code 130 (measured 2026-11-27; closing the window at the same moment not measured); pkexec's textual agent fails with the correct password (upstream polkit, see below) |

Reported by the maintainer on 2026-11-25, KDE Plasma, Wayland, CachyOS, `dev/0.4.0` before the T5 changes:

- 32" 2K monitor at 100 % and 130 % scale: the window resizes dynamically, no page scrollbar; at 130 % the single-column layout still fits.
- 22" 1920×1080 monitor at 100 %: works; at 120 % the layout switches to two columns; no page scrollbar at 120 % and 130 %.
- Found: the menu arrow of the sun/moon button covered the icon. Fixed (`f4f898c`); not re-checked on the desktop yet.
  - Later (2026-11-26): confirmed on KDE Plasma and GNOME (quick switcher and restoring the system following).
- Not recorded: Plasma, Qt and PySide6 versions, the logical work area, the system font.
- Not tested yet on the main computer: the manual light mode on the dark KDE desktop (with the old code it showed Fusion's dark palette, measured offscreen with the KDE platform theme; fixed in `20a7d98`), then back to automatic and dark in every direction.
- Not tested yet: a laptop screen (1280×800, 1366×768), the 880×550 minimum on KDE Plasma and XFCE, a monitor, dock or resolution/scale change while the program runs, the other desktops, a session without a polkit agent, automatic theme following and restoring the system mode, and the layout after the T5 changes (tighter compact spacing, wrapping mode buttons and check box).

Reported by the maintainer on 2026-11-25, GNOME 51.1, Wayland, CachyOS in VirtualBox, `dev/0.4.0` at `55a212d`, at 1280×800 (100 % and 125 %), 1366×768 (133 %) and 1920×1080 (125 %):

- With the GTK theme `adw-gtk3-dark` and `color-scheme` `prefer-light`, Qt reports `ColorScheme.Dark` (`QT_QPA_PLATFORMTHEME` empty, platform `wayland`), so the automatic mode is dark while GNOME's own settings and libadwaita applications are light. With the GTK theme `Adwaita` Qt reports `Light` at once, and the window switches to light while running, and back to dark with `adw-gtk3-dark`; both looked correct. Qt follows the GTK theme name here, not GNOME's `color-scheme` (open finding A).
- Switching between manual "Sötét" and "Rendszer / Automatikus" while the automatic mode is also dark mixes the colours: the text colours change, the window and panel colours do not, and the text is hard to read. Other switches (automatic light ↔ automatic dark, manual light ↔ dark) were correct (open finding B).
- At 1366×768 with 133 %, changing the scale while the program runs leaves the bottom of the window (the button row) off the screen; after a restart it fits. Changing the scale while running at 1280×800 (100 % / 125 %) and 1920×1080 (125 %) was correct (open finding C).
- To be re-tested after the fixes: both GTK themes, automatic mode with `color-scheme` default, prefer-dark and prefer-light, every manual/automatic switch pair, and the scale change while running.
- Fixes since then, not yet re-tested on GNOME (finding B stays open until the maintainer reports): the manual light mode is light under a dark Qt colour scheme (`20a7d98`), and the appearance is applied one way and completely on every switch, without Qt's colour scheme override (`a031391`). Finding A is kept as a documented limitation (READMEs). Finding C: the diagnostic log showed that every signal arrives, but Qt reports the whole 1020×576 output as the work area on Wayland; fixed by the Wayland reserve (see above), not yet re-tested on GNOME or KDE.

Reported by the maintainer on 2026-11-26, KDE Plasma, Wayland, CachyOS (main computer), `dev/0.4.0` (commit not recorded), at 1440p, 1080p, 1280×960 and 1280×720, each at 100 % and 120 % scale:

- Switching the system theme between Breeze and Breeze Dark while the program runs: in automatic mode the window follows at once.
- Manual switches inside the program: no mixed colours and no drawing errors.
- In a manual mode a system theme change recolours only the window frame (drawn by the desktop); the program stays in the manual mode. This is the expected behaviour.
- Finding: at 1280×720 with 120 % (about 1067×600 logical) the bottom of the window is slightly cut off; the buttons are visible and clickable, no page scrollbar appeared. The maintainer considers it cosmetic because the buttons are usable; at 1280×800 it is correct. Analysis open (`docs/history/0.4.0.md`).
- Not reported separately: each switch direction (for example manual "Világos" on the dark desktop, then back to automatic and dark), a scale change while the program runs, the Plasma, Qt and PySide6 versions and the system font.
- Answer to a question, same day: the slightly cut-off bottom is visible right after starting at 1280×720 with 120 %; the maintainer does not mind it and expects nobody to use such a small resolution with this scale. After changing the resolution or the scale while the program runs, the window stays in the single-column layout and its whole bottom is missing.

Diagnostic logs of the maintainer, 2026-11-26, same machine (a diagnostic script outside the repository: the program's own resize calls with their callers, every resize event with its size, and `WAYLAND_DEBUG=1`):

- Change while running, 2560×1440 → 1280×720 (scale stays 100 %) and 100 % → 120 %: KWin sends `xdg_toplevel.configure(880, 900)`, the size from before the change, in the same batch as the output change (`wl_output.mode`, `scale`), without new `configure_bounds`. The program fits the window first (`adapt_to_screen`: 880×672, then 880×552); 1 ms later Qt applies the queued configure (`ack_configure`, a spontaneous resize event 672 → 900, 552 → 900). The program made no resize call in between and gets no further signal, so the window stayed 900 px high on a 720 or 600 px output with the buttons outside the screen. Our code did not cause the 900; the compositor did. Fixed by the size guard (`COMPOSITOR_RESIZE_GUARD_MS`, `COMPOSITOR_RESIZE_CORRECTIONS` in `app.py`; `CompositorRestoresSizeTests` in `tests/test_layout.py`): on Wayland, for 2 s after fitting the window to a changed work area (restarted after each correction), a resize that does not come from the program and is larger than the work area is undone, at most twice per change; a fitting resize from outside ends the watch; maximized and full-screen windows, later resizes by the user and X11 are left alone. The 2 s limit is about 2000 times the measured delay and leaves room for a slow or busy machine (a VM). Not yet re-tested on the desktop.
- Start-up at 1280×720 with 120 %: KWin sends `configure_bounds(1067, 542)` with `configure(0, 0)`, and Qt limits the window to 960×542 itself, below the 880×550 minimum. At start-up at 2560×1440 the bounds were 2560×1382. KWin therefore keeps 58 logical px of height free on this machine (the output height minus the bounds); the program's Wayland reserve (`WAYLAND_PANEL_RESERVE`) is 48 px. KWin sends the bounds only at start-up, not after a change while the program runs, so there the reserve stays an estimate.
- Remaining difference after the fix (computed from the code and the logged values, not measured on the desktop): at start-up none, Qt follows KWin's bounds. After a change while running the window was fitted to the usable area with the 48 px reserve: client height 672 at 1280×720 and 552 at 1067×600 (Qt reports no frame for the server-side decoration on KDE Wayland), 10 px more than KWin's bounds (662 and 542). With the 60 px reserve (below) it is 660 and 540, 2 px less than KWin's bounds (computed). On the desktop the maintainer reported the bottom fully visible at 1280×720 with 120 %, at start-up and after a change while running; the remaining pixel value itself was not measured on KDE, nor on GNOME at 1360×768 with 133 %.

Re-tested by the maintainer on 2026-11-26 after the size guard (`741d0d4`): on KDE Plasma (Wayland) the resolution and scale change while the program runs (2560×1440 → 1280×720, then 100 % → 120 %) and on GNOME (Wayland, 1360×768, 100 % → 133 % while running, then a restart) the window is correct; on KDE only the few pixels coming from the reserve are missing at the bottom. The maintainer approved raising the reserve to 60 px, accepting a page scrollbar on GNOME at 133 % with a window frame.

Reported by the maintainer on 2026-11-26 after raising the reserve to 60 px (`33f7bc5`): on KDE Plasma (Wayland) at 1280×720 with 120 % the bottom of the window is fully visible in every case, at start-up and after a change while the program runs.

Reported by the maintainer on 2026-11-26, GNOME in the VM, after the one-way appearance fix (`a031391`): switching the colour modes no longer mixes the colours in any case; finding B is closed. Not reported separately: which GTK themes and `color-scheme` settings were used.

Reported by the maintainer on 2026-11-26, Openbox in the VM (no polkit agent; pkexec's own textual agent asks in the terminal), program started from a terminal:

- Ctrl+C at the password prompt: no crash; the terminal line appeared. The exit code was not measured.
- Megszakítás button and the window's X during the password prompt: the status line "Megszakítás kérve; a hitelesítés után érvényesül." and the button text "Megszakítás folyamatban…" appear; the window stays open until the password step ends (the approved plan A).
- Wrong password without a pending cancel: the dialog "A hitelesítés nem sikerült" (pkexec 127, the target was not changed) appears; the program does not quit silently.
- Closing the window or Megszakítás during the password prompt: the confirmation appeared; with a pending cancel and a wrong password, and with a pending cancel and the correct password, the program showed an error dialog and the USB drive stayed unchanged (`lsblk -f`: `sdb1` still the earlier Linux Mint ISO, `iso9660`). Starting without a polkit agent gave a clear error dialog.
- Environment finding, not a program error: in this VM (Openbox via SDDM, no graphical polkit agent, active logind session) pkexec's own textual agent fails with the correct password also without the program: plain `pkexec true` and `pkexec true </dev/null` both end with "==== AUTHENTICATION FAILED ====" and exit code 127, while `sudo` accepts the same password and the faillock table is empty. The journal shows `polkit-agent-helper-1: error response to PolicyKit daemon: ... No session for cookie` and polkitd "FAILED to authenticate"; a real wrong password shows a `pam_unix` authentication failure instead. The maintainer identified it as a known upstream polkit issue with the textual agent (https://gitlab.freedesktop.org/polkit/polkit/issues/17). So the earlier "cancel and correct password" failure says nothing about the cancel path; the full check (Megszakítás during the password prompt, then the correct password: the worker stops on the cancel, exit 130) is pending under GNOME with a graphical agent. The program's close and cancel paths only write the `cancel` line to pkexec's standard input and close it (checked with the real window and a shell in place of pkexec: no terminate, kill or signal); the cancel protocol is unchanged.
  - Later (2026-11-27): measured on XFCE with a graphical agent; not applicable on GNOME (the polkit dialog is modal).
- Ctrl+C: the exit code 130 was not measured.

Reported by the maintainer on 2026-11-27, the `docs/REGRESSION_CHECKLIST.md` writes on the main computer with disposable USB drives, installed program `6f83a86` (the program files have not changed since):

- Linux RAW, Linux Mint 22.3 XFCE ISO: the read-back verification completed; the drive boots in UEFI and in Legacy BIOS mode.
- Windows UEFI (GPT), Windows 11 26H2 ISO: the verification completed; the drive boots.
- Windows Legacy (MBR/BIOS), the same ISO: the verification completed; the drive boots in Legacy/CSM mode, and on the maintainer's computer also in UEFI mode (known and documented since 0.3.0: firmware that reads NTFS).
- On a faulty USB drive, in Linux RAW mode with the Linux Mint ISO, the write succeeds and the read-back verification reports an error, which is the correct behaviour.
- The main computer starts normally after the tests (its own boot loader is untouched).
- Without the `grub` package the Legacy value is disabled with its hint, and it can be chosen again after reinstalling `grub` (item 5).
- Not recorded: the `sfdisk -d`, `wipefs` and `lsblk` output, how far Windows Setup got, and on which computer or firmware each drive booted (apart from the Legacy drive in UEFI mode).

Reported by the maintainer on 2026-11-27, KDE Plasma (Wayland), main computer, installed program `6f83a86` (checked against the repository):

- 150 % and 200 % scale with a larger font: nothing cut off or covered (test table).
- Without the `grub` package the Legacy value is disabled with its hint; after installing `grub` again it can be chosen (test table; REGRESSION_CHECKLIST item 5, optional for this release).
- A monitor unplugged while the program runs (in place of undocking a laptop): the window moved to the other monitor in one piece; everything was visible and could be clicked.
- The minimum-size measurement script ran at 1024×576 logical with a device pixel ratio of 2.0, not at 1280×800 with 125 % (1024×640): Qt work area 1024×576 (the whole output), the program's usable area 1024×516 with the 60 px Wayland reserve, so the minimum followed it to 880×516; no page scrollbar; the frame is unknown to Qt on Wayland. The measurement at 1280×800 with 125 % is still to be done.
- Later the same day: the DP-1 monitor offers no 1280×800 mode, so the 880×550 minimum was checked at the stricter 1280×720 with 125 % (1024×576 logical): the window fits, no page scrollbar. The Qt work area and the size with the frame are not recorded for that setting; the script's output file was rewritten at that time but still shows 1024×576 logical with a device pixel ratio of 2.0, not 1.25, so it is not taken as that measurement.
- The unit and offscreen GUI tests (384, OK) and the loop-device integration tests as root (10, OK, none skipped) passed on the maintainer's machine; the commit was not stated, the program files are identical to `6f83a86` (no non-documentation change since).

Reported by the maintainer on 2026-11-27, XFCE 4.20 (X11) in the VM, installed program `6f83a86`, minimum-size measurement at 1024×640 logical (device pixel ratio 1.0): Qt work area 1024×613 (+0+27, a 27 px panel), window at its minimum 880×550, with the frame 890×584 (left 5, top 29, right 5, bottom 5), 29 px of height to spare, the frame inside the work area, no page scrollbar.

Reported by the maintainer on 2026-11-27, Openbox in the VM (no polkit agent), started from a terminal as `bootmediakit; echo $status`:

- Ctrl+C at the textual "Password:" prompt: no crash (earlier SIGSEGV), exit code 130 (`echo $status` printed 130), and the terminal line "BootMediaKit: megszakítva (Ctrl+C). A háttérfolyamat nem indult el, a célmeghajtóhoz nem nyúltunk." appeared.
- Not measured: closing the window at the same moment as Ctrl+C.
- At start-up the output showed "qt.svg.draw: The requested buffer size is too big, ignoring" four times. A known, cosmetic warning that does not block the release; its cause is not investigated (low priority, `docs/history/0.4.0.md`).

Common to the XFCE, Cinnamon and MATE rows (the information script in the maintainer's test table, 2026-11-27): CachyOS in a VM, kernel 7.3.6-1-cachyos, X11 (Qt platform `xcb`), PySide6 6.12.0, Qt 6.12.1, Python 3.14.10, device pixel ratio 1.0, `dev/0.4.0` at `b2811dc` when the script ran; the scale and display values of the individual checks are in the table rows, not recorded here.

Reported by the maintainer on 2026-11-27, XFCE 4.20 (X11) in the VM with a graphical polkit agent (polkit-gnome), commit not recorded:

- Megszakítás during the password prompt, then Mégse in the polkit dialog: pkexec returns 126 ("Request dismissed"); the program says "A jelszókérő ablakot bezártad vagy megszakítottad, ezért a művelet nem indul el. A célmeghajtóhoz nem nyúlunk.", the log and the status line show the cancel, and "A célmeghajtót nem módosítottuk." appears. No crash. This is the expected behaviour.
- Megszakítás during the password prompt, then the correct password: the disk was not changed (the maintainer's check). This is the branch that could not be measured without an agent because of the textual agent's known polkit issue (above).
- Not measured: the exit code (130) and the worker's exact closing message.
- **A single measurement, not a guarantee:** stopping before the target is changed is expected but not strictly guaranteed, because the worker reads the `cancel` line on a separate thread (deferred, `docs/history/0.4.0.md`).
- Under GNOME the graphical agent's dialog blocks the program window during the password prompt (the maintainer's test table): Megszakítás and closing cannot be pressed there; the correct password starts the operation, refusing the prompt shows the authentication error dialog and nothing is written. Approved by the maintainer (2026-11-27): the cancel check is not applicable on GNOME; the correct-password branch was measured on XFCE. The program's texts and code do not change; the user guide of the documentation phase (0.9.3) describes it (`docs/history/0.4.0.md`, deferred).

### ISO test set (0.5.0)

The Windows 7, 8 and 8.1 installer ISOs that 0.5.0 is checked with. A successful Windows 10/11 result does not prove that these older installers work; a combination counts as supported only after it has been tested on its own and recorded here, and until then it is "not tested". This table lists the images; it records no test result.

The maintainer supplied the images and their data (size, hashes, volume label, the image list of `sources/install.wim`, the boot file lists). The size and the hashes were recomputed on 2026-11-28 and match. The `install.wim` sizes and the root, `boot/` and `efi/` file lists were read with `7z l -slt` and match the maintainer's lists. BootMediaKit's Windows modes copy the ISO files to NTFS, so the FAT32 file size limit (4294967295 bytes) does not apply; the `install.wim` size is recorded because the I5 image is above it. The test machine or VM is filled in by the maintainer before the physical tests. For I5 only the fields shown are published.

| ID | Image | Size (bytes) | SHA-256 | Volume label | Editions (`install.wim`) | Architecture | Language | Build / SP build | `install.wim` (bytes) | `efi/boot/` | Source | Test machine / VM |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| I1 | `hu_windows_7_professional_with_sp1_x64_dvd_u_676942.iso` | 3190636544 | `b74f5bb14a5f829a4a22e64916b1e72c7e29feb6b7d5eca9bd533d4b58e3a660` | `GSP1RMCPRXFRER_HU_DVD` | 4: HomeBasic, HomePremium, Professional, Ultimate | x86_64 | hu-HU | 7601 / 17514 | 2818254332 | missing; `efi/microsoft/boot/` and a root `bootmgr.efi` are present | MSDN-origin image from a third-party archive; Microsoft hash not independently verified | |
| I2 | `hu_windows_7_professional_with_sp1_x86_dvd_u_677080.iso` | 2431600640 | `fb2b96e062a200a7661417d72ff8876bd7261a111898c2d420f40d75c5d2f432` | `GSP1RMCPRFRER_HU_DVD` | 5: Starter, HomeBasic, HomePremium, Professional, Ultimate | x86 | hu-HU | 7601 / 17514 | 2110265315 | missing; no root `bootmgr.efi` | MSDN-origin image from a third-party archive; Microsoft hash not independently verified | |
| I3 | `hu_windows_8.1_with_update_x64_dvd_4048260.iso` | 4078424064 | `16e2f6c331105ee5ea1f78da258f5c610ce097a1fe292467ad2b9f4b4562fe67` | `IR3_CCSA_X64FRE_HU-HU_DV9` | 2: Professional (Windows 8.1 Pro), Core (Windows 8.1) | x86_64 | hu-HU | 9600 / 17031 | 3445684103 | `bootx64.efi` | MSDN-origin image from a third-party archive; Microsoft hash not independently verified | |
| I4 | `hu_windows_8.1_with_update_x86_dvd_4048162.iso` | 3031533568 | `77021d1967fe253f45e5cbef10c3fe3dd1ed193f52ae84297c444dbc8761f53e` | `IR3_CCSA_X86FRE_HU-HU_DV9` | 2: Professional (Windows 8.1 Pro), Core (Windows 8.1) | x86 | hu-HU | 9600 / 17031 | 2561703540 | only `bootia32.efi` | MSDN-origin image from a third-party archive; Microsoft hash not independently verified | |
| I5 | third-party integrated Windows 7 SP1 x64 AIO image, not official Microsoft media | 8675379200 | `c7c8337dcf3f2fd99c33fdd85c01e3b765284e3975f557bf53a26334aabcb4d0` | not published | 5 | — | — | Windows 7 SP1, build 7601 | more than 4 GiB | `bootx64.efi` present | third-party integrated image, not official Microsoft media | |

The Windows UEFI mode is supported from Windows 8.1 x64 up; Windows 7 and 32-bit (x86) Windows ISOs are Legacy BIOS only, and 32-bit (IA32) UEFI is not supported anywhere. When such an ISO is selected, the GUI disables the UEFI mode and selects Legacy BIOS before the password prompt: it reads `sources/idwbinfo.txt` from the ISO (a `BuildBranch` starting with `win7` means Windows 7, `BuildArch=x86` means 32-bit; I1/I2: `win7sp1_rtm`, I5: `win7sp1_gdr`, I3/I4: `winblue_rtm`), and without that file it treats an ISO without `efi/boot/bootx64.efi` the same way. The worker still refuses an ISO without `efi/boot/bootx64.efi` in UEFI mode before the first write to the USB drive. The official Windows 7 media (I1, I2) do not contain this file; the integrated image (I5) does, but its UEFI mode did not start in any of the three measured environments (an extra test without a support promise; results in [docs/history/0.5.0.md](history/0.5.0.md)). An ISO with only `bootia32.efi` (I4) has no x64 UEFI loader either.

The loop-device integration tests in CI (below) boot synthetic media in QEMU/SeaBIOS; they do not use these ISOs, and CI has no OVMF boot test.

Secure Boot is not tested for Windows 7 / 8.1 media in 0.5.0; it stays listed as "not tested" and moves to the 0.6.0 Secure Boot checks.

### Loop-device integration tests

`tests/integration/` runs the real `worker.write_raw`, `worker.write_windows_uefi` and `worker.write_windows_bios` functions against a loop device backed by a disk image file. No physical drive is touched; all test files live on a private tmpfs that is unmounted afterwards.

```bash
sudo -E env BMK_INTEGRATION=1 QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests/integration -v
```

With `BMK_QEMU=1` the Legacy BIOS tests also boot the written disk image in QEMU with SeaBIOS (this is what CI runs):

```bash
sudo -E env BMK_INTEGRATION=1 BMK_QEMU=1 QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests/integration -v
```

Skip conditions: every integration test is skipped unless `BMK_INTEGRATION=1` is set, the process is root, and `losetup`, `sfdisk`, `wipefs`, `mkfs.ext4`, `mkfs.ntfs` and `fatlabel` are available. A normal, non-root `unittest discover -s tests` run does not enter this directory. CI sets `BMK_INTEGRATION_REQUIRED=1`, which turns a missing precondition into an error so the step cannot pass by skipping.

The Legacy BIOS tests (`test_loop_windows_bios.py`) additionally need `grub-install` and the `/usr/lib/grub/i386-pc` directory (Arch: `grub`; Debian/Ubuntu CI: `grub-pc-bin` and `grub2-common`); the writer tests also need every program in `worker.WINDOWS_BIOS_PROGRAMS`. The ntfs-3g variants of the T0 tests are skipped when `ntfs-3g` is missing. The QEMU boot tests are skipped unless `BMK_QEMU=1` is set; with `BMK_QEMU=1`, a missing `qemu-system-x86_64`/`qemu-system-i386` is a skip, or an error under `BMK_INTEGRATION_REQUIRED=1`. The OVMF boot tests (`test_loop_windows_uefi_ovmf.py`) additionally need `qemu-system-x86_64` and a plain OVMF firmware without Secure Boot (Arch: `edk2-ovmf`; Debian/Ubuntu CI: `ovmf`, whose firmware files on the ubuntu-26.04 runner belong to the `ovmf-generic` package it pulls in), found through the QEMU firmware descriptors in `/usr/share/qemu/firmware/` or `/etc/qemu/firmware/` (or given with `BMK_OVMF_CODE` and `BMK_OVMF_VARS`); with `BMK_QEMU=1` a missing one is a skip, or an error under `BMK_INTEGRATION_REQUIRED=1`.

The worker itself additionally needs `lsblk`, `blockdev`, `findmnt`, `udevadm`, `partprobe`, `blkid`, `7z` and a working NTFS mount (kernel `ntfs3` or `ntfs-3g`); a missing one is reported as a test error, not a skip.

What the tests do:

- **RAW (`test_loop_raw.py`):** a 128 MiB image with an old two-partition GPT (ext4 on the first partition) is attached with `losetup --partscan`; a 40 MiB pseudo-random image with an MBR is written with `write_raw` and read-back verification. The test compares the written bytes with the source (`cmp`), checks that `wipefs` finds neither the primary nor the backup GPT signature (only the source's `dos` table), and that the kernel dropped the stale second partition. A second test keeps a stale partition open exclusively during the write; `wipefs` then fails without `--force`, so the test notices if that flag is dropped.
- **Windows (`test_loop_windows.py`):** a directory with the essential Windows Setup file names is bind-mounted in place of an ISO (`worker.mount_iso` and `worker.read_iso_volume_label` are replaced), and `write_windows_uefi` runs with SHA-256 verification on a 384 MiB image. The test checks the GPT (`sfdisk --json`: two Microsoft Basic Data partitions, the second named `BMK_EFI` with `GUID:63`), the NTFS label, the FAT label and the SHA-256 of every copied file. The pinned UEFI:NTFS image is taken from `BMK_UEFI_NTFS_IMAGE`, from the installed copy, or downloaded and verified with `fetch_uefi_ntfs.py`.

- **Windows Legacy BIOS (`test_loop_windows_bios.py`):** both groups use a test `bootmgr`: a few bytes of 16-bit real-mode code that writes `BMK-BOOT-OK` to the QEMU debug port (`0xE9`) and halts. With `BMK_QEMU=1` the image boots in `qemu-system-x86_64 -machine pc` (SeaBIOS, TCG, `snapshot=on`) and the test waits up to 60 s for that text; on failure it prints the GRUB and QEMU versions, the SeaBIOS log, the VGA text screen and, at a `grub>` prompt, the output of read-only GRUB commands.
  - `LoopWindowsBiosFeasibilityTests` (the T0 gate) builds the media itself, without the production writer: MBR with one active type-7 partition, NTFS with the production geometry, the kernel `ntfs3` or `ntfs-3g` driver, `grub-install --target=i386-pc` without `--force`, and a `grub.cfg` that runs `ntldr /bootmgr`. It checks the `55 AA` signature, non-empty MBR boot code, `core.img` in the gap before the partition, the unchanged partition table, the GRUB modules, and that the host's `/boot/grub` did not change. It stays as a writer-independent reference, so a GRUB or distribution change can be told apart from a writer bug.
  - `LoopWindowsBiosWriterTests` runs `write_windows_bios` with SHA-256 verification on a 256 MiB image; a directory with mixed-case Windows Setup file names (no EFI loader) is bind-mounted in place of the ISO. It checks `sfdisk --json` (`dos`, one active type-`7` partition from sector 2048 with the size `calculate_mbr_layout` gives), the NTFS label, the same static MBR checks, `grub/grub.cfg` against `worker.BIOS_GRUB_CFG`, the SHA-256 of every copied file and that only `/grub` was added, that no mount or `/run/bootmediakit-*` directory is left, and that the host's `/boot/grub` did not change. A second test first writes the image with `write_windows_uefi`, then with `write_windows_bios`, and checks that neither `wipefs` nor a direct read finds the primary or the backup GPT header. A further test does the reverse, `write_windows_bios` first and then `write_windows_uefi` (GRUB leftover, A6 gate): after the UEFI write the first 440 bytes of the protective MBR are zero, the `0x55AA` signature and the `0xEE` entry are there, both GPT headers exist, `worker.verify_gpt_layout` accepts the layout and `wipefs` finds `gpt` and `PMBR` but no `dos`. A third boots the written image in QEMU.

- **Windows UEFI in OVMF (`test_loop_windows_uefi_ovmf.py`, `LoopWindowsUefiOvmfBootTests`):** `write_windows_uefi` writes a 384 MiB image, once with and once without SHA-256 verification; in the bind-mounted ISO directory `efi/boot/bootx64.efi` is a small test EFI program (`tests/integration/efi_test_app.py`, built from bytes when the test runs) that writes `BMK-EFI-BOOT-OK` to the QEMU debug port (`0xE9`) and halts. With `BMK_QEMU=1` the image boots in `qemu-system-x86_64 -machine q35` (TCG) with OVMF without Secure Boot (the firmware read-only, a copy of its variable store per run), attached as a removable `usb-storage` device on a `qemu-xhci` controller with `snapshot=on`; the test waits up to 120 s for the text. The expected chain is OVMF, the `BMK_EFI` partition's UEFI:NTFS, its NTFS driver, then the test program on the NTFS partition. On failure it prints the QEMU version, the firmware file, the OVMF log on port `0x402` (empty with a release build), the debug port output and the QEMU monitor's `info block`, `info usb` and `info status`, and saves a screenshot in the test's temporary directory. Measured in CI (run `46199263314`, ubuntu-26.04, 2026-11-28): with the `ovmf` package the test chose `/usr/share/qemu/firmware/60-edk2-x86_64.json`, that is `/usr/share/OVMF/OVMF_CODE_4M.fd`, with QEMU 10.2.1; each of the two boots reached the marker in about 2.8 s. The chosen descriptor and the `OVMF_CODE_4M.fd`/`OVMF_VARS_4M.fd` files belong to the `ovmf-generic` package (2025.11-3ubuntu7.4), which `ovmf` pulls in (`dpkg -S` step of CI run `46202860744`). On the maintainer's Arch system (edk2-ovmf 202608-1, QEMU 11.1.3) it chose `60-edk2-ovmf-x86_64-4m.json` (`/usr/share/edk2/x64/OVMF_CODE.4m.fd`), about 1.5 s. Proof level: loop device + QEMU/OVMF, test EFI program, Secure Boot off; it does not prove that a real Windows Setup starts.

- **Installer as root (`test_install_root.py`, `InstallAsRootTests`, T1):** the test mode of `install.sh` and `uninstall.sh` into a temporary root, as root: every installed file and directory is `root:root` with the expected mode and no group or other write bit, a second installation and the uninstall leave nothing of ours, and the real system paths do not change. It needs no loop device; it is opt-in like the other integration tests.

The loop device is a stand-in: `tests/integration/loop_helpers.py` makes `worker.lsblk_tree` report exactly the test's loop device as a removable `disk`. `validate_target` and every other safety check run unmodified. This substitution exists only in the test helper.

Known limits and problems:

- If the kernel or udev does not create the partition nodes (`/dev/loopNp1`, …) within 20 seconds, the test **fails** with a message pointing here; it does not pass silently. This happens in containers without udev and with kernels that have no partition-table parsers. Run the tests on a normal host or VM, or make sure `udevadm settle` works and `/dev` is a devtmpfs.
- These tests are not a substitute for physical USB tests. They give no evidence about partitions actually *used* by the kernel (mounted, swap, LUKS), about USB-specific properties (`rm`, `tran=usb`), about firmware boot, or about Windows Setup. The QEMU boot only shows that SeaBIOS, GRUB and the `ntldr` chainload reach a test `bootmgr`; it says nothing about the real Windows Boot Manager or Setup. The OVMF boot only shows that OVMF without Secure Boot, UEFI:NTFS and its NTFS driver reach a test EFI program on the written media; it says nothing about Secure Boot, real firmware or Windows Setup.

### Manual QEMU boot check of a finished USB drive

Before rebooting a physical computer, a finished Windows Legacy BIOS drive can be booted in QEMU with SeaBIOS. The check below never writes to the drive: QEMU runs as your normal user with **read-only** access to the device, and `snapshot=on` sends the guest's writes to a temporary file. (`readonly=on` is not used because QEMU refuses read-only IDE disks: "Block node is read-only".)

1. Plug in the drive, do not mount it, and find its device name (`/dev/sdX` below) by size, model and `TRAN` = `usb`:

   ```bash
   lsblk -o NAME,SIZE,MODEL,TRAN,MOUNTPOINTS
   ```

2. Give your user read-only access to that device node. The entry disappears when the drive is unplugged. This only limits QEMU if your user is not in the `disk` group (check with `id -nG`); members of that group can already write to every disk, so do not run the check from such an account:

   ```bash
   sudo setfacl -m u:"$USER":r /dev/sdX
   ```

3. Boot it in QEMU (`-machine pc` uses SeaBIOS, i.e. Legacy BIOS):

   ```bash
   qemu-system-x86_64 -machine pc -accel kvm -cpu host -m 4096 -drive file=/dev/sdX,format=raw,if=ide,snapshot=on -boot c
   ```

   Without KVM use `-accel tcg -cpu max` instead of `-accel kvm -cpu host`; Windows Setup is then very slow. Expected result: the Windows Setup screen appears. Close the QEMU window there; do not install. Do not use the QEMU monitor's `commit` command (or `Ctrl-A s`), which would try to write the temporary changes back.

4. Remove the access entry (or unplug the drive):

   ```bash
   sudo setfacl -x u:"$USER" /dev/sdX
   ```

If `-machine pc` is replaced by `-machine q35 -bios /usr/share/edk2/x64/OVMF.4m.fd` (Arch package `edk2-ovmf`; the firmware path can differ between distributions), the drive is expected **not** to boot, because OVMF has no NTFS driver. This does not prove that the drive never starts in UEFI mode: UEFI firmware that reads NTFS can start the ISO's own `efi/boot/bootx64.efi` from the NTFS partition (seen on a Gigabyte B850 board with CSM disabled, see [docs/history/0.3.0.md](history/0.3.0.md)). Neither check replaces a test on the real computer.

## BootMediaKit 0.1.3 — Historical release test record

### Automated checks

The 0.1.3 GitHub Actions workflow ran:

- Python compilation for the GUI, worker, ISO helpers and UI helpers.
- Shell syntax checks for the installer, uninstaller and privileged worker wrapper.
- Download and hash verification of the pinned UEFI:NTFS helper image.
- A real-tool dry-run of NTFS formatting arguments.
- Unit and packaging tests for disk identity, source/target collision detection, protected volume rejection, cancellation boundaries, Polkit packaging, responsive UI, ISO label parsing and GPT partition naming.

### Physical validation reported by the user

- **Linux DD/RAW:** a Linux ISO written in DD mode booted successfully on tested hardware in both Legacy BIOS and UEFI modes.
- **Windows UEFI:** Windows 10 IoT Enterprise LTSC 2021 x64 booted from the created USB and completed installation in UEFI mode.
- **Cancellation:** the user cancelled a physical USB creation operation; the worker stopped safely and the USB remained usable for a subsequent attempt.
- **Write performance:** successful creation was reported on different USB 2.0 drives, with elapsed times varying by the individual drive.
- **Polkit and application installation:** the installed package was used on CachyOS; the GUI and privileged worker completed a Windows USB creation.

### Still requiring broader validation

- Secure Boot enabled/disabled on multiple firmware implementations.
- Physical target hot-unplug/replug race testing.
- Physical source-on-target rejection test.
- LUKS/LVM/RAID/swap rejection on disposable devices.
- Additional Windows ISO families and non-CachyOS distributions.

Do not claim physical hardware behavior based only on unit tests.
