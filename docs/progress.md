# Fejlesztési állapot (belső)

Ez a fájl a fejlesztés belső állapotkövetője: az aktuális verzió feladatai, a jóváhagyott eltérések a munkaleírástól, a halasztott tételek és a fizikai tesztek. A nyilvános áttekintés: [ROADMAP.hu.md](../ROADMAP.hu.md); a lezárt kiadások szakaszai: [history/](history/).

A feladat akkor tekinthető késznek, ha az automatizált ellenőrzések és a hozzájuk tartozó valós eszközös tesztek eredménye is rögzítve van.

## 0.6.0 — Fejlesztés alatt: megbízhatósági és biztonsági regressziózárás a csomagolás előtt

A kötelező szabályok: [docs/INVARIANTS.md](INVARIANTS.md), a korábbi hibák: [docs/LESSONS.md](LESSONS.md), a kiadás előtti fizikai ellenőrzőlista: [docs/REGRESSION_CHECKLIST.md](REGRESSION_CHECKLIST.md).

**Cél:** új írási funkció nélkül lezárni a csomagolás előtti regressziókat: a nyitott fizikai tesztek, a telepített példány (telepítés, frissítés, eltávolítás, újratelepítés), a CI kihagyásmentessége, gyűjthető diagnosztika, egységes függőséglista, a writer-ujjlenyomat tesztek. Mellette a 0.5.0-ban megfigyelt GUI-szépséghibák javítása (pörgő állapotjelző, folyamatsáv súlyozása).

### Állapot

- [ ] T0. Ág; a nyitott fizikai tesztek listájának összegyűjtése (0.2.2 és 0.3.0 maradékai)
- [ ] T1. Telepített példány ellenőrzése: tiszta telepítés, frissítés, eltávolítás, újratelepítés
- [x] T2. CI-jelentés: a kötelező loop/QEMU tesztek nem lehetnek csendben kihagyva — *2026-11-28/29, a 0.5.0-ból átvett OVMF-ellenőrzéssel összevonva: `860f4f1` (teszt-EFI-program), `58bcad5` (OVMF loop-teszt: a termelési UEFI-writer pendrive-ja usb-storage-ként a qemu-xhci-n, Secure Boot nélküli OVMF-fel eljut a teszt-EFI-programig; a gazda root-futtatása 14/14, a két ideiglenes negatív kontroll jel nélkül), `e3c765c` (CI: az integrációs lépés kihagyásnál elbukik, modulonkénti összegzés a job summaryban, `ovmf` a runneren), `d513516` (a választott firmware tulajdonos csomagja `dpkg -S`-sel). CI-futás `46199263314` (ubuntu-26.04): 443 egység- és 12 integrációs teszt, kihagyás nélkül; a választott leíró `60-edk2-x86_64.json` (`/usr/share/OVMF/OVMF_CODE_4M.fd`), QEMU 10.2.1, az OVMF-indítás kb. 2,8 s. Bizonyító erő: loop + QEMU/OVMF, teszt-EFI, Secure Boot ki; nem bizonyítja a valódi Windows Setup indulását.*
- [ ] T3. Hibadiagnosztika (gyűjthető napló személyes adat nélkül)
- [ ] T4. Dokumentáció és függőséglista egységesítése
- [x] T5. Writer-ujjlenyomat tesztek ellenőrzése és szükség szerinti bővítése — *2026-11-28, `c7f228b`: új ujjlenyomat-eset nem kell; a 0.5.0 GUI-oldali Windows 7 / x86 / darabolt WIM szűrése nem writer-kód, a `copy_file_range` tartalék-üzenet szövege (a 0.5.0 egyetlen worker-változása) csak másolási hibánál jelenik meg, a golden fájlokban nem szerepel, a `test_worker` és a `test_messages` fedi; a négy Windows golden fájl a folyamatsáv súlyozása miatt az A6 kapun át frissült (a gazda jóváhagyásával), a RAW golden fájlok változatlanok; új teszt: `WindowsProgressPercentTests`*
- [ ] T6. Kiadási commit

A munkaleírás első tételei, a T0–T6 előtt:

