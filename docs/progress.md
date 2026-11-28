# Fejlesztési állapot (belső)

Ez a fájl a fejlesztés belső állapotkövetője: az aktuális verzió feladatai, a jóváhagyott eltérések a munkaleírástól, a halasztott tételek és a fizikai tesztek. A nyilvános áttekintés: [ROADMAP.hu.md](../ROADMAP.hu.md); a lezárt kiadások szakaszai: [history/](history/).

A feladat akkor tekinthető késznek, ha az automatizált ellenőrzések és a hozzájuk tartozó valós eszközös tesztek eredménye is rögzítve van.

## 0.6.0 — Fejlesztés alatt: megbízhatósági és biztonsági regressziózárás a csomagolás előtt

A kötelező szabályok: [docs/INVARIANTS.md](INVARIANTS.md), a korábbi hibák: [docs/LESSONS.md](LESSONS.md), a kiadás előtti fizikai ellenőrzőlista: [docs/REGRESSION_CHECKLIST.md](REGRESSION_CHECKLIST.md).

**Cél:** új írási funkció nélkül lezárni a csomagolás előtti regressziókat: a nyitott fizikai tesztek, a telepített példány (telepítés, frissítés, eltávolítás, újratelepítés), a CI kihagyásmentessége, gyűjthető diagnosztika, egységes függőséglista, a writer-ujjlenyomat tesztek. Mellette a 0.5.0-ban megfigyelt GUI-szépséghibák javítása (pörgő állapotjelző, folyamatsáv súlyozása).

### Állapot

- [ ] T0. Ág; a nyitott fizikai tesztek listájának összegyűjtése (0.2.2 és 0.3.0 maradékai)
- [ ] T1. Telepített példány ellenőrzése: tiszta telepítés, frissítés, eltávolítás, újratelepítés
- [ ] T2. CI-jelentés: a kötelező loop/QEMU tesztek nem lehetnek csendben kihagyva
- [ ] T3. Hibadiagnosztika (gyűjthető napló személyes adat nélkül)
- [ ] T4. Dokumentáció és függőséglista egységesítése
- [ ] T5. Writer-ujjlenyomat tesztek ellenőrzése és szükség szerinti bővítése
- [ ] T6. Kiadási commit

A munkaleírás első tételei, a T0–T6 előtt:

- [x] Szerzői jogi sor a README-kben (`d3ce5f7`; a gazda lezárta, 2026-11-28).
- [ ] A „Művelet állapota” pörgő jelzője: a „folyamatban” ikon íve 90 ms-onként 30 fokot fordul (`QTimer`, csak ebben az állapotban; minden más állapot, a művelet vége, a hiba, a megszakítás és az ablak bezárása leállítja); a téma tokenjeiből és a DPI-arányból rajzol, témaváltáskor az új színnel; az akadálymentes név és az állapotszövegek változatlanok; a csökkentett mozgás a munkaleírás szerint kimarad. — *kód és offscreen tesztek: 2026-11-28; a gazda ellenőrzése a valódi ablakban (forog írás közben, megáll a végén, témaváltáskor is) nyitott*
- [ ] A folyamatsáv súlyozása a két Windows writerben (1. lépés: a rögzített százalékok lenyomása; 2. lépés opcionális), a T5-tel együtt.

### Meghozott döntések

- **RAW, 95%-os megállás a visszaellenőrzés végén (a gazda döntése, 2026-11-28): lezárva.** A gazda ellenőrzéssel újra kiírta a lemezképet, a művelet hiba nélkül végigfutott; a jelenség nem reprodukálható. Kódváltozás nincs.
- **Secure Boot (a gazda döntése, 2026-11-28):** a BootMediaKit UEFI-médiája a UEFI:NTFS betöltőn át Secure Boot mellett is indulhat, ha a betöltő aláírt (a rögzített segédkép EFI-binárisainak aláírását a 0.6.0-ban ellenőrizzük); a telepített rendszer Secure Boot-kompatibilitása a telepített rendszeren múlik, nem a BootMediaKit dolga. A Windows 10 alatti rendszerek (7, 8, 8.1) Secure Boot-viselkedése nem cél; Legacy BIOS módban a Secure Boot nem értelmezett, nem támogatjuk. A Windows 11 26H2 Secure Boot-eredményét a gazda jelenti. A 0.5.0-ból átvett OVMF-ellenőrzés a CI-ben csak Secure Boot nélkül fut. Univerzális Secure Boot-garanciát egyetlen dokumentum sem állíthat; csak a mért gépet és a dátumot.

### Jóváhagyott és dokumentált eltérések a munkaleírástól

- **Sorrend (a gazda döntése, 2026-11-28):** a 0.5.0 szakasz áthelyezése és a 0.6.0 indítása után: szerzői jogi sor a README-kben; a pörgő állapotjelző; a folyamatsáv súlyozása a T5-tel együtt (a writer-ujjlenyomat golden fájlok a folyamatsáv miatt úgyis változnak, A6 kapu); a T2 (CI) a 0.5.0-ból átvett OVMF-ellenőrzéssel összevonva; a GRUB-maradvány az UEFI-módú pendrive-on (így az UEFI-writer módosításakor már lesz OVMF-es indítási regressziós teszt); majd a T3, a T1, a T4 és a kisebb javaslatok (RAW ia32-figyelmeztetés, a worker UEFI-elutasító üzenetének átfogalmazása).
- **A 0.5.0-ból átvett OVMF-ellenőrzés (a 0.5.0 T3-ja, a gazda döntése, 2026-11-28):** loop + QEMU OVMF-indítási teszt a termelési `write_windows_uefi` íróval, a SeaBIOS-teszt mintájára, `BMK_QEMU=1` alatt csendes kihagyás nélkül; csak Secure Boot nélkül. A 0.6.0-ban a T2 része. A 0.6.0 T3-ja ettől független (diagnosztika).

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
