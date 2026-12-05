English | [Magyar](ROADMAP.hu.md)

# Roadmap

BootMediaKit is a graphical, open-source USB creator for Linux: it writes disk images raw (DD/RAW) and makes Windows installation USB drives for UEFI (GPT) or Legacy BIOS (MBR) boot. It currently supports the Arch Linux family (CachyOS first).

This overview shows the direction; it is not a promise: the plan can change with the test results, and it gives no dates. Released changes are recorded in [CHANGELOG.md](CHANGELOG.md).

## Where we started

- **0.1.3 (2026-11-03):** the first stable Arch/CachyOS release. Raw (DD/RAW) writing of Linux disk images; Windows x64 UEFI installer on GPT with one large NTFS partition and one UEFI:NTFS helper partition; its own polkit action and a root-owned worker; the graphical interface runs without privileges.
- **0.2.1 (2026-11-05):** the first stable release of the 0.2.x line: safer disk writing, more reliable error and cancel handling, a more stable interface, broader regression tests.
- **0.2.2 (2026-11-10):** a maintenance release without new features: a more precise source file system check, a single version source, shell checks in CI, and loop-device integration tests with the real writers.
- **0.3.0 (2026-11-24):** a new Windows Legacy BIOS/MBR mode: one active NTFS partition with the GNU GRUB (i386-pc) chainloader installed on the computer. The Linux RAW and the Windows UEFI modes did not change.
- **0.4.0 (2026-11-27):** a responsive interface independent of the desktop environment: it follows the system's light/dark setting with a dark fallback and a manual switch, has a documented 880×550 minimum window size, and gives a clear error without an authentication agent. Fingerprint tests pin the behaviour of the three disk writers; it did not change. Physically checked under KDE Plasma, GNOME, XFCE, Cinnamon, MATE and LXQt.
- **0.5.0 (2026-11-28):** Windows 7 and Windows 8.1 checked on their own: Windows 7 SP1 in Legacy BIOS mode only, Windows 8.1 x64 in Legacy BIOS and UEFI mode, Windows 8.1 x86 in Legacy BIOS mode only. The interface does not offer the UEFI mode for Windows 7 and 32-bit Windows, before the password prompt. The three disk writers did not change.
- **0.6.0 (2026-11-30):** reliability and safety regression closure before packaging: a Windows UEFI write clears the boot code left by an earlier Legacy write, the selected target drive never moves to another drive, a Windows-mode write with an ISO that is certainly not a Windows installer stops before the password prompt, the installer replaces the application as a whole and has a tested uninstaller, and a diagnostics window builds a report without personal data. Windows 11 26H2 was measured with Secure Boot active on three machines. The Linux RAW writer did not change.
- **0.6.5 (2026-12-05):** a maintenance release: the graphical interface's code split by responsibility into the `bmk_gui` package with no change in behaviour, and one safety fix: while a drive is being written, the start button can no longer become active again, so a second write cannot start. Physically checked under KDE Plasma, GNOME, XFCE, Cinnamon, MATE and LXQt. The disk writers and the worker did not change.

The detailed development records of the closed versions: [docs/history/](docs/history/).

## Where we are

**0.7.0 – in development.** Goal: the common installation contract (file list, dependency inventory, permissions, only the files needed at run time in the package, upgrade and removal), the architecture of the privileged worker (split by responsibility only if a prototype shows that it can load its modules safely), and the interface fixes planned after 0.6.5: a starting window size measured for the longest texts, a minimum size that follows the system font, a remembered window size, a wrapping status line and a clearer checkbox. All interface changes come first and are checked once on every desktop environment; after that the interface is frozen. The previous release, 0.6.5, was completed on 2026-12-05.

The detailed development status: [docs/progress.md](docs/progress.md).

## Versions

| Version | Goal | Status |
|---|---|---|
| 0.4.0 | Responsive interface independent of the desktop environment, with a light/dark theme; the disk writers' behaviour pinned by tests; identifiers on the worker messages | done |
| 0.5.0 | Checking Windows 7 (Legacy only) and Windows 8/8.1 (Legacy and UEFI) | done |
| 0.6.0 | Reliability regression closure before packaging: open physical tests, installation, upgrade, removal | done |
| 0.6.5 | Internal architecture tidy-up: the graphical interface (`app.py`) split by responsibility, with no change in behaviour, and one safety fix (no second write can start while one runs) | done |
| 0.7.0 | Common installation contract: file list, dependency inventory, only the files needed at run time in the package; the architecture of the privileged worker (moved from 0.6.5); window size and interface fixes | in development |
| 0.8.0 | Hungarian language catalogue and translation infrastructure | planned |
| 0.8.1 | English language and a language selector ("HU / EN") | planned |
| 0.8.2 | Room for more languages without code changes | planned |
| 0.9.0 | Distribution-independent runtime capability layer | planned |
| 0.9.1 | Native Arch/CachyOS package (PKGBUILD) | planned |
| 0.9.2 | Debian/Ubuntu DEB package | planned |
| 0.9.3 | Documentation and publication package, in Hungarian and English | planned |
| 1.0.0 | Final, distributable release | planned |

