[English](README.md) | Magyar

# BootMediaKit

**BootMediaKit** egy grafikus, nyílt forráskódú Linuxos USB-készítő. A grafikus felület Python és PySide6 alapú; a lemezre írást külön, root tulajdonú wrapperen és saját Polkit-szabályon át indított, izolált Python worker végzi.

**Verzió:** `0.6.5` (stabil kiadás, 2026-12-05)  
**Elsődleges platform:** Arch Linux család (elsőként CachyOS)  
**Az alkalmazás licence:** GNU GPL-3.0-only  
Copyright (C) 2026 rsanya87

> A 0.6.5 karbantartási kiadás. A grafikus felület kódja felelősségi körök szerint a `bmk_gui` csomagba bomlik, viselkedésváltozás nélkül, és egy szándékos biztonsági javítás: írás közben az indítógomb nem válhat újra aktívvá, így ugyanarra a meghajtóra nem indulhat második írás. A három írási mód (Linux DD/RAW, Windows UEFI, Windows Legacy BIOS), a worker és a writer-ujjlenyomat golden fájljai a 0.6.0 óta változatlanok. Az automatizált GitHub Actions ellenőrzések sikeresek (592 egység-, csomagolási és offscreen GUI-teszt; 15 rootként futó loop-eszközös integrációs teszt, köztük a Legacy pendrive QEMU/SeaBIOS alatti és a Windows UEFI pendrive Secure Boot nélküli QEMU/OVMF alatti indítása). A 0.6.5-tel fizikailag ellenőrizve: a telepített build KDE Plasma/Wayland alatt (jelszókérés, kihúzott célmeghajtó, Linux RAW írás visszaolvasással, megszakítás és bezárás írás közben), valamint a felület KDE Plasma, GNOME, Xfce, LXQt, MATE és Cinnamon alatt. A 0.6.0 Windows-eredményei (lásd: [Secure Boot](#secure-boot)) továbbra is a változatlan writerekre vonatkoznak. Ezek a teszteredmények a kipróbált konfigurációkra vonatkoznak, nem általános kompatibilitási garanciát. A BootMediaKit nem teljes Rufus-funkciópótlás.

## Jelenlegi funkciók

- Külön, root tulajdonú worker-wrapper és saját Polkit akció; a GUI nem kap rendszergazdai jogosultságot.
- Biztonságos megszakítási kérés a GUI-ból; a worker írási egységek között áll le, nem kényszerített folyamatkilövéssel.
- A forrás és a cél fizikai meghajtójának ütközésvizsgálata; a cél meghajtóazonosságának ismételt ellenőrzése közvetlenül a törlés előtt.
- A rendszer- és swap-meghajtók védelme, valamint LUKS/LVM/RAID/swap kötetek elutasítása.
- Partíciók és címkék részletes megjelenítése a megerősítés előtt; dupla megerősítés nagy vagy nem eltávolítható USB-meghajtóknál.


- Reszponzív PySide6 felület, amely a rendszer betűtípusát és a Qt saját nagy DPI-s méretezését használja: magas képernyőn egy oszlop, alacsonyon két oszlop tömörebb térközökkel. A legkisebb ablakméretet a program induláskor méri meg abból, hogy az aktuális rendszerbetűvel mennyi szöveg jelenhet meg egyszerre az ablakban: 15 px-es Noto Sans betűvel 812×605 logikai képpont, kisebb betűvel ugyanilyen széles és alacsonyabb, sokkal nagyobb betűvel szélesebb (legfeljebb 1100 px). Betű-, képernyő- vagy felbontásváltáskor újraméri, és sosem nagyobb a munkaterületnél. Ekkora vagy nagyobb ablakban a felületen nincs görgetősáv, csak a napló görgethető a saját dobozában. Ennél kisebb méretnél (kis munkaterületen, például egy 1280×800-as kijelzőn 125%-on) a felület görgethető, de egyetlen vezérlő sem tűnik el. Ezt offscreen tesztek ellenőrzik DejaVu Sans, Noto Sans és Adwaita Sans betűvel; a mért minimumot valódi asztali környezetben még nem ellenőriztük. A korábbi változatok rögzített 880×550-es minimumát KDE Plasma alatt (Wayland, CachyOS), virtuális gépben GNOME (Wayland), XFCE, Cinnamon és MATE (X11), valamint LXQt alatt ellenőriztük (lásd [docs/history/0.4.0.md](docs/history/0.4.0.md) és [docs/TESTING.hu.md](docs/TESTING.hu.md)).
- Világos/sötét megjelenés, amely a rendszert követi (ha az nem állapítható meg, sötét), jobb felül nap/hold gyorsváltóval; a gomb menüje visszaállítja a rendszer szerinti módot.
- Élő elteltidő-kijelzés a pendrive készítésének tényleges futási idejéről.
- Saját BootMediaKit alkalmazásikon az ablakhoz, a tálcához és az alkalmazásmenühöz.
- A meghajtóadatok világos és sötét módban is jól olvashatók (KDE Plasma, GNOME, XFCE, Cinnamon, MATE és LXQt alatt ellenőrizve); a partíciók teljes listája a kis `i` információs ikon fölé húzott egérmutatóval jelenik meg.

- ISO, IMG, BIN és RAW lemezképek közvetlen kiírása.
- Nyers lemezkép írása után opcionális teljes visszaolvasás.
- Windows telepítő ISO-k felismerése, hogy ne kerüljenek véletlenül nyers kiírásra.
- Windows x64 UEFI telepítő készítése GPT lemezen, két partícióval:
  - egy nagy NTFS Microsoft Basic Data partíció az eredeti Windows ISO fájljainak;
  - egy 1 MiB-os FAT `BMK_EFI` UEFI:NTFS segédpartíció a pendrive végén. A GPT-típusa Microsoft Basic Data (nem EFI System), be van állítva a NoDriveLetter (GUID-specifikus 63-as) attribútum, és a GPT partíciónév, valamint a FAT kötetcímke is `BMK_EFI`.
- Windows telepítő pendrive **Legacy BIOS/CSM** indításhoz, az „Indítási mód” választóval: MBR lemez egyetlen aktív NTFS partícióval az eredeti Windows ISO fájljainak, és GNU GRUB i386-pc indító, amely az ISO saját Windows `bootmgr`-ét indítja. Lásd: [Windows Legacy BIOS/MBR – hogyan működik?](#windows-legacy-biosmbr--hogyan-működik).
- Az eredeti `install.esd`, `install.wim` és a többi Windows telepítőfájl változatlanul kerül át. Nincs ESD→WIM konvertálás és SWM-darabolás; a már darabolt képet (`install.swm`, `install2.swm`, …) a program felismeri, és változatlanul másolja.
- A hivatalos UEFI:NTFS segédkép méretének és Git-blob SHA-1 azonosítójának ellenőrzése telepítéskor és használat előtt.
- A Windows telepítő nagy NTFS partíciója megőrzi az ISO eredeti kötetcímkéjét; a `BMK_EFI` név kizárólag a kis segédpartícióhoz tartozik.
- A segédkép visszaolvasásos ellenőrzése a pendrive-ra írás után.
- A kernel NTFS3 driverét részesíti előnyben, az ntfs-3g tartalék lehetőséggel.
- Kikapcsolt SHA-256 visszaellenőrzésnél megpróbálja a kernel `copy_file_range`, majd `sendfile` fájlmásolását használni; ha az ISO9660 és NTFS3 közötti mindkét gyors másolási mód nem támogatott, automatikusan visszaáll a streamelt másolásra.
- Ritkítja a grafikus folyamatfrissítéseket, és csak az USB fájlrendszerét üríti ki, nem a gép összes meghajtóját.
- A fájlok kiírását kötegelt lemezre ürítéssel végzi, nem minden fájl után külön fsync művelettel.
- Opcionális SHA-256 visszaellenőrzés minden átmásolt Windows fájlra. A Windows mód gyorsabb induló beállítása miatt ez alapértelmezésben ki van kapcsolva, de a grafikus felületen bármikor bekapcsolható.
- Grafikus folyamatjelző és napló.
- Rendszergazdai engedélykérés csak a tényleges, romboló lemezművelethez.

## Windows UEFI:NTFS – hogyan működik?

A megoldás az UEFI:NTFS projekt és a Rufus által használt elrendezést követi: a pendrive első, nagy partíciója NTFS, és az eredeti Windows telepítőfájlokat tartalmazza. A második, kisméretű FAT segédpartíció a lemez legvégére kerül. GPT esetén ezt a Rufus Microsoft Basic Data típusúnak jelöli és beállítja a NoDriveLetter attribútumot ahelyett, hogy második EFI System Partitionként deklarálná. Ez fontos: a Windows Setup hibázhat, ha ugyanazon a gépen két ESP-t talál.

A gép UEFI firmware-e a FAT partícióról elindítja az UEFI:NTFS betöltőt. Az betölti az NTFS UEFI illesztőprogramot, megkeresi ugyanazon az USB-eszközön az NTFS partíciót, majd elindítja rajta a Windows x64 EFI bootloadert.

A tiszta UEFI:NTFS segédképet a telepítő a Rufus hivatalos GitHub-forrásából, rögzített commitból tölti le, majd ellenőrzi a pontos méretét, Git-blob SHA-1 és SHA-256 azonosítóját. USB-készítéskor a program egy ideiglenes másolat FAT kötetcímkéjét `RUFUS_BOOT` értékről `BMK_EFI` értékre állítja a `fatlabel` eszközzel. A hitelesített upstream képfájl változatlan marad, az aláírt EFI binárisokhoz nem nyúlunk. Az elkészült ideiglenes képet SHA-256 alapján visszaellenőrzi a pendrive-ról, és külön ellenőrzi a `BMK_EFI` kötetcímkét is.

A Windows ISO fájljai eredeti formában kerülnek az NTFS partícióra. Így a FAT32 4 GiB-os fájlkorlátja nem érvényesül, és az ESD/WIM képfájlt sem kell módosítani. CachyOS-on a program először a Linux kernel NTFS3 driverét használja; ha az nem érhető el vagy nem tudja csatolni a kötetet, az ntfs-3g a kompatibilitási tartalék. A fájlok kiírása után csak a cél USB fájlrendszerét szinkronizálja. Kikapcsolt SHA-256 módban először kernel-assisted `copy_file_range`, majd szükség esetén `sendfile` másolást próbál használni. Csak akkor vált a biztonságos streamelt másolásra, ha egyik gyors útvonal sem támogatott. A teljes SHA-256 visszaolvasás a teljes adatmennyiséget újra elolvassa, ezért lassabb USB 2.0 pendrive-oknál jelentős időt adhat hozzá; emiatt alapértelmezésben kikapcsolt, de opcionálisan kérhető.

**Fontos:** a Windows UEFI (GPT) módban készült pendrive csak UEFI módban indul; az a gép, amely Legacy BIOS/CSM módban indítja, nem indul róla. Az UEFI mód törli a pendrive első szektorának BIOS-os boot-kód területét, azt is, amit egy korábbi Legacy-írás ott hagyott. Legacy BIOS-os géphez a Legacy BIOS (MBR) mód való. Egy mért gép viselkedése: [docs/TESTING.hu.md](docs/TESTING.hu.md#a-060-megerősített-fizikai-ellenőrzése) (GRUB-maradvány UEFI adathordozón).

### Secure Boot

A Rufus által közzétett UEFI:NTFS segédkép tartalmaz Secure Boot aláírású x64 UEFI:NTFS összetevőket. Ez **nem jelent minden gépen garantált Secure Boot kompatibilitást**: a firmware tanúsítványtárolója, a Microsoft harmadik féltől származó UEFI CA beállítása és a visszavonási lista eltérhet. Egyes gépeken engedélyezni kell a harmadik féltől származó UEFI tanúsítványokat, más esetben a firmware visszautasíthat egy visszavont aláírást. A BootMediaKit nem kapcsolja ki a Secure Bootot és nem módosít firmware-beállításokat.

Mérve 2026-11-30-án a hivatalos Windows 11 26H2 x64 ISO-val, Windows UEFI módban, a BootMediaKit 0.6.0 kiadásjelölt buildjével, aktív Secure Boot mellett (user mód, a firmware-ben ellenőrizve): egy Gigabyte AX370-Gaming K5 alaplapon (BIOS F54e) a pendrive-ról indított teljes telepítés eljutott a Windows beállítási (OOBE) szakaszáig; egy ASRock B550M Phantom Gaming 4 és egy ASRock B650M-HDV/M.2 alaplapon a Windows Telepítő elindult a pendrive-ról, és eljutott a lemezválasztóig. Más firmware, más kulcsok vagy egy későbbi visszavonás eltérő eredményt adhat; csak ezek a gépek és ez a dátum mért.

## Windows Legacy BIOS/MBR – hogyan működik?

UEFI nélküli, vagy CSM (legacy) módban használt UEFI-s géphez válaszd a Windows módot, és az **Indítási mód** legyen **Legacy BIOS (MBR)**. A választó csak felismert Windows telepítő ISO-nál aktív; az alapérték továbbra is az UEFI (GPT). Windows 7 ISO-nál, 32 bites (x86) Windows ISO-nál és `efi/boot/bootx64.efi` nélküli ISO-nál az UEFI (GPT) nem választható: az ISO kiválasztásakor a program automatikusan a Legacy BIOS (MBR) módot állítja be, és a mód leírása megmondja, miért.

A BootMediaKit ekkor MBR partíciós táblát készít egyetlen aktív NTFS partícióval (típus: `7`), amely 1 MiB-tól a pendrive végéig tart. Erre másolja az eredeti Windows ISO fájljait, majd lefuttatja a gépre telepített `grub` csomag `grub-install` programját. A BIOS az MBR-ből a GRUB indítókódját tölti be, a partíció előtti résből a GRUB magját, az NTFS partíció `/grub` könyvtárából pedig a modulokat és a `grub.cfg`-t. A `grub.cfg` az `ntldr /bootmgr` paranccsal elindítja a Windows rendszerindító-kezelőjét, onnan a Windows Telepítő a megszokott módon folytatódik. Az SHA-256 ellenőrzés csak az ISO fájljaira vonatkozik; a `/grub` könyvtár utána kerül fel.

- **Nincs beépített indítókód.** A BootMediaKit ehhez a módhoz nem tartalmaz és nem tölt le indítókódot, és más projektből sem másol Microsoft MBR- vagy boot-szektor-kódot. Az indítókódot a gép saját `grub-install` programja írja ki.
- **A gép rendszere érintetlen marad.** A `grub-install` csak `--target=i386-pc` kapcsolóval fut, a `--boot-directory` a pendrive saját NTFS csatolási pontjára mutat, utolsó argumentuma pedig az újraellenőrzött USB-eszköz. A BootMediaKit soha nem futtat EFI-s `grub-install`-t, `grub-mkconfig`-ot vagy `efibootmgr`-t, és indítókönyvtárként elutasítja a gép gyökérkönyvtárát, valamint a `/boot`, az `/efi` és az alattuk lévő könyvtárakat; indítókönyvtár csak a pendrive NTFS partíciójának csatolási pontja lehet.
- **Legacy indításhoz készül.** A pendrive Legacy BIOS/CSM indításhoz készül. NTFS-driver nélküli UEFI firmware-en (például a QEMU OVMF-en) **nem** indul. Az ISO saját `efi/boot/bootx64.efi` fájlja azonban a pendrive-ra kerül, ezért olyan gépen, amelynek UEFI firmware-e olvassa az NTFS-t, UEFI módban is elindulhat. Erre ne építs: UEFI-s géphez az UEFI (GPT) indítási módot használd, ahol az ISO ezt engedi; a csak Legacy módban használható Windows 7-hez és 32 bites Windowshoz helyette a CSM (Legacy) indítást kapcsold be. A megerősítő ablak is figyelmeztet erre.
- **Régebbi gépekhez.** A mód régebbi gépekhez készült. Az újabb Windows telepítők ellenőrzik a hardverkövetelményeket, és régi gépen megtagadhatják a telepítést; ez a Windows Telepítő döntése, nem a pendrive hibája.
- Feltételek és elutasítások: 2 TiB-os vagy nagyobb meghajtót nem fogad el (az MBR korlátja); 512 bájtos logikai szektor kell, mint az UEFI módban; Windows XP / Server 2003 jellegű ISO (`i386` könyvtár `bootmgr` nélkül) nem támogatott; ha az ISO gyökerében már van `grub` nevű elem, a program megáll, nem írja felül. `grub-install` és `/usr/lib/grub/i386-pc` nélkül a Legacy érték a felületen tiltott.
- Tesztelés: az automatikus tesztek a termelési íróval loop-eszközre írják a pendrive-ot, és QEMU/SeaBIOS alatt egy teszt-`bootmgr`-ig indítják. A valódi Windows ISO-kkal és gépeken végzett fizikai teszteket az aktuális verzióra a [docs/progress.md](docs/progress.md), a korábbiakra a [docs/history/](docs/history/) követi.

### Jelenlegi korlátozások

- Windows telepítő: **UEFI x64 (GPT)** vagy **Legacy BIOS/CSM (MBR)**, pendrive-onként egy mód; kombinált BIOS+UEFI Windows pendrive még nincs. A Linux ISOHybrid/DD mód az ISO saját bootképessége szerint Legacy BIOS és UEFI rendszeren is használható.
- Windows To Go, FreeDOS, Linux persistence és Windows 11 telepítő testreszabása még nincs.
- A jelenlegi elrendezés 512 bájtos logikai szektorú USB-meghajtót igényel.
- A telepítőszkript egyelőre Arch-alapú rendszereket támogat; Debian/Ubuntu és Fedora későbbi fejlesztési cél.
- A Windows 10 és Windows 11 IoT Enterprise LTSC x64 UEFI telepítése a tesztelt rendszeren sikeresen befejeződött. Aktív Secure Boot mellett a hivatalos Windows 11 26H2 x64 ISO teljes telepítése a [Secure Boot](#secure-boot) részben felsorolt három gép közül az egyiken eljutott a beállítási (OOBE) szakaszig, a másik kettőn a Windows Telepítő a lemezválasztóig jutott (2026-11-30).
- A fájl-ellenőrzés a másolt fájlok méretét és SHA-256 hashét ellenőrzi. Az ISO eredetiségét vagy kiadói aláírását nem vizsgálja.
- Az automatikus világos/sötét mód a Qt jelzését követi. GNOME alatt a Qt ezt a GTK-téma nevéből veheti: sötét GTK-témánál (például `adw-gtk3-dark`) az Automatikus mód akkor is sötét, ha a GNOME Beállításokban a világos megjelenés van kiválasztva (GNOME 51.1 alatt mérve). A menü kézi Világos/Sötét módja ezt felülírja.

### Kipróbált Windows-verziók

A Windows-támogatás csak az alábbi kombinációkra vonatkozik. A méréseket a karbantartó magyar nyelvű telepítőképekkel végezte; más nyelveket külön nem teszteltünk. A „lemezválasztó” azt jelenti, hogy a Windows Telepítő betöltött, és eljutott a lemezválasztó képernyőig; fizikai gépen a telepítést innen nem folytattuk.

- **Windows 7 SP1:** csak Legacy BIOS (MBR) módban; az UEFI mód nem támogatott, és a program Windows 7 ISO-nál fel sem kínálja. Mérve a hivatalos x64 és x86 képpel (virtuális gépben a telepítés befejeződött, és az asztal elindult; fizikai gépen a Telepítő eljutott a lemezválasztóig), valamint egy harmadik féltől származó, integrált x64 képpel (két fizikai gépen a Telepítő eljutott a lemezválasztóig; virtuális gépben a fájlmásolás eljutott a Telepítő első újraindításáig). A hivatalos Windows 7 adathordozón nincs USB 3-driver, ezért USB 3 porton a Telepítő nem biztos, hogy megtalálja a pendrive-ot, vagy drivert kérhet (egy gépen az integrált képpel is előfordult); használj USB 2 portot. Ez ismert Windows 7-korlát, nem BootMediaKit-hiba.
- **Windows 8.1 with Update x64:** Legacy BIOS és UEFI módban. UEFI: virtuális gépben a telepítés befejeződött, és a Windows elindult; fizikai gépen a Telepítő eljutott a lemezválasztóig. Legacy: virtuális gépben és fizikai gépen a Telepítő eljutott a lemezválasztóig; a virtuális gépben a fájlmásolás eljutott a Telepítő első újraindításáig.
- **Windows 8.1 with Update x86:** csak Legacy BIOS módban (a Telepítő virtuális gépben és fizikai gépen is eljutott a lemezválasztóig). A 32 bites UEFI egyik képnél sem támogatott.
- **Windows 8 (8.1 nélkül):** nem próbáltuk ki.
- **Secure Boot:** Windows 7 és Windows 8.1 adathordozóval nem tesztelt.

A részletes jegyzőkönyv: [docs/history/0.5.0.md](docs/history/0.5.0.md), az ISO-k listája: [docs/TESTING.hu.md](docs/TESTING.hu.md).

## Telepítés Arch-alapú Linuxon

A telepítőnek internetkapcsolat kell, mert a hivatalos Rufus GitHub-forrásból letölti a rögzített UEFI:NTFS segédképet, majd ellenőrzi.

```bash
chmod +x install.sh
./install.sh
```

Indítás az alkalmazásmenüből vagy terminálból:

```bash
bootmediakit
```

Szükséges Arch csomagok:

- `pyside6` — grafikus felület
- `util-linux` — `lsblk`, `blockdev`, `sfdisk`, `wipefs`, `mount` és `umount`
- `parted` — `partprobe`, hogy a kernel újraolvassa a partíciós táblát
- `ntfs-3g` — NTFS csatolás
- `ntfsprogs` — `mkfs.ntfs` formázó (Arch külön csomag)
- `dosfstools` — `fatlabel` a BMK_EFI FAT kötetcímkéjének beállításához és ellenőrzéséhez
- `polkit` — jogosultságemelés
- `7zip` — Windows ISO felismerése
- `grub` — a `grub-install` és az i386-pc modulok a Windows Legacy BIOS módhoz. A BootMediaKit csak ezeket használja, és a `grub-install`-t kizárólag a kiválasztott pendrive-ra futtatja. A csomag telepítése **nem** módosítja a gép saját rendszerbetöltőjét. A csomag telepítés utáni üzenete a `grub-install` és a `grub-mkconfig` futtatását javasolja; ez a gép saját rendszerbetöltőjére vonatkozik, a BootMediaKit-hez nem kell.

A futásidejű, a teszt- és a CI-függőségek teljes táblázata, azzal együtt, hogy melyik csomag melyik programot adja: [docs/TESTING.hu.md](docs/TESTING.hu.md#függőségek).

Az íráshoz a polkit szolgáltatás és a grafikus munkamenetben futó polkit hitelesítési ügynök szükséges; az ügynök jeleníti meg a jelszókérő ablakot. A legtöbb asztali környezet elindít ilyet (Archon például `polkit-kde-agent`, `polkit-gnome`, `lxqt-policykit` vagy `mate-polkit`); minimális ablakkezelőnél vagy távoli munkamenetben előfordulhat, hogy a disztribúció ügynökét magadnak kell elindítanod. A BootMediaKit nem hoz magával ügynököt, nem indít ilyet, és soha nem tér át `sudo`-ra. Ügynök nélkül a hitelesítés sikertelen (a pkexec kilépési kódja 127); a BootMediaKit ilyenkor leírja, mit ellenőrizz, és a célmeghajtóhoz nem nyúl.

A telepítő a fenti csomagokat kifejezetten telepítettként jelöli (`pacman -D --asexplicit`), azokat is, amelyek egy másik csomag függőségeként már a gépen voltak. Különben annak a másik csomagnak az eltávolítása után árvává válhatnának (a `pacman -S --needed` a már telepített csomagot kihagyja, és a telepítési okát nem változtatja). Az eltávolító ezt nem vonja vissza.

## Eltávolítás

```bash
./uninstall.sh
```

A script maga kéri a rendszergazdai jelszót (`sudo`). Ha a fájl nem futtatható, például egy régebbi példányban, futtasd így: `bash uninstall.sh`. Eltávolítja, amit a telepítő a rendszerre tett: a `/usr/lib/bootmediakit` könyvtárat, a worker-wrappert a `/usr/libexec/bootmediakit` alatt, a polkit-akciót, a menübejegyzést, az ikont, a `bootmediakit` parancsot és a UEFI:NTFS segédképet a `/usr/share/bootmediakit` alatt.

Megtartja a beállításaidat (`~/.config/BootMediaKit`, például a megjelenés választását) és a fenti csomagokat, amelyek kifejezetten telepítettként maradnak. Ha valamelyikre már nincs szükséged, te döntesz róla: például jelöld ismét függőségként, majd listázd ki azokat a csomagokat, amelyekre már semmi nem épül:

```bash
sudo pacman -D --asdeps 7zip
pacman -Qdtq
```

Csomagot csak akkor távolíts el, ha meggyőződtél róla, hogy a gépen más nem használja.

## Automatikus tesztek

```bash
python3 -m py_compile app.py worker.py iso_utils.py ui_helpers.py theme.py diagnostics.py fetch_uefi_ntfs.py version.py bmk_gui/__init__.py bmk_gui/devices.py bmk_gui/dialogs.py bmk_gui/widgets.py bmk_gui/texts.py bmk_gui/device_controller.py bmk_gui/operation_controller.py
bash -n install.sh uninstall.sh bootmediakit-worker
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v
```

A GUI-tesztekhez (`tests/test_app.py`) `PySide6` kell; a CI ezen felül a `shellcheck -S warning install.sh uninstall.sh bootmediakit-worker` parancsot is futtatja.

Az egységtesztek ellenőrzik a célmeghajtó-védelmet, a forrás/cél ütközésvizsgálatot, a GPT partícióelrendezést, a partícióneveket, az sfdisk típusokat, az ISO szerkezetét, a fájlmásolási manifestet, az SHA-256 visszaellenőrzést, a megszakítást és a csomagolást. Az opcionális loop-eszközös integrációs tesztek a valódi RAW, Windows UEFI és Windows Legacy BIOS írót futtatják rootként egy lemezképfájlon; `BMK_QEMU=1` mellett a Legacy BIOS pendrive-képet QEMU/SeaBIOS alatt el is indítják:

```bash
sudo -E env BMK_INTEGRATION=1 QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests/integration -v
```

`BMK_INTEGRATION=1`, root jog és a szükséges programok nélkül ezek kimaradnak; részletek: [docs/TESTING.hu.md](docs/TESTING.hu.md). Egyik szint sem helyettesíti a valódi USB-s, firmware-es és Windows Telepítő tesztet.

## Fejlesztési irány

Elsőként az Arch/CachyOS változatot stabilizáljuk. A Debian/Ubuntu csomag ezután következik; a Fedora nem része az 1.0.0-nak. Részletek: [ROADMAP.hu.md](ROADMAP.hu.md), [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.hu.md](CONTRIBUTING.hu.md). A minden változtatásnál kötelező szabályok, a korábbi hibák tanulságai és a kiadás előtti fizikai ellenőrzőlista: [docs/INVARIANTS.md](docs/INVARIANTS.md), [docs/LESSONS.md](docs/LESSONS.md), [docs/REGRESSION_CHECKLIST.md](docs/REGRESSION_CHECKLIST.md).

## Windows Telepítő több belső meghajtó esetén

Ha a `setupact.log` naplóban `GetMachineInfo: Couldn't find info for boot disk`, `CanBeSystemVolume` vagy „The selected disk is not the computer's boot disk” jelenik meg, előfordulhat, hogy a Windows PE több belső HDD/SSD mellett rosszul azonosítja a boot-/rendszerlemezt. Ez nem feltétlenül a telepítő pendrive hibája. A `Shift+F10` után futtasd a `diskpart`, majd `list disk` parancsot, és a kapacitás alapján azonosítsd a céllemezt. Diagnosztikai próbához ideiglenesen válaszd le a nem célként használt belső meghajtókat, és csak a cél SSD maradjon csatlakoztatva a telepítő USB mellett. **Ne futtass `clean` parancsot a másodlagos lemezen.** UEFI-s Windows telepítéshez a céllemeznek GPT partíciós táblát kell használnia. [Microsoft UEFI/GPT útmutató](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/configure-uefigpt-based-hard-drive-partitions?view=windows-11).

## Diagnosztikai adatok hibabejelentéshez

A napló melletti **Diagnosztika…** gomb egy csak olvasható ablakot nyit, benne rövid jelentéssel a hibabejelentéshez: a program verziója és hogy a telepített példány fut-e, a kernel és a disztribúció, a Python, a PySide6 és a Qt verziója, az asztali környezet és a munkamenet típusa, a `grub-install`, az `sfdisk`, a `wipefs`, az `lsblk`, a `mkfs.ntfs`, az `ntfs-3g`, a `7z` és, ha telepítve van, a `qemu-system-x86_64` verziója (maguktól a programoktól, `LC_ALL=C`-vel), elérhető-e a kernel `ntfs3` drivere, valamint az utolsó művelet (mód, eredmény, a worker üzenetazonosítói, a használt NTFS-driver, a meghajtó mérete, csatolófelülete és logikai szektormérete).

A jelentés nem tartalmazza a lemezkép útvonalát és nevét, az eszköz- és partícióneveket, a modellt, a sorozatszámot, a WWN-t, a by-id neveket, a kötetcímkéket, a UUID-ket, a csatolási pontokat, a felhasználó- és a gépnevet, valamint a home könyvtárat; az utolsó művelet hibaüzenete szűrve kerül bele, és az a sor, amelyben ilyen érték maradna, `<removed>` jelzést kap. A BootMediaKit semmit nem küld el és nem ment: a jelentést te olvasod el, és a **Másolás a vágólapra** gombbal másolod ki.

## Biztonság

Az USB teljes tartalma törlődik. Mindig ellenőrizd a meghajtó eszköznevét, típusát és kapacitását. Csak olyan pendrive-ot használj, amelyen nincs megőrzendő adat. A program írás előtt újraellenőrzi a céleszközt és tiltja a rendszerlemezt, de a téves eszközválasztás kockázatát semmilyen program nem tudja teljesen megszüntetni.

Ha a grafikus felület írás közben bezárul vagy megszakad a kapcsolata a workerrel, a worker a következő írási határon biztonságosan leáll, de a pendrive részlegesen írt állapotban maradhat. Ilyenkor az eszközt használat előtt újra kell írni.

## Külső összetevők

A BootMediaKit nem tartalmaz átmásolt Rufus alkalmazás-forráskódot. Telepítéskor a hivatalos Rufus tárolóból külön licencű UEFI:NTFS segédképet tölt le; ez harmadik féltől származó UEFI bootloader- és fájlrendszer-driver binárisokat tartalmaz. A forrásokra, szerzői jogokra és licencekre vonatkozó részletek: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

A BootMediaKit független projekt, nem áll kapcsolatban a Rufus projekttel és a Microsofttal. A Windows a Microsoft védjegye.
