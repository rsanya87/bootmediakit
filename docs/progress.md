# Fejlesztési állapot (belső)

Ez a fájl a fejlesztés belső állapotkövetője: az aktuális verzió feladatai, a jóváhagyott eltérések a munkaleírástól, a halasztott tételek és a fizikai tesztek. A nyilvános áttekintés: [ROADMAP.hu.md](../ROADMAP.hu.md); a lezárt kiadások szakaszai: [history/](history/).

A feladat akkor tekinthető késznek, ha az automatizált ellenőrzések és a hozzájuk tartozó valós eszközös tesztek eredménye is rögzítve van.

## 0.7.0 — fejlesztés alatt: közös telepítési alapok, worker-architektúra és GUI-méretezés

A kötelező szabályok: [docs/INVARIANTS.md](INVARIANTS.md), a korábbi hibák: [docs/LESSONS.md](LESSONS.md), a kiadás előtti fizikai ellenőrzőlista: [docs/REGRESSION_CHECKLIST.md](REGRESSION_CHECKLIST.md). Az előző kiadás szakasza: [history/0.6.5.md](history/0.6.5.md).

**Cél:** a disztribúciófüggetlenítés (0.9.x) előtt pontosan meghatározni, mit telepít a BootMediaKit, milyen útvonalakra, milyen jogosultsággal és függőséggel, milyen frissítési és eltávolítási viselkedéssel (telepítési manifest, függőségleltár, jogosultsági szerződés, csomagtartalom, metaadatok). A `worker.py` felelősségi körök szerinti bontása (a 0.6.5-ből áthelyezve), ha a worker-kapu prototípusa ezt igazolja; a writer-viselkedés bájtra változatlan. A tervezett 0.6.6 GUI-tételei (a 0.6.6 nem jelenik meg külön verzióként): a mért, legrosszabb esetre méretezett kétoszlopos induló ablak, a dinamikus minimum, a megjegyzett méret, az állapotsor tördelése, a jelölőnégyzet kontrasztja; mellette a GUI saját szövegeinek revíziója.

**Alapelv (a gazda döntése, 2026-12-05):** a teljes DE-mátrix a 0.7.0-ban egyszer fut. Minden megjelenést érintő tétel a B szakaszban van, a végén GUI-fagyasztás és az egyetlen mátrix; utána a G12 kapu minden commitnál bizonyítja, hogy a GUI nem változott.

**Nem cél:** új disztribúciós telepítő vagy natív csomag (0.9.1, 0.9.2); a worker szövegeinek revíziója, a worker létezés-ellenőrzése és előellenőrzési szövegei, az `LC_ALL=C` a worker parancsainál (0.8.0); a képességvizsgálat (0.9.0); writer-algoritmus, parancs, paraméter, sorrend, megszakítási határ vagy üzenetszöveg módosítása (A1–A6); saját betűtípus és rögzített méretezés; 125%-os és nagyobb méretezésen a tökéletes megjelenés (ott a görgetősáv elfogadott).

**Ág:** `dev/0.7.0`, a `main`-ből (`1a4700a` = `v0.6.5`), 2026-12-05. Az első commit a lezárt 0.6.5 szakasz áthelyezése a [history/0.6.5.md](history/0.6.5.md)-be.

### Hol tartunk (2026-12-09, a munkamenet vége)

- Kész: T0–T6, T7(a), T7(b) és T11.
  - T6: `7572210` és `baec5a0`, CI `47647222457` zöld.
  - T11: `258a99c`, CI `47659293733` zöld.
  - T7(a) és T7(b): `bf4d521` (`fix:`, a futás közbeni betűváltás, a T7(a) előtt), `87804cd` (T7(a)), `7605aea` (T7(b)), `b694021` (docs); CI `47676515212` zöld: 635 egység- és 15 integrációs teszt, kihagyás nélkül. Lent: „T7(a)–(b) – a megvalósítás”. A T7 pipája a T7(c) után kerül be.
- **Kész a T7(c)** is: `4c81d96` (lent, „T7(c) – a megvalósítás”); CI 47685449569, zöld.
- **A T8 előtt két javítás:** `5fd2b94` (a meghajtó- és a lemezkép-kártya súgói tördelnek, V1) és `7e46e94` (a hosszú meghajtónév rövidül az eltűnt meghajtó értesítésében). Lent, „A T8 előtti javítások”.
- **Kész a T8:** `3b81145`, docs `b47de6b` (lent, „T8 – a megvalósítás”); CI `47849632393` zöld (661 egység- és 15 integrációs teszt; az egységteszt-lépés 327 s, a job 7 perc 14 s). A 194 s-os tesztidőt a gazda elfogadta (eltérések, 14. pont); a két új `patch_audit`-célpont K2 besorolást kapott (a gazda, 2026-12-07).
- **Kész a T9:** `b16ee83`, docs `d4ff373` (lent, „T9 – a megvalósítás”); CI `47865512257` zöld (672 egység- és 15 integrációs teszt; az egységteszt-lépés 229 s, a job 4 perc 46 s).
- **Kész a T12:** `3ced691` (B5) és `f815db6` (a bezáráskori lsblk-figyelmeztetés), docs `afd447e`; lent, „T12 – a megvalósítás”; CI `47877521907` zöld (673 egység- és 15 integrációs teszt; az egységteszt-lépés 236 s, a job 4 perc 51 s).
- **Kész a T10:** `8f0b569`, docs `773f9c2` (lent, „T10 – a megvalósítás”). A `773f9c2` a munkaterületi tesztterv útvonalát írta ide, a `test_packaging` ezt tiltja: a CI `47887034836` piros (1 bukás); helyben is piros volt, de a commit előtti láncban a `| tail` elfedte a kilépési kódot. Javítva a következő docs-commitban; a munkaterület kapuszkriptjei `set -o pipefail`-lel futnak, a csövek kilépési kódja a kapu eredményébe számít (a gazda döntése, 2026-12-07).
- **A letiltott jelölőnégyzet:** a Fusion halványított rajzával marad (a gazda döntése, 2026-12-07; eltérések, 15. pont).
- **A javítás:** `d8d7e21` (docs); CI `47891543568`: az 1. kísérlet piros (`test_ctrl_c_without_an_operation`, −2; lent, „Későbbre halasztva”), az újrafuttatás (a gazda jóváhagyásával) zöld: 679 egység- és 15 integrációs teszt, az egységteszt-lépés 457 s.
- **A T14 automatizált köre kész** (lent, „T14 – az automatizált kör”), a `6eb1025` (`test:`, a Ctrl+C-teszt egyetlen SIGINT-je) után CI `47904461414` zöld; a gazda telepítése és root-köre a `6eb1025`-ön zöld (G7, G8).
- **A DE-mátrix első sora (Debian 13 XFCE, forrásból, csak GUI; PySide6 6.8.2.1, Qt 6.8.2)** három hibát talált; javítva: `5999bab` (a témaváltás a PySide6 6.8-on félbeszakadt, a témagomb ikonja beragadt) és `bb1107a` (a GTK3-platformtémával a Diagnosztika-ablak után a témaváltás monospace betűt adott). Új CI-job a Debian 13 Python- és PySide6-verziójával: `9234f21`. Lent, „T14 – a Debian-sor és a javítások”.
- **A Debian-sor kész** (a gazda ismétlése a `bb1107a`-n, 2026-12-08; lent, „T14 – a Debian-sor és a javítások”).
- **A Debian-sor második mérése és a KDE-sor (2026-12-09):** két javítás: `69cf538` (a meghajtókártya részletsora: csak az azonosító értéke rövidül, a modell a listában és a tooltipben; a gazda B döntése) és `191a2aa` (a maximalizált bezárás a normál méretet menti; az R1 4. pontja), mellettük a `95af2eb` (`test:`, a `test_window_size` saját beállításmappája). A KDE-sor: R1 1., 2. (1280×720) és 5–9., R3, P1–P3 és az R0 panelpontja rendben; a KDE X11-sora nem alkalmazható (a Plasma 6 nem kínál X11-munkamenetet). Lent, „T14 – a Debian-sor második mérése és a KDE-sor”.
- **Az R1 4. pontja kész** a `191a2aa` után (a gazda ismétlése a telepített `3cd6723`-on, 2026-12-09); ezzel az R0 is kész. Lent, „T14 – a Debian-sor második mérése és a KDE-sor”.
- **Következik:** (1) a VM-ek DE-sorai (GNOME, Cinnamon, MATE, LXQt; ott az 1366×768 és a 15 px-es betű pontja); (2) a GUI-fagyasztás (K-T14), csak a gazda jóváhagyásával.
- **Munkamód (a gazda, 2026-12-09):** csak dokumentációt érintő (`docs:`) commit pushja után a CI-t nem kell megvárni; az eredményét a következő tétel elején vagy a jelentés előtt olvasó `gh`-paranccsal kell ellenőrizni, és ha piros, megállás és jelentés. Kódot, tesztet vagy CI-t érintő commit után a CI-t (mindkét jobot) továbbra is meg kell várni, a következő push előtt.
- **A Debian 13 Qt-s CI-job** (`9234f21`): a gazda maga teszi kötelezővé a `main` ruleset-ben.
- **A kapu állapota:** a `patch_audit` (G5) 8 GiB-os memóriakorláttal fut (munkaterület); a csúcs kb. 5,8 GiB. Ha nő, a párhuzamos jobok száma (`--jobs`) csökken. A futtató a pozitív és negatív futásban minden teszt után bezárja a hátrahagyott ablakokat. A G5 a v0.6.5-ön két teljes futással 49/49, eltérés nélkül, a két futás azonos.

### Állapot

**A szakasz – alapozás és újramérés (a GUI és a repó kódja nem változik)**

- [x] T0. Ág és dokumentációs alapozás *(2026-12-05: `07f4ebd` (a 0.6.5 szakasz áthelyezése), `6180c8b` (a progress-váz), `0586c2f` (ROADMAP EN/HU); CI `47551236023` zöld: 592 egység- és 15 integrációs teszt, kihagyás nélkül)*
- [x] T1. Újramérés a v0.6.5-re, az eszközök felkészítése *(2026-12-05: `b5c1968`, lent, „Mérőszámok”; a gazda jóváhagyta, a G6 új alapvonala elfogadva; CI `47551236023` zöld)*
- [x] T2. A telepített fájlok térképe *(2026-12-05: `9e556db`, lent, „T2 – a telepített fájlok térképe”; a gazda jóváhagyta; CI `47553199068` zöld)*
- [x] T3. GUI-mérések kód nélkül és a B szakasz terve (K-A3) *(2026-12-05: a terv a munkaterületen; lent, „T3 – a B szakasz terve és a K-A3 döntései”; a gazda jóváhagyta, feltételekkel)*

**B szakasz – GUI-blokk, a végén GUI-fagyasztás és az egyetlen DE-mátrix**

- [x] T4. A B szakasz mérőeszközei *(2026-12-05: munkaterület; lent, „T4 – a mérőeszközök és a döntések”; a gazda jóváhagyta)*
- [x] T5. A GUI saját szövegeinek revíziója (K-T5) *(a gazda döntése, 2026-12-05: a `LEGACY_LIMIT` a tényleges értékre csökken (142 → 118); a szövegtábla jóváhagyva 2026-12-05, lent, „T5 – a K-T5 döntései és a jóváhagyott szövegek”; megvalósítva 2026-12-06: `f92b396`, lent, „T5 – a megvalósítás”; a gazda jóváhagyta; CI `47633840836` zöld: 592 egység- és 15 integrációs teszt, kihagyás nélkül)*
- [x] T6. Az állapotsor tördelése *(a gazda, 2026-12-05, a T4 alapján: a T6 után a `worst_case_layout` átfedés-ellenőrzése zöld; a CHANGELOG-sor megnevezi a v0.6.5 javított hibáját: hosszú állapotsornál a szövegek egymásra csúsztak; megvalósítva 2026-12-06: `7572210` (a módkártya javítása, a T6 előtt) és `baec5a0`, lent, „T6 – a megvalósítás”; a gazda jóváhagyta; CI `47647222457` zöld: 600 egység- és 15 integrációs teszt, kihagyás nélkül)*
- [x] T7. A napló minimuma (4 sor), a Wayland-tartalék (60 → 100 px), a legrosszabb eset mérése és az induló méret (K-T7) *(a T7(a) és a T7(b) megvalósítva 2026-12-06: `87804cd`, `7605aea`, előttük a `bf4d521` javítás; lent, „T7(a)–(b) – a megvalósítás”; CI `47676515212` zöld; a T7(c) terve a gazda döntéseivel 2026-12-06, lent, „T7(c) – a terv és a gazda döntései”; a T7(c) megvalósítva 2026-12-06: `4c81d96`, lent, „T7(c) – a megvalósítás”; CI 47685449569, zöld)*
- [x] T8. A dinamikus minimum *(a gazda, 2026-12-05, a T4 alapján: (1) az induló méret és a minimum a robusztus szabállyal, a görgetősáv szélességével számolva; teszt: az igény méretű ablakon a görgetősáv akkor sem ragad be, ha előtte kisebb méreten vagy hosszabb állapotnál megjelent; (2) az induló méret és a minimum független az előzményektől; teszt: legalább két különböző állapotsorrend után ugyanaz az eredmény; (3) a CHANGELOG-sor megnevezi a v0.6.5 javított hibáját, a beragadó görgetősávot; a gazda, 2026-12-06, a T6 alapján: (4) levágás-kapu: a `worst_case_layout` szövegellenőrzése (átfedés, levágott tördelt szöveg) a dinamikus minimumon és fölötte, valamint a görgetős tartalékban (a munkaterület kisebb a minimumnál) 0 találat; ha a T8 ezt nem éri el, a gazda dönt (külön `fix:` tétel). A módkártya javításával (`7572210`) ez már a T8 előtt teljesül (0 találat), de a T8-ban is kötelező marad. **Nyitott kérdés a T7(c)-hez és a T8-hoz** (2026-12-06): a „minimum szélessége = ahonnan a legrosszabb eset magassága már nem csökken” szabály a T6 utáni görbén kb. 1047 px-es minimumot adna (Noto 15 px; Adwaita 15 px-en 1057, Noto 13 px-en 923, DejaVu 15 px-en 938, a robusztus igénnyel), és az „induló méret = max(rögzített induló méret, dinamikus minimum)” szabállyal ugyanekkora induló szélességet. Ez ellentmond a robusztus 688 px-es induló szélességnek és a K-A3 kb. 850 px-ének. A szabály újrafogalmazását a T7(c) terve javasolja, a gazda dönt. **A gazda döntése (2026-12-06, D2):** a minimum szélessége = max(rögzített induló szélesség, az aktuális betű N3 szerinti robusztus szélessége), a magassága az ott mért igény, a munkaterülethez szorítva (M3); ez a korábbi „ahonnan a magasság már nem csökken” szabályt váltja (lent, „Jóváhagyott és dokumentált eltérések”, 10. pont). (5) a rejtett mérőpéldány `WA_DontShowOnScreen` + `show()` módon, a négy vezető állapottal (D3); őrteszt: a vizsgált betűkkel (Noto, Adwaita, DejaVu 15 px, Noto 13 px) a négy vezető állapot igénye minden vizsgált szélességen legalább a teljes állapotlista maximuma; a T8 előtt a gazda KDE-próbája (Wayland és X11); **megvalósítva 2026-12-07: `3b81145`**, lent, „T8 – a megvalósítás”; CI `47849632393` zöld)*
- [x] T9. A méret és a maximalizált állapot mentése *(megvalósítva 2026-12-07: `b16ee83`, lent, „T9 – a megvalósítás”)*
- [x] T10. A jelölőnégyzet kontrasztja *(2026-12-07: `8f0b569`; lent, „T10 – a megvalósítás”)*
- [x] T11. Forrás/cél ütközés felismerése a GUI-ban, a jelszókérés előtt *(megvalósítva 2026-12-06: `258a99c`, lent, „T11 – a megvalósítás”; CI `47659293733` zöld: 627 egység- és 15 integrációs teszt, kihagyás nélkül. A tiltó szöveg (`gui.source.on_target`) néhány szélességen pontosan a legrosszabb eset magasságát adja, tartaléka nincs: **módosítása csak `worst_case_layout`-újraméréssel lehetséges**, a `test_layout` `test_h` tesztje is őrzi)*
- [x] T12. A B5 hiba és a bezáráskori lsblk-figyelmeztetés javítása *(2026-12-07: `3ced691`, `f815db6`; lent, „T12 – a megvalósítás”)*
- [x] T13. (Opcionális) R0: rövid KDE/Wayland-próba *(a gazda visszajelzése, 2026-12-09: az R0 kész a fő gépen, KDE Plasma, Wayland; az X11-lépés nem alkalmazható; lent, „T14 – a Debian-sor második mérése és a KDE-sor”)*
- [ ] T14. GUI-szakaszkapu és GUI-fagyasztás: R1–R3, az egyetlen teljes DE-mátrix (K-T14) *(az automatizált kör zöld, 2026-12-07; lent, „T14 – az automatizált kör”; a fizikai tesztek és a fagyasztás nyitott. A CI −2-es bukásának oka a teszt volt: a T8 óta a rejtett mérőablakok `show()`-ja is SIGINT-et küldött, ezért a harmadik a leállás közben érkezhetett; a `test_terminal_interrupt` ezért csak a valódi ablakra küld, és pontosan egy SIGINT-et állít (a gazda döntése, 2026-12-07; 0,57/0,58 s-os időzítéssel előtte 40-ből 24 −2, utána 40/40 130). A DE-mátrix Debian-sora (2026-12-08) után két `fix:` (`5999bab`, `bb1107a`) és egy `ci:` commit (`9234f21`); lent, „T14 – a Debian-sor és a javítások”; a Debian-sor második mérése és a KDE-sor (2026-12-09) után két `fix:` (`69cf538`, `191a2aa`) és egy `test:` commit (`95af2eb`); lent, „T14 – a Debian-sor második mérése és a KDE-sor”)*

**C szakasz – privilegizált, nem GUI-s tételek (G12 minden commitnál)**