- [x] Szerzői jogi sor a README-kben (`d3ce5f7`; a gazda lezárta, 2026-11-28).
- [x] A „Művelet állapota” pörgő jelzője: a „folyamatban” ikon íve 90 ms-onként 30 fokot fordul (`QTimer`, csak ebben az állapotban; minden más állapot, a művelet vége, a hiba, a megszakítás és az ablak bezárása leállítja); a téma tokenjeiből és a DPI-arányból rajzol, témaváltáskor az új színnel; az akadálymentes név és az állapotszövegek változatlanok; a csökkentett mozgás a munkaleírás szerint kimarad. — *kód és offscreen tesztek: 2026-11-28 (`363e7a9`). A gazda jelentése (2026-11-28, telepített fejlesztői build a fő gépen): „a pörgő állapotjelző jó, minden állapotban az elvárt a működése, az ablak átméretezésekor sem áll le, akkor sem, ha a legkisebb megengedett méretig zsugorítom, és közben átrendezi az ablakot.”*
- [x] A folyamatsáv súlyozása a két Windows writerben, 1. lépés (a 2. lépés, a ténylegesen kiírt bájtok mérése, opcionális), a T5-tel együtt. A6-kapu (a gazda jóváhagyása, 2026-11-28): *jelenség* – a gazda megfigyelése szerint Windows UEFI és Legacy módban a csík a partíciók után rögtön kb. 40–45%-ra ugrik, a lassú másolás onnan indul; *ok* – a rögzített 42%-os másolási kezdőpont: a pár másodperces előkészítés kapta a skála 42%-át (mellékesen a 41%-os csatolás a 42%-os „másolás” bejelentése után egy pontot visszalépett); *változás* – a `worker.py`-ban csak a `percent` értékek (előkészítés 2–5, BMK_EFI 7/8, „másolás” és csatolás 9, a másolás kezdete 10, a másolási ív 75/86; a 85/96-os végpontok, a visszaellenőrzés 86–98, a GRUB 99 és a 100 változatlan), a sorrend, a parancsok, a szövegek, az `msg_id`-k és a megszakítási határok nem; a négy Windows golden fájlban a százalékok, a fejléc íve (`[75, 86]`) és fájlonként egy további `worker.copy.progress` esemény (a szélesebb ív és a meglévő ritkítás következménye), a RAW golden fájlok bájtra azonosak; *kockázat* – alacsony, tájékoztató mezők; *teszt* – a Windows writerek százaléka monoton nem csökken, és az első másolási esemény előtt legfeljebb 10% (a golden fájlokon és élő writer-futáson). — *kód és automatizált tesztek: 2026-11-28 (`c7f228b`). A gazda jelentése (2026-11-28, telepített fejlesztői build a fő gépen): „A tesztek sikeresek, a folyamat jelző csík tervezetten működik uefi és legacy íráskor is, a százalékok jók, minden rendben, jóváhagyom.”*

### Meghozott döntések

- **RAW, 95%-os megállás a visszaellenőrzés végén (a gazda döntése, 2026-11-28): lezárva.** A gazda ellenőrzéssel újra kiírta a lemezképet, a művelet hiba nélkül végigfutott; a jelenség nem reprodukálható. Kódváltozás nincs.
- **Secure Boot (a gazda döntése, 2026-11-28):** a BootMediaKit UEFI-médiája a UEFI:NTFS betöltőn át Secure Boot mellett is indulhat, ha a betöltő aláírt (a rögzített segédkép EFI-binárisainak aláírását a 0.6.0-ban ellenőrizzük); a telepített rendszer Secure Boot-kompatibilitása a telepített rendszeren múlik, nem a BootMediaKit dolga. A Windows 10 alatti rendszerek (7, 8, 8.1) Secure Boot-viselkedése nem cél; Legacy BIOS módban a Secure Boot nem értelmezett, nem támogatjuk. A Windows 11 26H2 Secure Boot-eredményét a gazda jelenti. A 0.5.0-ból átvett OVMF-ellenőrzés a CI-ben csak Secure Boot nélkül fut. Univerzális Secure Boot-garanciát egyetlen dokumentum sem állíthat; csak a mért gépet és a dátumot.

### Jóváhagyott és dokumentált eltérések a munkaleírástól

- **Sorrend (a gazda döntése, 2026-11-28):** a 0.5.0 szakasz áthelyezése és a 0.6.0 indítása után: szerzői jogi sor a README-kben; a pörgő állapotjelző; a folyamatsáv súlyozása a T5-tel együtt (a writer-ujjlenyomat golden fájlok a folyamatsáv miatt úgyis változnak, A6 kapu); a T2 (CI) a 0.5.0-ból átvett OVMF-ellenőrzéssel összevonva; a GRUB-maradvány az UEFI-módú pendrive-on (így az UEFI-writer módosításakor már lesz OVMF-es indítási regressziós teszt); majd a T3, a T1, a T4 és a kisebb javaslatok (RAW ia32-figyelmeztetés, a worker UEFI-elutasító üzenetének átfogalmazása).
- **A 0.5.0-ból átvett OVMF-ellenőrzés (a 0.5.0 T3-ja, a gazda döntése, 2026-11-28):** loop + QEMU OVMF-indítási teszt a termelési `write_windows_uefi` íróval, a SeaBIOS-teszt mintájára, `BMK_QEMU=1` alatt csendes kihagyás nélkül; csak Secure Boot nélkül. A 0.6.0-ban a T2 része. A 0.6.0 T3-ja ettől független (diagnosztika).

