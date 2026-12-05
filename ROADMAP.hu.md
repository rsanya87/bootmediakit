[English](ROADMAP.md) | Magyar

# Roadmap

A BootMediaKit grafikus, nyílt forráskódú USB-készítő Linuxra: lemezképeket ír ki nyersen (DD/RAW), és Windows telepítő pendrive-ot készít UEFI (GPT) vagy Legacy BIOS (MBR) indításhoz. Jelenleg az Arch Linux családot támogatja (elsőként a CachyOS-t).

Ez az áttekintés az irányt mutatja, nem ígéret: a terv a tesztek eredményei szerint változhat, és dátumot nem vállal. A megjelent változásokat a [CHANGELOG.md](CHANGELOG.md) rögzíti.

## Honnan indultunk

- **0.1.3 (2026-11-03):** az első stabil Arch/CachyOS kiadás. Linux lemezképek nyers (DD/RAW) írása; Windows x64 UEFI telepítő GPT-n, egy nagy NTFS partícióval és egy UEFI:NTFS segédpartícióval; saját polkit-akció és root tulajdonú worker, a grafikus felület jogosultság nélkül fut.
- **0.2.1 (2026-11-05):** a 0.2.x sor első stabil kiadása: biztonságosabb lemezírás, megbízhatóbb hiba- és megszakításkezelés, stabilabb felület, bővebb regressziós tesztek.
- **0.2.2 (2026-11-10):** karbantartó kiadás új funkció nélkül: pontosabb forrás-fájlrendszer-ellenőrzés, egyetlen verziószám-forrás, shell-ellenőrzés a CI-ben, és loop-eszközös integrációs tesztek a valódi írókkal.
- **0.3.0 (2026-11-24):** új Windows Legacy BIOS/MBR mód: egyetlen aktív NTFS partíció a gépre telepített GNU GRUB (i386-pc) láncbetöltőjével. A Linux RAW és a Windows UEFI mód nem változott.
- **0.4.0 (2026-11-27):** asztali környezettől független, reszponzív felület: a rendszer világos/sötét beállításának követése sötét tartalékkal és kézi váltóval, dokumentált 880×550-es minimális ablakméret, érthető hiba hitelesítési ügynök nélkül. A három lemezíró viselkedését ujjlenyomat-tesztek rögzítik; nem változott. Fizikailag KDE Plasma, GNOME, XFCE, Cinnamon, MATE és LXQt alatt ellenőrizve.
- **0.5.0 (2026-11-28):** a Windows 7 és a Windows 8.1 külön ellenőrizve: Windows 7 SP1 csak Legacy BIOS módban, Windows 8.1 x64 Legacy BIOS és UEFI módban, Windows 8.1 x86 csak Legacy BIOS módban. A felület a jelszókérés előtt Windows 7-nél és 32 bites Windowsnál fel sem kínálja az UEFI módot. A három lemezíró nem változott.
- **0.6.0 (2026-11-30):** megbízhatósági és biztonsági regressziózárás a csomagolás előtt: a Windows UEFI írás törli egy korábbi Legacy írás rendszerbetöltő-kódját, a kiválasztott célmeghajtó sosem vált át másik meghajtóra, a Windows módú írás olyan ISO-val, amely biztosan nem Windows-telepítő, a jelszókérés előtt megáll, a telepítő egészében cseréli az alkalmazást, és van tesztelt eltávolító, egy diagnosztikai ablak pedig személyes adat nélküli jelentést készít. A Windows 11 26H2 aktív Secure Boot mellett három gépen mérve. A Linux RAW lemezíró nem változott.
- **0.6.5 (2026-12-05):** karbantartási kiadás: a grafikus felület kódja felelősségi körök szerint a `bmk_gui` csomagba bomlott, viselkedésváltozás nélkül, és egy biztonsági javítás: írás közben az indítógomb nem válhat újra aktívvá, így nem indulhat második írás. Fizikailag ellenőrizve KDE Plasma, GNOME, XFCE, Cinnamon, MATE és LXQt alatt. A lemezírók és a worker nem változtak.

A lezárt verziók részletes fejlesztési naplója: [docs/history/](docs/history/).

## Hol tartunk