- [ ] T15. Worker-kapu: bootstrap-prototípus, O1/O2/O3, `-S` (K-T15) *(a gazda, 2026-12-05, a T2 alapján: az önellenőrzés hatóköre O1 esetén szándékosan a worker saját fájljaira szorítkozik (`worker.py`, wrapper, policy és a szülőkönyvtáraik); O2 esetén a csomagfára bővül (D4/O2 (11)). Ez nem hiba)*
- [ ] T16. Telepítési manifest és függőségleltár (K-T16) *(a gazda, 2026-12-05, a T2 alapján: az `uefi-ntfs.img` „külső letöltés” típusú manifest-tétel, a teszt hamis letöltéssel és rögzített hash-sel; a `diagnostics.GUI_FILES` eltérései (a `worker.py` és az `.svg` hiánya) a manifesttel együtt rendeződnek, D-14)*
- [ ] T17. Jogosultsági szerződés és automatikus ellenőrzés *(a gazda, 2026-12-05, a T2 alapján: (1) az `install.sh` 87. sora a meglévő rendszerkönyvtárak módját és tulajdonosát állítja: D-16 szerinti hibajavítás, `fix:` commit, előtte piros teszttel; (2) a `/usr/bin/bootmediakit` indító ugyanabban a könyvtárban ideiglenes fájlba íródik, és onnan cserélődik a helyére, a `cat >` átirányítás helyett; (3) minden telepített tétel tulajdonosa és módja kifejezetten beállítva; a szimbolikus linkes negatív teszt ezeket fedi)*
- [ ] T17a. *(K-T17a (a) esetén)* Folyamatközi írási zár a workerben
- [ ] T18. *(O2)* Protokoll, állapot, konstansok, biztonsági réteg, önellenőrzés, bootstrap
- [ ] T19. *(O2)* Elrendezésszámítás, ISO-vizsgálat, másolás, GRUB-segédek
- [ ] T20. *(O2)* A három writer (egy commit írónként)
- [ ] T21. *(O2)* Integráció
- [ ] T22. Fejlesztői telepítő és felhasználói csomag szétválasztása
- [ ] T23. Csomagtartalom-ellenőrzés (fájlszintű allowlist)
- [ ] T24. Kiadási metaadatok, licenc-leltár, licencfájlok *(a T2 szerint ma licencfájl nem települ: a `LICENSE` és a `THIRD_PARTY_NOTICES.md` telepítése ennek a tételnek a része)*
- [ ] T25. Frissítés és eltávolítás, a megszakadt telepítés helyreállítása *(a gazda, 2026-12-05, a T2 alapján: az eltávolítás sorrendje megfordul: előbb a polkit-akció és a wrapper, utána a worker; előtte piros teszttel. A telepítés sorrendje már ma a H27 szerinti)*
- [ ] T26. C-szakaszkapu: a végleges telepített build, R4–R8

**D szakasz – lezárás**

- [ ] T27. Dokumentáció *(LESSONS-javaslat, a gazda döntése, 2026-12-05: a `docs/LESSONS.md` 15 px-es tételének hivatkozása („a `docs/progress.md` »Későbbre halasztva« tétele, a 0.7.0 jelöltje”) a 0.7.0 T7–T8 tényleges helyére igazítva; LESSONS-javaslat, a gazda döntése, 2026-12-05, a T5 méréséből: a rövidebb szöveg is növelheti a magasságot, mert egy hosszú, kötőjeles összetett szó máshol töri a sort; szövegcserénél a magasságot mérni kell, nem a karakterszámból következtetni; LESSONS-javaslatok, a gazda, 2026-12-06, a T6-ból: (1) a kapu a mérőeszközök önellenőrző tesztjeit is futtassa, különben egy szövegváltozás csendben érvénytelenítheti az eszköz egy tesztjét; (2) egy kártya belső rétegének `AlignTop` igazítása a méretjavaslat magasságát adja a szélességhez tartozó helyett, és a tördelő címkék levágódnak; a tördelő címkék magasságát tesztnek kell őriznie; LESSONS-javaslat, a gazda, 2026-12-06, a T11 kapujából: egy mérőeszköz negatív futásában a félig felépült ablakok felhalmozódhatnak, ezért a mérőeszköz memóriáját is mérni kell; LESSONS-javaslat, a gazda, 2026-12-06, a T7(c) tervéből: egy soha meg nem jelenített widget elrendezési méretei hamisak (a mérőeszköz számaival 0 egyezés a 21 504-ből); mérőpéldányt `WA_DontShowOnScreen` + `show()` módon kell létrehozni (ezzel 21 504/21 504); LESSONS-javaslat, a gazda, 2026-12-07, a T10 docs-commitjából: a csővezeték (`| tail`) elfedi a teszt kilépési kódját; a commit előtti láncban `set -o pipefail` vagy a kilépési kód külön ellenőrzése kell; LESSONS-javaslatok, **jóváhagyva** (a gazda, 2026-12-08, a T14 Debian-sorából): (1) a PySide6 6.8-ban a lenyíló lista belső listanézete (`QComboBoxListView`) csak `update(index)`-et kínál, a paraméter nélküli `update()` TypeError-t dob; vegyes widgetlistán `QWidget.update(widget)` hívandó, és a régebbi PySide6-verziót a CI-nek is futtatnia kell; (2) a Qt GTK3-platformtémájával egyetlen `QFontDatabase.systemFont(FixedFont)`-lekérdezés a platform általános betűjét monospace-re állítja, és a következő rendszertéma-váltás ezt adja az alkalmazásnak; fix szélességű betűt családnévből kell kérni, a platformtémától nem)*
- [ ] T28. Kiadási commit (csak „mehet a kiadás” után)

A T3, a T5, a T15, a T16, a T17a és (O2 esetén) a T18 előtt a Claude Code a tervet kód nélkül bemutatja, és megvárja a gazda jóváhagyását. Ha egy mérés vagy egy új karakterizációs teszt a v0.6.5-ön elbukik, vagy a legrosszabb eset a rövidítés után sem fér el: megállás és jelentés, nem csendes javítás.

### Döntések (a gazda, 2026-12-05)

- **D-1.** A tervezett 0.6.6 tételei a 0.7.0-ba kerülnek; a 0.6.6 nem jelenik meg külön verzióként.
- **D-2.** Saját betűtípus és rögzített méretezés: nem; alkalmazkodó elrendezés.
- **Ablakméret.** Az induló méret mérésből jön: a szövegrevízió és a tördelés után a legrosszabb eset, két oszlopban, 15 px-es rendszerbetűvel (Noto Sans és Adwaita Sans), görgetősáv nélkül; rögzített érték a kódban, logikai képpontban. Kemény feltétel: 1280×800-on és 1366×768-on (100%) a panellel és a címsorral teljesen elfér; a teszt kerete legfeljebb kb. 1270×668 logikai képpont kliensterület. Az induló szélesség a legkisebb olyan szélesség, amelyen a legrosszabb eset a keret magasságába 16 px tartalékkal belefér; felső határa 1100 px; ha így sem fér el, a szövegrevízió rövidít, ha utána sem, megállás és jelentés. A dinamikus minimum a legrosszabb eset igénye az aktuális betűvel, állapotfüggetlenül, a munkaterülethez szorítva, képernyő-, felbontás- és betűváltáskor újraszámolva; a rögzített 880×550 megszűnik. Az induló méret = max(rögzített induló méret, dinamikus minimum), a munkaterülethez szorítva. A mérőeszköz és a futásidejű számítás ugyanazokat a termelési segédfüggvényeket hívja.
- **Mentés.** A normál (nem maximalizált) szélesség és magasság (egész, logikai képpont) és a maximalizált jelző a `BootMediaKit.ini`-ben, az elfogadott bezáráskor; visszaállításkor előbb a normál méret, utána a maximalizálás; ha Waylandon a normál méret maximalizált állapotban nem olvasható ki megbízhatóan, a program maga tartja nyilván. A hely nem mentődik. A bezáráskor esetleg kicsinyített méret mentődik.
- **E1.** A `WAYLAND_PANEL_RESERVE` 60 → 100 px (B szakasz). **E2.** A folyamatnapló minimuma 4 sor az aktuális betűvel; a többlet-magasságot a napló kapja.
- **D-6.** A jelölőnégyzet javítása csak a Fusion stílusnál (a KDE Breeze érintetlen); a be nem jelölt keret és a pipa legalább 3:1 a háttérhez mindkét témában, a fókuszált állapotban is.
- **D-7.** Az állapotsor tördel, csonkítás nélkül; a kétoszlopos küszöböt és az oszlopszélességeket nem az állapotsor szövege határozza meg.
- **D-8, D-10, D-11.** A GUI saját szövegeinek revíziója a B szakasz elején; a worker szövegei és előellenőrzési szövegei a 0.8.0-ban; a képességvizsgálat a 0.9.0-ban.
- **D-9, D-12.** A worker-bontás (O1/O2/O3) és a `-S` a T15 prototípusának mérése után dől el.
- **D-13.** A B5 hiba és a bezáráskori lsblk-figyelmeztetés a B szakaszba; a B2, B3, B4, a művelet-`QProcess`-ek törlése és a `run_lsblk()` halasztva.
- **D-14.** A `diagnostics.py` a fagyasztás után is változhat; a főablak és a pillanatképek változatlanok.
- **D-15.** A `.desktop` látható mezői nem változnak; AppStream metainfo csak akkor, ha az érvényesítője helyben és a CI-ben elérhető, különben a 0.9.1-be kerül.
- **D-16.** A telepítő csak a saját könyvtárait hozza létre és állítja; a meglévő rendszerkönyvtárak módjához nem nyúl (ma igen: hibajavítás, `fix:` commit, előtte piros teszttel).
- **D-17.** A manifest a telepítés és a csomagolás egyetlen kanonikus fájllistája. O2 esetén a `worker.py` engedélylistája beágyazott biztonsági másolat: a root worker futás közben kizárólag ezt használja, a manifestet nem olvassa; a két lista egyezését teszt ellenőrzi.
- **D-18, D-19.** Az R5–R7 írások egyszer, a végleges telepített buildön; az R0 opcionális.
- **D-20.** CHANGELOG: a GUI-tételek és a javítások tételenként `Unreleased`-sort kapnak; a worker-bontás (O2) egyetlen felhasználói szintű sort.
- **T17a és a golden fájlok.** A folyamatközi írási zárat a writer-ujjlenyomat tesztben nem rögzítő helyettesítő pótolja; a hat golden fájl változatlan. A zár helyét a lépéssorban egy külön sorrend-teszt őrzi: a valódi `worker.main()`-t futtatja mindhárom writer-módra, a visszaolvasásos változatokkal együtt; ellenőrzi, hogy a zár megszerzése a `validate_privileged_install` után és az első lemezt érintő hívás előtt történik; a zár kivétele vagy az első lemezművelet utánra helyezése a tesztet elbuktatja. A zárfájl kifejezett `O_CLOEXEC`-kel nyílik, root által írható könyvtárban, `O_NOFOLLOW`-val; nyitás után `fstat`: normál fájl, root tulajdonos, csoport és más nem írhatja; minden más fail-closed hiba.
- **A CI concurrency-beállítása (a gazda, 2026-12-09):** a `tests.yml` most nem kap `concurrency`-csoportot `cancel-in-progress: true`-val. Indoklás: a leállított futás (`cancelled`) a GitHub szerint nem számít sikeresnek, ezért ha a fej-commit saját futása állna le, a kötelező ellenőrzés újrafuttatásig blokkolná a PR-t; a megtakarítás ezt nem éri meg.
- **A 0.6.5-ből örökölt döntések:** D1 (a `bmk_worker/` csomagnév, a meglévő belépési pontok maradnak), D2 (minősített hívás, re-export nincs, függőségi mátrix, körmentesség, nincs dinamikus betöltés), D3 (`refactor:` előtag a viselkedésváltozás nélküli bontásra), D6 (a mozgatás zárt A6-kivétele, AST-szabálylista) és a T1 döntései; a D4 feltételei a T15-ben érvényesek ([history/0.6.5.md](history/0.6.5.md)).

**Munka közben eldöntendő kapuk (a gazdáé):** K-A3 (a B szakasz terve), K-H23 (az Adwaita Sans a CI-ben; a T3-ban, a T4 előtt), K-T5 (a szövegek), K-T7 (ha a legrosszabb eset nem fér el), K-T14 (a GUI-fagyasztás), K-T15 (O1/O2/O3 és `-S`), K-T16 (a manifest formátuma), K-T17a (folyamatközi írási zár: (a) a 0.7.0-ban, vagy (b) dokumentált korlát), K-B2 (az INVARIANTS B2 és B9 új szövege).

### Szakaszkapu (minden szakasz végén, és ahol a feladat előírja, commitonként)

| # | Ellenőrzés | Elvárás |
|---|---|---|
| G1 | Teljes egységteszt | zöld; külön számolva: forrásbeli `def test_`, gyűjtött, lefuttatott, kihagyott, `setUpClass` hiba; a hivatalos alapérték a v0.6.5 CI-ja (T1); minden eltűnő vagy átnevezett azonosító indokolt; a kihagyások és a hibák száma nem nő |
| G2 | Golden fájlok | `git diff v0.6.5 -- tests/fixtures/writer_fingerprints` üres, a hat sha256 egyezik |
| G3 | Worker-üzenetek | 46 `emit()`, 42 különböző literál `msg_id`, a halmaz azonos a v0.6.5-tel (K-T17a (a) esetén egy előre jóváhagyott új esemény) |
| G4 | Szkennerek | az i18n-szkenner szövegei és a régi lista elemei pontosan egyeznek; a `LEGACY_LIMIT` nem nő |
| G5 | `patch_audit` | a v0.6.5 alapvonalához (T1) mér; minden 1. osztályú cél negatív menete az elvárt módon bukik; új tétel vagy zöldre váltás megállás és indoklás |
| G6 | Pillanatképek | A szakasz: képpontra azonos a v0.6.5-tel; B szakasz: minden eltérés tételhez rendelt, dokumentált szándékos változás; a T14 után a fagyasztási commit az alapvonal |
| G7 | CI és root-futás | `Python and shell checks` zöld; a gazda root-futtatása kihagyás nélkül zöld |
| G8 | Telepítés | `test_install` és `test_install_root` zöld; a T16-tól a manifesttel egyezően |
| G9 | Őrök | nincs verziószám a `version.py`-n kívül; a kétnyelvű párok zöldek |
| G10 | Dokumentálás | ez a fájl frissítve (mi, miért, mérés); a LESSONS-javaslatok listája |
| G11 | Writer-bizonyíték (csak O2, T20) | az AST-egyenértékűség zöld az adott writerre, a v0.6.5-höz |
| G12 | GUI-fagyasztás (a T14 után minden commitnál) | a GUI-fájlok (`app.py`, `bmk_gui/`, `theme.py`, `ui_helpers.py`, `iso_utils.py`, `bootmediakit.desktop`, `bootmediakit.svg`) diffje a fagyasztáshoz üres (kivétel: `diagnostics.py`); a pillanatképek képpontra egyeznek; a worker szövegliterálai (`emit()` `message`, `log`, `error`, a `raise` helyek, a statikus stderr-szövegek; mellette ellenőrző halmaz: minden szövegliterál és f-string-sablon, docstringek nélkül) azonosak; egyetlen előre jóváhagyott kivétel a T17a új eseménye. A dinamikus stderr (Python-traceback, a pkexec saját szövege, a külső programok `command()`-on át továbbított kimenete) nem őrizhető, és nem része a G12-nek |

Minden kapuban a bizonyító erő címkézett (INVARIANTS D6): egység/mock, offscreen elrendezés, loop-integráció, QEMU/OVMF/SeaBIOS, fizikai USB, Windows Setup nem helyettesítik egymást.

### Mérőszámok

**A T1 alapértékei (2026-12-05, a `v0.6.5` tagen, `1a4700a`).** A munkaterületi mérőeszközök csak olvasnak, ideiglenes klónon; a 0.7.0-ban minden kapu ezekhez az alapvonalakhoz mér.

| # | Mérés | Érték a v0.6.5-ön |
|---|---|---|
| G1 | Hivatalos (CI `47532829699`, `main`, `1a4700a`, ubuntu-26.04) | egységteszt 592 lefuttatott, OK, kihagyás nélkül; root-integráció 15, OK, kihagyás nélkül; `setUpClass` hiba nincs |
| G1 | Helyi gyűjtés és futás | forrásbeli `def test_` 588 + 15 (a különbség az öröklött tesztmetódusokból jön), gyűjtött 592 + 15; a CI-ben futott 592 + 15 azonosító betűre azonos a helyben gyűjtöttekkel; a helyi futás (a `dev/0.7.0`-n, a T0 után) 592 OK |
| G2 | Golden fájlok | a hat sha256 a v0.6.0-val azonos (`raw_no_verify` `afd94c0c…`, `raw_verify` `0999c011…`, `windows_bios_no_verify` `ddf808e8…`, `windows_bios_verify` `899e4daf…`, `windows_uefi_no_verify` `ab299ed7…`, `windows_uefi_verify` `96767c4c…`); `git diff v0.6.0 v0.6.5` a `worker.py`-n, a wrapperen, a policyn és a golden fájlokon üres |
| G3 | Worker-üzenetek | 46 `emit()`, 42 különböző literál `msg_id` |
| G4 | Szkennerek | 230 szöveg a GUI-forrásokban (76 `tr()`-ben), 142 különböző `tr()` nélkül; a régi lista 142 elem, `LEGACY_LIMIT` 145 |
| G5 | `patch_audit` | új alapvonal a v0.6.5-ön: 592 teszt, 101 cél, besorolatlan nincs; az 1. osztály 49/49 negatív menete az elvárt módon bukik; ismert pozitív piros csak a két `UEFI_NTFS`-konstans; részleges hatókör 6 cél; a negatív menetben is zöld a 0.6.5 (c) listája (5 cél); külső folyamat a két `sfdisk`-es `test_worker`-teszt. Az _r2-höz (a 0.6.5 T4 kulcspárosításával) az eltérés pontosan a 0.6.5-ben elfogadott 16 `shutil.which` részleges hatókörű pár, más eltérés nincs |
| G6 | Pillanatképek | új alapvonal a v0.6.5-ön, 30 kép (a gazda elfogadta, 2026-12-05; a T28 kiadási commitja a verziószám miatt a pillanatképeket várhatóan megváltoztatja: ez akkor dokumentált, várt eltérés). A v0.6.0 alapvonalától képenként 52 képpontban tér el; az ok a kiírt verziószám: a v0.6.5 fáján a verziót 0.6.0-ra állítva a 30 kép képpontra azonos a v0.6.0-éval, és a v0.6.0 fája ma is azonos a régi alapvonallal |
| G11 | AST-egyenértékűség | a v0.6.5-höz: 74 függvény azonos, a három writer OK |
| G12 | Worker-szövegek (új mérés) | `message` 42, `log` 11, `error` 2, `raise` 137, stderr 5 különböző szöveg vagy sablon; ellenőrző halmaz (minden szövegliterál és f-string-sablon, docstringek nélkül) 544. A két `log`-változó (`detail`, `state_log`) a függvényen belüli értékadásokból feloldva; az f-string sablonként (például `HIBA: {exc}. {state_log}`). A v0.6.0-n ugyanezek az értékek (a `worker.py` változatlan) |

