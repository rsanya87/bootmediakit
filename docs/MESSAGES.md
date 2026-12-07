# Worker message identifiers

Every JSON event that `worker.py` sends to the GUI through `emit()` carries a stable identifier in `msg_id`, and its dynamic values (sizes, counters, device and path names) in `msg_args`. Both fields are **additive** (INVARIANTS C2): the existing fields (`message`, `log`, `error`, `percent`, `target_modified`, `worker_started`, `cancelled`) and their Hungarian texts are unchanged, and the GUI still shows those texts. In this release the GUI ignores `msg_id` and `msg_args`; they prepare a later translation of the worker's messages.

Rules:

- One identifier means one Hungarian `message` text (or text pattern). When the same message is sent from two places with the same meaning (for example a step shared by the UEFI and the Legacy writer), it has one identifier.
- `msg_args` holds the values that are inserted into `message` or `log`. Integers are plain JSON numbers; the Hungarian text shows them with `,` thousands separators. Paths are sent as text.
- Not arguments: the `error` text of `worker.self_check_failed`, `worker.cancelled` and `worker.failed` comes from the exception that stopped the operation, and the `log` of `worker.ntfs.ntfs3g_fallback` is the kernel mount error. These diagnostic texts have no identifiers yet.
- The `log` text of `worker.cancelled` and `worker.failed` depends on `target_modified` (whether the target had already been changed); that field is in every event.
- An event without `msg_id` (from an older worker) or with an unknown one is shown by its Hungarian texts.

`tests/test_messages.py` checks that every `emit()` call in `worker.py` passes a literal `msg_id` listed here, that the `msg_args` names match the table, and that one identifier is never used for two different messages. The writer fingerprint tests (`tests/test_writer_fingerprint.py`) compare the old fields byte for byte with the golden files and check the identifiers and arguments of every event of the six writer runs.

## Worker process

| `msg_id` | Message (Hungarian) | `msg_args` | Where |
|---|---|---|---|
| `worker.usage_error` | Hibás paraméterezés. | none | `main`: wrong number of arguments |
| `worker.not_root` | A háttérfolyamat nem kapott rendszergazdai jogosultságot. | none | `main`: not running as root |
| `worker.self_check_failed` | A privilegizált worker biztonsági ellenőrzése sikertelen. | none | `main`: installed paths, wrapper or polkit action check failed |
| `worker.started` | A BootMediaKit biztonságos háttérfolyamata elindult. | none | `main`: arguments accepted (`worker_started`) |
| `worker.cancelled` | A művelet biztonságosan megszakítva. | none | `main`: cooperative cancel, exit code 130 (`cancelled`) |
| `worker.failed` | A művelet megszakadt. | none | `main`: an error stopped the operation |

## Shared steps

| `msg_id` | Message (Hungarian) | `msg_args` | Where |
|---|---|---|---|
| `worker.disk.unmounting` | Meghajtó leválasztása: {mountpoint} | `mountpoint` (str): mount point being unmounted | `unmount_disk`, all writers |
| `worker.copy.progress` | Windows fájlok másolása… {done_bytes} / {total_bytes} bájt | `done_bytes` (int): bytes copied so far; `total_bytes` (int): bytes to copy | `copy_tree_progress`, both Windows writers |
| `worker.copy.fallback_sendfile` | A közvetlen gyorsmásolás itt nem érhető el; a program másik másolási módra vált. Ez normális, a másolás rendben folytatódik. | none | `copy_tree_progress`: `copy_file_range` unsupported, `sendfile` used |
| `worker.copy.fallback_buffered` | A gyors kernelmásolás nem támogatott ezen a fájlrendszer-kombináción; kompatibilis adatmásolásra váltok. | none | `copy_tree_progress`: kernel copy unsupported, normal reads and writes used |
| `worker.copy.done` | Windows telepítőfájlok átmásolva. | none | `copy_tree_progress`, both Windows writers |
| `worker.ntfs.mounting_ntfs3` | NTFS kötet csatolása a Linux kernel NTFS3 driverével… | none | `mount_ntfs_volume`, both Windows writers |
| `worker.ntfs.ntfs3g_fallback` | A kernel NTFS3 driver nem érhető el; kompatibilitási tartalék: ntfs-3g… | none | `mount_ntfs_volume`: ntfs3 mount failed, ntfs-3g used |

## Windows writers (`write_windows_uefi`, `write_windows_bios`)