**0.7.0 – fejlesztés alatt.** Cél: a közös telepítési szerződés (fájllista, függőségleltár, jogosultságok, a csomagban csak a futáshoz szükséges fájlok, frissítés és eltávolítás), a privilegizált worker felépítése (felelősségi körök szerinti szétbontás csak akkor, ha egy prototípus igazolja, hogy a moduljait biztonságosan be tudja tölteni), és a 0.6.5 után tervezett felületi javítások: a leghosszabb szövegekhez mért induló ablakméret, a rendszerbetűt követő minimális méret, a megjegyzett ablakméret, a tördelő állapotsor és jobban látható jelölőnégyzet. Minden felületi változás előbb készül el, és egyszer, minden asztali környezetben ellenőrizzük; utána a felület befagy. Az előző kiadás, a 0.6.5, 2026-12-05-én készült el.

A fejlesztés részletes állapota: [docs/progress.md](docs/progress.md).

## Verziók

| Verzió | Cél | Állapot |
|---|---|---|
| 0.4.0 | Asztali környezettől független, reszponzív felület világos/sötét témával; a lemezírók viselkedésének tesztes rögzítése; azonosítók a worker üzenetein | kész |
| 0.5.0 | Windows 7 (csak Legacy) és Windows 8/8.1 (Legacy és UEFI) ellenőrzése | kész |
| 0.6.0 | Megbízhatósági regressziózárás a csomagolás előtt: nyitott fizikai tesztek, telepítés, frissítés, eltávolítás | kész |
| 0.6.5 | Belső architektúra-rendezés: a grafikus felület (`app.py`) felelősségi körök szerinti szétbontása, viselkedésváltozás nélkül, és egy biztonsági javítás (futó írás közben nem indulhat második) | kész |
| 0.7.0 | Közös telepítési szerződés: fájllista, függőségleltár, a csomagban csak a futáshoz szükséges fájlok; a privilegizált worker felépítése (a 0.6.5-ből áthelyezve); ablakméret és felületi javítások | fejlesztés alatt |
| 0.8.0 | Magyar nyelvi katalógus és fordítási infrastruktúra | tervezett |
| 0.8.1 | Angol nyelv és nyelvválasztó („HU / EN”) | tervezett |
| 0.8.2 | További nyelvek befogadása kódmódosítás nélkül | tervezett |
| 0.9.0 | Disztribúciófüggetlen futásidejű képességréteg | tervezett |
| 0.9.1 | Arch/CachyOS natív csomag (PKGBUILD) | tervezett |
| 0.9.2 | Debian/Ubuntu DEB csomag | tervezett |
| 0.9.3 | Dokumentáció és közzétételi csomag, magyarul és angolul | tervezett |
| 1.0.0 | Végleges, terjeszthető kiadás | tervezett |

Köztes javítóverzió (például 0.5.1) csak valós, külön javítandó hiba esetén készül.

## Meghozott döntések