**K-H23 előkészítése (az Adwaita Sans a CI-ben).** Az Ubuntu 26.04 (resolute, a CI-runner) csomagjai között a `fonts-adwaita-sans` (universe, a `fonts-adwaita` forráscsomagból) adja az `AdwaitaSans-Regular.ttf`-et, 49.0-s verzióban (a packages.ubuntu.com csomag- és fájllistája szerint; a CI-ben nem telepítettük ki). A fő gépen az `adwaita-fonts` 51.0 van telepítve. A két verzió betűmetrikája eltérhet: ha a CI kötelezően Adwaita Sansszal mér, a helyi és a CI-mérés eltérése ebből is jöhet. Döntés: a T3-ban, a T4 előtt.

### T3 – a B szakasz terve és a K-A3 döntései (2026-12-05)

**Módszer.** Eldobható, offscreen mérőszkript a munkaterületen (a T4 `worst_case_layout` előfutára), a v0.6.5 GUI-kódján. A szkript a termelési `MainWindow.content_requirement()`-et hívja 700–1100 px között, 10 px-es lépéssel, a kétoszlopos profilban. Minden ponton a valódi úton ellenőriz: az ablak (szélesség, igény) méretre állítva, a függő `LayoutRequest`-ek után maga választja a profilt; mindenhol két oszlop, görgetősáv nélkül (H24, H25). A T6 (tördelő állapotsor) és a T7(a) (4 soros napló) még nem létezik, ezért közelítéssel mérve. A telepített Qt-hoz (6.12.1) nincs dokumentációs csomag, ezért a Qt-pontok méréssel ellenőrizve. A bizonyító erő: offscreen elrendezés (D6).

**A legrosszabbeset-lista (a kódból).**
- A figyelmeztető panel mindig látszik.
- Az ia32-figyelmeztetés csak RAW-módban.
- Az eltűnt meghajtó jelzése (sorozatszámmal / azonosító nélkül).
- A módleírás egyszerre egy: RAW induláskor és ISO-val; Windows ISO nélkül, UEFI, UEFI ellenőrizetlen telepítővel, Legacy; a Win7-, x86- és x64-betöltő-blokk; nem Windows-telepítő.
- A GRUB-tipp a Legacy-megjegyzést helyettesíti.
- Az állapotsor egyszerre egy szöveget mutat. Az eltűnt meghajtó jelzése és egy művelet állapotszövege nem látszhat egyszerre: művelet alatt nincs meghajtófrissítés, a jelzés idején a Start tiltott, és a jelzés saját állapotszöveget ír.
- A forrás/cél ütközés (T11) saját állapotszöveg (`gui.source.on_target`): csak képpel (a RAW induláskor és a Windows ISO nélkül állapotnak nincs képe) és rendben lévő meghajtóval jelenik meg; eltűnt meghajtónál nincs cél, így ütközés sem, művelet alatt nem jelenik meg.
- Mérve 110 megjeleníthető kombináció (11 mód és kép × GRUB van/nincs × 5: meghajtó rendben három állapotszöveggel, valamint a két eltűnt változat a saját állapotszövegével); a T11 óta 128 (+ 9 képes mód × GRUB van/nincs az ütközés szövegével).

**A korai mérés (15 px).**

| Betű | A mai kód (tördelés nélkül) | A T6 és a T7(a) közelítésével: igény 850 px-en | Induló méret |
|---|---|---|---|
| Noto Sans | a hosszú állapotsor miatt két oszlop csak 961 px-től, ott 861 px: nem fér | 640 px | kb. 850×640 (841–850 px között) |
| Adwaita Sans 49.0 és 51.0 | 970 px-től, 815 px: nem fér | 612 px | 700 px-en már elfér |
| DejaVu Sans | 1100 px-ig nincs két oszlop | 592 px | 700 px-en már elfér |
| Noto Sans 13 px | 1100 px-ig nincs két oszlop | 575 px | – |

- Kemény feltétel: 640 + 16 = 656 ≤ 668, a tartalék 12 px.
- A legrosszabb állapot: Windows-mód, x86-os ISO, GRUB nélkül, eltűnt meghajtóval. Az „Írási mód” kártya vezet.
- 850 px fölött az igény nem csökken: a `content_requirement` alsó korlátja a gyökér szélességfüggetlen `minimumSizeHint()`-je.
- A gazda M2-mérésével (kb. 990×650, 127-es sor, ISO, tördelés nélkül) összevetve: ugyanez az állapot 942 px-től kétoszlopos, 990 px-en 626 px.
- Az állapotsor leghosszabb szövege a worker egyik `message`-e: 907 px Noto 15 px-en, 786 px 13 px-en.

**Az Adwaita Sans 49.0 és 51.0.**
- A két `AdwaitaSans-Regular.ttf` minden táblája bájtra azonos, kivéve a `head` ellenőrzőösszegét és dátumát.
- Az azonos úton betöltött két verzió mérése minden pontban azonos.
- A worst case-re a verzió nem számít.

**Qt (mérve).**
- **Offscreen:**
  - `QApplication.setFont` után a `QGuiApplication.fontChanged` jel jön.
  - A tényleges stílus `app.style().name()`: offscreen `fusion`, KDE alatt `breeze`.
  - Fusionnél a `QCheckBox::indicator` kerete vagy háttere a stíluslapban a natív pipát eltünteti.
  - A Fusion jelölőnégyzetében a pipa a `Text`, a háttér a `Base` szerepből jön; a keret a `Window`-ból származik.
- **KDE Plasma, Wayland és XWayland** (rövid próbaablak a program nélkül):
  - a `resize()` az első megjelenítés előtt és után a kért méretet adja;
  - maximalizáltan a `normalGeometry()` az utolsó normál méret, a `showNormal()` azt állítja vissza;
  - Waylandon a hely a Qt-értékből nem ellenőrizhető;
  - a panel és a címsor együtt 58 px (a címsor XWayland alatt 28 px).

**A gazda döntései (2026-12-05).**
1. **K-A3:** a terv jóváhagyva: az állapotlista, a kb. 850×640-es induló méret, a 0 kötelező rövidítési sor és a T5–T12 commitjai. Két feltétellel:
   - (a) a T6 és a T7(a) után újramérés a valódi kóddal; ha a tartalék (668 − igény − 16) 12 px alá csökken vagy negatív, megállás és jelentés (K-T7);
   - (b) a T5 és a T11 a legrosszabb esethez egyetlen sort sem adhat, és ezt `worst_case_layout`-alapú teszt őrzi.
2. **K-H23:** a CI telepíti a `fonts-adwaita-sans` csomagot. A 15 px-es Adwaita Sans mérése kötelező, a hiánya hiba, nem kihagyás. Betűfájl nem kerül a repóba. Ha a CI-mérés eltér a helyitől: megállás és jelentés.
3. **H17, T7(c):** a worker `error` mezője a naplóba kerül; az állapotsor-tesztek a leghosszabb `message`-szöveget mérik (lásd „Jóváhagyott és dokumentált eltérések”).
4. **T8, a minimum szélessége:** a legkisebb szélesség, ahonnan a legrosszabb eset igénye már nem csökken.
5. **T8, a futásidejű igény:** rejtett példányon mérve, ugyanazokkal a kártyaépítő függvényekkel (H25), a következő feltételekkel:
   - csak képernyő- és betűváltáskor fut, állapotváltáskor nem;
   - a futási ideje mérve, a progress-be kerül;
   - a rejtett példány soha nem jelenik meg, és nem marad vissza (H13, teszt).
6. **T10:** előbb ellenőrizni, hogy a Fusion palettaszerepeinek módosítása (stíluslap-szabály és új fájl nélkül) eléri-e a 3:1-et a keretre és a pipára, világos és sötét témában, fókuszban is. Ha igen, az a megoldás (C4); ha nem, `QProxyStyle`. Képfájl és futásidejű fájl nem.
7. **T9:** a mentés a `normalGeometry()`-re épül, külön nyilvántartás nélkül; ha az R0 mást mutat, javítás.
8. **T6:** az állapotsor a többi tördelő címke mechanizmusával tördel; a `setWordWrap(True)` önmagában nem elég (mérve: az oszlop így is szélesedik).

### T14 – az automatizált kör (2026-12-07, a `d8d7e21` fáján)

| Kapu | Eredmény |
|---|---|
| G1 | 679 egységteszt helyben OK (676 + 15 `def test_`, 679 + 15 gyűjtött); a T1 leltárához (v0.6.5) képest 7 eltűnt azonosító, mind indokolt (H18): a `ResponsiveWindowProfileTests` négy tesztje és a `test_tall_work_area_grows_…` (`4c81d96`, T7(c)), a `test_minimum_fits_1280x800_at_100_and_125_percent` és a `test_minimum_size_is_the_documented_constant_…` (`3b81145`, T8); kihagyás nincs |
| G2 | a golden fájlok, a `worker.py`, a wrapper és a policy diffje a v0.6.5-höz üres; a hat sha256 egyezik |
| G3 | 46 `emit()`, 42 különböző literál `msg_id`, a halmaz a v0.6.5-é |
| G4 | a szövegek a v0.6.5-től a T5 szövegrevíziója és a T6–T11 új szövegei szerint térnek el (tételenként dokumentálva); a régi lista és a `LEGACY_LIMIT` 117 (a v0.6.5-ön 145, nem nőtt) |
| G5 | `patch_audit` a v0.6.5 alapvonalához: 679 teszt, 104 cél, besorolatlan nincs, az 1. osztály 49/49 negatív menete az elvárt módon bukik, alapvonal-eltérés nincs; memóriacsúcs 5697 MiB (8 GiB-os korlát) |
| G6 | a `gui_snapshot` 130 képe képpontra azonos a T10 kapujáéval (`t10`), a geometriafájlok is. A v0.6.5 óta a mátrix bővült (30 → 88 → 130 kép), és minden képeltérés egy tételhez kötött: a tételek és a közbeiktatott javítások (`7572210`, `5fd2b94`, `7e46e94`) kapu-bejegyzései ebben a fájlban rögzítik, mely képek és miért változtak; a T9 és a T12 kapuja képpontra azonos |
| `worst_case_layout` | 172 állapot × a betűk: a rögzített induló méret a keretbe fér, a legrosszabb eset görgetősáv nélkül; a T10-hez képest nem nő; 0 szövegtalálat, 0 valódi úti eltérés; a tartalék-, induló- és lefedettség-ellenőrzés zöld |
| G7 | CI zöld (`47891543568`, az újrafuttatás; a `6eb1025` után `47904461414`); a gazda root-köre (a gazda, 2026-12-07, a `6eb1025` telepített buildjén): 15/15 OK, „Ran 15 tests, OK”, a QEMU SeaBIOS- és OVMF-indítás is `BMK-BOOT-OK` / `BMK-EFI-BOOT-OK` |
| G8 | `test_install` zöld (egységteszt); a `test_install_root` a gazda root-körében zöld (a 15/15 része). A telepítés (a gazda, 2026-12-07, `6eb1025`): az `install.sh` hibátlan; a telepített build ellenőrzése: „OK: a telepitett fajlok egyeznek a repoval (15 fajl)” |
| G9 | a verziószám-őr és a `BilingualDocumentTests` zöld |
| G10 | ez a szakasz; a LESSONS-javaslatok a T27 sorában |

- **A munkaterületi kapu** (`meres/0.7.0_T14/gates/t14`) `set -o pipefail`-lel fut; a pillanatkép és a `worst_case_layout` szigorú (minden eltérés piros).
- **A fizikai tesztterv** a munkaterületen elkészült (R0–R3, P1–P3; a minimális Debian forrásból, csak GUI-ellenőrzés, a gazda döntése szerint). Fizikai teszt nincs elvégezve.
- **A fagyasztás (K-T14) nem történt meg;** a gazda döntésére vár.

### T14 – a Debian-sor és a javítások (2026-12-08, `5999bab`, `bb1107a`, `9234f21`)

**A gazda eredménye** (a DE-mátrix első sora: Debian 13.8 XFCE, VM, X11, forrásból, csak GUI; Python 3.13.5, PySide6 6.8.2.1, Qt 6.8.2, xcb; a `4b23774` fáján). A gazda szavaival:
- Rendben: induló méret, két oszlop görgetősáv nélkül; a legkisebb méreten nincs görgetősáv; a mentett méret újraindítás után visszaáll; a súgó és a "Kiírás utáni…" sor teljes; a lemezkép kiválasztása; 1366×768; a program saját témaváltója. 1280×800-on (100%) két oszlop, görgetősáv nélkül, minden látszik; a jelölőnégyzet Tab-bal ráállva egyértelműen kiemelt, világos és sötét témában is; indításkor és témaváltáskor nem villant fel semmi.
- Hiba 1: rendszertéma-váltáskor (XFCE Megjelenés: Adwaita ↔ Adwaita sötét, a program futása közben) a terminálban sorozatos TypeError: "QListView.update() takes exactly one argument (0 given)", az `apply_style`-ban.
- Hiba 2: ugyanekkor a lemezkép mezője, a lenyíló listák és a napló helykitöltő szövege fix szélességű (monospace) betűre vált. A gazda megfigyelése: abban a futásban a Diagnosztika-ablakot is megnyitotta; egy későbbi futásban a Diagnosztika-ablak megnyitása nélkül a rendszertéma-váltás után a betűk normálak maradtak.
- Hiba 3: a témagomb nap/hold ikonja beragad, nem változik témaváltáskor (sem a program saját gombjával, sem a rendszertéma váltásakor); a képeken világos témában a halvány hold ikon áll.
- Megfigyelések: világos témában a lenyíló listák jobb szélén fekete, kettős keretvonal; ha az ablakot a minimumra húzza, és elengedi az egeret, egy kicsivel még kisebbre ugrik, mint amennyire húzás közben engedte (nagyobb méretnél nem).

**Mérés kód nélkül** (offscreen, PySide6 6.8.2.1 / Qt 6.8.2 és 6.12.1). Eltérés: a 6.8-as mérőkörnyezet Python 3.14 alatt fut (a PySide6 6.8.2.1 a pip-ben 3.14-re nem érhető el, `--ignore-requires-python`-nal telepítve; a fejlesztői gépen nincs 3.13); a Debian 3.13.5-öt használ. A gazda tudomásul vette (2026-12-08).
- Hiba 1: egyetlen widget dobja, a lenyíló listák belső listanézete (`QComboBoxListView`, a PySide6-ban `QListView`): a 6.8-ban csak `QAbstractItemView.update(index)` hívható rajta, a paraméter nélküli `update()` nem; minden váltásnál (saját gomb, menü, rendszertéma) egyszer. A 6.12-n nincs ilyen. A 6.8-on a `test_theme` 34 tesztje bukott.
- Hiba 3: az 1. következménye (mérve): az `apply_style` a kivételnél megszakad, a témagomb ikonja nem frissül.
- Hiba 2: a Qt GTK3-platformtémájával (a 6.8-on és a 6.12-n is) egyetlen `QFontDatabase.systemFont(FixedFont)`-lekérdezés a platform általános betűjét monospace-re állítja; a következő témaváltás után ez lesz az alkalmazás betűje, és az osztályonkénti betű nélküli widgetek (`QLineEdit`, `QComboBox`, `QPlainTextEdit`) fix szélességű betűt kapnak; a címkék és gombok nem. A programban egyedül a Diagnosztika-ablak kérte ezt a betűt. A szimulációban a program saját témagombja nem állította vissza a normál betűt (a gazda megfigyelése szerint a Debianon igen); a javítás után a kérdés tárgytalan: a megismételt téma-pontban a betűk normálak maradtak.

**A javítások**
- `5999bab` (`fix:`): az `apply_style` minden widgetet `QWidget.update(widget)`-del frissít. Teszt (`ThemeApplyReachesTheEndTests`): a témagomb ikonja minden váltás után (saját gomb, menü három módja, rendszertéma oda-vissza; világos és sötét rendszer × a három mód) a tényleges téma rajza a tényleges színnel, slotban elnyelt kivétel nélkül (a gyűjtő önmagát ellenőrzi); minden widget, a lenyíló listák listanézete is, a `QWidget.update`-en át frissül. A javítás előtt a 6.8-on mindkettő, a 6.12-n a második piros; utána mindkét verzión zöld, a C4 és a `ThemeSwitchMatrixTests` is. A G5 két új patch-célpontja (`PySide6.QtWidgets.QWidget.update`, `sys.excepthook`) K2 (kiegészítő) besorolást kapott (a gazda, 2026-12-08).
- `bb1107a` (`fix:`): a Diagnosztika-ablak a fix szélességű betűt a „monospace” családnévből, az ablak betűjének méretében állítja elő, a platformtémától nem kér. Tesztek: a program kódja sehol nem használ `FixedFont`-ot vagy `systemFont`-ot (a javítás előtt piros); a jelentés fix szélességű betűvel, az ablak méretében jelenik meg. A GTK3-platformtémás szimuláció (Diagnosztika megnyitása, majd témaváltás) kijelzőt és GTK-t kíván, ezek a CI-ben nincsenek; ezért munkaterületi ellenőrzés, pozitív kontrollal (a gazda döntése, 2026-12-08): a javítás előtt piros, utána zöld, a 6.8-on és a 6.12-n is.
- `9234f21` (`ci:`): a fő job mellett egy második job („Unit tests with the Qt of Debian 13 (Python 3.13, PySide6 6.8.2.1)”) ugyanazt az egységteszt-lépést futtatja Python 3.13-mal és a PyPI PySide6 6.8.2.1-ével (a gazda döntése, 2026-12-08). A kötelező ellenőrzés (`Python and shell checks`) nem változik; az új jobot a gazda később a ruleset-ben teheti kötelezővé. Teszt őrzi a jobot.
- A kapuk (munkaterület): mindhárom commit előtt zöld; a pillanatkép a T14 alapvonalával képpontra azonos, a `worst_case_layout` nem nő, a G5-ben alapvonal-eltérés nincs. A teljes egységkör a 6.8-as környezetben a `bb1107a` után: 683 teszt, OK, kihagyás nélkül. CI: a `bb1107a` után `48145617515` zöld (683 egység- és 15 integrációs teszt, kihagyás nélkül).

