# Fejlesztési állapot (belső)

Ez a fájl a fejlesztés belső állapotkövetője: az aktuális verzió feladatai, a jóváhagyott eltérések a munkaleírástól, a halasztott tételek és a fizikai tesztek. A nyilvános áttekintés: [ROADMAP.hu.md](../ROADMAP.hu.md); a lezárt kiadások szakaszai: [history/](history/).

A feladat akkor tekinthető késznek, ha az automatizált ellenőrzések és a hozzájuk tartozó valós eszközös tesztek eredménye is rögzítve van.

## 0.5.0 — Fejlesztés alatt: Windows 7 (Legacy) és Windows 8/8.1 (Legacy és UEFI) minősítése

A kötelező szabályok: [docs/INVARIANTS.md](INVARIANTS.md), a korábbi hibák: [docs/LESSONS.md](LESSONS.md), a kiadás előtti fizikai ellenőrzőlista: [docs/REGRESSION_CHECKLIST.md](REGRESSION_CHECKLIST.md).

**Cél:** a Windows 7, 8 és 8.1 telepítő ISO-k működését külön-külön igazolni; a Windows 10/11 sikere nem bizonyítja a régebbi telepítőkét. A támogatási ígéret csak a ténylegesen kipróbált ISO-kra és módokra terjed ki. Windows 7: csak Legacy BIOS (MBR); Windows 8/8.1: Legacy és UEFI.

### Állapot

- [ ] T0. Ág, ISO-tesztkészlet jegyzőkönyve (a gazda adatai alapján)
- [ ] T1. ISO-felismerés ellenőrzése az összes tesztelt változaton (csak `scan_windows_iso`/GUI-módválasztás) — *a kód és az automatizált tesztek elkészültek (2026-11-28); a gazda ellenőrzi az I1-, I2- és I4-UEFI-elutasítás tételeit, utána pipálható*
- [ ] T2. Windows 7 UEFI elutasítása érthető hibával (fail-closed)
- [ ] T3. Loop/QEMU ellenőrzés a termelési íróval (SeaBIOS, OVMF) a minősített változatokra, ahol lehetséges
- [ ] T4. Dokumentáció: csak bizonyított kompatibilitás
- [ ] T5. Kiadási commit

### Meghozott döntések

- **32 bites UEFI (a gazda döntése, 2026-11-28):** a 32 bites (IA32) UEFI nem támogatott; az x86 Windows adathordozó csak Legacy BIOS módban támogatott. Kódváltoztatás nem kell: a worker UEFI-előellenőrzése (`scan_windows_iso`) az `efi/boot/bootx64.efi` nélküli ISO-t már ma elutasítja, a pendrive első írása előtt. A GUI előzetes jelzése (ilyen ISO-nál ne ajánlja fel a UEFI módot, érthető üzenettel) a T1/T2 feladata. Nyilvánosan: `ROADMAP.md`/`ROADMAP.hu.md`, „Decisions made” / „Meghozott döntések”.
- **Secure Boot (a gazda döntése, 2026-11-28):** a Windows 7 / 8.1 adathordozók Secure Boot-viselkedését a 0.5.0-ban nem teszteljük; „nem tesztelt” marad, és a 0.6.0 Secure Boot-ellenőrzései közé kerül. Nyilvánosan: `docs/TESTING.md`/`docs/TESTING.hu.md`, az ISO-tesztkészlet szakasz vége.

- **Windows UEFI a Windows 8.1 x64-től felfelé (a gazda döntése, 2026-11-28, a T1 indításakor):** a Windows 7 és minden 32 bites (x86) Windows ISO-nál az UEFI mód tiltott, és a GUI-ban nem is választható: az ISO kiválasztásakor, a jelszókérés előtt a GUI letiltja az UEFI-elemet, a Legacy BIOS módot választja, és a mód leírása megmondja, miért. A 32 bites UEFI sehol nem támogatott. A felismerés: a `sources/idwbinfo.txt` `BuildBranch` (`win7…`) és `BuildArch` (`x86`) értéke; e fájl nélkül az `efi/boot/bootx64.efi` szabály. A worker fail-closed előellenőrzése változatlan. Nyilvánosan: `ROADMAP.md`/`ROADMAP.hu.md` „Decisions made” / „Meghozott döntések”, `docs/TESTING.md`/`docs/TESTING.hu.md`, README-k. A nem Windowsos (RAW) lemezképek 32 bites UEFI-képét a T1 nem érinti (külön javaslat).
- **A `copy_file_range` tartalék-üzenet szövege (a gazda jóváhagyása, 2026-11-28, a T1 része):** a worker egyetlen módosítása, csak a szöveg (`worker.copy.fallback_sendfile`); a logika, a writerek és a golden fájlok változatlanok.

