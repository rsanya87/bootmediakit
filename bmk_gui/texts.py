"""User texts of the GUI by identifier (T2, moved from app.py).

gui_text() returns a GUI text by its identifier (docs/MESSAGES.md, GUI
texts); the pkexec exit codes and the UEFI restriction reasons map to
identifiers here. No widget is created in this module.
"""

from __future__ import annotations

from iso_utils import UEFI_BLOCK_32_BIT, UEFI_BLOCK_NO_X64_LOADER, UEFI_BLOCK_WINDOWS_7
from theme import tr


# pkexec(1), polkit 128: 126 = the user dismissed the authentication dialog;
# 127 = not authorized, no authorization obtained, or an error. Without a
# registered authentication agent pkexec tries its own textual agent, which
# fails without a terminal, so a missing agent also ends with 127. Only the
# exit code is used; pkexec's (possibly translated) text is only logged.
PKEXEC_DISMISSED = 126
PKEXEC_NOT_AUTHORIZED = 127


# Why the Windows UEFI mode is not offered (iso_utils.windows_uefi_block, T1).
UEFI_BLOCK_TEXTS = {
    UEFI_BLOCK_WINDOWS_7: "gui.boot_mode.legacy_only_windows7",
    UEFI_BLOCK_32_BIT: "gui.boot_mode.legacy_only_x86",
    UEFI_BLOCK_NO_X64_LOADER: "gui.boot_mode.legacy_only_no_x64_loader",
}