**A gazda döntései a megfigyelésekről (2026-12-08)**
- A minimum-ugrás: offscreen mindkét Qt-verzión a minimum átméretezés közben és után nem változik (a `window.minimumSize()` és a platformnak átadott minimum is; újramérés nincs), a T8 feltétele teljesül. A gazda X11-en (XFCE) elengedéskor kis ugrást lát. Szonda nincs. A gazda ismétlése szerint (2026-12-08) az ugrás véletlenszerű, növelésnél is előfordul, mindig az utolsó egérmozdulat irányában: ez az ablakkezelő viselkedése, nem a program minimuma.
- A lenyíló listák kettős kerete: ismert kozmetikai eltérés a v0.6.5 óta (a stíluslap lekerekített kerete belsejébe a Fusion saját, szögletes nyílgombot rajzol; egy `::drop-down` szabály a vonallal a nyilat is eltünteti). Most nem javítjuk (J2); a halasztott listán (J1).
- Fizikai pipa nincs: az R2 a teljes DE-mátrix, a Debian-sor ennek egy sora.

**A gazda ismétlése a `bb1107a`-n (2026-12-08), a gazda szavaival:** a terminál tiszta, nincs TypeError; a témagomb ikonja vált (világosban nap, sötétben hold); a Diagnosztika megnyitása és a rendszertéma-váltás (Adwaita <-> Adwaita sötét) után a betűk normálak maradnak. Az átméretezéskori kis ugrás véletlenszerű, növelésnél is előfordul, mindig az utolsó egérmozdulat irányában: ez az ablakkezelő viselkedése, nem a program minimuma (offscreen mindkét Qt-verzión a minimum nem változik, a T8 feltétele teljesül). **A Debian-sor kész.**

### T14 – a Debian-sor második mérése és a KDE-sor (2026-12-09, `69cf538`, `191a2aa`, `95af2eb`)

**A Debian-sor második mérése** (a gazda szavaival, 2026-12-09; natív laptop: Core 2 Duo T7200, 1280×800, Debian 13.8 XFCE; forrásból, a `bb1107a` fáján): két oszlop, görgetősáv nélkül, minden látszik. Hiba: a meghajtókártya részletsora egy hosszú sorozatszámú pendrive-nál középen kipontozódik, és a fix feliratot is csonkítja ("Azonosít…"). Ez sérti a 2026-12-07-i szabályt: kipontozni csak az azonosító értékét szabad, a feliratokat és az elválasztókat soha.
- **Mérés:** a fix rövidítési szabállyal („…” és az utolsó 6 karakter) a régi sor („Kapacitás • Azonosító • Eszköz”) a 812 px-es minimumon a legtöbb betűvel nem fér el (a sor 376 px-et kap; a rövid forma „USB Disk” modellel DejaVu Sans 10 pt-tal 396, 15 px-es betűkkel 410–457 px; 47 karakteres modellel 1100 px-ig sehol). **A gazda döntése (2026-12-09): B** – a részletsor „Kapacitás: <méret> • Azonosító: <érték>”, a modell a lenyíló listában és a tooltipben teljes.
- **`69cf538` (`fix:`):** a feliratok és az elválasztó mindig egészben; az érték egészben, ha elfér, különben „…” és az utolsó 6 karakter; a teljes sor a modellel a tooltipben. Teszt (`DriveDetailLineTests`): 24 karakteres azonosító, 47 karakteres modell, DejaVu, Noto és Adwaita, 10 pt, 13 és 15 px, a minimumon, 812 és 880 px-en (előtte 30 bukás, 1 hiba). A `test_packaging` elavult forrásellenőrzése az új sorra cserélve, ugyanolyan szigorúan. A pillanatképek 112 képe csak a részletsor sávjában változik (szándékos, a gazda elfogadta; az új alapvonal a munkaterületi `gates/fix2`); a minimum, a vezető állapotok és a 812×605 változatlan. A mérőeszköz (munkaterület) `ELIDE_ALLOWED`-szabálya szűkült: csak az azonosító értéke rövidülhet (az önellenőrzés a hibás fán 168 találat, a javítotton 0). Megfigyelés (a gazda döntése: javítás nem kell): a minimum alatti görgetős tartalékban, 640×400-as munkaterületen 15 px-es betűvel a rövid forma vége néhány képponttal túllóg, a feliratok épek; 700×480-tól elfér. CI `48284156691` zöld (fő job 6 perc 20 s, a Debian-job 6 perc 23 s; 688 egység- és 15 integrációs teszt).

**A KDE-sor** (a gazda szavaival, 2026-12-09; a fő gép, CachyOS, KDE Plasma, Wayland, Qt 6.12.1, a telepített `69cf538`, a telepített fájlok egyeznek a repóval; 2560×1440, 100%, panel 30 px, lebegő):
- R1: 1. indítás mentés nélkül, 2. 1280×720-on (az 1280×800 a monitoron nem választható), 5–9. (felbontásváltás futás közben; a legkisebb ablak; a téma, automatikus módban a rendszert követi, az ikon vált; a jelölőnégyzet Breeze-ben és kézi Fusion módban, Tab-bal kiemelt; a pkexec 127, „A hitelesítés nem sikerült” ablak, az állapotsor tördel, az oszlopok nem szélesednek, a Start újra aktív): elvárt működés. A legtöbb nem méretezési pontot a legkisebbre húzott ablakon végezte. 3. (1366×768): a monitoron nem választható, VM-ben lesz. 4.: a mentett méret visszaáll, maximalizálva bezárva maximalizálva indul; HIBA: a visszaállítás (dupla kattintás a címsoron) után az ablak csak egy kicsit kisebb a maximalizáltnál. Kiegészítő mérés: normál méretben indult, maximalizálva bezárta; a mentett érték width=2560, height=1382, maximized=true, vagyis a maximalizált kliensterület.
- R3 (FAT/exFAT pendrive-on az ISO, a cél ugyanez): a tiltó szöveg az állapotsorban és a naplóban, a Start tiltott; másik célmeghajtóra váltva a tiltás feloldódik.
- P1 (NTFS, ntfs-3g-vel csatolva, `findmnt` szerint `fuseblk`): ugyanaz, mint az R3. Kiegészítés: a `fuseblk`-forrásból egy másik, eldobható pendrive-ra valódi RAW írás is lefutott visszaolvasással, sikeresen (kb. 1 perc).
- P2 (futás közbeni betűváltás: WenQuanYi Zen Hei Mono 10 pt, Noto Serif 12 pt): a felület átveszi az új betűt, az ablak automatikusan igazodik; 12 pt-on a részletsor „Azonosító: …” és az utolsó 6 karakter, a feliratok egészben. Kiegészítés (a gazda, 2026-12-09): (1) nagyobb betűvel (Noto Serif 12 pt) a legkisebbre húzott ablakon nincs görgetősáv, a napló legalább 4 sor (vagy 5); (2) az eredeti betűre visszaváltva az ablak magától nem lett kisebb (ez várt: a program a minimumot csökkenti, az ablak méretét nem), kézzel kisebbre húzható volt, mint a nagy betűnél.
- P3: 2560×1440, 150%: elfér, görgetősáv nélkül. 1280×720, 125%: a program 812×476-tal indul (a logikai 576 px-es magasságból a 100 px-es Wayland-tartalék után), görgetősáv van; kézzel 812×504-re húzva már nincs, teljes képernyőn sincs. 1280×720, 150%: a logikai magasság 480 px, görgetősáv van, teljes képernyőn is (a minimum nem fér el). A 125% feletti görgetés a döntés szerint elfogadott. Megfigyelés: a 100 px-es Wayland-tartalék kis logikai képernyőn kb. 28 px-et „elpazarol”, ha a panel valójában kisebb (javítás nem kell, a T7(b) döntése).
- R2, KDE X11-sor: nem alkalmazható, a Plasma 6 legújabb kiadásai nem kínálnak X11-munkamenetet; az X11-et a Debian XFCE és a VM-ek X11-es DE-i fedik (a gazda, 2026-12-09).
- R0: panel 30 px, lebegő; 2560×1440, 100%, Wayland; az induló ablak alja a panel fölött látszik. A mentett méret és a maximalizálás visszaállítása a `191a2aa` után ismétlendő.

**Az R1 4. pontjának ismétlése** (a gazda szavaival, 2026-12-09; a telepített `3cd6723`, a b) ellenőrzés: "OK: a telepitett fajlok egyeznek a repoval (15 fajl)"): maximalizált bezárásnál a mentett érték [window] height=605, maximized=true, width=812; újraindítás után maximalizálva indul, és a visszaállítás a normál méretre áll vissza, nem marad nagy. Elvárt működés. Az R0 mentett méret/maximalizálás pontja ezzel kész.

**`191a2aa` (`fix:`, T9, H14):** mérés kód nélkül (offscreen): a maximalizált indulás sorrendje már jó volt (a késleltetett illesztés a mentett normál méretre állít, utána `showMaximized()`). Ha viszont az ablakkezelő maximalizál (a címsor dupla kattintása nem a `QWidget.setWindowState`-en át megy; offscreen `QWindow.setWindowStates`-szel utánozva), a `normalGeometry()` a maximalizált geometria, és a maximalizált bezárás ezt mentette normál méretnek; a következő indulás után a visszaállítás ezt kapta, a munkaterülethez szorítva. Offscreen ilyenkor a maximalizált méretű átméretezés az állapotváltás előtt érkezik; Waylandon a sorrend nem igazolt. A javítás: az ablak maga tartja nyilván a normál kliensméretet (átméretezés vagy állapotváltás után egy eseményciklussal később, csak ha az ablak akkor is normál állapotú), és maximalizált bezáráskor ezt menti. Tesztek (`MaximizedNormalSizeTests`, a program és az ablakkezelő útján is): a maximalizált bezárás a normál méretet menti; maximalizált indulás után a visszaállítás a mentett normál méretet adja; két maximalizálás/visszaállítás után sem változik; a sorrend-teszt (őr, a javítás előtt is zöld). Előtte 4 bukás, mind az ablakkezelő útján. CI `48310093400` zöld (fő job 6 perc 3 s, a Debian-job 8 perc 35 s; 692 egység- és 15 integrációs teszt).

**`95af2eb` (`test:`, a teszt szigetelése, a gazda jóváhagyásával):** a `test_window_size` `test_g` tesztje önállóan futtatva a felhasználó valódi beállításfájlját nézte (a gazda R1-futásának `[window]` csoportja miatt bukott); a teljes futásban csak a `test_app.py` importálási mellékhatása szigetelte. A modul most maga állít ideiglenes `XDG_CONFIG_HOME`-ot, és teszt őrzi, hogy az alapértelmezett beállításfájl ebben van. CI `48315583463` zöld (fő job 8 perc 17 s, a Debian-job 7 perc 56 s; 693 egység- és 15 integrációs teszt).

**Fizikai pipák (a gazda visszajelzése alapján, 2026-12-09):** R3; a tervezett tételek közül az NTFS (P1), a futás közbeni betűváltás (P2), a 125% feletti görgetés (P3) és az R0 panelpontja. Nyitott: az R0 és az R1 (a 4. pont ismétlése a `191a2aa` után; a 3. pont, 1366×768, a VM-ben; 1280×800 a fő gépen nem választható), az R2 (a VM-ek DE-sorai).

### T10 – a megvalósítás (2026-12-07, `8f0b569`)

- **A paletta nem elég (a T3 6. döntésének első lépése, mérve, munkaterület `meres/0.7.0_T10/`):** a Fusion a jelölőnégyzet keretét a `Window` szerepből számolja (sötétítve); a saját világos palettán a keret és az ablak kontrasztja 1,65:1, a sötéten 1,09:1, és bármely szürke `Window` színnel legfeljebb 1,67:1. Palettaszerep-módosítással a 3:1 nem érhető el; a stíluslap `QCheckBox::indicator` szabálya a Fusion pipáját eltünteti (T3). Ezért a döntés második lépése: `QProxyStyle`.
- **A kód.** `theme.CheckBoxFrameStyle` (`QProxyStyle` a Fusionön): a Fusion saját rajza után az engedélyezett jelölőnégyzet 1 px-es keretet kap a `border` tokennel, billentyűzetes fókuszban a `focus` tokennel (mindkettő legalább 3:1 az ablakhoz és a `base`-hez). A pipa a Fusioné (`Text` a `Base`-en). A `theme.check_box_style` csak akkor adja, ha az alkalmazás stílusa Fusion (H20); különben a jelölőnégyzet az alkalmazás stílusát kapja (KDE Breeze változatlan). A `MainWindow.apply_style` (a megjelenés egyetlen útja, C4) minden alkalmazáskor a `MainWindow.check_boxes()` elemeire állítja; név szerint, mert az első alkalmazáskor a kártyák még nincsenek az ablakban, és a `findChildren` nem találta a jelölőnégyzetet (mérve).
- **Tesztek** (`tests/test_theme.py`, `CheckBoxContrastTests`): Fusion alatt a saját világos és sötét palettával, világos és sötét rendszerpalettával a keret minden élképpontja és a pipa legalább 3:1, bejelölve és nem, fókusszal és anélkül, és a valódi widget képén is; az ablakban nincs olyan jelölőnégyzet, amelyet a `check_boxes()` nem nevez meg; a sötétre és vissza váltás a friss indulás keretét adja; „Windows” stílusnál a rajz pontosan a stílusé (őr, a változtatás előtt is zöld). A változtatás előtt piros (keret 1,65 és 1,09). A `ThemeSwitchMatrixTests` zöld.
- **A kapu (munkaterület, `meres/0.7.0_T10/gates/t10`):** zöld; 679 teszt. A `gui_snapshot` (G6) mind a 130 képe változik, mindegyik pontosan egy 14×14-es négyzet kerületének 52 képpontjában (a jelölőnégyzet kerete; mérve), a geometriafájlok azonosak. Ez a T10 szándékos változása; a T14 új alapvonala a `t10` képei. A `worst_case_layout` nem nő; a `patch_audit` eltérés nélkül, új célpont nincs.
- **Eltérés a munkaleírás T10-szövegétől (a T3 6. döntése szerint):** a munkaleírás a stíluslap-szabályt és a „nem Fusion stílusnál a stíluslap nem tartalmazza a szabályt” tesztet írja; a T3 6. döntése után a megoldás `QProxyStyle`, a teszt ennek megfelelően azt ellenőrzi, hogy más stílus rajza változatlan.
- **A letiltott állapot (a gazda döntése, 2026-12-07):** a letiltott jelölőnégyzet (művelet közben) a Fusion saját, halványított rajzával marad; a 3:1-es kontraszt a letiltott állapotra nem vonatkozik. Eltérések, 15. pont.
- **Fizikai próba:** az R1 és az R2 (a munkaterületi fizikai tesztterv); nem tesztelt.

### T12 – a megvalósítás (2026-12-07, `3ced691`, `f815db6`)

- **B5 (`3ced691`):** megszakítás a háttérfolyamat indulása előtt, majd `FailedToStart`: a `process_error` most a többi végkimenethez hasonlóan visszaállítja a Megszakítás gombot (tiltott, „Megszakítás”). A `test_cancel_before_failed_to_start` eddig a régi végkimenetet rögzítette (T4 karakterizáció, „egy későbbi javítás megváltoztathatja”); most a visszaállított gombot és a következő indítás szokásos feliratát várja. A javítás előtt piros. A B2 és a B3 rögzítve marad.
- **Az lsblk-figyelmeztetés (`f815db6`):** a nem csendes (első vagy kézi) lekérdezés alatt bezárt ablaknál a `shutdown_window` által megölt lsblk „Az lsblk parancs váratlanul leállt.” figyelmeztetést adott. A `DeviceController.shutdown` a megölés előtt lezárja a kérést; a megölés és a bevárás változatlan. Teszt (`test_app.py`): valódi gyermekfolyamat az lsblk helyén, bezárás és `shutdown_window` a `main()` sorrendjében; nincs figyelmeztetés. A javítás előtt piros.
- **INVARIANTS B9:** az `OperationContractTests` és a `test_operation_controller.py` zöld.
- **A kapuk (munkaterület, `meres/0.7.0_T12/gates/b5`, `…/lsblk`):** zöldek; a `gui_snapshot` képpontra azonos, a `worst_case_layout` nem nő; a `patch_audit` eltérés nélkül, új célpont nincs.

### T9 – a megvalósítás (2026-12-07, `b16ee83`)

- **A kód.** Elfogadott bezáráskor (futó művelet alatt a bezárás továbbra is megtagadott, mentés nincs) a `window/width`, `window/height` (a normál kliensméret, egész logikai képpont; maximalizált vagy teljes képernyős ablaknál a `normalGeometry()`-ből, a T3 7. döntése szerint külön nyilvántartás nélkül) és a `window/maximized` az ablaknak átadott beállításfájlba kerül; a hely nem. A `main()` a téma fájlját adja (`BootMediaKit.ini`); a többi kulcs, köztük a megjelenés, megmarad. Beállítás nélkül (`MainWindow(settings=None)`, az alapérték) az ablak nem olvas és nem ment: a tesztek ablakai függetlenek (H13), a `gui_snapshot` és a `worst_case_layout` a rögzített méretről indul (H16).
- **Az induló méret egyetlen szabálya (H14):** a `ui_helpers.initial_window_size` a mentett méretet kapja, ha a `saved_window_size` elfogadja (mindkét érték egész, 200–16384), különben a rögzített 812×605; legalább a T8 mért minimuma; a munkaterületen belül. A konstruktor és a késleltetett igazítás ugyanezt használja; a maximalizálás a késleltetett igazítás végén.
- **Tesztek** (`tests/test_window_size.py`, új): mentés és visszaállítás (a késleltetett igazítás után is); maximalizált mentés a normál mérettel és visszaállítás; a munkaterületnél nagyobb mentett méret korlátozva; hiányzó, részleges, szöveges, negatív, nulla, túl nagy, tört és üres érték a rögzített méretet adja, ismeretlen maximalizált érték nem maximalizál; a minimumnál kisebb helyett a minimum; a megjelenés kulcsa és más kulcsok megmaradnak; beállítás nélkül nincs olvasás és mentés (H13); futó művelet alatt nincs mentés; nagy képernyőn mentett méret, majd kicsi, nagy, kicsi, nagy munkaterület: a munkaterületen belül, sosem a minimum alatt; a `main()` a téma fájlját adja; az értelmező határai. A változtatás előtt piros (17 hiba, 1 bukás; a H13-teszt a mai viselkedés őre); ellenpróba: a késleltetett igazítás mentett méret nélkül → 4 bukás.
- **A kapu (munkaterület, `meres/0.7.0_T9/gates/t9b`):** zöld; 672 teszt; a `gui_snapshot` képpontra azonos, a `worst_case_layout` nem nő, 0 szövegtalálat; a `patch_audit` eltérés nélkül, új célpont nincs, memóriacsúcs 5674 MiB.
- **Fizikai próba:** a T13 (R0, KDE/Wayland) és a T14 tervében; nem tesztelt.