### Jóváhagyott és dokumentált eltérések a munkaleírástól

- **A T0 előtt: a dokumentumok kétnyelvűsítése (a gazda kérése, 2026-11-27).** A felhasználóknak és közreműködőknek szóló dokumentumok angolul (eredeti fájlnév) és magyarul (`.hu.md`) is elérhetők: README, CONTRIBUTING, ROADMAP, docs/TESTING. A CHANGELOG, a kiadási jegyzetek, a THIRD_PARTY_NOTICES és a LICENSE csak az eredeti nyelvükön maradnak; a karbantartói dokumentumok (INVARIANTS, LESSONS, REGRESSION_CHECKLIST, progress, history/, MESSAGES) egynyelvűek. Csak dokumentáció és doksi-tesztek; a kód, a worker, a writerek és a golden fájlok nem változnak.

### Későbbre halasztva

- A 0.4.0-ból nyitva maradt halasztott tételek: [docs/history/0.4.0.md](history/0.4.0.md), „Későbbre halasztva”.

### Fizikai és kézi tesztek (a gazda végzi; csak az ő visszajelzése alapján pipálva)

A VM-es és a fizikai eredményt csak a gazda jelentheti; a jegyzőkönyvben külön oszlopba kerülnek. Az ISO-k (I1–I5): [TESTING.md](TESTING.md), „ISO test set (0.5.0)”.

**Szintek:**

1. A betöltő elindul.
2. A Setup felülete teljesen betölt, és a „Telepítés most” után eljut az első képernyőig (kiadáslista, termékkulcs vagy lemezválasztó); a jegyzőkönyvbe az kerül, melyik képernyőig jutott. Fizikai gépen itt megállunk; ha a Setup eljut a lemezválasztóig, ott is megállunk, belső lemezen nem lépünk tovább.
3. A fájlmásolás elindul.
4. Teljes telepítés és első indítás.

**Szabályok:**

