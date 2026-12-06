[English](CONTRIBUTING.md) | Magyar

# Közreműködés

A BootMediaKit korai szakaszban lévő projekt. A megbízhatóság és az adatbiztonság fontosabb a funkciók számánál.

## Mielőtt a kódhoz nyúlsz

Ezeket olvasd el először (magyarul): a [`docs/INVARIANTS.md`](docs/INVARIANTS.md) sorolja fel azokat a szabályokat, amelyeket egyetlen változtatás sem sérthet meg (a három writer befagyasztott), a [`docs/LESSONS.md`](docs/LESSONS.md) a már megtörtént hibákat, a [`docs/REGRESSION_CHECKLIST.md`](docs/REGRESSION_CHECKLIST.md) pedig azokat a fizikai ellenőrzéseket, amelyeket a karbantartó minden kiadás előtt elvégez. Egy új worker-üzenethez a [`docs/MESSAGES.md`](docs/MESSAGES.md)-ben felsorolt `msg_id` kell.

1. Nézd meg a `ROADMAP.hu.md`-t, a `docs/progress.md`-t és a meglévő hibajegyeket, hátha a probléma már ismert.
2. A grafikus felület maradjon jogosultság nélküli. A privilegizált műveletek maradjanak a szűk hatókörű workerben, és csak kifejezett megerősítés után induljanak.
3. Minden romboló művelet előtt közvetlenül ellenőrizd újra a cél blokkeszközt. A rendszerlemez védelmi ellenőrzéseit soha ne gyengítsd kényelmi okból.
4. Minden hibajavításhoz adj hozzá vagy frissíts automatizált tesztet.
5. Írd le, hogy egy teszt mockolt, egységszintű, hardverszintű, firmware-szintű vagy valódi Windows Setup-teszt.

## Karbantartói dokumentumok

A karbantartói dokumentumok csak egy nyelven léteznek, hogy minden változtatás egyszer készüljön el:

- Magyarul: [docs/INVARIANTS.md](docs/INVARIANTS.md), [docs/LESSONS.md](docs/LESSONS.md), [docs/REGRESSION_CHECKLIST.md](docs/REGRESSION_CHECKLIST.md), [docs/progress.md](docs/progress.md) és a lezárt kiadások naplói a [docs/history/](docs/history/) alatt.
- A [docs/MESSAGES.md](docs/MESSAGES.md) angolul írja le az üzenetazonosítókat; a benne lévő felületi szövegek a program magyar forrásszövegei.
- A [CHANGELOG.md](CHANGELOG.md), a kiadási jegyzetek és a [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) csak angolul léteznek.

A felhasználóknak és a közreműködőknek szóló dokumentumok angolul (eredeti fájlnév) és magyarul (ugyanaz a név `.hu.md` végződéssel) is léteznek: README, CONTRIBUTING, ROADMAP és `docs/TESTING`. Ha valamelyiket módosítod, mindkét nyelvi változatot frissítsd.

## Fejlesztői környezet