### A T8 előtti javítások (2026-12-07, `5fd2b94`, `7e46e94`)

**`5fd2b94` – a meghajtó- és a lemezkép-kártya súgói tördelnek.** A meghajtókártya részletsora (`ElidedLabel`, középen kipontozva) mutatta a súgókat is: üres listánál a „Nem található USB / eltávolítható lemez…” súgót 1100 px-ig minden kétoszlopos ablakban rövidítette 15 px-es betűvel (a v0.6.5-ön is); a gazda a telepített fejlesztői változaton látta (KDE Plasma, Noto Sans 10 pt, 880×605). A súgók saját, tördelő címkét kaptak; egyetlen súgó az üres listára („Csatlakoztass egy USB-meghajtót, majd frissítsd a listát.”); a lemezkép-kártya formátumsora is tördel.
- **A gazda választása: V1** (két mért változatból): meghajtó nélkül a „Partíció információk:” sor és gombja rejtett, meghajtóval a régi helyén; a Tab-sorrend változatlan.
- **Miért nem V2** (a partíciósor a kártya fejlécébe költözik; V2a: a teljes felirat és az (i) gomb, V2b: csak az (i), a felirat a súgóban), mérve 812 px-en, robusztus igény:

| | V1 | V2a | V2b |
|---|---|---|---|
| Noto 15 px (előtte 605) | 605 | 603 | 603 |
| Adwaita 15 px (561) | 561 | 577 | 561 |
| DejaVu 15 px (560) | 560 | 573 | 560 |
| Noto 13 px és 10 pt (539) | 539 | 539 | 539 |
| A négy vezető állapot | változatlan | változik | változik |
| A legrosszabb eset nő | sehol | 705–872 px között (a kétoszlopos küszöb Noto 15 px-en 575 → 705) | sehol |
| Eltérő `gui_snapshot`-kép (130-ból) | 0 | 112 | 112 |

  A V2b nem növel, de a vezető állapot Noto 15 px-en a meghajtó nélküli lenne (603), a rögzített 605-ös induló magasság már nem mért érték (a T7(c) újramérése kellene), és a T8 mérőpéldányának a meghajtó nélküli állapotot is mérnie kellene; a Tab-sorrend is változna.
- **Elfogadva (a gazda, 2026-12-07):** a V1 állapotonkénti növekedése. Kép nélkül, eltűnt meghajtóval (`raw_start`/`win_noiso` + `lost`/`lost_no_id`) a tördelő formátumsor 547–626 px között +5…+21 px-t ad; ez a 812 px-es minimum alatti, görgető tartomány, ahol a levágás-kapu 0, és a legrosszabb eset egyetlen szélességen sem nő. (A változatjelentés „580–700 px”-e pontatlan volt.)

**`7e46e94` – a hosszú meghajtónév rövidül az eltűnt meghajtó értesítésében.** A T8 megállása (2026-12-07): a tesztek 59 karakteres nevével az értesítés a mért minimumon görgetősávot adott (DejaVu Sans 10 pt: 525 a 812×515-ös minimumon, +10; Adwaita Sans 15 px: 573 a 812×561-en, +12). **A gazda döntése (2026-12-07):** a sablon nem változik; a meghajtónév legfeljebb 32 karakter (`devices.DEVICE_NAME_LIMIT`), hosszabbnál az első 31 karakter (a záró szóközök nélkül) és „…”; a teljes szöveg az értesítés súgójában, a teljes név a naplóban. Ez a T8 előtti javítással jóváhagyott azonosító-rövidítési szabály (az azonosító rövidülhet, ha a teljes értéke máshol elérhető); a `docs/MESSAGES.md` a `gui.device.lost` és a `gui.device.lost_no_id` sorában rögzíti. Az 59 karakteres meglévő teszt nem változott. Kapu (munkaterület): zöld, 643 teszt, `gui_snapshot` képpontra azonos, nincs növekedés, `patch_audit` eltérés nélkül (memóriacsúcs 5884 MiB).

**A határ hosszú név mérése** (`worst_case_layout`, új állapot: eltűnt meghajtó, az értesítésben pontosan 32 karakteres név; 172 állapot, hét betű 10 pt-tól 15 px-ig, 10 px-es rács): 812 px-en és fölötte a négy vezető állapot fedi, 812 px alatt (görgető tartomány) nem: DejaVu Sans 15 px-en 750–770 px-en +12 (`win_x86+nogrub+lost_limit+own` 572, a vezetők 560), DejaVu Sans 10 pt-on 650–680 px-en +10. **Ezért ötödik vezető állapot** (a gazda szabálya szerint): Windows mód, 32 bites UEFI-korlátozás, GRUB i386-pc nélkül, eltűnt meghajtó határ hosszú névvel. Az öttel 377 betű/szélesség pontból 0 fedetlen, a néggyel 7. A mért minimum egyik betűn sem változik (812 px-en a négy vezető dominál).

### T8 – a megvalósítás (2026-12-07, `3b81145`)

- **A kód.** A rögzített 880×550-es minimum (`MIN_WINDOW_WIDTH/HEIGHT`) megszűnt. A minimum az M3 szabály (`ui_helpers.dynamic_minimum`, bináris kereséssel), a munkaterülethez szorítva. A futásidejű mérés (D3) rejtett példányokon: `MainWindow(probe=True)`, `WA_DontShowOnScreen` + `show()`; az egyik kiválasztott példameghajtóval, a másik eltűnt, hosszú nevű meghajtóval. Az állapotokba az ablak saját függvényein át lép (`show_image_inspection`, az `inspect_image` megjelenítő része; `select_mode`; az állapotsor; `DeviceController.show_example_drive` és `lose_example_drive`, amelyek a rendszerből nem olvasnak), és úgy mér, mint a mérőeszköz (H25: `content_requirement` a robusztus szélességen). Újramérés csak betű- vagy képernyőváltáskor (kulcs: a betű szövege, a képernyő neve és geometriája; a `logicalDotsPerInch`-et a `FontAndDpiTests` tiltja); állapotváltáskor nincs mérés. Idő (offscreen): 15 px-ig kb. 60 ms, 17–18 px-en kb. 240 ms.
- **A szkenner kivétele** (`tests/text_scan.py`, név szerint): `WORKER_LONGEST_STATUS` (a worker legszélesebb állapotsorának tükre; a GUI nem importálja a workert, teszt ellenőrzi, hogy a worker szövege és a legszélesebb) és `MEASURED_LONG_MODEL` (a mérőpéldány példameghajtójának modellneve). **Ismert korlát:** ha a worker üzenetei fordíthatók lesznek, a tükör a magyar szöveget méri; a más nyelvű leghosszabb üzenetet a mérés nem látja.
- **A mért minimum** (offscreen):

| Betű | Minimum |
|---|---|
| Noto Sans 15 px | 812×605 |
| Adwaita Sans 15 px | 812×561 |
| DejaVu Sans 15 px | 812×560 |
| Noto Sans 13 px és 10 pt | 812×539 |
| DejaVu Sans 13 px és 10 pt | 812×515 |
| Adwaita Sans 13 px és 10 pt | 812×503 |
| Noto Sans 17 px | 976×632 |
| Noto Sans 18 px | 1026×648 |

- **A rejtett példány nem olvas rendszert** (a `patch_audit` találata, javítva): a példameghajtó az `unsafe_layout_reason` → `disk_identity` úton olvasta a lemez sorszámát és a by-id linket; a lista most az egyszer olvasott azonosítót adja át (a valódi úton ugyanaz az érték, egy olvasással kettő helyett). A `test_8` őrzi (nélküle piros).
- **A tesztek gyorsítótára (a gazda döntése, 2026-12-07, B változat szűkítéssel).** A program változatlan. A tesztekben a teszt végéig nyitva maradó ablakok minden betűváltáskor újramértek: a teljes egységteszt 100 s helyett 513 s, három teszt a `patch_audit` 60 s-os tesztenkénti korlátja fölött. A `LayoutTestCase.make_window` az ablak egy alosztályát építi, amelynek `measure_minimum`-ja egy tesztenként üres gyorsítótárból válaszol (mock-patch nélkül, ezért új `patch_audit`-célpontot nem ad). Kulcs: a betű, a képernyő (név, geometria, devicePixelRatio), a stíluslap, a telepített fordítás (a GUI-források minden `tr()`-szövege lefordítva) és a vezető állapotok bemenetei. A `DynamicMinimumTests` és a `MeasuredMinimumTests` (`MINIMUM_CACHE = False`) a valódi úton mér; teszt rögzíti, hogy ott betűváltás valódi újramérést indít, és hogy a gyorsítótár nyolc betűn a mért értéket adja, a pszeudo-fordítás új kulcs. Az őrteszt és a 200 karakteres teszt betűnként külön metódus; az őrteszt egy állapotot úgy állít be, mint a mérőpéldány (csak `LayoutRequest`). Idők (offscreen, ezen a gépen): a teljes egységteszt a T8 előtt 100,6 s (643 teszt), gyorsítótár nélkül 513 s, vele 194 s (661 teszt; ebből a `DynamicMinimumTests` 69 s). A három lassú teszt (T8 előtt / gyorsítótár nélkül / vele): `StatusLineTests.test_e` 23,7 / 104,0 / 25,6 s; `test_b_c` 9,8 / 53,7 / 11,7 s; az őrteszt egyben 58,5 s, betűnként 8,5–11,1 s. **A cél (közel 100 s) nem teljesült** (lent, eltérések, 14. pont).
- **A gazda KDE-próbája** (a T8 előtt, a D3 feltétele): Wayland és xcb alatt: „Nem láttam felvillanást és fókuszváltást sem (igazából semmi látható nem történt).” A próba kimenete minden körben: a natív ablak `visible False`, `exposed False`, `Hidden`, látható ablak nem marad; Noto Sans 10 pt-on a legrosszabb igény 812 px-en 545 (a próba a T7(c) állapotán futott, a T8 előtti javítások előtt).
- **Új tesztek** (`DynamicMinimumTests`): a futásidejű minimum a táblázat öt betűvel (H25), Noto 15 px-en a rögzített induló szélességen az igény a rögzített induló magasság; a vezető állapotok maximuma a mérőeszköz mind a 172 állapotának maximuma (öt betű, 13 és 15 px; a minimum szélességén, 660, 760 és 1024 px-en), és minden állapot a minimumon két oszlopban, görgetősáv és levágott szöveg nélkül, egyenesen és görgetett előzmény után (a négy régi vezetővel piros: DejaVu 15 px, 760 px, 560 ≠ 572); két állapotsorrend és egy második ablak ugyanazt adja; állapotváltáskor nincs mérés; betűváltáskor (13 → 15 → 17 px) egy-egy mérés, ugyanarra a betűre nincs; képernyőváltáskor újramérés és szorítás; kisebb munkaterületen görgetés, vezérlő nem vész el; a rejtett példány soha nem látható, nem marad utána ablak, nem indít lsblk-t és GRUB-ellenőrzést; a tükör a legszélesebb worker-üzenet; 200 karakteres meghajtónév sem ad görgetősávot a minimumon (DejaVu, Noto, Adwaita; 10 pt, 13 és 15 px).
- **Elavult tesztek (H18):** a dokumentált konstanst ellenőrző teszt a mért minimumra íródott át; a 1280×800 125%-os teszt: a 812×605-ös minimum 1024×640-be nem fér, ott a munkaterület korlátoz, és a lap görget (C3), ezt ellenőrzi; a `MIN_WINDOW_*`-ra épülő elrendezési tesztek a betű mért minimumán futnak. Tesztenként a commitüzenetben. Az 59 karakteres teszt változatlan, és zöld.
- **A kapu (munkaterület, `gates/t8c`):** zöld. 72 eszközteszt; 661 egységteszt; a writer/worker/golden diff üres; a G1 eltérései a H18 tesztjei és a T7(c) törölt tesztjei; a `gui_snapshot` eltérése pontosan a 32 „minimum” kép (880×550 → Noto 13 px 812×539, Noto 15 px 812×605) és a 32 „start” kép (880×605 → 812×605); a `worst_case_layout` (172 állapot) nem nő, 0 szövegtalálat, 0 ellenőrzési hiba; az öt vezető állapot mind a 268 összevetett pontot fedi, 812 px-en Noto 15 px 605, Adwaita 15 px 561; a `patch_audit` alapvonal-eltérés nélkül, nincs 60 s fölötti teszt, a memóriacsúcs 5666 MiB. Két új, osztályozatlan `patch_audit`-célpont: `app.MainWindow.leading_state_need` (kém a `test_8`-ban és a `test_11`-ben) és `bmk_gui.devices.source_on_target` (az ütközés-állapot az őrtesztben); 2. osztály (K2), a gazda jóváhagyásával (2026-12-07) a `patch_audit_classes.json`-ban.

### T7(c) – a terv és a gazda döntései (2026-12-06)

A terv a munkaterületen (kód nélkül): a `worst_case_layout` hét betűvel (Noto és Adwaita 15 px döntő; DejaVu 15 px, Noto 13 px; tájékoztatásul Noto 16–18 px), 128 állapot, 1 px-es lépés; a négy alapbetű táblázata bitre azonos a T7(b) kapufutásáéval. A robusztus igény (a görgetősáv szélességével) egyik betűnél sem nő a szélességgel. A legrosszabb esetet mind a hét betűn és minden mért szélességen négy állapot adja (Windows-mód ellenőrizetlen ISO-val; RAW 32 bites UEFI-képpel, GRUB-bal és anélkül; Windows-mód nem Windows-telepítővel; mind a leghosszabb worker-állapotsorral).

| Változat | Méret | Tartalék (668 − 16 − igény) Noto 15 / Adwaita 15 px |
|---|---|---|
| A (az N3 betű szerint) | 688×639 | 13 / 41 |
| C1 | 701×626 | 26 / 72 |
| **C2 (választva)** | **812×605** | **47 / 91** |
| B (a K-A3 kb. 850 px-e) | 850×605 | 47 / 91 |

812 px-en az igény DejaVu 15 px-en 560, Noto 13 px-en 539. Mind a négy változat a 1270×668-as keretbe és az 1100 px-es határ alá esik.

**A gazda döntései:**
- **D1:** induló méret C2, 812×605 (eltérés az N3 betűjétől, lent, 9. pont).
- **D2:** a T8 minimuma M3 (fent, a T8 sorában; eltérés, lent, 10. pont). A jelöltek közül a „nem csökken tovább” (1047 px) és a betűnkénti N3 (Adwaita és DejaVu 15 px-en a rögzített induló magasságot emelné) ellentmond az „induló = max(rögzített, minimum)” szabálynak; az M3 nem (13–15 px-en a minimum legfeljebb a rögzített induló méret, Noto 15 px-en egyenlő vele; 17–18 px-en a keretben maradva szélesít). A valódi úton (két előzmény, szövegellenőrzés) minden jelölt-szabály minimumpontja, a fölötte lévő pontok és a görgetéses tartalék 0 hibát és 0 szövegtalálatot adott (445 pont × 128 állapot).
- **D3:** a futásidejű mérés rejtett példánya `WA_DontShowOnScreen` + `show()`, a négy vezető állapottal. Mérve (offscreen): a soha meg nem jelenített példány a mérőeszközzel 0/21 504 pontban egyezik, a `WA_DontShowOnScreen`-es 21 504/21 504-ben; a négy állapot egy szélességen kb. 70–105 ms (a teljes 128 állapot kb. 1,5–3 s). A T8 előtt a gazda KDE-próbája Wayland és X11 alatt.
- **D4:** a T8 commitja a README EN/HU és a `docs/TESTING` EN/HU minimum-mondatát is cseréli (eltérés, lent, 11. pont).
- **D5:** az induló méret számításában a 24 px-es munkaterület-margó marad.
- **D6:** a `calculate_window_profile` megszűnik; a törölt tesztek indoklása a commitüzenetben, tesztenként a helyettesítő teszttel.
- **D7:** a T7(c) már a max(rögzített induló, minimum) szabályt vezeti be; a T8-ig a rögzített 880×550-es minimum miatt az induló 880×605, a T8 után 812×605.

### T7(c) – a megvalósítás (2026-12-06, `4c81d96`)

- **A kód.** `ui_helpers.START_CLIENT_SIZE = (812, 605)`; az `initial_window_size()` az egyetlen induló-méret szabály (H14): max(rögzített, minimum), a munkaterületen belül a 24 px-es margóval és az ablakkerettel. A konstruktor és a késleltetett `fit_window_to_screen()` is a `MainWindow.start_client_size()`-on át hívja, így az igazítás csak a valódi keretet vonja le. A `calculate_window_profile` és az egyoszlopos indulás megszűnt (D6). A T8-ig a rögzített 880×550-es minimum miatt az induló 880×605 (D7).
- **CI (K-H23):** a CI telepíti a `fonts-adwaita-sans` csomagot és ellenőrzi a betűt; a `docs/TESTING` és a `CONTRIBUTING` (EN/HU) függőségi sorai felsorolják (Arch: `adwaita-fonts`).
- **Új tesztek** (`StartSizeTests`): a rögzített méret a keretbe fér (16 px tartalék, 1100 px-es határ); a négy vezető állapot legrosszabb robusztus igénye a rögzített szélességen pontosan a mért érték (Noto 605, Adwaita 561, DejaVu 560; 15 px), és az induló magasság a Noto-érték; a rögzített méreten minden vezető állapot két oszlop, görgetősáv, levágott és egymásra csúszó szöveg nélkül, egyenesen és görgetett előzmény után, DejaVu, Noto és Adwaita 15 px-en; a valódi indítási sorrend (megjelenítés, majd a késleltetett igazítás) a rögzített méretet adja, kis munkaterületen belül marad. Ellenpróba: 812×590, 800×605 és 812×650 mellett a tesztek bukanak.
- **Elavult tesztek (H18):** a `ResponsiveWindowProfileTests` négy tesztje (a `calculate_window_profile`-lal törölve; helyette a `LayoutHelperTests` két tesztje és a `StartSizeTests.test_d`); a `test_initial_window_size` újraírva; a `test_tall_work_area_grows_to_the_single_column_need_not_to_the_screen` helyett `test_tall_work_area_does_not_change_the_start_size`; a `test_first_window_on_tall_screens_is_not_screen_high` felső korlátja egyenlőség lett; a `CompositorRestoresSizeTests` régi mérete (a gazda naplójának 880×900-a) kifejezetten beállítva, mert az induló méret már minden célnál alacsonyabb; az elvárások változatlanok. Tesztenként a commitüzenetben.
- **A kapu (munkaterület):** zöld. 635 teszt; a writer/worker/golden diff üres; a G1 eltérései pontosan az öt törölt teszt, a G4 a T11 óta ismert; a `gui_snapshot` eltérése pontosan a 32 „start” kép (960×644 → 880×605, mind két oszlop, görgetés nélkül); a `worst_case_layout` változatlan (nincs növekedés, 0 szövegtalálat, 0 ellenőrzési hiba), a rögzített méreten Noto 15 px-en az igény 605 (tartalék 47), Adwaita 561 (91), DejaVu 560 (92), Noto 13 px 539; a `patch_audit` alapvonal-eltérés nélkül, a memóriacsúcs 5834 MiB.