| `msg_id` | Message (Hungarian) | `msg_args` | Where |
|---|---|---|---|
| `worker.windows.uefi.scanning` | Windows ISO és UEFI:NTFS segédkép ellenőrzése… | none | UEFI writer: ISO and UEFI:NTFS image checks start |
| `worker.windows.bios.scanning` | Windows ISO ellenőrzése a Legacy BIOS módhoz… | none | Legacy writer: ISO checks start |
| `worker.windows.precheck_done` | ISO előellenőrzés kész; a pendrive-ot még nem módosítottam. | `boot_wim` (str): Windows PE image, relative to the ISO root; `install_image` (str): install image, relative to the ISO root; `iso_label` (str): ISO volume label; `copy_bytes` (int): bytes to copy | both writers, before the target is changed |
| `worker.windows.uefi.partitioning` | USB lemez leválasztása és GPT partíciók létrehozása… | none | UEFI writer |
| `worker.windows.uefi.layout_verified` | GPT ellenőrzése sikeres: két Microsoft Basic Data partíció; az UEFI:NTFS segédpartíció automatikus meghajtóbetűjel nélkül. | none | UEFI writer |
| `worker.windows.bios.partitioning` | USB lemez leválasztása és MBR partíció létrehozása… | none | Legacy writer |
| `worker.windows.bios.layout_verified` | MBR ellenőrzése sikeres: egy aktív NTFS partíció. | none | Legacy writer |
| `worker.windows.formatting_ntfs` | NTFS fájlrendszer létrehozása… | none | both writers |
| `worker.windows.uefi.writing_efi_partition` | BMK_EFI FAT indítópartíció telepítése… | none | UEFI writer, `write_uefi_ntfs_image` |
| `worker.windows.uefi.efi_partition_verified` | BMK_EFI FAT segédpartíció SHA-256 és kötetcímke visszaellenőrzése sikeres. | none | UEFI writer, `write_uefi_ntfs_image` |
| `worker.windows.copying` | Windows ISO fájlok másolása az NTFS partícióra… | none | both writers |
| `worker.windows.flushing` | A másolt adatok kiírása a pendrive-ra… | none | `copy_windows_files`, both writers |
| `worker.windows.verify.started` | USB-re másolt Windows fájlok SHA-256 visszaellenőrzése… | none | `copy_windows_files`, with verification |
| `worker.windows.verify.progress` | SHA-256 visszaellenőrzés… {done_bytes} / {total_bytes} bájt | `done_bytes` (int): bytes checked so far; `total_bytes` (int): bytes to check | `verify_copied_files` |
| `worker.windows.verify.done` | Minden telepítőfájl SHA-256 ellenőrzése sikeres. | none | `verify_copied_files` |
| `worker.windows.verify.skipped` | A teljes SHA-256 ellenőrzés kihagyva; az indítófájlok meglétét ellenőriztem. | none | `copy_windows_files`, without verification |
| `worker.windows.bios.installing_bootloader` | GRUB indító telepítése a pendrive-ra… | none | Legacy writer, `install_bios_chainloader` |
| `worker.windows.bios.bootloader_installed` | A GRUB indító települt; a partíciós tábla változatlan. | none | Legacy writer, `install_bios_chainloader` |
| `worker.windows.finishing` | Fájlrendszer kiürítése és leválasztása… | none | both writers |
| `worker.windows.uefi.done` | A Windows UEFI:NTFS telepítő USB elkészült. | none | UEFI writer, success |
| `worker.windows.bios.done` | A Windows Legacy BIOS telepítő USB elkészült. | none | Legacy writer, success |

## Linux RAW writer (`write_raw`)

| `msg_id` | Message (Hungarian) | `msg_args` | Where |
|---|---|---|---|
| `worker.raw.checking_target` | Célmeghajtó ellenőrzése… | `image` (str): source image path; `image_bytes` (int): image size; `device` (str): target device path; `target_bytes` (int): target size | before the target is changed |
| `worker.raw.wiping` | Régi partíciós és fájlrendszer-aláírások eltávolítása… | none | `wipefs` step |
| `worker.raw.write_started` | Lemezkép kiírása… | none | writing starts |
| `worker.raw.write_progress` | Lemezkép kiírása… {done_bytes} / {total_bytes} bájt | `done_bytes` (int): bytes written so far; `total_bytes` (int): image size | writing |
| `worker.raw.verify_started` | Visszaolvasás és adategyezőség ellenőrzése… | none | with verification |
| `worker.raw.verify_progress` | Ellenőrzés… {done_bytes} / {total_bytes} bájt | `done_bytes` (int): bytes compared so far; `total_bytes` (int): image size | with verification |
| `worker.raw.done_verified` | A lemezkép sikeresen kiírva és ellenőrizve. | none | success with verification |
| `worker.raw.done` | A lemezkép sikeresen kiírva. | none | success without verification |