- **Windows UEFI a Windows 8.1 x64-től felfelé (a karbantartó döntése, 2026-11-28):** a Windows UEFI-mód a Windows 8.1 x64-től felfelé támogatott. A Windows 7 és minden 32 bites (x86) Windows ISO csak Legacy BIOS (MBR) módban használható; a program ezeknél az UEFI módot fel sem kínálja. A 32 bites (IA32) UEFI sehol nem támogatott. A mért indok: a Windows 7 UEFI módban a 0.5.0-ban kipróbált három környezet (egy VM és két fizikai gép, egy olyan integrált képpel, amelyen van `efi/boot/bootx64.efi`) egyikében sem indult el; a hivatalos Windows 7 SP1 ISO-n UEFI-s rendszertöltő egyáltalán nincs, a telepítőkép módosítása pedig nem cél.
- **Windows 8.1:** az x64 Legacy és UEFI módban, az x86 csak Legacy módban. A Windows 8-at (.1 nélkül) nem próbáltuk ki; a támogatás csak a ténylegesen kipróbált változatokra vonatkozik.
- **Secure Boot (a karbantartó döntése, 2026-11-28):** a BootMediaKit UEFI-médiája a UEFI:NTFS betöltőn át Secure Boot mellett is indulhat, ha a betöltő aláírt (a rögzített segédkép aláírását a 0.6.0-ban ellenőrizzük); a telepített rendszer Secure Boot-kompatibilitása a telepített rendszeren múlik, nem a BootMediaKiten. A Windows 10 alatti rendszerek (Windows 7, 8, 8.1) Secure Boot-viselkedése nem cél; Legacy BIOS módban a Secure Boot nem értelmezett, nem támogatjuk. Univerzális Secure Boot-kompatibilitást egyetlen dokumentum sem állít; a jegyzőkönyvek csak a mért gépet és a dátumot nevezik meg. A Windows-mérések magyar nyelvű képekkel készültek.
- **A 0.6.0 után a 0.6.5 (a karbantartó döntése, 2026-11-29):** a 0.6.0 kiadása után, a 0.7.0 előtt egy belső karbantarthatósági kör az `app.py`-t és a `worker.py`-t felelősségi körök szerint szétbontja. Új funkció nincs, a viselkedés nem változik; a kiindulás a kiadott és tesztelt 0.6.0. A 0.6.5 munkacím. A 0.6.1–0.6.4 szándékosan kimarad; a 0.6.0 utáni valódi hibajavítás ettől még lehet 0.6.1. A részletes tervet a karbantartó 2026-12-01-jén jóváhagyta.
- **A 0.6.5 a felület szétbontásával zárul (a karbantartó döntése, 2026-12-05):** a felület szétbontásának fizikai tesztjei után a 0.6.5 a grafikus felület szétbontását és az indítógomb biztonsági javítását tartalmazza. A privilegizált worker szétbontása a 0.7.0-ba kerül, mert ugyanazokat a telepített fájlokat és jogosultságokat érinti, mint az ott tervezett telepítési manifest és jogosultsági szerződés.
- **RAW mód, megállás kb. 95%-on a visszaellenőrzés alatt (a karbantartó döntése, 2026-11-28):** lezárva. Ellenőrzéssel újra kiírva a művelet hiba nélkül végigfutott; a megállás nem reprodukálható. Kódváltozás nincs.
- **Disztribúciók az 1.0.0-ban:** Arch/CachyOS és Debian/Ubuntu, natív csomaggal. A projekt egyszerre egy disztribúciócsaládot vesz fel, és csak az előző stabilizálása után bővít.
- **Fedora (RPM):** nem része az 1.0.0-nak; egy hibamentes 1.0.0 után újra mérlegeljük.
- **AppImage:** nincs tervben.
- **Flatpak:** nem cél, mert a program közvetlenül a blokkeszközökkel dolgozik.
- A grafikus felület és a lemezírási logika disztribúciófüggetlen marad; a csomagtelepítés, a függőségek felismerése, az asztali integráció és a polkit-beállítás külön, disztribúciónkénti rétegbe kerül.

## Tudatosan nem része az 1.0.0-nak

- Linux persistence
- Windows To Go
- ISO-letöltés és ISO-katalógus
- Több pendrive párhuzamos írása
- Kombinált BIOS+UEFI Windows-pendrive
- A Windows telepítő testreszabása vagy a WIM/ESD átalakítása
- 32 bites UEFI
- Windows 7 UEFI módban
- Fedora RPM, AppImage, Flatpak
- Minden asztali környezet és disztribúció általános támogatásának ígérete

## Hosszabb távú ötletek

Az 1.0.0 után kerülhetnek sorra; egyik sem vállalás.

- Kombinált BIOS+UEFI Windows-pendrive egyetlen MBR-rel
- Windows To Go és FreeDOS
- Linux persistence
- USB-meghajtók állapot- és kapacitástesztje
- Lemezkép-ellenőrzőösszegek és kiadói aláírás ellenőrzése
- Opcionális ISO-letöltés és ISO-katalógus
- Rugalmasabb formázási lehetőségek

## További dokumentumok

- [CHANGELOG.md](CHANGELOG.md): a kiadások változásai
- [docs/progress.md](docs/progress.md): az aktuális verzió részletes fejlesztési állapota
- [docs/history/](docs/history/): a lezárt verziók fejlesztési naplója
- [CONTRIBUTING.hu.md](CONTRIBUTING.hu.md): közreműködés