### T7(a)–(b) – a megvalósítás (2026-12-06, `bf4d521`, `87804cd`, `7605aea`)

**`bf4d521` – a futás közbeni betűváltás** (`fix:`, a gazda döntése a T7(a) előtt). Mérve (Qt 6.12.1): stíluslapos ablak alatt a `QApplication.setFont` után a gyerek-widgetek a régi betűn maradnak, amíg a stíluslap újra be nem áll; csak az ablak maga kapja meg az újat. Az állapotsor, a beviteli mezők, a gombok és a napló újraindításig a régi méretben maradt. Az ablak betűváltáskor egyszer újra lefuttatja a témakezelő egyetlen útját (`ThemeController.apply()`, C4), utána újramér; a `changeEvent` a `FontChange`-et kapja, az `ApplicationFontChange`-et nem (mérve). Tesztek (`test_theme.RuntimeFontChangeTests`): az új betű a rendszer, a világos és a sötét módban is megérkezik; egyetlen újraalkalmazás, hurok nélkül, ugyanaz a betű újra semmit sem indít; témaváltás után a betű megmarad. Előtte piros (`d721028`).

**`87804cd` – T7(a), a napló 4 soros minimuma** (E2). A minimum 4 × `ceil(lineSpacingF)` + a dokumentum-margó fent és lent + a keret és a stíluslap belső margója + 1 px, minden profilban; újraszámolás betű- és stílusváltáskor. A képlet mérésből (Qt 6.12.1, DejaVu, Noto és Adwaita Sans, 13 és 15 px): a dokumentum a sort `ceil(lineSpacing)` magasra rakja, és a görgetési tartomány a szöveggel pontosan egyező magasságú nézetet egy sorral rövidebbnek számolja. A T3 közelítése (4 × egész `lineSpacing` + 2 × `frameWidth` + 8) betűnként −3…+1 px-szel tért el. Tesztek (`LogMinimumTests`): 13 és 15 px-en a minimumon négy sor egészben, görgetősáv nélkül, az ötödik görget, 1 px-szel kevesebben már négy is; betűváltás futás közben; a többletet a napló kapja (két oszlopban a módkártya kerete a sorral nő, a tartalma nem; a gazda döntése). Elavuló elvárás (H18, a commitüzenetben): magas képernyőn egy oszlop, ha az egyoszlopos igény belefér, különben kettő (Noto 9 és 10 pt-on most kettő), görgetősáv egyikben sincs.

**`7605aea` – T7(b), a Wayland-tartalék 60 → 100 px** (E1). Tesztek: az érték, és 1366×768-on Waylandon 668 px marad, az ablak és a minimuma belefér; X11 változatlan. **A 125%-os szétválasztás** (H18, D2; a gazda döntése: 125% felett a görgetősáv elfogadott): a `CompositorRestoresSizeTests` szigorú elvárása (görgetősáv nélkül, minden gomb látszik) a 100%-os eseteken marad (1280×720, és újként 1280×800 és 1366×768); az 1067×600-as eset (1600×900, 150%; a tartalékkal 500 px marad, kevesebb, mint az ablak igénye) a saját tesztjébe került (`test_above_125_percent_the_page_scrolls_as_the_fallback`): függőleges görgetés megengedett, vízszintes nincs, levágott és egymásra csúszó szöveg nincs (a mérőeszköz szövegellenőrzésével egyenértékű tesztsegéd), az ablak a munkaterületen belül, egy korrekció, a Start és a Megszakítás gomb görgetéssel elérhető.

**K-A3 (a): a `worst_case_layout` a valódi kóddal** (a `7605aea` kapuja; a tartalék 668 − igény − 16):

| Betű | Igény 688 px-en | Tartalék | Előtte (56 px-es napló) |
|---|---|---|---|
| Noto 15 px | 639 | 13 | 639 / 13 |
| Adwaita 15 px | 611 | 41 | 611 / 41 |
| DejaVu 15 px | 590 | 62 | 590 / 62 |
| Noto 13 px | 574 | 78 | 574 / 78 |

A robusztus induló méret változatlanul 688×639: 688 px-en a bal oszlop dönt (Windows-mód ellenőrizetlen ISO-val, a leghosszabb worker-állapotsorral), a 4 soros napló a jobb oszlopban elfér. A „688×639” a T6 óta a valódi kódon mért érték (56 px-es naplóval); közelítés csak a T6 előtti K-A3 mérésben volt (863×640). A szélesebb pontokon a 4 soros napló emeli az igényt (robusztus igény, px):

| Szélesség | 680–900 | 920 | 940–1040 | 1060–1100 |
|---|---|---|---|---|
| Noto 15 px | változatlan | 580 (+17) | 580 (+21) | 559 (+11) |
| Adwaita 15 px | változatlan | 542 (+13) | 542 (+13) | 523 (+7) |

1 px-es lépéssel Noto 15 px-en 888 px-től nő, legfeljebb +21 px; Adwaita 15 px-en 894-től +13; DejaVu 15 px-en 742-től +4; Noto 13 px-en 596-tól +9; csökkenés nincs. A szövegellenőrzés 0 találat, a robusztus pontokon 0 hiba.

**Kapuk** (munkaterület, `patch_audit` 8 GiB-os korláttal): mindhárom commit előtt zöld. G1 (630, 633, 635 egységteszt), G2–G4 és G12 eltérés nélkül, G5 49/49 és eltérés nélkül (az audit csúcsa kb. 5,8 GiB), a writer-, worker- és golden-diff üres, 0 szövegtalálat. A `gui_snapshot`: a javítás és a T7(b) után pixelre azonos; a T7(a) után 4 kép tér el, mind a régi, rögzített 880×550-es minimumon, Noto 15 px-szel, hosszú állapotsorral (`hosszu`, `pkexec127`, világos és sötét): a lap ott már előtte is görgetett, a görgetési tartomány 13 → 23 px, illetve a napló területe változott.

**Megfigyelés.** A javítás egyik kapufutásában a `worst_case_layout` egy mérő részfolyamata egyszer SIGSEGV-vel elhalt (Adwaita 15 px, egy eltűnt-pendrive állapot; a veremben csak a Python-értelmező keretei). Három ismételt mérés és a későbbi kapuk hibátlanok; a javítás kódja abban a folyamatban nem fut. Ha újra előjön: megállás és vizsgálat.

### T11 – a megvalósítás (2026-12-06, `258a99c`)

**A felismerés** (`bmk_gui/devices.source_on_target`). A GUI saját lsblk-adatából (a cél és minden leszármazottja), `os.stat`-ból és a `/proc/self/mountinfo`-ból dönt, külső program és a worker importja nélkül. „A célon” csak akkor, ha a kép saját fájlrendszere biztosan a célmeghajtón van:
- a fájl eszközszáma a lemezé, egy partícióé vagy egy rá épülő device-mapper (LUKS, LVM) rétegé; a bind csatolás is ide tartozik;
- vagy a fájlt tartó egyetlen csatolás forrás-eszköze ilyen (btrfs, `fuseblk`).

Mérve a fejlesztői gépen: ext4 és vfat esetén az `st_dev` a partícióé; btrfs-nél a fájlé és a mountinfo-bejegyzésé eltér (névtelen), ezért ott a forrás-eszköz dönt. `fuseblk` nem volt mérhető; a módszer ettől független, a teszt mindkét változatot fedi. A halmozott csatolás, a `UUID=` forrás, a hálózati fájlrendszer, az lsblk-fában ismeretlen eszköz, minden olvasási hiba és kivétel „nem eldönthető”: nem tilt, a worker `ensure_source_not_on_target` ellenőrzése dönt (a worker nem változott).

**A bekötés.** Minden Start-állapotfrissítéskor (forrás- és célváltás, minden meghajtófrissítés) újraértékelődik: ütközésnél a Start gomb tiltott, az állapotsorban a tiltó szöveg („warning”), egy naplósor; ha más szöveg felülírná, visszaáll. Az eltűnt meghajtó jelzése elsőbbséget kap. A `start_operation` újra ellenőriz, és a megerősítés előtt figyelmeztet (`gui.source.on_target_title`): a pkexec nem indul.

**A szöveg és a mérés.** „A lemezkép a célmeghajtón van, az írás törölné. Másold máshová, és onnan válaszd ki.” (a V2; a hosszabb V1 11–13 px-szel növelte volna a legrosszabb esetet). A kapu (munkaterület) a `baec5a0` fájához: egyetlen állapot sem nő, az ütközés-állapotok egyik betű legrosszabb esetét sem emelik, a szövegellenőrzés 0 találat, a robusztus induló méret változatlanul 688×639 (tartalék 13 px); a `gui_snapshot` 12 új „utkozes” képet ad, minden más kép pixelre azonos; G1–G5 és G12 eltérés nélkül (a G4-ben a két új `tr()`-es szöveg); a writer-, worker- és golden-diff üres.

**Tesztek.** `tests/test_source_target.py` (a felismerés hamis mountinfóval és `os.stat`-tal; ablaktesztek a valódi úton, a felismerés cseréje nélkül), a `test_layout` állapotsor-útvonalai és `test_h`-ja (a tiltó szöveg sosem tördelődik magasabbra a legszélesebb worker-üzenetnél; a V1-gyel bukik), `test_messages.SourceOnTargetMessageTests`. Előtte piros (`1d110a1`): az ablaktesztekből 6 bukik (ütközésnél is engedélyezett a Start gomb), 2 a hiányzó azonosító miatt hibás; a többi importhibával bukik.

### T6 – a megvalósítás (2026-12-06, `7572210`, `baec5a0`)

**Mérés előtte.** A T4 pótolt szövegellenőrzése (fent, „Jóváhagyott és dokumentált eltérések”, 4. pont) az `f92b396` fáján piros: 856 levágás 350 betű–állapot párban; ebből 140 pár a hosszú állapotsorhoz köthető (a T4-hiba), 210 nem. A mérés alapú terv (munkaterület) megmutatta, hogy mind a 856 levágást a módkártya felülre igazítása okozza: egy igazított réteg a méretjavaslata magasságát kapja (a próbában 313 px a szélességhez tartozó 355 helyett). A Qt-forrás és -dokumentáció nincs telepítve, ezért ez csak méréssel megállapított (Qt 6.12.1).

**`7572210` – a módkártya javítása** (`fix:`, a gazda jóváhagyásával a T6 előtt). `AlignTop` helyett a kártya alján nyújtható üres hely (`addStretch(1)`), a lemezkép-kártya mintájára; a tartalom felül marad. Teszt: `WrappedLabelHeightTests`, minden látható tördelő címke legalább a `heightForWidth` magasságát kapja két keskeny kétoszlopos szélességen, az induló méreten és 880×550-en, DejaVu és Noto Sans, 15 px, minden módállapot és mindkét eltűnt-pendrive állapot (96 eset). Előtte piros (a `0d08790` fáján 23 eset, a v0.6.5-ön is), utána zöld. Kapu: a szövegellenőrzés 0 találat; a `gui_snapshot` az `f92b396`-hoz képest 4 képen tér el (Noto 15 px, minimum és induló méret, hosszú állapotsor), mind a négyen az eddig levágott módleírások jelennek meg teljesen.

**`baec5a0` – a T6.**
- `StatusLabel` (`bmk_gui/widgets.py`): tördel, vízszintesen Ignored, a magassága a `heightForWidth`-en át számít; újraválasztást csak a tördelt magasság változásakor kér. Az `update_layout_profile` és a `setText`-hívások nem változtak.
- Szóköz nélküli, „/”-t tartalmazó szóban (útvonal) a „/” és a „_” után láthatatlan törési pont (U+200B); a `text()` és az akadálymentes név az eredeti szöveg. A 42 worker-sablonból csak a `worker.disk.unmounting` érintett, a csatolási pont miatt.
- `SpanningColumn`: az eltűnt pendrive elrendezésében a jobb oszlop két rácssort fog át; a `QGridLayout` az ilyen elemet a méretjavaslatával számolja (csak méréssel megállapított, Qt 6.12.1), ezért a méretjavaslat magassága a valódi szélességen számol. Nélküle 20 meglévő teszt bukik (880×550, eltűnt pendrive, görgetősáv).
- Tesztek: (a) a leghosszabb állapotsor mellett az oszlopszélességek azonosak az üres állapotsoréval; (b)(c) minden állapotszöveg a valódi úton teljes, csonkítás és három pont nélkül; (d) hosszú–rövid–hosszú után korlátos számú újraválasztás, függő `LayoutRequest` nélkül; (e) az eredmény független az előzményektől, az eltűnt pendrive mindkét állapotára is, több szélességgel és átméretezési sorrenddel; (f) az azonos magasságú folyamatüzenetek nem kérnek újraválasztást; (g) törési pont csak útvonal jellegű szóban. A javítás utáni, T6 előtti fán (a), (b)(c), (e) és (g) piros; a (d), az (f) és az eltűnt pendrive előzmény-tesztje előtte is zöld (a régi kód sosem kért újraválasztást; az előzményfüggetlenség a `SpanningColumn` nélkül is fennáll, ezt a 880×550-es teszt őrzi).
- G5: az `app.MainWindow.request_relayout` (a tesztek számláló kémfüggvénye) 2. osztály, K2 (a gazda jóváhagyta).

**Kapu** (a javítás utáni fához): 600 egység- és 15 integrációs teszt definiálva; a mérőeszközök 60 önellenőrző tesztje zöld; G1–G4 és G12 az `f92b396`-alapvonalhoz képest eltérés nélkül; G5 az alapvonaltól eltérés nélkül; a writer-, worker- és golden-diff üres. A `gui_snapshot` csak a hosszú állapotsoros képeken tér el (34 kép: a 126-os, a 127-es és a „hosszú” képek). A `worst_case_layout` szövegellenőrzése minden szélességen és betűvel, az állapotsor-váltás előzményével együtt 0 találat; a robusztus pontokon 0 hiba.

**Tájékoztatás a T7(c)-hez (a kód nem változik).** A T6 után mind a 110 állapot kétoszlopos a küszöbtől (Noto 15 px: 575, Adwaita 15 px: 574 px). A robusztus induló méret 688×639 (Noto 15 px, Windows-mód ellenőrizetlen ISO-val és a leghosszabb worker-állapotsorral), a tartalék 13 px; az Adwaita 15 px ugyanott 41 px. A K-A3 kb. 850 px-et hagyott jóvá, az N3 szabálya most kb. 688 px-et ad; az induló szélességről a gazda a T7(c)-nél dönt. A robusztus igény (px), 20 px-es lépéssel:

| Szélesség | 680 | 700 | 720 | 740 | 760 | 780 | 800 | 820 | 840 | 860 | 880 | 900 | 920 | 940–1020 | 1040 | 1060–1100 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Noto 15 px | 660 | 626 | 626 | 626 | 626 | 626 | 605 | 605 | 605 | 605 | 584 | 584 | 563 | 559 | 559 | 548 |
| Adwaita 15 px | 611 | 592 | 580 | 580 | 580 | 580 | 580 | 561 | 561 | 561 | 561 | 561 | 529 | 529 | 529 | 516 |

A sima ponton (a görgetősáv szélessége nélkül mért igényen) 85 csapda van, 72 közülük 850 px fölött; ez a T4-ben ismert jelenség, ezért kapuz a T8 a robusztus szabállyal. Állapotonként a javítás utáni fához képest: az eltűnt pendrive állapotai 630–950 px között legfeljebb 42 px-et nőnek (az állapotsor a keskeny jobb oszlopban tördel), a 127-es állapotsor 880–1100 px között legfeljebb 21 px-et; a többi állapot nem nő.

### T5 – a K-T5 döntései és a jóváhagyott szövegek (2026-12-05)

**Mérés (offscreen, eldobható másolaton).** A javaslatot a `worst_case_layout` mérte:
- 110 állapot, Noto Sans és Adwaita Sans 15 px, DejaVu Sans 15 px, Noto Sans 13 px;
- `compare --per-state` a v0.6.5 alapvonalával szemben;
- egyik állapot sem nő; a valódi úton két előzménnyel 0 hiba.
- A módleírások Noto 15 px-en legfeljebb 2,5–3,5 sorral, az eltűnt pendrive értesítése 1–3,5 sorral rövidebb.
- Az R2 első változata („Windows-telepítők”, kötőjellel) rövidebb volt, mégis 5–21 px-et növelt minden Windows-állapoton; az egyenkénti kihagyásos próba egyedül ezt mutatta. A mért, kötőjel nélküli változat nem nő.

**A gazda döntései (2026-12-05).**
1. A szövegek a táblázat szerint jóváhagyva; az R11 a gazda javításával; az R2 a mért, kötőjel nélküli változatban.
2. **R15:** a „Disk sequence” és a „By-id” sor kimarad a végső megerősítésből; a célazonosság-ellenőrzés (B4) a kódban változatlan.
3. **R7/R8:** „Az írás le van tiltva” kimarad.
4. **D1:** a README EN/HU-ban az általános szabály marad; a mért gépre vonatkozó mondat a `docs/TESTING` EN/HU-ba kerül (EN/HU azonos commitban).
5. A LESSONS-javaslat a T27 listájára kerül.

**A jóváhagyott szövegek.** Főablak (a magasságba számít, mérve):