A jelenlegi alap Arch-alapú Linuxot céloz. A futási függőségek azok az Arch-csomagok, amelyeket az `install.sh` telepít, és mindkét README felsorol: `pyside6`, `util-linux`, `parted`, `ntfs-3g`, `ntfsprogs`, `dosfstools`, `polkit`, `7zip` és `grub` (csak a `grub-install` és az i386-pc modulok, a Windows Legacy BIOS módhoz). A `wimlib` a 0.1.2 óta nincs használatban (nincs WIM-darabolás). A tesztekhez ezen felül a DejaVu Sans, a Noto Sans és az Adwaita Sans betűtípus kell (Arch: `ttf-dejavu`, `noto-fonts`, `adwaita-fonts`), a `shellcheck`, a `desktop-file-utils`, az integrációs tesztekhez a `mkfs.ext4` (Arch: `e2fsprogs`), és azok QEMU-s indítási próbáihoz a `qemu-system-x86_64` (Arch: `qemu-system-x86`). A futásidejű, a teszt- és a CI-függőségek teljes táblázata: [docs/TESTING.hu.md](docs/TESTING.hu.md#függőségek).

## A kód felépítése

- Az `app.py` a grafikus felület belépési pontja és főablaka. Felépíti az ablakot, ellenőrzi a lemezképet, a módot és a meghajtót, és írás előtt elkéri a megerősítéseket.
- A `bmk_gui/` az `app.py`-ból kiemelt GUI-kódot tartalmazza: `devices.py` (a meghajtólista adatai és az okok, amiért egy meghajtó nem választható célnak, Qt nélkül), `texts.py` (a GUI-szövegek azonosító szerint és a pkexec kilépési kódjai), `widgets.py` (saját méretezésű címkék, jelölőnégyzetek, gombok és a naplónézet), `dialogs.py` (a diagnosztikai ablak), `device_controller.py` (a meghajtó-lekérdezés, a kiválasztott meghajtó és az eltűnt meghajtó jelzése) és `operation_controller.py` (egy írás privilegizált workere: az indítás pkexec-en át, az eseményei, a megszakítás, a vége).
- A `worker.py` a privilegizált író, egyetlen fájl. Az `iso_utils.py`, a `ui_helpers.py`, a `theme.py` és a `diagnostics.py` segédmodul.
- Az `app.py` a `bmk_gui` modulokat modulként importálja és minősítve hívja (`devices.human_size(...)`, nem `from bmk_gui.devices import human_size`), így a definíció helyén patch-elő teszt minden hívót elér. Egy `bmk_gui` modul soha nem importálja az `app.py`-t vagy a workert, és tesztek kedvéért semmi nincs újraexportálva. Az importokat a `tests/test_module_boundaries.py` ellenőrzi.
- Új modul a `py_compile` parancsba (ez a fájl, mindkét README, a `docs/TESTING`, a CI) és az `install.sh`-ba kerül; új `bmk_gui` modul a `diagnostics.GUI_FILES`-ba is. Ezeket a listákat a csomagolási és a diagnosztikai tesztek ellenőrzik.

## Tesztek

```bash
python3 -m py_compile app.py worker.py iso_utils.py ui_helpers.py theme.py diagnostics.py fetch_uefi_ntfs.py version.py bmk_gui/__init__.py bmk_gui/devices.py bmk_gui/dialogs.py bmk_gui/widgets.py bmk_gui/texts.py bmk_gui/device_controller.py bmk_gui/operation_controller.py
bash -n install.sh uninstall.sh bootmediakit-worker
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v
```

A GUI-tesztekhez `PySide6` kell. A CI ezen felül a `shellcheck -S warning install.sh uninstall.sh bootmediakit-worker` parancsot és rootként a loop-eszközös integrációs teszteket is futtatja:

```bash
sudo -E env BMK_INTEGRATION=1 QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests/integration -v
```

A Windows Legacy BIOS pendrive QEMU/SeaBIOS-os és a Windows UEFI pendrive QEMU/OVMF-es (Secure Boot nélküli) indítási próbájával együtt, ahogy a CI is futtatja:

```bash
sudo -E env BMK_INTEGRATION=1 BMK_QEMU=1 QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests/integration -v
```

Az OVMF-próbához QEMU firmware-leírókkal érkező OVMF-firmware kell (Arch: `edk2-ovmf`; Ubuntu CI: `ovmf`, amelynek firmware-fájljai az általa behúzott `ovmf-generic` csomagból jönnek). A követelményeiket és a kihagyási feltételeiket, valamint egy kész pendrive csak olvasó kézi QEMU-próbáját lásd a `docs/TESTING.hu.md`-ben. Az alkalmazás verziószáma csak a `version.py`-ban él; csak egy kiadási commit változtathatja meg.

Ne állítsd, hogy egy fizikai eszközzel vagy a Windows Setuppal kapcsolatos hiba javítva van, pusztán egységtesztek alapján. Valódi USB-írási tesztet csak eldobható adathordozón végezz.

## Pull requestek

- Írd le a problémát és a várt viselkedést.
- Add meg a teszteredményeket és a teszt szintjét.
- Csatold a releváns naplókat, a személyes útvonalak, sorozatszámok és nem kapcsolódó azonosítók eltávolítása után.
- Ha indokolt, frissítsd a `CHANGELOG.md`-t és a `docs/progress.md`-t.

## A hozzájárulások licence

A BootMediaKithez beküldött hozzájárulások (pull requestek, javítások) a projekt licence, a GPL-3.0-only alatt kerülnek a projektbe; lásd: [LICENSE](LICENSE). Csak olyan munkát küldj be, amelyet jogosult vagy így licencelni.