def gui_text(msg_id: str) -> str:
    """A user text of the GUI by its identifier (docs/MESSAGES.md, GUI texts)."""
    texts = {
        "gui.result.target_unknown": tr(
            "A háttérfolyamat záró jelzés nélkül állt le, ezért nem tudjuk, módosult-e a célmeghajtó. "
            "A célmeghajtó részleges állapotban maradhat; újrahasználat előtt készítsd el újra."
        ),
        "gui.device.choose": tr("Válassz céleszközt"),
        "gui.device.lost": tr(
            "A kiválasztott pendrive ({device}) eltűnt. Az írás le van tiltva; válassz céleszközt a listából. "
            "Ha ugyanezt a pendrive-ot csatlakoztatod újra, a program visszaválasztja, ha egyértelműen felismeri."
        ),
        "gui.device.lost_no_id": tr(
            "A kiválasztott pendrive ({device}) eltűnt. Az írás le van tiltva; válassz céleszközt a listából. "
            "A program ezt a pendrive-ot nem ismeri fel biztosan, ezért nem választja vissza."
        ),
        "gui.device.lost_status": tr("A kiválasztott pendrive eltűnt; válassz céleszközt."),
        "gui.device.reselected": tr("A korábbi pendrive ismét ki van választva."),
        "gui.device.changed_title": tr("A céleszköz megváltozott"),
        "gui.device.changed_during_confirmation": tr(
            "A kiválasztott meghajtó a megerősítés közben eltűnt vagy megváltozott; az írás nem indult el. "
            "Ellenőrizd a kiválasztást, és indítsd újra."
        ),
        "gui.result.target_gone": tr(
            "A kiválasztott pendrive a művelet indulása előtt eltűnt (valószínűleg kihúzták). "
            "A célmeghajtóhoz nem nyúltunk; csatlakoztasd újra, és válaszd ki a listából."
        ),
        "gui.diagnostics.button": tr("Diagnosztika…"),
        "gui.diagnostics.button_tooltip": tr(
            "A hibabejelentéshez szükséges adatok a programról, a rendszerről és az utolsó műveletről; "
            "személyes adat nélkül, a program semmit nem küld el."
        ),
        "gui.diagnostics.title": tr("Diagnosztikai adatok"),
        "gui.diagnostics.intro": tr(
            "A program, a rendszer, a lemezkezelő programok és az utolsó művelet adatai. "
            "Nem tartalmazza a lemezkép útvonalát és nevét, az eszköz- és partícióneveket, "
            "a modellt, a sorozatszámot, a kötetcímkéket, a csatolási pontokat, a felhasználó- és a gépnevet. "
            "A program semmit nem küld el és nem ment fájlba: a szöveget te másolod ki."
        ),
        "gui.diagnostics.collecting": tr("Adatok gyűjtése…"),
        "gui.diagnostics.ready": tr("Kész. Nézd át, mielőtt továbbadod."),
        "gui.diagnostics.copy": tr("Másolás a vágólapra"),
        "gui.diagnostics.copied": tr("A szöveg a vágólapra került."),
        "gui.diagnostics.close": tr("Bezárás"),
        "gui.button.erase_and_write": tr("Törlés és írás"),
        "gui.button.erase_this_drive": tr("Igen, ezt a meghajtót törlöm"),
        "gui.button.cancel": tr("Mégse"),
        "gui.button.stop": tr("Megszakítás"),
        "gui.button.stop_and_close": tr("Megszakítás és bezárás"),
        "gui.button.continue": tr("Folytatás"),
        "gui.cancel.pending_authentication": tr("Megszakítás kérve; a hitelesítés után érvényesül."),
        "gui.cancel.before_authentication": tr(
            "A megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt "
            "(ez nem szigorúan garantált). A hitelesítő ablak Mégse gombjával a művelet nem indul el, "
            "és a lemezhez nem nyúlunk."
        ),
        "gui.close.before_start": tr(
            "A jelszókérés még folyamatban van, a pendrive írása még nem kezdődött el. "
            "A hitelesítő ablak Mégse gombjával a művelet nem indul el, és a lemezhez nem nyúlunk. "
            "Ha itt szakítod meg, a megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt; "
            "ezt nem garantáljuk szigorúan, a célmeghajtó részleges állapotban maradhat.\n\n"
            "Megszakítod és bezárod?"
        ),
        "gui.cancel.confirm_before_start": tr(
            "A jelszókérés még folyamatban van, a pendrive írása még nem kezdődött el. "
            "A hitelesítő ablak Mégse gombjával a művelet nem indul el, és a lemezhez nem nyúlunk. "
            "Ha itt szakítod meg, a megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt; "
            "ezt nem garantáljuk szigorúan, a célmeghajtó részleges állapotban maradhat.\n\n"
            "Biztosan megszakítod?"
        ),
        "gui.interrupt.untouched": tr(
            "BootMediaKit: megszakítva (Ctrl+C). A háttérfolyamat nem indult el, a célmeghajtóhoz nem nyúltunk."
        ),
        "gui.interrupt.not_modified": tr(
            "BootMediaKit: megszakítva (Ctrl+C). A worker jelezte, hogy a célmeghajtót nem módosította."
        ),
        "gui.interrupt.complete": tr("BootMediaKit: megszakítva (Ctrl+C). A művelet előtte sikeresen befejeződött."),
        "gui.interrupt.partial": tr("BootMediaKit: megszakítva (Ctrl+C). A célmeghajtó részleges állapotban maradhat."),
        "gui.boot_mode.legacy_only_windows7": tr(
            "Windows 7: csak Legacy BIOS mód, az UEFI nem támogatott."
        ),
        "gui.boot_mode.legacy_only_x86": tr(
            "32 bites Windows: csak Legacy BIOS mód, a 32 bites UEFI nem támogatott."
        ),
        "gui.boot_mode.legacy_only_no_x64_loader": tr(
            "Nincs x64 UEFI-indítófájl (efi/boot/bootx64.efi): csak Legacy BIOS mód."
        ),
        "gui.boot_mode.uefi_unavailable_title": tr("Az UEFI mód nem használható"),
        "gui.grub.missing_legacy_only": tr(
            "A Legacy BIOS módhoz szükséges GRUB (i386-pc) nem található a gépen.\n\n"
            "Ehhez az ISO-hoz csak a Legacy BIOS mód használható. Telepítsd a grub csomagot "
            "(sudo pacman -S grub), majd indítsd újra a programot."
        ),
        "gui.mode.raw_ia32_only": tr(
            "Csak 32 bites UEFI-betöltő: 64 bites UEFI-s gépen valószínűleg nem indul; "
            "BIOS/CSM módban indulhat."
        ),
        "gui.mode.windows_not_installer": tr(
            "Ez a lemezkép nem Windows-telepítő ISO (nincs rajta sources/install.wim, .esd vagy .swm), "
            "ezért Windows módban nem írható ki; ehhez a „Lemezkép közvetlen kiírása” mód való."
        ),
        "gui.mode.windows_not_installer_title": tr("Nem Windows-telepítő ISO"),
        "gui.mode.windows_unverified": tr("Az ISO tartalma előre nem ellenőrizhető; a program írás előtt ellenőrzi."),
        "gui.mode.windows_legacy_only": tr(
            "MBR, aktív NTFS partíció, GRUB a /grub könyvtárban; UEFI-s gépen CSM-mel indul."
        ),
        "gui.confirm.windows_uefi_not_on_legacy": tr(
            "Legacy BIOS (CSM) módban induló gépen ez a pendrive nem indul, mert nincs rajta BIOS-os boot-kód: "
            "a mért gépen (Lenovo G565) néhány másodperc után, üzenet nélkül a következő indítóeszköz indult; "
            "más firmware másképp viselkedhet. Legacy BIOS-os géphez a Legacy BIOS (MBR) mód való."
        ),
        "gui.confirm.windows_bios_legacy_only": tr(
            "Írási mód: Windows telepítő, indítási mód: Legacy BIOS (MBR).\n"
            "MBR-t hoz létre egy aktív NTFS partícióval, és a GRUB láncbetöltőt a pendrive "
            "/grub könyvtárába telepíti. A Windows ISO eredeti fájljai másolódnak.\n\n"
            "FIGYELEM: ez a pendrive Legacy BIOS / CSM indításhoz készül. Ehhez az ISO-hoz az "
            "UEFI (GPT) mód nem használható; UEFI-s gépen a CSM (Legacy) indítást kell bekapcsolni."
        ),
    }
    return texts[msg_id]