| # | Hely | Új szöveg |
|---|---|---|
| R1 | `app.py`, veszélyjelző sor | A kiválasztott meghajtó minden adata törlődik; írás előtt ellenőrizd a típusát és a méretét. |
| R2 | `app.py`, `boot_mode_note` | A Legacy BIOS mód régebbi gépekhez való; az újabb Windows telepítők régi gépen megtagadhatják a telepítést. |
| R3 | `app.py`, RAW módleírás (induláskor és módváltás után ugyanaz) | ISOHybrid Linux- és egyéb lemezképekhez: a lemezkép változatlanul a pendrive-ra kerül, a meglévő adatok elvesznek. |
| R4 | `app.py`, Windows Legacy módleírás | Legacy BIOS / CSM indításhoz: MBR, NTFS, GRUB. UEFI-s géphez az UEFI (GPT) mód való. |
| R5 | `app.py`, Windows UEFI módleírás | 64 bites UEFI-s gépekhez: GPT, NTFS adatpartíció és UEFI:NTFS segédpartíció; a nagy install.wim/.esd is változatlanul másolódik. |
| R6 | `gui.mode.windows_legacy_only` | MBR, NTFS, GRUB; UEFI-s gépen CSM-mel indul. |
| R7 | `gui.device.lost` | A kiválasztott pendrive ({device}) eltűnt; válassz céleszközt. Ha újra csatlakoztatod, a program visszaválasztja, ha egyértelműen felismeri. |
| R8 | `gui.device.lost_no_id` | A kiválasztott pendrive ({device}) eltűnt; válassz céleszközt. A program nem ismeri fel biztosan, ezért nem választja vissza. |
| R9 | `app.py`, a képmező helykitöltője | Válassz ISO, IMG, BIN vagy RAW fájlt… |
| R10 | `operation_controller.py`, állapotsor (`FailedToStart`) | A háttérfolyamat nem indult el; a célmeghajtóhoz nem nyúltunk. |

Párbeszédablakok (a főablak magasságát nem érintik):

| # | Hely | Változás |
|---|---|---|
| R11 | `describe_privilege_failure`, egyéb hiba | A jogosultságkérést megszakították vagy elutasították, vagy a worker nem indult el. A célmeghajtóhoz nem nyúltunk. |
| R12 | `describe_privilege_failure(127)` | Az első ok: „Ebben a munkamenetben nem fut polkit hitelesítési ügynök (minimális ablakkezelőnél vagy távoli munkamenetben külön kell elindítani).”; „Mit tegyél: indíts polkit hitelesítési ügynököt, ellenőrizd a jogosultságodat, majd próbáld újra. A BootMediaKit nem indít saját ügynököt, és nem használ sudo-t.” A többi pont változatlan. |
| R13 | `operation_controller.py`, hiányzó indító | Cím: „Hiányzó worker-indító”; szöveg: „Nem található a telepített worker-indító: {útvonal} … Telepítsd újra a BootMediaKitet.” |
| R14 | `app.py`, indítás előtti figyelmeztetések | „Válassz ki egy létező ISO, IMG, BIN vagy RAW fájlt.”; „Csak ISO, IMG, BIN és RAW fájl használható.” |
| R15 | `app.py`, végső megerősítés | A „Disk sequence” és a „By-id” sor kimarad. |
| R16 | ugyanott | „Cél fizikai meghajtó:” helyett „Célmeghajtó:” |
| R17 | ugyanott | A célmeghajtón MINDEN partíció és adat törlődik. |
| R18 | ugyanott, UEFI | Csak az első sor marad: „Írási mód: Windows telepítő, indítási mód: UEFI (GPT).” |
| R19 | `gui.confirm.windows_uefi_not_on_legacy` | Legacy BIOS (CSM) módban induló gépen ez a pendrive nem indul, mert nincs rajta BIOS-os boot-kód. Legacy BIOS-os géphez a Legacy BIOS (MBR) mód való. *(a mért gép kikerül)* |
| R20 | `app.py`, végső megerősítés, Legacy | Az első sor marad; a partíció-leírás kimarad; „FIGYELEM: ez a pendrive Legacy BIOS / CSM indításhoz készül; UEFI-s géphez az UEFI (GPT) indítási módot használd.” |
| R21 | `gui.confirm.windows_bios_legacy_only` | A középső bekezdés („MBR-t hoz létre …”) kimarad; az első sor és a FIGYELEM-bekezdés változatlan. |
| R22 | `app.py`, második megerősítés | Cím: „Második megerősítés – nagy vagy nem eltávolítható meghajtó”; szöveg: „Ez a {méret} méretű meghajtó nagy (legalább 128 GiB), vagy a rendszer nem eltávolíthatóként jelenti. … Biztosan ezt a teljes meghajtót törlöd?” |
| R23, R24 | `gui.close.before_start`, `gui.cancel.confirm_before_start` | A jelszókérés még tart, az írás nem kezdődött el. A hitelesítő ablak Mégse gombjával a művelet nem indul el, és a lemezhez nem nyúlunk. Az itteni megszakítás a hitelesítés után érvényesül, várhatóan a lemez módosítása előtt; ez nem garantált, a célmeghajtó részleges állapotban maradhat. (+ a kérdés változatlan) |

Dokumentáció:
- **D1:** README EN/HU „Important”/„Fontos”: az általános szabály marad, a mért gépre vonatkozó mondat a `docs/TESTING` EN/HU-ba kerül.
- **D2:** `README.hu.md`: „nem-removable” helyett „nem eltávolítható”.
- **D3:** `docs/MESSAGES.md`: az R6, R7, R8, R11, R12, R19, R21, R23, R24 sorai.

A többi GUI-szöveg változatlan. A worker szövegeihez a T5 nem nyúl (A6).

### T5 – a megvalósítás (2026-12-06, `f92b396`)

**Mi készült.** A jóváhagyott szövegtábla (R1–R24) az `app.py`-ban, a `bmk_gui/texts.py`-ban és a `bmk_gui/operation_controller.py`-ban; a `docs/MESSAGES.md` GUI-sorai (R6, R7, R8, R19, R21, R23, R24); README EN/HU (D1, D2); CHANGELOG `Unreleased`-sor.
- Minden átírt szöveg `tr()`-ben. A változó részt tartalmazó szövegek (végső és második megerősítés, hiányzó worker-indító) `tr("…{név}…").format(…)` alakban, hogy a kivonatoló literált lásson; a végső megerősítés sablonja a változatlan „Forrás:” és „Partíciók és kötetek:” részt is magával vitte.
- A régi lista 142 → 118 elem (24 kikerült), `LEGACY_LIMIT` = 118. A `test_new_texts_are_found_in_tr` nyolc új szöveget ellenőriz.
- Az elavult tesztszövegek az új szövegre igazítva, gyengítés nélkül: a Legacy-megerősítés tesztje a teljes új FIGYELEM-mondatot és a partícióleírás hiányát ellenőrzi; a megszakítás/bezárás szövegei az új töredékekkel; a két `FailedToStart`-állapotsor az új szöveggel.

**Ellenőrzés (helyben, offscreen és egység/mock; D6).**
- A megjelenő szövegek bájtra a jóváhagyottak: eldobható rögzítő (főablak-szövegek, végső és második megerősítés négy módban, indítás előtti figyelmeztetések, hiányzó indító, `FailedToStart`, a `gui_text` és a `describe_privilege_failure` szövegei) a `proposal.py` alkalmazása után és a `tr()`-átalakítás után azonos kimenetet adott.
- G1: 592 OK, kihagyás nélkül (588 + 15 `def test_`, 592 + 15 gyűjtött). G2: a hat golden fájl változatlan; a `worker.py`, a wrapper és a policy diffje a v0.6.5-höz üres. G3: 46 `emit()`, 42 `msg_id`. G4: 223 szöveg (93 `tr()`-ben), 118 `tr()` nélkül = a régi lista = `LEGACY_LIMIT`. G12: változatlan (42/11/2/137/5, 544).
- G5: 49/49 negatív menet az elvárt módon bukik; az alapvonalhoz képest nincs eltérés (az eszköz kilépési kódja az ismert két `UEFI_NTFS`-konstans miatt 1, ahogy a T1 alapvonalfutásán is).
- G6: a 118 kép mindegyike eltér a v0.6.5-étől; az ok a T5: a veszélyjelző sor (R1) minden képen látszik, mellette a módleírások, a helykitöltő és az eltűnt meghajtó szövegei.
- T5-őr: `worst_case_layout compare --per-state` a v0.6.5-tel és a jóváhagyott javaslat mérésével szemben: egyetlen állapot sem nő.

**A gazda kérdései és döntései (2026-12-06).** Az 1. és a 2. pont jóváhagyott eltérés (lent, „Jóváhagyott és dokumentált eltérések”, 2. és 3. pont); a 3. pont elfogadva.
1. *(D3)* Az R11 és az R12 (`describe_privilege_failure`) szövegeinek nincs sora a `docs/MESSAGES.md`-ben (azonosító nélküli szövegek; a GUI-tábla és a `gui_text()` egyezését teszt őrzi, új sor azonosító nélkül nem vehető fel). Ezért nem került be sor.
2. *(D1)* A mért gép (Lenovo G565) viselkedése a `docs/TESTING` EN/HU 0.6.0-s fizikai jegyzőkönyvében már szerepel („GRUB leftover on UEFI media” / „GRUB-maradvány UEFI adathordozón”); a README az általános szabályt tartja meg, és oda hivatkozik. A `docs/TESTING` nem változott (a lezárt kiadás jegyzőkönyve). A „más firmware másképp viselkedhet” fél mondat így kimaradt.
3. A `docs/MESSAGES.md` két „Where” leírása igazítva: a `gui.confirm.windows_uefi_not_on_legacy` már nem a mért viselkedést írja le (a mérés helyére hivatkozik), a `gui.confirm.windows_bios_legacy_only` sortörés-leírása a kimaradt bekezdés miatt.

### T4 – a mérőeszközök és a döntések (2026-12-05)

**Eszközök (munkaterület):**
- `worst_case_layout`: a T3 110 kombinációja, Noto Sans és Adwaita Sans 15 px (döntő), DejaVu Sans 15 px, Noto Sans 13 px; 1 px-es szélességlépés 500–1100 px között; a valódi úton két előzménnyel ellenőriz; `compare` a K-A3 őréhez.
- A `gui_snapshot` új mátrixa: 88 kép (Noto 13 és 15 px; induló, minimális, keret- és maximalizált méret; kikapcsolt jelölőnégyzet; hosszú állapotsor). Minden kép saját, üres beállítással fut (H16). A régi 30 kép képpontra azonos a T1-alapvonallal.

**Mérési tanulságok.**
- **Sorrendfüggés:** a v0.6.5-ön a kétoszlopos igény attól függ, milyen sorrendben számol a program. Kényszerített kétoszlopos profillal a leghosszabb állapotsor mellett 961 px a küszöb, a program saját sorrendjében (`update_layout_profile`: egy oszlop, utána két oszlop) 1255 px. Az eszköz a program sorrendjében mér.
- **880 px alatti ellenőrzés:** a T3-próba 880 px alatti ellenőrzése valójában 880 px-en futott: a rögzített 880×550-es minimum átméretezéskor visszaállt. Az eszköz a mérés idejére kikapcsolja.
- **Görgetősáv-csapda (v0.6.5-hiba):** ugyanannál a méretnél két stabil állapot létezik.
  - Görgetősáv nélkül a tartalom elfér.
  - Görgetősávval a nézet 14 px-rel keskenyebb, a tartalom magasabb, ezért a sáv megmarad.
  - Hogy melyik áll be, az előzménytől függ. A program úgy dönt, mintha nem lenne sáv.
- **Egymásra csúszó szövegek (v0.6.5-hiba):** minimális ablakban, 15 px-en, hosszú állapotsornál az „Írási mód” kártya sorai átfedik egymást.
- **A pillanatképek időzítése:** a régi pkexec-képeken a képmező törlőgombja animációval jelenik meg, terhelés alatt egy kép 160 képpontban eltért. A régi mátrix ezért sorban fut, az új megvárja az animációk végét.

**Alapvonal a v0.6.5-ön.** A leghosszabb worker-állapotsor miatt egyik betűvel sincs olyan szélesség, ahol mind a 110 kombináció kétoszlopos.

**A K-A3 alapja újramérve** (a T6 és a T7(a) közelítésével, valódi úton, két előzménnyel, 0 hiba):
- a görgetősáv nélküli szabállyal 849×640;
- a görgetősáv szélességével számolva **863×640**;
- a tartalék mindkettőnél 12 px.
- A görgetősáv nélküli szabály pontjai közül 113 a görgetés után beragad.

**A gazda döntései (2026-12-05).**
1. **N3, T8:** a robusztus szabály, a görgetősáv szélességével számolva (most 863×640). Teszt a T8-ban: az igény méretű ablakon a görgetősáv akkor sem ragad be, ha előtte kisebb méreten vagy hosszabb állapotnál megjelent.
2. **A T5-őr: `compare --per-state`.** Egyetlen állapot magassága sem nőhet egyik mért szélességen és betűn sem. Ha a revízió mégis növelné, nincs commit: jelentés (állapot, szöveg, növekedés), a kivételről a gazda dönt.
3. **A forrás/cél ütközés képe** a T11-gyel kerül a `gui_snapshot`-ba.
4. **Kiegészítések:**
   - A `worst_case_layout` átfedés-ellenőrzést kap: egyetlen mért állapotban és méretben sem metszheti egymást két látható szöveges elem. A v0.6.5-ön ez ma bukik (a T6 „előtte” bizonyítéka), a T6 után zöld kell legyen.
   - A T8-ban az induló méret és a minimum független az előzményektől.
   - A görgetősáv-csapda és az egymásra csúszás a T6/T8 CHANGELOG-sorában szerepel.

### T2 – a telepített fájlok térképe (2026-12-05, a `dev/0.7.0` állapotán; csak olvasva)

Forrás: `install.sh`, `uninstall.sh`, `bootmediakit-worker`, `org.bootmediakit.policy`, `fetch_uefi_ntfs.py`, a `worker.py` önellenőrzése (`validate_privileged_install`), a `diagnostics.py`, a `tests/test_install.py` (`INSTALLED`, `SOURCES`, `SHARED_DIRS`) és a `tests/integration/test_install_root.py`. A tulajdonos a valódi telepítésben mindenütt root (a telepítő rootként fut); ahol a telepítő nem állítja kifejezetten, ott ez csak abból következik, hogy root hozza létre. A sorszámok az `install.sh`/`uninstall.sh` sorai. Ez a T16 manifest kiinduló adata.

| Cél | Forrás / eredet | Mód | Tulajdonos beállítva | Létrehozza | Törli | Más ellenőrzi |
|---|---|---|---|---|---|---|
| `/usr/lib/bootmediakit/` | könyvtár; `.new` előkészítő könyvtárból átnevezve | 0755 | igen (86, 104: `chown -R`), `chmod -R go-w` (105) | 85–114 (átnevezéses csere) | `uninstall.sh` 21 (és a `.new`/`.old`: 22) | worker-önellenőrzés (könyvtár), `test_install` |
| `…/app.py`, `…/worker.py` | forrásfájl, másolás | 0755 | `chown -R` (104) | 88, 89 | a könyvtárral | worker: a `worker.py` útvonala és tulajdona; diagnosztika: `installed_worker_sha256`, a GUI-fájlok egyezése (`app.py`) |
| `…/iso_utils.py`, `ui_helpers.py`, `theme.py`, `diagnostics.py`, `version.py` | forrásfájl, másolás | 0644 | `chown -R` | 90–94 | a könyvtárral | diagnosztika `GUI_FILES` |
| `…/bmk_gui/` és hét modulja | könyvtár + forrásfájlok | 0755 / 0644 | igen (95), `chown -R` | 95–102 | a könyvtárral | diagnosztika `GUI_FILES` |
| `…/bootmediakit.svg` | forrásfájl (az ablakikon, `app.APP_ICON`) | 0644 | `chown -R` | 103 | a könyvtárral | `test_install` |
| `/usr/libexec/bootmediakit/` | könyvtár | 0755 | igen (86) | 86 | `uninstall.sh` 26 (`rmdir`, csak ha üres) | worker-önellenőrzés |
| `…/bootmediakit-worker` (wrapper) | forrásfájl, másolás | 0755 | igen (117, 119–120) | 117 | `uninstall.sh` 25 | worker: root, nem írható, végrehajtható; GUI: `PRIVILEGED_WRAPPER`; policy `exec.path` |
| `/usr/share/polkit-1/actions/org.bootmediakit.policy` | forrásfájl, másolás | 0644 | igen (118, 119, 121) | 118 | `uninstall.sh` 27 | worker-önellenőrzés (a fájl és a két szülőkönyvtár) |
| `/usr/share/applications/bootmediakit.desktop` | forrásfájl, másolás | 0644 | nem (implicit) | 116 | `uninstall.sh` 28 | `test_install` |
| `/usr/share/icons/hicolor/scalable/apps/bootmediakit.svg` | forrásfájl, másolás | 0644 | nem (implicit) | 115 | `uninstall.sh` 29 | `test_install` |
| `/usr/share/bootmediakit/`, `…/uefi/` | könyvtár | 0755 (a hiányzó szülőkönyvtárat az `install -d` a `-m`-től és az umasktól függetlenül 755-tel hozza létre: `info coreutils`, és mérve) | nem (implicit) | 77 | `uninstall.sh` 23 (`rm -rf`) | `test_install` |
| `/usr/share/bootmediakit/uefi/uefi-ntfs.img` | külső letöltés (`fetch_uefi_ntfs.py`: méret, Git blob SHA-1, SHA-256; ideiglenes fájl, `chmod 0644`, `os.replace`) | 0644 | nem (implicit) | 81 (csak valódi telepítésnél) | a könyvtárral (23) | a worker használatkor ellenőrzi (méret, hash); tesztmódban nem készül, a `test_install` nem listázza |
| `/usr/bin/bootmediakit` | generált fájl (a telepítő írja, heredoc: `exec /usr/bin/python3 /usr/lib/bootmediakit/app.py`) | 0755 (130) | nem (implicit) | 126–130 (`cat >`) | `uninstall.sh` 24 | `test_install` (`LAUNCHER`); a `.desktop` `Exec=bootmediakit` |
| Meglévő rendszerkönyvtárak: az ikon-, a `.desktop`- és a policy-könyvtár | nem a programé | **0755-re állítva** | **igen, root:root** | 87 (`install -d -o root -g root -m 0755`) | soha | – |

Rögzített útvonalak a kódban (a T16 egyezési tesztjének helyei): `worker.py` (`UEFI_NTFS_IMAGE`, a `validate_privileged_install` hét könyvtára és három fájlja), `bmk_gui/operation_controller.py` (`PRIVILEGED_WRAPPER`), `diagnostics.py` (`INSTALLED_APP_DIR`, `INSTALLED_WRAPPER`, `GUI_FILES`), `org.bootmediakit.policy` (`exec.path`), `bootmediakit-worker` (`/usr/lib/bootmediakit/worker.py`), a generált indító, `install.sh`, `uninstall.sh`, `tests/test_install.py`.

**Megfigyelések a későbbi tételekhez (most nem változik semmi):**