- Fizikai gépen csak az 1–2. szint; belső lemezen soha nem lépünk tovább a lemezválasztónál.
- VM: QEMU, a boot-média `snapshot=on` módban, minden futásnál friss célmeghajtó; Legacy = SeaBIOS, UEFI = OVMF Secure Boot nélkül. Minden UEFI-teszt rekordja megmondja a Secure Boot állapotát (0.5.0-ban: ki). Fizikai gépeken a gazda jelentése szerint a Secure Boot nem volt bekapcsolva (a gépek gyári alapállapota nem ellenőrzött); a fizikai UEFI-sorok ezt jelölik. A Windows 7 / 8.1 UEFI-tesztek Secure Boot mellett a 0.5.0-ban nem teszteltek.
- VM, Legacy, teljes telepítés (tanulság az I2 bónusz-telepítéséből, 2026-11-28): a Setup első újraindítása után a pendrive nem lehet az első boot-eszköz, különben a telepítés elölről kezd. Ezért a Legacy 4. szintű VM-futás `--boot-order target --boot-menu` kapcsolóval indul (induláskor a boot menüben a pendrive választható, a további újraindítások a célról indulnak), vagy az első újraindítás után a futást le kell állítani, és `--resume`-mal a célról folytatni. Az I1 teljes telepítése (2026-11-28) a `--boot-order target --boot-menu` úton, `--resume` nélkül ment végig.
- Pendrive: 8 GB elég az I1–I4-hez (az I3 adata ≈ 4,3 GB, 4 GB-os nem elég), 16 GB kell az I5-höz.
- Várakozás a 2. szint első képernyőjére (az ISO-szerkezet és a Setup ismert viselkedése alapján, nem mérés): az I1 és az I2 `sources/ei.cfg` fájlja `EditionID=Professional`, `Channel=Retail`, ezért a Setup valószínűleg nem mutat kiadáslistát, hanem a Professional kiadást telepíti; az I3-nál és az I4-nél nincs `ei.cfg`, így a Setup termékkulcsot kérhet. Az I1-nél és az I2-nél ez mérés alapján bejött (fizikai gép és VM, 2026-11-28: kulcskérés és kiadáslista nélkül, Professional, a lemezválasztóig). Az I3-nál és az I4-nél is bejött (VM és fizikai gép, 2026-11-28): a Setup termékkulcsot kért, kiadáslistát nem mutatott. A Microsoft dokumentációjában közölt Windows 8.1 Pro KMS-ügyfél telepítési kulcsot (GVLK) a Setup mindkét, retail jellegű médián elfogadta, és a telepítés továbbment (aktiválás nélkül); ez cáfolja a korábbi várakozást, hogy retail jellegű médián nem fogadja el. A kulcs szövege nem kerül a repóba. Az ISO-kat nem módosítjuk (nincs `ei.cfg`/`PID.txt` beillesztés).
- A Windows 7 hivatalos médiája nem tartalmaz USB 3-meghajtót: modern, csak xHCI-portos gépen a Setup nem biztos, hogy látja a pendrive-ot. Ez ismert Windows 7-korlát, nem BootMediaKit-hiba (a support-szövegbe később kerül). Az integrált kép USB 3-drivere sem fedi le feltétlenül az adott vezérlőt: az I5-tel (2026-11-28) egy Gigabyte 970A-DS3P alaplap USB 3 portján a Setup drivert kért és nem lépett tovább, ugyanott USB 2 porton rendben ment. Windows 7-hez USB 2 port ajánlott.

**I1 – Windows 7 SP1 x64 (hivatalos)**

- [x] Legacy, VM: 2. szint. *(A gazda jelentése, 2026-11-28; QEMU/KVM, Legacy (SeaBIOS), a pendrive USB 2.0 EHCI-n, `removable=on`, a futás `--boot-order target --boot-menu` kapcsolóval; a pendrive a BootMediaKit 0.4.0 kiadással készült: „A gép elindul, a telepítő a lemezválasztóig eljut, kulcsot nem kér, csak a 60GB lemez látszik a telepitőben, az usb nem. fixen professional verzió (nincs verzióválasztó).” A 4. szint ugyanebből a futásból.)*
- [x] Legacy, VM: 4. szint. *(A gazda jelentése, 2026-11-28; ugyanaz a futás és környezet, mint a 2. szintnél, BootMediaKit 0.4.0: „A boot eszköz választó működik, nem kell külön indítani –resume paranccsal. A rendszer települ és működik, asztal bejön, Rendszerinfó szerint 4.00GB ram, 64bites rendszer. A VM kifogástalanul működik, a telepítéssel nincs probléma.” A `--boot-order target --boot-menu` megoldás (induláskor Esc, a pendrive kiválasztása a boot menüből) így mérés alapján működött; a `--resume` nem kellett.)*
- [x] Legacy, fizikai (valódi BIOS-os gép): 2. szint. *(A gazda jelentése, 2026-11-28; Lenovo G565 laptop; a pendrive a BootMediaKit 0.4.0 kiadással készült: „A gép elindul, a telepítő a lemezválasztóig eljut, kulcsot nem kér, fixen professional verzió (nincs verzióválasztó).”)*
- [ ] UEFI: elutasítás ellenőrzése (T1/T2). A T1 elkészült (2026-11-28): a GUI ehhez az ISO-hoz az UEFI módot nem kínálja fel, a Legacy BIOS módot választja, és a mód leírásában megmondja, miért; a gazda ellenőrzi (BootMediaKit a `dev/0.5.0` ágról telepítve): az UEFI-elem szürke, a Legacy BIOS van kiválasztva, és ez már az ISO kiválasztásakor, a jelszókérés előtt látszik.