## GUI texts (`bmk_gui/texts.py`)

Texts the GUI writes itself, with an identifier, through `gui_text()` in `bmk_gui/texts.py` (in `app.py` until the T2 module split); the text is translated by `tr()`, the identifier names it in the documentation and the tests. `tests/test_target_state.py` checks that this table and `gui_text()` list the same identifiers with the same texts.

| `msg_id` | Text (Hungarian) | Where |
|---|---|---|
| `gui.result.target_unknown` | A háttérfolyamat záró jelzés nélkül állt le, ezért nem tudjuk, módosult-e a célmeghajtó. A célmeghajtó részleges állapotban maradhat; újrahasználat előtt készítsd el újra. | log and failure dialog: the worker started, then ended without a closing event or abnormally (killed, crashed); fail-closed, INVARIANTS B3 |
| `gui.interrupt.untouched` | BootMediaKit: megszakítva (Ctrl+C). A háttérfolyamat nem indult el, a célmeghajtóhoz nem nyúltunk. | terminal (stderr) after Ctrl+C during an operation; the worker never started (for example at the pkexec password prompt) |
| `gui.interrupt.not_modified` | BootMediaKit: megszakítva (Ctrl+C). A worker jelezte, hogy a célmeghajtót nem módosította. | terminal after Ctrl+C; the worker's closing event reported the target unchanged and it exited normally |
| `gui.interrupt.complete` | BootMediaKit: megszakítva (Ctrl+C). A művelet előtte sikeresen befejeződött. | terminal after Ctrl+C; the operation had already succeeded |
| `gui.interrupt.partial` | BootMediaKit: megszakítva (Ctrl+C). A célmeghajtó részleges állapotban maradhat. | terminal after Ctrl+C in every other case (target changed or state unknown); nothing is printed when no operation ran |
| `gui.cancel.pending_authentication` | Megszakítás kérve; a hitelesítés után érvényesül. | status line: Megszakítás (or Ctrl+C) while pkexec still authenticates, before the worker started |
| `gui.cancel.before_authentication` | A megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt (ez nem szigorúan garantált). A hitelesítő ablak Mégse gombjával a művelet nem indul el, és a lemezhez nem nyúlunk. | log, same moment; the cancel line waits in the pipe and the worker reads it on a separate thread, so stopping before the first change of the target is expected but not strictly guaranteed (`docs/history/0.4.0.md`, deferred) |
| `gui.button.erase_and_write` | Törlés és írás | accept button of the final confirmation before writing (was Qt's Yes) |
| `gui.button.erase_this_drive` | Igen, ezt a meghajtót törlöm | accept button of the second confirmation for a large or non-removable drive |
| `gui.button.cancel` | Mégse | reject (default, Escape) button of both write confirmations (was Qt's Cancel) |
| `gui.button.stop` | Megszakítás | accept button of the Megszakítás confirmation |
| `gui.button.stop_and_close` | Megszakítás és bezárás | accept button of the close confirmation while an operation runs |
| `gui.button.continue` | Folytatás | reject (default, Escape) button of the Megszakítás and close confirmations |
| `gui.close.before_start` | A jelszókérés még tart, az írás nem kezdődött el. A hitelesítő ablak Mégse gombjával a művelet nem indul el, és a lemezhez nem nyúlunk. Az itteni megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt; ez nem garantált, a célmeghajtó részleges állapotban maradhat. Megszakítod és bezárod? | close confirmation while the worker has not started (two line breaks before the question); after it started the earlier text stays |
| `gui.cancel.confirm_before_start` | A jelszókérés még tart, az írás nem kezdődött el. A hitelesítő ablak Mégse gombjával a művelet nem indul el, és a lemezhez nem nyúlunk. Az itteni megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt; ez nem garantált, a célmeghajtó részleges állapotban maradhat. Biztosan megszakítod? | Megszakítás confirmation while the worker has not started (two line breaks before the question); after it started the earlier text stays |
| `gui.boot_mode.legacy_only_windows7` | Windows 7: csak Legacy BIOS mód, az UEFI nem támogatott. | mode description (before `gui.mode.windows_legacy_only`), tooltips of the selector and of the disabled UEFI item, and warning text: a Windows ISO whose `sources/idwbinfo.txt` has `BuildBranch` starting with `win7` (T1); UEFI is disabled and Legacy BIOS selected before the password prompt |
| `gui.boot_mode.legacy_only_x86` | 32 bites Windows: csak Legacy BIOS mód, a 32 bites UEFI nem támogatott. | same places: `BuildArch=x86` in `sources/idwbinfo.txt` (T1) |
| `gui.boot_mode.legacy_only_no_x64_loader` | Nincs x64 UEFI-indítófájl (efi/boot/bootx64.efi): csak Legacy BIOS mód. | same places: no build information and no `efi/boot/bootx64.efi` in the 7z listing, the worker's UEFI rule (T1) |
| `gui.boot_mode.uefi_unavailable_title` | Az UEFI mód nem használható | title of the warning if a start in UEFI mode is still requested for such an ISO (defensive; the selector does not offer it) |
| `gui.grub.missing_legacy_only` | A Legacy BIOS módhoz szükséges GRUB (i386-pc) nem található a gépen. Ehhez az ISO-hoz csak a Legacy BIOS mód használható. Telepítsd a grub csomagot (sudo pacman -S grub), majd indítsd újra a programot. | "Hiányzó GRUB" warning at start, before pkexec, for an ISO the UEFI mode is not offered for (Windows 7, 32-bit Windows, no `efi/boot/bootx64.efi`); two line breaks after the first sentence. For every other ISO the earlier text, which suggests the UEFI mode, stays (T1) |
| `gui.mode.raw_ia32_only` | Csak 32 bites UEFI-betöltő: 64 bites UEFI-s gépen valószínűleg nem indul; BIOS/CSM módban indulhat. | image card, under the file details (word-wrapping, warning style), in RAW mode only, when 7z lists `efi/boot/bootia32.efi` and no `efi/boot/bootx64.efi` (iso_utils.ia32_only_uefi_loader); a hint only, the write stays allowed |
| `gui.mode.windows_not_installer` | Ez a lemezkép nem Windows-telepítő ISO (nincs rajta sources/install.wim, .esd vagy .swm), ezért Windows módban nem írható ki; ehhez a „Lemezkép közvetlen kiírása” mód való. | Windows mode description (warning style) when 7z lists the ISO and it has no sources/install.wim, install.esd or install.swm; the "USB elkészítése" button is disabled; also the text of the warning start_operation shows before the password prompt if it is reached |
| `gui.mode.windows_not_installer_title` | Nem Windows-telepítő ISO | title of that warning |
| `gui.source.on_target` | A lemezkép a célmeghajtón van, az írás törölné. Másold máshová, és onnan válaszd ki. | status line (warning style) while the image's own filesystem is certainly on the selected drive (`devices.source_on_target`, T11); the "USB elkészítése" button is disabled; also a log line when it appears, and the text of the warning start_operation shows before the password prompt after a fresh check; an undecided case does not block, the worker's check decides |
| `gui.source.on_target_title` | A lemezkép a célmeghajtón van | title of that warning |
| `gui.mode.windows_unverified` | Az ISO tartalma előre nem ellenőrizhető; a program írás előtt ellenőrzi. | appended to the Windows UEFI description when 7z cannot list the ISO (no 7z, unreadable file); not blocking, the worker checks before writing |
| `gui.mode.windows_legacy_only` | MBR, NTFS, GRUB; UEFI-s gépen CSM-mel indul. | mode description in Windows Legacy BIOS mode when UEFI is not offered for the ISO, after the reason (one of the three `gui.boot_mode.legacy_only_*` texts) (T1) |
| `gui.confirm.windows_uefi_not_on_legacy` | Legacy BIOS (CSM) módban induló gépen ez a pendrive nem indul, mert nincs rajta BIOS-os boot-kód. Legacy BIOS-os géphez a Legacy BIOS (MBR) mód való. | final confirmation of the Windows UEFI (GPT) mode, last paragraph: the drive does not start on a computer booting in Legacy BIOS (CSM) mode; the measured behaviour is in docs/history/0.6.0.md, F12 |
| `gui.confirm.windows_bios_legacy_only` | Írási mód: Windows telepítő, indítási mód: Legacy BIOS (MBR). FIGYELEM: ez a pendrive Legacy BIOS / CSM indításhoz készül. Ehhez az ISO-hoz az UEFI (GPT) mód nem használható; UEFI-s gépen a CSM (Legacy) indítást kell bekapcsolni. | final confirmation in Legacy BIOS mode when UEFI is not offered for the ISO (two line breaks before FIGYELEM); otherwise the earlier text that recommends the UEFI mode for UEFI machines stays (T1) |
| `gui.diagnostics.button` | Diagnosztika… | button in the log header that opens the diagnostics window (T3); disabled while an operation runs |
| `gui.diagnostics.button_tooltip` | A hibabejelentéshez szükséges adatok a programról, a rendszerről és az utolsó műveletről; személyes adat nélkül, a program semmit nem küld el. | tooltip and accessible description of that button |
| `gui.diagnostics.title` | Diagnosztikai adatok | title of the diagnostics window |
| `gui.diagnostics.intro` | A program, a rendszer, a lemezkezelő programok és az utolsó művelet adatai. Nem tartalmazza a lemezkép útvonalát és nevét, az eszköz- és partícióneveket, a modellt, a sorozatszámot, a kötetcímkéket, a csatolási pontokat, a felhasználó- és a gépnevet. A program semmit nem küld el és nem ment fájlba: a szöveget te másolod ki. | text at the top of the diagnostics window: what the report holds and leaves out; nothing is sent or saved |
| `gui.diagnostics.collecting` | Adatok gyűjtése… | diagnostics window status while the report is built (version commands with a timeout each) |
| `gui.diagnostics.ready` | Kész. Nézd át, mielőtt továbbadod. | diagnostics window status when the report is shown |
| `gui.diagnostics.copy` | Másolás a vágólapra | button of the diagnostics window that copies the shown text to the clipboard |
| `gui.diagnostics.copied` | A szöveg a vágólapra került. | diagnostics window status after copying |
| `gui.diagnostics.close` | Bezárás | button that closes the diagnostics window |
| `gui.device.choose` | Válassz céleszközt | placeholder of the empty drive selector: several drives at start, or the selected drive disappeared (the item after T3) |
| `gui.device.lost` | A kiválasztott pendrive ({device}) eltűnt; válassz céleszközt. Ha újra csatlakoztatod, a program visszaválasztja, ha egyértelműen felismeri. | drive detail line (warning style) and log, once: the selected drive disappeared; writing is disabled; it has a stable key (serial or WWN + size + model + vendor), so it is reselected if exactly one such drive returns; `{device}` = model and size, cut to `DEVICE_NAME_LIMIT` (32) characters ending in "…" when longer (`bmk_gui/devices.shown_device_name`: an identifier may be shortened where its full value is available elsewhere); the full text is in the notice's tooltip and in the log |
| `gui.device.lost_no_id` | A kiválasztott pendrive ({device}) eltűnt; válassz céleszközt. A program nem ismeri fel biztosan, ezért nem választja vissza. | the same for a drive without serial number and WWN: never reselected automatically (fail-closed); `{device}` is cut in the same way |
| `gui.device.lost_status` | A kiválasztott pendrive eltűnt; válassz céleszközt. | status line with the warning icon while the lost notice is shown |
| `gui.device.reselected` | A korábbi pendrive ismét ki van választva. | status line and log, once: the lost drive returned and was reselected by its stable key; stays until the next manual choice or operation |
| `gui.device.changed_title` | A céleszköz megváltozott | title of the warning below |
| `gui.device.changed_during_confirmation` | A kiválasztott meghajtó a megerősítés közben eltűnt vagy megváltozott; az írás nem indult el. Ellenőrizd a kiválasztást, és indítsd újra. | warning after the confirmation dialogs when the confirmed drive is no longer the selected one in the same plug-in session; pkexec is not started |
| `gui.result.target_gone` | A kiválasztott pendrive a művelet indulása előtt eltűnt (valószínűleg kihúzták). A célmeghajtóhoz nem nyúltunk; csatlakoztasd újra, és válaszd ki a listából. | log and failure dialog: the worker sent its regular closing event with target_modified false, exited normally, and the target path given to it no longer exists; every other end keeps the fail-closed texts |