An intermediate fix version (for example 0.5.1) is made only for a real bug that needs a separate fix.

## Decisions made

- **Windows UEFI from Windows 8.1 x64 up (maintainer decision, 2026-11-28):** the Windows UEFI mode is supported from Windows 8.1 x64 up. Windows 7 and every 32-bit (x86) Windows ISO are Legacy BIOS (MBR) only; the program does not offer the UEFI mode for them. 32-bit (IA32) UEFI is not supported anywhere. Measured reason: Windows 7 in UEFI mode did not start in any of the three environments tried in 0.5.0 (a VM and two physical machines, with an integrated image that does contain `efi/boot/bootx64.efi`); the official Windows 7 SP1 ISO has no UEFI boot loader at all, and changing the installer image is not a goal.
- **Windows 8.1:** x64 in Legacy and UEFI mode, x86 in Legacy mode only. Windows 8 (without .1) has not been tried; support covers only the versions actually tried.
- **Secure Boot (maintainer decision, 2026-11-28):** the BootMediaKit UEFI media can start with Secure Boot on through the UEFI:NTFS loader if that loader is signed (the signature of the pinned helper image is checked in 0.6.0); whether the installed system works with Secure Boot depends on that system, not on BootMediaKit. Secure Boot with systems older than Windows 10 (Windows 7, 8, 8.1) is not a goal; with Legacy BIOS, Secure Boot does not apply and is not supported. No document claims universal Secure Boot compatibility; the records name only the measured machine and the date. The Windows measurements were made with Hungarian-language images.
- **0.6.5 after 0.6.0 (maintainer decision, 2026-11-29):** after 0.6.0 is released, and before 0.7.0, an internal maintainability round splits `app.py` and `worker.py` by responsibility. It adds no feature and does not change behaviour; it starts from the released and tested 0.6.0. 0.6.5 is a working number. 0.6.1–0.6.4 are skipped on purpose; a real bug fix after 0.6.0 can still be 0.6.1. The detailed plan was approved on 2026-12-01.
- **0.6.5 ends with the interface split (maintainer decision, 2026-12-05):** after the physical tests of the interface split, 0.6.5 contains the split of the graphical interface and the safety fix of the start button. The split of the privileged worker moves to 0.7.0, because it touches the same installed files and permissions as the installation manifest and the privilege contract planned there.
- **RAW mode, stop at about 95 % during verification (maintainer decision, 2026-11-28):** closed. Written again with verification, the operation ran to the end without error; the stop could not be reproduced. No code change.
- **Distributions in 1.0.0:** Arch/CachyOS and Debian/Ubuntu, with native packages. The project adds one distribution family at a time and extends only after the previous one is stable.
- **Fedora (RPM):** not part of 1.0.0; it will be considered again after a bug-free 1.0.0.
- **AppImage:** not planned.
- **Flatpak:** not a goal, because the program works directly with block devices.
- The graphical interface and the disk-writing logic stay distribution-independent; package installation, dependency detection, desktop integration and polkit setup go into a separate, per-distribution layer.

## Deliberately not part of 1.0.0

- Linux persistence
- Windows To Go
- ISO download and ISO catalogue
- Writing several USB drives in parallel
- Combined BIOS+UEFI Windows USB drive
- Customising the Windows installer or converting WIM/ESD
- 32-bit UEFI
- Windows 7 in UEFI mode
- Fedora RPM, AppImage, Flatpak
- A promise of general support for every desktop environment and distribution

## Longer-term ideas

They may come after 1.0.0; none of them is a commitment.

- Combined BIOS+UEFI Windows USB drive with a single MBR
- Windows To Go and FreeDOS
- Linux persistence
- Health and capacity tests of USB drives
- Checking disk image checksums and publisher signatures
- Optional ISO download and ISO catalogue
- More flexible formatting options

## More documents

- [CHANGELOG.md](CHANGELOG.md): the changes of each release
- [docs/progress.md](docs/progress.md): the detailed development status of the current version
- [docs/history/](docs/history/): the development records of the closed versions
- [CONTRIBUTING.md](CONTRIBUTING.md): contributing