**I2 – Windows 7 SP1 x86 (hivatalos)**

- [x] Legacy, VM: 2. szint. *(A gazda jelentése, 2026-11-28; QEMU/KVM, Legacy (SeaBIOS), a pendrive USB 2.0 EHCI-n, `removable=on`; a pendrive a BootMediaKit 0.4.0 kiadással készült: a Setup kiadáslista és kulcskérés nélkül egyből a lemezválasztóra ugrott, és csak a 60 GB-os célt listázta; a pendrive nem volt választható (valószínű ok, nem mért: `removable=on`). Bónusz, teljes telepítés (a gazda jelentése, 2026-11-28): a Windows 7 Professional SP1, 32 bites, magyar, sikeresen települt a 60 GB-os célra, és az első indítás eljutott az asztalig (a Rendszer ablak 4 GB RAM-ot, ebből 3 GB használhatót jelzett). Menete: a Setup az első újraindítás után újra a pendrive-ról indult (a pendrive volt az első boot-eszköz); a gazda leállította a QEMU-t, és folytatásos futással (`--resume`) a célról folytatta; a telepítés ezután végigment.)*
- [x] Legacy, fizikai (opcionális): 2. szint. *(A gazda jelentése, 2026-11-28; Lenovo G565 laptop; a pendrive a BootMediaKit 0.4.0 kiadással készült: „A gép elindul, a telepítő a lemezválasztóig eljut, kulcsot nem kér, fixen professional verzió (nincs verzióválasztó).”)*
- [ ] UEFI: elutasítás ellenőrzése (T1/T2). A T1 elkészült (2026-11-28): a GUI ehhez az ISO-hoz az UEFI módot nem kínálja fel, a Legacy BIOS módot választja, és a mód leírásában megmondja, miért; a gazda ellenőrzi (BootMediaKit a `dev/0.5.0` ágról telepítve): az UEFI-elem szürke, a Legacy BIOS van kiválasztva, és ez már az ISO kiválasztásakor, a jelszókérés előtt látszik.

**I3 – Windows 8.1 with Update x64 (hivatalos)**