1. *(T17, D-16)* A 87. sor a meglévő rendszerkönyvtárak módját és tulajdonosát is beállítja (mérve: egy 0700-as könyvtár az `install -d -m 0755` után 755). Hibajavítás `fix:` commitban, előtte piros teszttel.
2. *(T17)* A `/usr/bin/bootmediakit` `cat >` átirányítással készül: egy ott álló szimbolikus link célját írná felül, és a tulajdonost nem állítja kifejezetten. Az ikon, a `.desktop`, a `/usr/share/bootmediakit` és a letöltött kép tulajdonosa is csak implicit (root fut).
3. *(T25, H27)* A telepítés sorrendje már most a H27 szerinti: előbb az alkalmazáskönyvtár (benne a worker) cserélődik (113), utána a wrapper és a policy (117–118); a két átnevezés között a könyvtár rövid ideig hiányzik, a wrapper ekkor elbukik (fail-closed, a kód kommentje szerint). Az eltávolítás sorrendje fordított a kívánthoz képest: előbb a worker (21), utána a wrapper (25) és a policy (27).
4. *(T16)* A letöltött `uefi-ntfs.img` tesztmódban nem készül, a `test_install` listája nem tartalmazza; a manifestben „külső letöltés” eredetű tétel.
5. *(T16)* A worker-önellenőrzés a `worker.py`-t, a wrappert és a policyt nézi; az alkalmazáskönyvtár többi fájlját nem (a worker `-I`-vel fut, és csak a szabványos könyvtárat tölti be). A diagnosztika `GUI_FILES` listája a `worker.py`-t és az `.svg`-t nem tartalmazza (a worker hash-e külön sor).
6. *(T22, T24)* Licencfájl ma nem települ; az `uninstall.sh` a telepítéskor kifejezetten telepítettnek jelölt csomagokat és a felhasználói beállításokat (`~/.config/BootMediaKit`) meghagyja.

### Jóváhagyott és dokumentált eltérések a munkaleírástól

1. *(H17, T6, T7(c); a gazda, 2026-12-05, a T3 alapján)* A munkaleírás szerint a worker `error` mezője az állapotsorban is megjelenik. A kód szerint az állapotsorba csak a `message` kerül, az `error` „HIBA: ” előtaggal a naplóba (`bmk_gui/operation_controller.py`, `handle_worker_line`). Az állapotsor-tesztek és a legrosszabbeset-lista ezért a worker leghosszabb `message`-szövegét mérik; az `error`-szövegek a naplóban maradnak (a napló görget, az elrendezést nem befolyásolja). A G12 a worker minden szövegét változatlanul őrzi.
2. *(T5, D3; a gazda, 2026-12-06)* A munkaleírás szerint a `docs/MESSAGES.md` az R11 és az R12 sorát is megkapja. Az R11 és az R12 a `describe_privilege_failure` szövegei, azonosítójuk (`gui.…`) nincs; a `docs/MESSAGES.md` GUI-táblája azonosítónként sorol fel, és a táblát a `gui_text()` azonosítóival teszt (`test_target_state`) egyezteti. Ezért a két szöveghez nem kerül sor a `docs/MESSAGES.md`-be; a szövegek a kódban (`bmk_gui/texts.py`) és a jóváhagyott szövegtáblában (fent, „T5 – a K-T5 döntései és a jóváhagyott szövegek”) vannak.
3. *(T5, D1; a gazda, 2026-12-06)* A munkaleírás szerint a README „Important”/„Fontos” sorának mért gépre vonatkozó mondata a `docs/TESTING` EN/HU-ba kerül. A mért gép viselkedése a `docs/TESTING` EN/HU 0.6.0-s fizikai jegyzőkönyvében már szerepel, és egy lezárt kiadás jegyzőkönyvét nem írjuk át; ezért a `docs/TESTING` EN/HU nem változik. A README EN/HU az általános szabályt tartja meg, és erre a jegyzőkönyvre hivatkozik; a „más firmware másképp viselkedhet” fél mondat kimarad.

4. *(T4, 4. döntés; a gazda, 2026-12-06)* A T4 4. döntése (átfedés-ellenőrzés a `worst_case_layout`-ban) a T4 pipájakor nem készült el. A T6 előtt, 2026-12-06-án pótolva (munkaterület): a látható szöveges elemek páronként nem fedhetik egymást, és a tördelő címke magassága legalább a `heightForWidth` a kapott szélességen; a valódi utat az állapotsor-váltás előzménye adja (a gazda jóváhagyta). Az `f92b396` fáján 856 levágás 350 betű–állapot párban, átfedés nélkül.
5. *(T6; a gazda, 2026-12-06)* A munkaleírás sorrendjén kívül, a T6 előtt külön `fix:` commit (`7572210`): a módkártya felülre igazítása (`AlignTop`) a méretjavaslat magasságát adta a rétegnek, és keskeny kétoszlopos ablakban a tördelő szövegek levágódtak (a v0.6.5-ön is). A T5 → T6 → T7 → T8 → T9 sorrend nem változott.
6. *(T11; a gazda, 2026-12-06)* A T11 terve 132 kombinációt (+22 ütközés-állapot) adott meg; mérve 128 (+18): a RAW induláskor és a Windows ISO nélkül állapotnak nincs képe, így ütközése sem lehet. A gazda elfogadta.
7. *(T7(a); a gazda, 2026-12-06)* A munkaleírás sorrendjén kívül, a T7(a) előtt külön `fix:` commit (`bf4d521`): a futás közben megváltozott rendszerbetűt a felület nem vette át (a T3 mérése stíluslap nélküli címkén készült). A T7(a) betűváltási tesztje erre épül; a T8 rendszerbetű-váltási újraszámolása is.
8. *(T7(b), H18; a gazda, 2026-12-06)* A `CompositorRestoresSizeTests` 1067×600-as esete (150%) a 100 px-es tartalékkal nem teljesítheti a görgetősáv nélküli elvárást; a munkaleírás szerint 125% felett a görgetősáv elfogadott. Az eset saját, görgetéses tartalékos tesztbe került (C3), a szigorú elvárás a 100%-os eseteken maradt, két új esettel.

9. *(T7(c), N3; a gazda, 2026-12-06, D1)* Az N3 szerint az induló szélesség a legkisebb olyan szélesség, ahol a legrosszabb eset 16 px tartalékkal a 668 px-es keretbe fér: ez 688×639. Helyette 812×605: a 688 px-es változat tartaléka Noto 15 px-en 13 px, csak 1 px-szel a K-A3 (a) 12 px-es megállási küszöbe fölött; 688 px-en a meghajtó részletsora már rövid meghajtónévvel is rövidül; a 812×605 a K-A3 kb. 850 px-es változatának magasságát adja 38 px-szel keskenyebben, tartaléka Noto 15 / Adwaita 15 px-en 47 / 91 px. A 812 px a mért görbe pontja (mindkét döntő betű lépcsőjének eleje), így az N4 („a T7-ben mért, rögzített érték”) teljesül.
10. *(T8; a gazda, 2026-12-06, D2)* A T3 4. döntése („a minimum szélessége a legkisebb szélesség, ahonnan a legrosszabb eset igénye már nem csökken”) helyett: a minimum szélessége = max(rögzített induló szélesség, az aktuális betű N3 szerinti robusztus szélessége), a magassága az ott mért igény, a munkaterülethez szorítva. Ok: a régi szabály a T6 és a T7(a) után kb. 1047 px-es minimumot és ugyanekkora induló szélességet adna.
11. *(T8, H19; a gazda, 2026-12-06, D4)* A munkaleírás szerint a T8 dokumentációja a T27-ben készül. A README EN/HU és a `docs/TESTING` EN/HU minimum-mondata (880×550) mégis a T8 commitjában cserélődik, mert a `test_minimum_is_documented` a rögzített minimumot keresi bennük; a H19 többi része a T27-ben marad.
12. *(T8; a gazda, 2026-12-07)* A munkaleírás sorrendjén kívül, a T8 előtt két külön `fix:` commit: `5fd2b94` (a súgók tördelnek, a gazda V1-választása) és `7e46e94` (a meghajtónév 32 karakternél rövidül; az azonosító-rövidítési szabály). Részletek: „A T8 előtti javítások”.
13. *(T8, D3; a gazda, 2026-12-07)* A D3 négy vezető állapota helyett öt: a határ hosszú nevű eltűnt meghajtó 812 px alatt a négyet meghaladja (DejaVu Sans). A mért minimum egyik betűn sem változott. A rejtett mérés ezért két példányon fut (kiválasztott és eltűnt meghajtóval).
14. *(T8; a gazda, 2026-12-07, jóváhagyva)* A tesztidő célja (a teljes egységteszt közel a T8 előtti kb. 100 s-hoz) nem teljesült: a gyorsítótárral 194 s; ebből a `DynamicMinimumTests` 69 s (az őrteszt 172 állapot × 5 betű a valódi úton), a többi 125 s a korábbi 100 s helyett (a tesztek közvetlenül épített ablakai és tesztenként az első betű mérése). A `patch_audit` 60 s-os korlátja alatt minden teszt. A gazda a 194 s-ot elfogadta (2026-12-07).
15. *(T10; a gazda, 2026-12-07)* A munkaleírás T10-szövege a letiltott állapotot is a tokenekből rajzolná. A letiltott jelölőnégyzet a Fusion saját, halványított rajzával marad; a 3:1-es kontraszt a letiltott állapotra nem vonatkozik. Felhasználói változás nincs (a letiltott állapot a korábbival azonos), ezért a `CHANGELOG.md`-be nem kerül.

A 2. és a 3. pont a `CHANGELOG.md`-be nem kerül (a gazda döntése, 2026-12-06): a CLAUDE.md „eltérés a CHANGELOG-ba is” szabálya csak a felhasználót érintő eltérésekre vonatkozik; a belső dokumentációs eltérés csak ebbe a fájlba kerül.

### Fizikai és kézi tesztek (a gazda végzi, eldobható adathordozón; csak az ő visszajelzése alapján pipálva)

- [x] **R0** *(opcionális, T13)*. KDE Plasma/Wayland: a mentett méret és a maximalizált állapot visszaállítása; a KDE-panel magassága, az induló ablak alja a panel fölött látszik. *(a gazda visszajelzése, 2026-12-09: a panel és az induló ablak; a mentett méret és a maximalizálás a `191a2aa` után; az X11-lépés nem alkalmazható)*
- [ ] **R1** (T14). A telepített build a fő gépen: induló méret két oszlopban, görgetősáv nélkül; 1280×800 és 1366×768 (100%); méret- és maximalizálás-visszaállítás; felbontásváltás; világos/sötét; a jelölőnégyzet KDE-n változatlan; a 127 utáni tördelt állapotsor; a napló legalább 4 sor; a megerősítő ablakok új szövegei.
- [ ] **R2** (T14). Az egyetlen teljes DE-mátrix (KDE Plasma, GNOME, XFCE, Cinnamon, MATE, LXQt × világos/sötét × X11/Wayland, ahol elérhető), LXQt és Cinnamon alatt 15 px-es betűvel; 125%-on a görgetősáv elfogadott.
- [x] **R3** (T14). GUI-oldali forrás/cél ütközés: tiltás a jelszókérés előtt, írás nélkül. *(a gazda visszajelzése, 2026-12-09; lent, „T14 – a Debian-sor második mérése és a KDE-sor”)*
- [ ] **R4** (T26). Telepítés, frissítés a v0.6.5-ről, eltávolítás, újratelepítés; K-T17a (a) esetén két programpéldányból indított írás; a licencfájlok; a beállításfájl megmarad; a telepített worker tényleges indulása (az egyetlen KDE-s indítás és jelszókérés a fagyasztás után).
- [ ] **R5** (T26). Linux RAW írás visszaolvasással, indítás UEFI-ből.
- [ ] **R6** (T26). Windows UEFI írás, `sfdisk -d` (GPT, `first-lba: 2048`, `BMK_EFI`, `GUID:63`), indítás Secure Boot-os gépen a Setup lemezválasztójáig.
- [ ] **R7** (T26). Windows Legacy írás ugyanarra a pendrive-ra (`wipefs`: csak `dos`; `sfdisk -d`: `label: dos`, `start=2048`, `type=7`, `bootable`), Legacy indítás a lemezválasztóig.
- [ ] **R8** (T26). Forrás/cél ütközés két pendrive-val: a worker megáll, az ISO ép.

Tervezett tételek (tervezett, a T13/T14-ben; csak a gazda visszajelzése alapján pipálva):
- [x] NTFS-re formázott pendrive, rajta az ISO, és ugyanez a pendrive a cél: a GUI tiltja az írást (T11, `fuseblk` valódi csatoláson). *(a gazda visszajelzése, 2026-12-09; lent, „T14 – a Debian-sor második mérése és a KDE-sor”)*
- [x] Futás közbeni rendszerbetű-váltás KDE alatt: a felület és a napló minimuma követi (`bf4d521`, T7(a)). *(a gazda visszajelzése, 2026-12-09; lent, „T14 – a Debian-sor második mérése és a KDE-sor”)*
- [x] 125% feletti méretezésen a görgetéses tartalék megjelenése (T7(b)). *(a gazda visszajelzése, 2026-12-09; lent, „T14 – a Debian-sor második mérése és a KDE-sor”)*
- [x] R0: a KDE-panel magassága és az induló ablak alja (E1, 100 px). *(a gazda visszajelzése, 2026-12-09; lent, „T14 – a Debian-sor második mérése és a KDE-sor”)*

### Kiadási kapu (0.7.0)

- [ ] A kapuk lezárva (K-A3, K-H23, K-T5, K-T7 ha előfordult, K-T14, K-T15, K-T16, K-T17a, K-B2 ha alkalmazható), a döntések ebben a fájlban.
- [ ] Minden elvégzett szakasz szakaszkapuja (G1–G12) zöld, az értékek ebben a fájlban.
- [ ] A hat golden fájl bájtra azonos a v0.6.5-tel; a writer-viselkedés változatlan (A1–A6).
- [ ] Az induló méret a mért legrosszabb esetből jön, és a 1270×668-as keretbe fér; a mérés ebben a fájlban.
- [ ] A GUI a fagyasztás óta változatlan (G12); az R0 (ha volt), az R1–R3 és az egyetlen DE-mátrix a gazdától rögzítve.
- [ ] Egyetlen teljes telepítési manifest és függőségleltár; a tulajdon, a jogosultság és a polkit policy automatizáltan ellenőrzött; a csomagtartalom explicit, fájlszintű allowlistből.
- [ ] Frissítés és eltávolítás tesztelt, a megszakadt telepítés utáni helyreállítással együtt; a felhasználó beállításai nem törlődnek.
- [ ] Licenc-leltár, egyezik a `THIRD_PARTY_NOTICES.md`-vel és a `fetch_uefi_ntfs.py` rögzített értékeivel; a licencfájlok a `/usr/share/licenses/bootmediakit/` alá települnek.
- [ ] A folyamatközi írás kizárása a K-T17a döntése szerint.
- [ ] Worker-bontás esetén (O2): az önellenőrzés negatív tesztjei zöldek, a G11 mindhárom writerre zöld, az INVARIANTS B2 a gazda jóváhagyott szövegével.
- [ ] Az R4–R8 a gazdától rögzítve; a CI zöld, a root-integrációs készlet kihagyás nélkül zöld, a telepített példány a repóval egyezik.
- [ ] Minden dokumentum EN/HU párja egyezik; a LESSONS-javaslatok a gazda döntése szerint.

### Későbbre halasztva

- A 0.4.0-ból nyitva maradt halasztott tételek: [history/0.4.0.md](history/0.4.0.md), „Későbbre halasztva”.
- A 0.6.0 halasztott tételei ([history/0.6.0.md](history/0.6.0.md)): a GUI-oldali forrás/cél ütközésfelismerés és a rendszerkönyvtárak módja a 0.7.0-ban (T11, T17); a worker létezés-ellenőrzése és az `LC_ALL=C` a worker parancsainál a 0.8.0-ba; a 95%-os várakozás mondata a felhasználói útmutatóba (0.9.3).
- A 0.6.5 halasztott tételei ([history/0.6.5.md](history/0.6.5.md), „Későbbre halasztva”): a B5 és a bezáráskori lsblk-figyelmeztetés a T12-ben (javítva: `3ced691`, `f815db6`); az állapotsor, a 15 px-es minimum és a jelölőnégyzet a T6–T10-ben. Halasztva maradnak: a B2 (az `operation_finished` nem idempotens), a B3 (késői `FailedToStart` felülírja az állapotsort), a B4 (ablaktörlés futó workerrel), a művelet-`QProcess`-ek törlése, a megölt lsblk `RuntimeError`-ja ablaktörléskor, a `run_lsblk()` sorsa.
- A tesztek ablaktakarítása (a gazda, 2026-12-06, a `patch_audit` memóriavizsgálatából): hét teszthely az ablakot csak `deleteLater`-rel takarítja, `close()` és a halasztott törlés feldolgozása nélkül; közös takarító segéd. Nem sürgős; a C szakaszban vagy a T27 körül, a gazda jóváhagyásával.
- A tesztek ideiglenes mappái (a gazda, 2026-12-06): az egységtesztek `tempfile.mkdtemp`-pel takarítás nélkül hoznak létre mappákat (`bmk-diag-test-*`, `bmk-test-*`, `bmk-test-config-*`; 27 hívás, egyikhez sincs takarítás); egy munkamenet után kb. 15 700 maradt a `/tmp`-ben, ami tmpfs-en memória. A `tests/test_source_target.py` egy része a `/dev/shm`-be ír: ott egy futás után kb. 1800 `bmk-test*` bejegyzés marad. Közös takarítás a tesztek ablaktakarításával együtt, a gazda jóváhagyásával.
- A tesztek nyitva maradó ablakai (a gazda, 2026-12-07, a T8-ból): a teszt végéig nyitva maradó ablakok betűváltáskor a minimumot újramérik (a tesztek gyorsítótára ezt tompítja); a tesztek ablaktakarítása (fent) ezt is csökkentené. Mellette a C javaslat (a `patch_audit` tesztenkénti korlátjának emelése) nem választott, halasztott lehetőség.
- A lenyíló listák kettős kerete világos témában, Fusion alatt (a gazda, 2026-12-08, J1): saját, a téma színeiből rajzolt nyíl a lenyíló listán, csak Fusion alatt (a T10 jelölőnégyzet-stílusának mintájára), a stíluslap kerete mellett kettős vonal nélkül; egy későbbi GUI-körben, a pillanatképek változásával.
- További nyitott tételek: a worker SIGINT-kezelése és eseménysorrendje, a cancel-olvasó szál, a pkexec leállítása hitelesítés közben, az ISO-vizsgálat háttérszálon, a `smb://` hely a fájlválasztóban, a 4096 bájtos logikai szektor mérése, a `qt.svg.draw` figyelmeztetés.