def describe_privilege_failure(exit_code: int) -> tuple[str, str, str]:
    """(status line, dialog title, dialog text) for a worker that never started.

    BootMediaKit brings no authentication agent of its own, starts none and
    never falls back to sudo (docs/INVARIANTS.md B1).
    """
    if exit_code == PKEXEC_DISMISSED:
        return (
            tr("A jogosultságkérés megszakítva; a célmeghajtóhoz nem nyúltunk."),
            tr("A hitelesítés megszakítva"),
            tr(
                "A jelszókérő ablakot bezártad vagy megszakítottad, ezért a művelet nem indult el. "
                "A célmeghajtóhoz nem nyúltunk.\n\n"
                "Ha folytatnád, indítsd újra a műveletet, és add meg a rendszergazdai jelszót."
            ),
        )
    if exit_code == PKEXEC_NOT_AUTHORIZED:
        return (
            tr("Nem sikerült rendszergazdai jogosultságot kapni; a célmeghajtóhoz nem nyúltunk."),
            tr("A hitelesítés nem sikerült"),
            tr(
                "A rendszer nem adott jogosultságot a lemezíráshoz (pkexec kilépési kód: 127), "
                "ezért a művelet nem indult el. A célmeghajtóhoz nem nyúltunk.\n\n"
                "Lehetséges okok:\n"
                "• Ebben a munkamenetben nem fut polkit hitelesítési ügynök, ezért nem jelent meg "
                "jelszókérő ablak. A legtöbb asztali környezet indít ilyet; minimális ablakkezelő "
                "vagy távoli munkamenet esetén külön kell elindítani.\n"
                "• A jelszó hibás volt, vagy a felhasználód nem jogosult rendszergazdai műveletre.\n"
                "• A polkit szolgáltatás nem fut.\n\n"
                "Mit tegyél: indítsd el a munkamenetedhez tartozó polkit hitelesítési ügynököt, vagy "
                "jelentkezz be egy olyan grafikus munkamenetbe, amely elindítja; ellenőrizd, hogy a "
                "felhasználód rendszergazdai jogosultságú; majd próbáld újra. "
                "A BootMediaKit nem indít saját ügynököt, és nem használ sudo-t."
            ),
        )
    return (
        tr("A jogosultságkérés vagy a worker indítása nem sikerült."),
        tr("A művelet nem indult el"),
        tr(
            "A rendszergazdai jogosultságkérés megszakadt/megtagadásra került, "
            "vagy a biztonságos worker nem indult el. A célmeghajtóhoz nem nyúltunk."
        ),
    )