- [x] Legacy, VM: 2. szint. *(A gazda jelentése, 2026-11-28; QEMU/KVM, Legacy (SeaBIOS), a pendrive USB 2.0 EHCI-n, `removable=on`; a pendrive a BootMediaKit 0.4.0 kiadással készült: „A VM elindul, kulcsot kér, verzióválasztó nincs.” A GVLK-val (lásd a Szabályok várakozás-pontját) „továbbmegy”, a lemezválasztón „csak a 60gb lemez látszik”. Bónusz, 3. szint: „a telepítést elindítottam a VM-ben, az első újraindulásig nincs hiba. Az újraindulás után a telepítő indul újra, ismert jelenség” (a pendrive volt az első boot-eszköz, lásd a Szabályokat); tovább nem folytatta.)*
- [x] Legacy, fizikai: 2. szint. *(A gazda jelentése, 2026-11-28; Lenovo G565 laptop; a pendrive a BootMediaKit 0.4.0 kiadással készült: „A gép elindul, kulcsot kér, verzióválasztó nincs.” A GVLK-val továbbment; „a partícióválasztón csak az ssd látszik, a telepítést a fizikai gépen nem indítottam el.”)*
- [x] UEFI (Secure Boot ki), VM: 2. szint. *(A gazda jelentése, 2026-11-28; QEMU/KVM, UEFI (OVMF, Secure Boot ki), a pendrive USB 2.0 EHCI-n, `removable=on`, a célmeghajtó az első boot-eszköz; a pendrive a BootMediaKit 0.4.0 kiadással készült: „A VM elindul, kulcsot kér, verzióválasztó nincs.” A GVLK-val továbbment; „a partícióválasztón csak a 60gb lemez látszik, a telepítést elindítottam a VM-ben.” Ez az első mérés arról, hogy az OVMF elindítja a BootMediaKit UEFI (GPT) elrendezését; korábban ez bizonyítatlan volt. Mivel az OVMF-nek nincs NTFS-drivere, a Setup csak a FAT segédpartíción lévő UEFI:NTFS-en át indulhatott (következtetés, nem külön mérés). A 4. szint ugyanebből a futásból.)*
- [x] UEFI (Secure Boot ki), VM: 4. szint. *(A gazda jelentése, 2026-11-28; ugyanaz a futás és környezet, mint a 2. szintnél: „Az első reboot után automatikusan a vm lemezről indul, nem kell kapcsoló. A telepítés sikeres, a rendszer betölt, a telepített verzió: 8.1 pro, ram 4,00gb, 64bites rendszer, x64 alapú processzor”. A Windows 8.1 Pro x64 teljes telepítése így 4 GB RAM-mal végigment, `--resume` nélkül.)*
- [x] UEFI (Secure Boot ki), fizikai: 2. szint. *(A gazda jelentése, 2026-11-28; Gigabyte 970A-DS3P alaplap, AMD FX-8120, 16 GB RAM, UEFI CSM nélkül; Secure Boot: a gazda jelentése szerint nem volt bekapcsolva (a gyári alapállapot nem ellenőrzött); a pendrive a BootMediaKit 0.4.0 kiadással készült: „A gép elindul, kulcsot kér, verzióválasztó nincs.” A GVLK-val továbbment; „a partícióválasztón csak az ssd és a hdd látszik, a telepítést a fizikai gépen nem indítottam el.” Megfigyelés (a gazda, ugyanebből a tesztből): az UEFI módban írt pendrive-ot egy BIOS-os (Legacy) laptopba (Lenovo G565) dugva „a telepítő nem indul el, a képernyőn a GRUB felirat és egy villogó kurzornál áll, de nem megy tovább, hibaüzenet nincs, lefagyva nincs”; Ctrl+Alt+Del után a laptop telepített rendszere indult.)*

**I4 – Windows 8.1 with Update x86 (hivatalos)**

- [x] Legacy, VM: 2. szint. *(A gazda jelentése, 2026-11-28; QEMU/KVM, Legacy (SeaBIOS), a pendrive USB 2.0 EHCI-n, `removable=on`; a pendrive a BootMediaKit 0.4.0 kiadással készült: „A VM elindul, kulcsot kér, verzióválasztó nincs.” A GVLK-val továbbment, a lemezválasztón „csak a 60gb lemez látszik”. Bónusz, 3. szint: „a telepítést elindítottam a VM-ben, az első újraindulásig nincs hiba. Az újraindulás után a telepítő indul újra, ismert jelenség”; tovább nem folytatta.)*
- [x] Legacy, fizikai (opcionális): 2. szint. *(A gazda jelentése, 2026-11-28; Lenovo G565 laptop; a pendrive a BootMediaKit 0.4.0 kiadással készült: „A gép elindul, kulcsot kér, verzióválasztó nincs.” A GVLK-val továbbment; „a partícióválasztón csak az ssd látszik, a telepítést a fizikai gépen nem indítottam el.”)*
- [ ] UEFI: elutasítás ellenőrzése (T1/T2). A T1 elkészült (2026-11-28): a GUI ehhez az ISO-hoz az UEFI módot nem kínálja fel, a Legacy BIOS módot választja, és a mód leírásában megmondja, miért; a gazda ellenőrzi (BootMediaKit a `dev/0.5.0` ágról telepítve): az UEFI-elem szürke, a Legacy BIOS van kiválasztva, és ez már az ISO kiválasztásakor, a jelszókérés előtt látszik. *(T1 előtti megfigyelés, a gazda jelentése, 2026-11-28, BootMediaKit 0.4.0: a GUI-ban az x86 ISO-hoz a UEFI mód kiválasztható, a pendrive-készítés gomb aktív; a jelszókérés után a program szinte azonnal leáll: „A célmeghajtó tartalmát nem módosítottam; az előellenőrzés állította le a műveletet. HIBA: Az ISO nem tartalmazza az EFI/BOOT/BOOTX64.EFI x64 UEFI indítófájlt. A háttérfolyamat kilépési kódja: 1”. A worker előellenőrzése tehát a pendrive írása előtt megállt; a T1 célja, hogy ez már a jelszókérés előtt, érthető üzenettel jelenjen meg. Nem pipálható: az elutasítás ellenőrzése a T1/T2 után jön.)*