### Belső megjegyzések

- **A rögzített UEFI:NTFS segédkép aláírása (csak olvasás, 2026-11-28; csak a gazda fő gépére érvényes, nyilvános dokumentumba nem kerül).** A telepített segédkép (SHA-256 egyezik a `fetch_uefi_ntfs.py`-ben rögzítettel) EFI-binárisai közül hat aláírt: `EFI/Boot/bootx64.efi`, `bootia32.efi`, `bootaa64.efi` és `EFI/Rufus/ntfs_x64.efi`, `ntfs_ia32.efi`, `ntfs_aa64.efi`; a többi (`bootarm.efi`, `bootriscv64.efi`, az összes `exfat_*.efi`, `ntfs_arm.efi`, `ntfs_riscv64.efi`) nem. A lánc mind a hatnál: „Microsoft Windows UEFI Driver Publisher” ← „Microsoft Corporation UEFI CA 2011” ← „Microsoft Corporation Third Party Marketplace Root”. A fájlok Authenticode SHA-256-ja egyezik az aláírásban tárolt kivonattal (saját számítás és `sbverify`; egy módosított másolaton az `sbverify` hash-hibát jelez). A gép `db` változójában megvan a „Microsoft Corporation UEFI CA 2011” (és a 2023-as Microsoft UEFI CA-k is); az aláíró tanúsítvány erre a CA-ra visszavezethető (`openssl verify -partial_chain -no_check_time`, a db-ből kinyert CA-val; a 2023-as CA-val és egy nem kapcsolódó db-tanúsítvánnyal ugyanez elbukik). A gép `dbx` változója 421 SHA-256 bejegyzést tartalmaz, tanúsítványt nem; a hat fájl Authenticode- és teljes fájl-hashe nincs köztük. Az aláíró és a CA 2011 tanúsítványa 2026 júniusában lejárt; hogy egy firmware ezt figyeli-e, nem mért. Az `sbverify --cert` ezen a verzión (sbsigntools 0.9.5) nem különböztette meg a megbízható tanúsítványt: nem kapcsolódó tanúsítvánnyal is „Signature verification OK”-t adott, ezért a megbízhatósági láncra nem bizonyíték. Hogy a pendrive Secure Boot mellett elindul-e, ebből nem következik; az csak méréssel dönthető el (a gazda Windows 11 26H2 Secure Boot-mérése).

### Későbbre halasztva

- A 0.4.0-ból nyitva maradt halasztott tételek: [docs/history/0.4.0.md](history/0.4.0.md), „Későbbre halasztva”.
- A 0.5.0 szakasza: [docs/history/0.5.0.md](history/0.5.0.md).

### Fizikai és kézi tesztek (a gazda végzi; csak az ő visszajelzése alapján pipálva)

A 0.2.2 és a 0.3.0 óta nyitott pontok; a gazda pontonként dönti el, hogy elvégzi-e, vagy dokumentáltan halasztja. A végleges listát a T0 rögzíti.

- [ ] Windows 11 26H2 (hivatalos ISO) Secure Boot be/ki, a jelenlegi kódon, legalább a partícióválasztóig (a gazda jelenti).
- Windows 7 / 8.1 adathordozók Secure Boot-viselkedése: **nem cél** (a gazda döntése, 2026-11-28, lásd „Meghozott döntések”).
- [ ] Legalább két különböző gyártójú/firmware-családú UEFI gép Windows UEFI módban.
- [ ] Forrás-ISO FUSE/hálózati helyről (elutasítás/elfogadás üzenete), valamint `fuseblk` (ntfs-3g) fájlrendszerről.
- [ ] USB kihúzás és visszacsatlakoztatás a GUI frissítési ciklusa közben.
- [ ] Forrás/cél ütközés és a céllemez védelme fizikai próbával, kizárólag ártalmatlan, eldobható eszközökön.
- [ ] Teljes Windows-telepítés végigvitele Legacy módú pendrive-ról.
- [ ] Külső USB-SSD (ha a gazda ezt tesztelőeszköznek használja): `lsblk -t` (LOG-SEC), `RM` jelzés és a program eszközszűrése, a LESSONS szerint.
- [ ] A [REGRESSION_CHECKLIST.md](REGRESSION_CHECKLIST.md) kötelező pontjai.