**I5 – harmadik féltől származó, integrált Windows 7 SP1 x64 kép (nem hivatalos)**

- [x] Legacy, VM: 2. szint. *(A gazda jelentése, 2026-11-28; QEMU/KVM, Legacy (SeaBIOS), a pendrive USB 2.0 EHCI-n, `removable=on`; a pendrive a BootMediaKit 0.4.0 kiadással készült: „A VM elindul, a telepítő elindul, kulcsot nem kér,van verzióválasztó (home basic, home premium, professional, enterprise, ultimate), a professional verziót választottam, a telepitő továbblép, csak a 60gb lemez látszik.” A 3. szint ugyanebből a futásból.)*
- [x] Legacy, VM: 3. szint (a 4 GiB-nál nagyobb `install.wim` NTFS-ről olvasása hiba nélkül halad-e). *(A gazda jelentése, 2026-11-28; ugyanaz a futás: „a windows fájlok másolása résznél kb 3-5percig 0%-on áll, majd elindul (szerintem a nagy wim és a pendrive sebessége miatt). A másolás elindulása után kb 5-6másodpercenkét lép 1%-ot a számláló. Az újraindulás után a telepítő indul újra, ismert jelenség”; „Teljes VM futás: 27 perc” (az első újraindulásig). A másolás így hibaüzenet nélkül végigment, és a Setup eljutott az első újraindulásig; tovább nem folytatta.)*
- [x] Legacy, fizikai (opcionális, modern gépen, USB 3): 2. szint. *(A gazda jelentése, 2026-11-28; a pendrive a BootMediaKit 0.4.0 kiadással készült. Gigabyte 970A-DS3P alaplap, AMD FX-8120, 16 GB RAM, Legacy módban: „USB3 portban ezen az alaplapon nem lép tovább, drivert kér (valószínűleg a nekünk kellő driver nincs integrálva). USB2-es portban a telepítő továbblép, drivert nem kér, kulcsot nem kér,van verzióválasztó (…), a professional verziót választottam, a telepitő továbblép, csak az ssd és hdd látszik”. Lenovo G565 laptop (csak USB 2 port): „minden rendben, nem kér drivert”, a Setup a lemezválasztóig jut, „csak az ssd látszik”. Az USB 3 porton tapasztalt driverkérés Windows 7-korlát, lásd a Szabályokat.)*
- [ ] UEFI (Secure Boot ki): extra, támogatási ígéret nélkül. **Hiba** *(a gazda jelentése, 2026-11-28; a pendrive a BootMediaKit 0.4.0 kiadással készült): VM-ben (QEMU/KVM, OVMF, Secure Boot ki) a telepítő nem indul el a pendrive-ról: „BlInitializeLibrary failed 0x0000225 hibakódnál áll.” Gigabyte 970A-DS3P (AMD FX-8120, 16 GB RAM, UEFI CSM nélkül): hibaüzenet nincs, de „a starting windows feliratnál megáll az egész és nem megy tovább (5perc várakozással tesztelve)”. A gazda saját gépén (B850M alaplap, Ryzen 7 7800X3D) ugyanígy, 5 perc várakozással. A fizikai gépeken a gazda jelentése szerint a Secure Boot nem volt bekapcsolva (a gyári alapállapot nem ellenőrzött). Összegzés: a Windows 7 UEFI-módja a három mért környezetben egyikben sem indult; Windows 7 UEFI nem támogatható. A GUI-s előszűrés (a `bootx64.efi` alapú szabály ezt a képet átengedi) döntése a T1-hez tartozik, még nincs meghozva.)*

**Minden kiadás előtt**

- [ ] A [REGRESSION_CHECKLIST.md](REGRESSION_CHECKLIST.md) kötelező pontjai.
