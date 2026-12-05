# Fejlesztési állapot (belső)

Ez a fájl a fejlesztés belső állapotkövetője: az aktuális verzió feladatai, a jóváhagyott eltérések a munkaleírástól, a halasztott tételek és a fizikai tesztek. A nyilvános áttekintés: [ROADMAP.hu.md](../ROADMAP.hu.md); a lezárt kiadások szakaszai: [history/](history/).

A feladat akkor tekinthető késznek, ha az automatizált ellenőrzések és a hozzájuk tartozó valós eszközös tesztek eredménye is rögzítve van.

## 0.6.5 — Stabil kiadás (2026-12-05): belső architektúra-rendezés (karbantarthatósági kör)

A kötelező szabályok: [docs/INVARIANTS.md](INVARIANTS.md), a korábbi hibák: [docs/LESSONS.md](LESSONS.md), a kiadás előtti fizikai ellenőrzőlista: [docs/REGRESSION_CHECKLIST.md](REGRESSION_CHECKLIST.md).

**Cél:** az `app.py` (3011 sor) és a `worker.py` (2213 sor) felelősségi körök szerinti szétbontása úgy, hogy a program viselkedése, a writerek parancsai és a worker–GUI protokoll bájtra ugyanaz marad. Új funkció nincs. A siker mércéje nem a modulok száma vagy a sorok csökkenése, hanem: tisztább felelősségi határok, legalább olyan erős tesztek, ugyanúgy működő telepített program, és bizonyíthatóan változatlan writer-viselkedés. *(A gazda D5-döntése, 2026-12-05: a 0.6.5 a GUI-bontással (T2–T5) és a B1 javításával (T4-fix) zárul; a `worker.py` bontása a 0.7.0-ba került, lent, „Döntési kapuk”.)* A 0.6.5 munkaszám (a 0.6.1–0.6.4 szándékosan kimarad; a 0.6.0 utáni valódi javítás 0.6.1 lehet).

**Nem cél (viselkedésváltozás lenne):** az ISO-ellenőrzés háttérszálra tétele; a forrás/cél ütközés jelszókérés előtti GUI-ellenőrzése (0.7.0 T4); a `smb://` hely a fájlválasztóban; a 4096 bájtos logikai szektorú meghajtó mérése; telepítési manifest, disztribúciófüggetlen telepítés, nyelvi katalógus; bármilyen writer-algoritmus, parancs, paraméter, sorrend, megszakítási határ vagy üzenetszöveg módosítása (ha ilyen kell, az külön hibajavítás, saját A6-kapuval); a worker `-S` kapcsolója (külön B2-döntés, a 0.7.0 jelöltje).

**Ág:** `dev/0.6.5`, a `main`-ből (`e6b0460` = `v0.6.0`), 2026-12-01. Az első commit a lezárt 0.6.0 szakasz áthelyezése a [docs/history/0.6.0.md](history/0.6.0.md)-be.

### Állapot

**A. szakasz – alapozás**

- [x] T0. Ág és dokumentációs alapozás (csak dokumentum) *(2026-12-01: `be02cd0`, `13e43c3`, `12aa797`, `7fdcb63`; CI `46682562369` zöld)*
- [x] T1. Kiinduló mérés, tesztfelület-leltár, eszközök *(lezárva 2026-12-01: mérés és leltár `e1c7db0`, a gazda döntései `c6e614f`, az eszközök és a v0.6.0 alapértékei lent, „Mérőszámok”; az eszközök és az alapvonal-fájlok a munkaterületen vannak, a repóban kód nem változott)*

**B. szakasz – GUI**

- [x] T2. Állapotfüggetlen részek kiemelése az `app.py`-ból *(2026-12-02: `a0f00fe`, `44dbad6`, `8411cc1`, `9eefcd4`, `a9930a2`; a kapuk lent, „T2 – kapuk commitonként”)*
- [x] T3. A `MainWindow` felépítésének szétszedése és a meghajtókezelő vezérlő *(2026-12-03: `6ca258d`, `72fdeb8`, `147d659`; a kapuk és a mérés lent, „T3 – kapuk commitonként”; CI `47146259171` zöld; a gazda root-köre a `c02965c`-n 15/15 OK, 13.673 s)*
- [x] T4. A műveletvezérlő (worker-folyamat, megszakítás, ablakbezárás) *(2026-12-04: `97d9b20`, `8f8d9bf`, `d6573b8`; a kapuk és a mérés lent, „T4 – kapuk commitonként”; CI `47377178863` zöld; a gazda root-köre a `450a4a4`-en 15/15 OK, 15.257 s)*
- [x] T4-fix. A B1 javítása: művelet közben a Start gomb újra aktív lehet (egy úton lévő lsblk-válasz), és egy második privilegizált worker indulhat ugyanarra a célra *(2026-12-04: `f7fe02a`; a kapuk és a mérés lent, „T4-fix – kapuk”; CI `47389889501` zöld; a gazda root-köre az `5479309`-en 15/15 OK, 14.659 s. Új tétel, a gazda döntése 2026-12-03; magas prioritású adatbiztonsági hiba, a v0.6.0-ban is megvan; a T4 után, a T5 előtt; saját terv a gazda jóváhagyására, a szerződés-teszt a javítás előtt piros, utána zöld; a worker, a writerek és a golden fájlok nem érhetők; ez a 0.6.5 egyetlen szándékos viselkedésváltozása)*
- [x] T5. GUI-szakaszkapu: automatizált, pillanatkép, fizikai (R1–R4), DE-mátrix, kiadási pont döntése *(az automatikus rész 2026-12-04, lent: „T5 – a B-szakasz automatikus kapuja”; a fizikai rész 2026-12-05, a gazdától: R1–R4 teljesül, lent: „T5 – a fizikai rész (R1–R4)”; három meglévő hiba, egyik sem regresszió, „Későbbre halasztva”)*

**C. szakasz – worker** *(a 0.7.0-ba áthelyezve: a gazda D5-döntése, 2026-12-05; a 0.6.5-ben nem készül)*

- T6. Worker-kapu: bootstrap-prototípus és döntés (D4) — *a 0.7.0-ba áthelyezve (D5)*
- T7. Protokoll, állapot, konstansok, biztonsági réteg, önellenőrzés — *a 0.7.0-ba áthelyezve (D5)*
- T8. Elrendezésszámítás, ISO-vizsgálat, másolás, segédek — *a 0.7.0-ba áthelyezve (D5)*
- T9. A három writer (egy commit írónként) — *a 0.7.0-ba áthelyezve (D5)*
- T10. Integráció és teljes regresszió — *a 0.7.0-ba áthelyezve (D5)*

**D. szakasz – lezárás**

- [x] T11. Dokumentáció, INVARIANTS B2, CONTRIBUTING/TESTING EN/HU, CHANGELOG *(a D5 után: az INVARIANTS B2 kiegészítése a worker-bontással együtt a 0.7.0-ba került. 2026-12-05: CONTRIBUTING EN/HU „Code layout” (`625e367`), ROADMAP EN/HU (`1f69ca5`), CHANGELOG D3-sor (`9f42022`); a TESTING EN/HU már leírta az új tesztfájlokat; INVARIANTS B9 és öt LESSONS-tétel a gazda jóváhagyásával (`14b475c`); CI `47531261220` zöld; a gazda root-köre a `14b475c`-n 15/15 OK, kihagyás nélkül)*
- [x] T12. Kiadási commit *(a gazda „mehet a kiadás” jóváhagyása után, 2026-12-05; a REGRESSION_CHECKLIST szűkítése a gazda döntése szerint: 1. az R3 lefedi, 2–4. kihagyva, mert a writerek, a worker, a wrapper, a policy és a golden fájlok bájtra azonosak a v0.6.0-val, 5. egységteszt fedi (`test_layout`, `test_app`), 6. az R4; a jegyzőkönyv a `docs/TESTING.md`/`docs/TESTING.hu.md`-ben)*

A T3, a T4 és a T6 előtt a Claude Code a tervet kód nélkül bemutatja, és megvárja a gazda jóváhagyását. Ha egy új karakterizációs teszt a v0.6.0 kódján elbukik, az meglévő hibát jelent: megállás és jelentés, nem javítás a refaktor közben.

### Döntési kapuk (a gazda döntése, 2026-12-01)

- **D1 – szerkezet és nevek: elfogadva.** Két csomag az alkalmazáskönyvtár mellett: `bmk_gui/` és `bmk_worker/`. Az `app.py`, a `worker.py`, a `version.py` és a segédmodulok (`iso_utils.py`, `theme.py`, `ui_helpers.py`, `diagnostics.py`) a helyükön maradnak, a meglévő belépési pontok nem változnak. A célstruktúra nem végleges: a fájlok a tényleges függőségek alapján jönnek létre, és csak ott vágunk, ahol a csatolás ténylegesen csökken.
- **D2 – hívási és patch-szabály: elfogadva**, a függőségi mátrixszal, a körmentességgel és a dinamikus betöltés tilalmával. A worker-csomagban a modulok közötti hívás minősített (`protocol.emit(...)`, `device_safety.validate_target(...)`); `from modul import név` tilos. A `TARGET_MODIFIED` és az `OUTPUT_BROKEN` egyetlen modulban (`protocol`) él, máshol nincs `global` rájuk. A tesztek a definíció helyét patch-elik. **Re-export nincs** (sem a GUI-, sem a worker-oldalon; a 2026-11-29-i vázlat „re-export csak átmeneti” szabályát ez szigorítja). A `MainWindow`-n vékony, továbbadó metódusként marad a `confirm`, az `available_area`, a `resize_by_program` és az `on_wayland` (a T1 leltár bővítheti). *(Bővítve 2026-12-01, a gazda T1-döntése: a listára felkerül a `refresh_devices` és a `_send_cancel_request` is, amelyeket a tesztek `MainWindow`-példányon cserélnek; hogy vékony metódusként maradnak-e, vagy a tesztjük költözik, a T3/T4 terve dönti el.)* Az engedélyezett függőségi mátrix a T1-ben, a mért hívásgráfból készül, a gazda jóváhagyásával; a `tests/test_module_boundaries.py` (új teszt) őrzi a mátrixot, a körmentességet, a csak-modul-importot, a `global`-szabályt, a fájllisták egyezését, és azt, hogy a worker-csomagban nincs dinamikus import, `exec`/`eval` és futás közbeni `sys.path`-módosítás. A `bmk_gui` nem importálja vissza az `app.py`-t, és nem importál worker-belsőt; a GUI és a worker között a JSON-protokoll (C2) az egyetlen kapcsolat.
- **D3 – `refactor:` előtag és CHANGELOG: elfogadva.** A CHANGELOG a kiadáskor egyetlen, felhasználói szintű összefoglaló sort kap angolul; feladatonkénti bejegyzés nincs, a részletes történet ebben a fájlban és a commitokban van. A `refactor:` előtag a munkaterületi útmutató módosításával, a gazda jóváhagyása után használható.
- **D4 – a worker-bontás stratégiája: feltételes.** A jóváhagyás a T6 prototípusra szól, nem az O2 előzetes kiválasztására. Lehetőségek: O1 (egyfájlos worker marad), O2 (root tulajdonú csomag, bootstrappel: az önellenőrzés minden saját kódbetöltés előtt; a modulok kizárólag a rögzített `/usr/lib/bootmediakit` útvonalról, környezettől függetlenül; explicit engedélylista a csomagfára; a wrapper `-I` kapcsolója marad; fail-closed `worker.self_check_failed`; negatív teszt minden hibaágra; `_bootstrap_emit` csak a három korai eseményhez, bájt-egyenértékűségi teszttel; `sys.dont_write_bytecode`; nincs dinamikus betöltés a betöltő függvényen kívül; az INVARIANTS B2 kiegészítése a gazda jóváhagyott szövegével), O3 (összeépített egyfájlos worker, csak ha az O2 megbukik, mérés után). A döntés a T6 prototípus mérései és a bootstrap összbonyolultsága alapján a gazdáé; aránytalan bonyolultság esetén az O1 a jó döntés.
- **D5 – kiadási pontok és verziószám: elfogadva.** A verziószámot csak a kiadási commit emeli; kiadatlan köztes verziószám nincs. Alapértelmezés: egyetlen 0.6.5 kiadás mindennel, ami a kapukon átment. Ha a worker-szakasz elmarad, vagy a T6 kapun O1 a döntés, a 0.6.5 csak a GUI-bontást tartalmazza, és a worker-bontás külön, a gazda által elnevezett, tervezett kiadásba kerül.
- **D6 – a mozgatás A6-kivétele (csak a writer-szakaszra): elfogadva.** A writer-törzsben csak (R-a) a T1 leltárban névszerint felsorolt hívások modul-minősítése (`név(...)` → `modul.név(...)`) és (R-b) az állapotírás átírása (`global TARGET_MODIFIED` + értékadás → `protocol.TARGET_MODIFIED = …`) engedett. Bizonyíték: a writer AST-je a zárt szabálylista szerinti normalizálás után egyezik a `v0.6.0` változatával; a hat golden fájl változatlan; a writer-ujjlenyomat tesztek és a patch-audit zöld. Minden más változtatás A6-kapu.
- **D5 – a kiadási pont döntése (a gazda, 2026-12-05, a T5 fizikai része után):** a 0.6.5 a GUI-bontással (T2–T5) és a B1 javításával (T4-fix) zárul. A worker-bontás (T6–T10) nem a 0.6.5 része: a 0.7.0-ba kerül, a jogosultsági szerződéssel (0.7.0 T3) és a telepítési manifesttel (0.7.0 T1) együtt tervezve. A D4 ezzel a 0.6.5-ben nem alkalmazható; a T6 prototípusa és a D4 döntése a 0.7.0 tervezésének része. A 0.6.6 vázlatának tételei (az induló ablakméret és mentése, az állapotsor tördelése, a 15 px-es betűvel el nem férő minimum, a jelölőnégyzet kontrasztja) várhatóan szintén a 0.7.0-ba kerülnek; a végleges döntés a 0.7.0 munkaleírásakor.
- **D7 – a DE-tesztmátrix helye: elfogadva.** A teljes DE-mátrix (KDE Plasma, GNOME, XFCE, Cinnamon, MATE, LXQt × világos/sötét × X11/Wayland, ahol elérhető) a GUI-szakasz végén, a T5-ben fut; a telepített build és a worker indulásának ellenőrzése a végleges buildön, a T10 végén. Ez a gazda 2026-11-29-i döntését („a teljes mátrix a 4. szakaszban”) módosítja.

### A munkaleírás kiegészítései (a gazda, 2026-12-01)

- **K1. Root integrációs tesztek és patch-pontok.** *(Bővítve 2026-12-01, a gazda T1-döntése: a K1 AST-őrének hatókörébe a `mount_iso`, a `UEFI_NTFS_IMAGE` és a `test_loop_windows_bios.py` két közvetlen `worker.TARGET_MODIFIED`-értékadása (603. és 656. sor) is beletartozik.)* A `tests/integration` loop-tesztjei rootként importálják a worker-t, és a `worker` névtéren patchelnek (`lsblk_tree`, `emit`, `read_iso_volume_label`, `TARGET_MODIFIED`, `OUTPUT_BROKEN`). A `patch_audit` rootként nem fut, ezért ezeket nem fedi. A T1 tesztfelület-leltára a `tests/integration`-t is tartalmazza; a T7–T9 költöztetésnél ezek a patchek a definíció helyére kerülnek, és egy nem root AST-ellenőrzés (a `test_module_boundaries` része vagy külön teszt) őrzi, hogy az integrációs tesztek patch-céljai a definíció modulján vannak, a `TARGET_MODIFIED`/`OUTPUT_BROKEN` patch a `protocol` modulon.
- **K2. A rögzített útvonal-szabály hatóköre.** A D4/O2 rögzített útvonal-szabálya a privilegizált belépési pontra (`worker.py` `main`, a wrapperen át) vonatkozik; a tesztek közvetlen modulimportja (egység- és root integrációs tesztek, a repóból) nem a belépési ponton át fut, ezért nem esik alá. A `worker.py` modulszintű importja nem tölthet be saját csomagot; a csomag betöltése csak a `main`-ben, az önellenőrzés után történik.
- **K3. G3 és a feltételes `msg_id`.** *(Javítva 2026-12-01, a gazda döntése; korábban: „A 41 literál `msg_id` közül kettő…”.)* 42 különböző literál `msg_id`, ebből kettő egy feltételes kifejezés két ága (`"worker.raw.done_verified" if verify else "worker.raw.done"`); a szkenner az `IfExp` mindkét ágát számolja, ahogy most is.
- **K4. A `diagnostics.py` és az i18n-szkenner.** *(Módosítva 2026-12-01, a gazda T1-döntése; az eredeti szöveg alább: a `diagnostics.py` **nem** kerül a `test_i18n` `GUI_SOURCES` listájába. Indok: a `text_scan` 20 literált talál benne (18 különbözőt); ezek a jelentés szándékosan nyelvfüggetlen angol értékei a hibabejelentéshez, a 0.8.0 fordítása sem fordíthatja le őket; a párbeszédablak szövegei az `app.py`-ban `tr()`-rel vannak, azokat a szkenner látja. A 0.8.0 munkaleírása ezt felülvizsgálja.)* Eredeti: A `diagnostics.py` nem tartalmaz felhasználói szöveget (a párbeszédablak szövegei `tr()`-rel az `app.py`-ban vannak). A T1 ezt méréssel rögzíti; a T2-ben a `diagnostics.py` bekerül a `test_i18n` `GUI_SOURCES` listájába (0 elemmel), hogy egy jövőbeli szöveg ne csússzon át.

*Mérési megjegyzés a K3-hoz (Claude Code, 2026-12-01, `e6b0460`, csak olvasás; a gazda 2026-12-01-jén ezt fogadta el, a K3 és a G3 javítva):* a `tests/test_messages.py` `emit_calls()` függvénye a `worker.py`-ban 46 `emit()`-hívást talál, és 47 bejegyzést ad vissza (a feltételes `msg_id` két ága két bejegyzés). A különböző literál `msg_id`-k száma 42: 40 közvetlen literál és a feltételes kifejezés két ága (`worker.raw.done_verified`, `worker.raw.done`), amelyek máshol nem szerepelnek. A munkaleírás korábbi 41-es értéke ettől eggyel eltért.

### Szakaszkapu (minden szakasz végén, mielőtt a pipa bekerül)

| # | Ellenőrzés | Elvárás |
|---|---|---|
| G1 | Teljes egységteszt | zöld; külön számolva: forrásbeli `def test_`, összegyűjtött, lefuttatott, kihagyott, `setUpClass` hiba; a hivatalos érték a v0.6.0 CI-ja; a T1 tesztleltárhoz képest minden eltűnő vagy átnevezett azonosító indokolt; a kihagyások és a hibák száma nem nő |
| G2 | Golden fájlok | `git diff v0.6.0 -- tests/fixtures/writer_fingerprints` üres, a hat sha256 egyezik; bármelyik változása azonnali megállás és A6 |
| G3 | Worker-üzenetek | 46 `emit()` hívás, 42 különböző literál `msg_id` (40 közvetlen és egy feltételes kifejezés két ága); a halmaz azonos a v0.6.0-val; az AST-szkenner az `emit(...)`, a `protocol.emit(...)` és a `_bootstrap_emit(...)` alakot is ugyanazon üzenetemittáló eseményként számolja; az összeg 46 *(javítva 2026-12-01, a gazda döntése)* |
| G4 | Szkennerek | az i18n-szkenner által talált szövegek és a régi lista elemei pontosan egyeznek; a `LEGACY_LIMIT` nem nő; az új modulok a szkennerek hatókörében vannak (a vágással azonos commitban) |
| G5 | `patch_audit` | *(Módosítva 2026-12-01, a gazda döntése; a munkaleírás „a sentinel sosem futhat” feltétele helyett.)* Minden 1. osztályú cél negatív menete az elvárt módon bukik; eszköz- vagy folyamatőr-sértés nincs, a v0.6.0 alapvonal (d) tételein kívül; az alapvonalhoz képest új tétel a (b) részleges hatókörű, (c) negatív menetben is zöld vagy (d) külső folyamat listában, vagy egy 1. osztályú cél negatív menetének zöldre váltása megállás és indoklás; besorolatlan cél nem maradhat; a 2. osztály eredménye itt jelentve. *2026-12-02-től az _r2 alapvonalhoz mér (lent); az ott ismertként jelölt pozitív piros csak pontosan a megnevezett tesztekkel és okkal fogadható el.* |
| G6 | `gui_snapshot` | a GUI-szakaszban képpontra azonos a v0.6.0-val (ugyanazon gép, Qt, betűtípus; csak helyi kapu) |
| G7 | CI és root-futás | `Python and shell checks` zöld; a gazda root-futtatása (`BMK_INTEGRATION_REQUIRED=1`, `BMK_QEMU=1`) kihagyás nélkül zöld |
| G8 | Telepítés | `test_install` és `test_install_root` zöld; a telepített fájlok egyeznek a repóval |
| G9 | Őrök | nincs verziószám a `version.py`-n kívül; a kétnyelvű párok (`BilingualDocumentTests`) zöldek; nincs `from modul import név` a worker-csomagban |
| G10 | Dokumentálás | ez a fájl frissítve (mi, miért, mérés); a LESSONS-javaslatok listája |
| G11 | Writer-bizonyíték (csak T9) | az AST-egyenértékűség zöld az adott writerre (D6) |

Minden kapuban a bizonyító erő címkézett (INVARIANTS D6): egység/mock, loop-integráció, QEMU/OVMF/SeaBIOS, fizikai USB és Windows Setup nem helyettesítik egymást.

A hat golden fájl sha256-ja (v0.6.0, `tests/fixtures/writer_fingerprints/*.jsonl`):

```
afd94c0cc8c932052cea819562da8987b5d4dd96c2e4ee3a644265949932da87  raw_no_verify.jsonl
0999c011192f55e043ce0434b78c1a7fd585c685cc84abdfa3850f94f0e38b72  raw_verify.jsonl
ddf808e8276e2d83ef46804fa58b9d9dd035138e9977d68f286e5a15470b267e  windows_bios_no_verify.jsonl
899e4daf142e0488c9a0cabdd49d154576ab6ce9e2453320d53c5ab427e46e2c  windows_bios_verify.jsonl
ab299ed7a5b24a11c0eab18df8ab9bac33dfc36bd9446c25d48ed408edf9cbc0  windows_uefi_no_verify.jsonl
96767c4cbaff708e0374f47ac466b91f24d0847c5d02abcf7652b18d04565ded  windows_uefi_verify.jsonl
```

### A T1 döntései (a gazda, 2026-12-01)

- **A `patch_audit` besorolása elfogadva** (108 cél; 1. osztály: külső folyamat vagy privilegizált indítás, eszköz- és csatolásművelet, eszközt vagy azonosságot érintő `os.*`, biztonsági ellenőrzés megkerülése, modális ablak, writer és belépési pont, protokollállapot; minden más 2. osztály), egy változtatással: a `subprocess.run` (az `iso_utils` 7z-listázása) 1. osztály, mert közvetlenül külső folyamatot indít. A többi határeset 2. osztály marad (`emit`, `tempfile.mkdtemp`, `copy_file_range`/`sendfile`, `shutil.which`; a `read_iso_volume_label`, a `scan_windows_iso` és a `verify_*_layout` külső hatását a `command` és a `subprocess.run` sentinele fedi).
- **A worker függőségi mátrixa elfogadva** (körmentes; `protocol` és `constants` csak stdlib; `device_safety` → `protocol`, `constants`; `source_storage` → + `device_safety`; `layout`, `uefi_ntfs` → `protocol`, `constants`; `grub` → + `device_safety`, `layout`; `disk_ops` → `protocol`, `source_storage`; `iso_copy` → `protocol`, `constants`, `layout`, `disk_ops`; a writerek az előző rétegekre; a `worker.py` a `protocol`-ra és a három writerre), két áthelyezéssel a v0.6.0 sorrendjéhez képest: a `normalize_iso_volume_label` a `layout`-ba, a `sha256_file` az `uefi_ntfs`-be. A modulok összevonhatósága a T7/T8 tervében dől el; a mátrix akkor összevont sorokkal frissül.
- **A D6 zárt szabálylistája elfogadva:** R-a (minősített hívás, writerenként név szerint felsorolva: `write_raw` 8, `write_windows_bios` 26, `write_windows_uefi` 27 név); R-b (a writerekben `global TARGET_MODIFIED` + `TARGET_MODIFIED = True` → `protocol.TARGET_MODIFIED = True`); R-c (kizárólag `write_raw`: `CHUNK` és `write_windows_uefi`: `UEFI_NTFS_IMAGE` → `constants.NÉV`; a `WINDOWS_BIOS_PROGRAMS` a Legacy-writer moduljában marad, átírás nélkül); R-b2 (csak olvasás: `TARGET_MODIFIED` → `protocol.TARGET_MODIFIED`, kizárólag a `cleanup_windows_write`-ban). A `main`-re az AST-egyenértékűség nem alkalmazandó (O2 esetén a bootstrappel együtt változik; a `main`-tesztek és a fingerprint-harness védik). A szabálylistát a munkaterületi `ast_equiv` egy külön, a gazda által jóváhagyott fájlból olvassa.
- **K1 bővítve és K4 módosítva** (fent, a kiegészítéseknél); a **D2/d listája** a `refresh_devices`-szel és a `_send_cancel_request`-tel bővül (fent, D2).
- **A `patch_audit` pozitív menete és a G5 (a gazda döntése, 2026-12-01, a v0.6.0 próbafutása után; *módosítja a munkaleírás „a sentinel sosem futhat” feltételét*):** a próbafutásban 16 cél pozitív menete piros lett, mert a tesztek a valódi függvényt a patch hatókörén kívül jogosan használják (a `FakeSystem`-harness ideiglenes fájljai, a közös `os.*` hívások). A döntés: a közös `os.*` célokon a lánc szerinti sentinel csak eszközszerű útvonalon tüzel (`/dev`, `/sys`, `/proc`, `/run`, `/usr/lib/bootmediakit`), egyébként delegál; a folyamatőr marad (folyamatindítás és `/dev/*` megnyitása tilos, ha a láncban termelési kód van); a termelési célok hatókörön kívüli használata „részleges hatókörű patch” címkét kap, nem bukás. A v0.6.0-n mért eredmény az alapvonal (lent); a G5 ehhez mér (fent, „Szakaszkapu”). *Végrehajtási pontosítás:* a teszt saját kém-patch-e (`wraps=`/`side_effect`, amely a mockon át az eredetit hívja) „spy” címkét kap; a patch hatókörén belül a termelési kódból közvetlenül elért sentinel „megkerült patch” (rossz modulba kötött cél), ez bukás; a `/dev/null` az eszközszerű útvonalak alól kivétel (a fingerprint-harness hamis célja).
- **A 7z-t patch nélkül indító 4 GUI-teszt** most nem változik; ismert tétel az alapvonalban. A javításuk a T2 tervének kérdése (külön `test:` commit a T2 elején, az ISO-segédek mozgatása előtt), a gazda dönt.

### Mérőszámok

*T1 első fele (2026-12-01, Claude Code): csak mérés és leltár, a repó kódja nem változott. A mérés tárgya a `v0.6.0` (`e6b0460`). A tesztazonosítónkénti és patch-hívásonkénti teljes lista és a mérőszkriptek a munkaterületen vannak (a repón kívül); ide az összesítés és a célonkénti leltár kerül. Bizonyító erő: forráselemzés (AST) és egység/offscreen futás; a root integrációs kör értéke a CI-ból.*

**Kiinduló tesztszámok (G1).** A hivatalos érték a v0.6.0 `main` CI-futása; a fejlesztői gép külön oszlopban, a `v0.6.0` helyi git-klónján.

| Mérőszám | v0.6.0 `main` CI `46436550920` (ubuntu-26.04, CPython 3.12.16, PySide6 6.12.0) | Fejlesztői gép (Python 3.14.10, PySide6 6.12.0, Qt 6.12.1) |
|---|---|---|
| Forrásbeli `def test_`, egység / integráció | 530 / 15 | 530 / 15 |
| Összegyűjtött, egység | 534 | 534 |
| Összegyűjtött, integráció | 15 | 15 (csak betöltve) |
| Lefutott / sikeres, egység | 534 / 534 | 534 / 534 |
| Kihagyott / hibás / `setUpClass`-hiba, egység | 0 / 0 / 0 | 0 / 0 / 0 |
| Lefutott / sikeres, integráció (root) | 15 / 15 | nem futott (root kell) |
| Kihagyott / hibás / `setUpClass`-hiba, integráció | 0 / 0 / 0 | – |

Az egységkör 534 összegyűjtött tesztje: 530 forrásbeli `def test_` és 4 örökölt teszt (`test_target_state.TargetGoneTests`: `test_closing_events_are_trusted`, `test_death_during_raw_wipefs_is_not_reported_as_untouched`, `test_success`, `test_worker_that_never_started`). A munkaleírás 545-ös értéke a két kör forrásbeli összege (530 + 15). A CI és a fejlesztői gép tesztazonosítói egyeznek (534 + 15). *Mérési megjegyzés:* `git archive`-exportból futtatva 2 teszt kihagyódik (`test_installer_is_stored_as_executable`, `test_uninstaller_is_stored_as_executable`: „nem git munkapéldány”), ezért a fejlesztői gépen git-klón a mérés alapja.

**G2.** A hat golden fájl sha256-ja a `v0.6.0`-n egyezik a fenti listával; `git diff v0.6.0 -- tests/fixtures/writer_fingerprints` a `dev/0.6.5`-ön üres.

**G3.** 46 `emit()`-hívás a `worker.py`-ban; a `tests/test_messages.py` szkennere 47 bejegyzést ad (a feltételes `msg_id` két ága kettő); 42 különböző literál `msg_id` (40 közvetlen és a `worker.raw.done_verified`/`worker.raw.done` pár).

**G4.** A `text_scan` szerint: `app.py` 225 literál (71 `tr()`-ben, 154 nélküle, ebből 142 különböző szöveg), `theme.py` 5 (mind `tr()`-ben), `ui_helpers.py` 0; `tr()` nem literál argumentummal: 0. A régi lista (`legacy_untranslated_texts.json`) 142 elem, pontosan a `GUI_SOURCES` `tr()` nélküli különböző szövegei; a `LEGACY_LIMIT` 145.

**K4 – a `diagnostics.py` szövegmérése (eltér a munkaleírástól, döntésre vár).** A `text_scan` a `diagnostics.py`-ban 20 literált talál (18 különböző), egyiket sem `tr()`-ben: a jelentés angol értékei (`BootMediaKit diagnostics`, `not found`, `not installed (optional)`, `error: `, `exit `, `no output`, `installed copy not found`, `no (`, `available (module)`, `built in`, `ntfs-3g (fallback)`, `not used`, `not started`, és négy formázó töredék: ` GiB, tran=`, `, rm=`, `, logical_sector=`, `, partitions=`). Magyar felhasználói szöveg nincs benne; a diagnosztikai ablak `app.py`-beli kódjában (`DiagnosticsDialog`) egy literál van, `tr()`-ben. Ha a `diagnostics.py` a T2-ben változatlan szkennerrel bekerülne a `GUI_SOURCES`-be, a `test_new_gui_texts_use_tr` elbukna, és a régi listára sem vehetők fel (142 + 18 > 145, a lista nem bővülhet). A K4 „0 elemmel” feltétele így nem teljesül; a megoldás a gazda döntése. *(Döntés 2026-12-01: a `diagnostics.py` nem kerül a `GUI_SOURCES`-be; lásd a K4-et fent.)*

**Az eszközök (T1 második fele, 2026-12-01).** A munkaterületen, a repón kívül; mind csak olvas (ideiglenes git-klónon vagy a megadott fán dolgozik), eltéréskor nem nulla kóddal lép ki. Saját pozitív és negatív önellenőrző tesztjeik: 30 teszt, mind zöld.

| Eszköz | Méret (sor) | Mit mér | Önellenőrző tesztek |
|---|---|---|---|
| `patch_audit` | 227 + 390 (futtató) | G5 | 11: helyes patch; rossz modulba kötött cél felismerése; közvetett eszközlánc (auditált függvény → `Path.exists()` → `os.stat` egy `/dev` útvonalon) megállítása; `os.stat` ideiglenes fájlon delegálva; külső folyamat megállítva és listázva; hatástalan patch listázva; kém-patch nem sértés; alapvonal-összevetés (új tétel, zöldre váltás, kulcspárosítás áthelyezés után); rootként nem indul; a valódi függvény a pozitív és a negatív menetben nem fut |
| `ast_equiv` | 141 | G11 | 9, a valódi v0.6.0 writereken: önmagával azonos; a független szöveges átírással áthelyezett három writer elfogadva; a `cleanup_windows_write` R-b2-vel elfogadva; szándékosan módosított writer-másolat elutasítva; rossz modulra minősítés, listán kívüli átírás, megtartott `global`, más writer szabálya, hiányzó és kettőzött writer elutasítva |
| `gui_snapshot` | 182 | G6 | 4: két futás képpontra azonos; egy képpont változása, más állapot és hiányzó kép felismerve |
| `baseline_metrics` | 179 | G1–G4 | 6: a v0.6.0 értékei; törölt `emit()`, módosított `msg_id`, módosított golden fájl, új `tr()` nélküli szöveg, eltűnt teszt felismerve; új teszt csak jelzés |

A `patch_audit` a jóváhagyott besorolást futásidejű kulcsokra fordítva használja: a 108 statikus célból 99 kulcs (47 az 1., 52 a 2. osztályban); a v0.6.0 egységkörében 98 fut (a `sys.argv` csak az integrációs körben). Nem auditálható: a `patch.dict(os.environ)` (sentinel nem tehető rá) és a `MainWindow`-példányon végzett két közvetlen értékadás (nem patch). Az integrációs tesztek célját a K1 AST-őre védi (a `patch_audit` rootként nem fut).

**A v0.6.0 alapvonala (`e6b0460`).**

*`patch_audit`, első alapvonal (T1, 2026-12-01) — FELVÁLTVA 2026-12-02 az _r2 alapvonallal (lent); csak a történet kedvéért marad itt, a G5 nem ehhez mér.* (Két teljes futás egymás után azonos eredménnyel; az alapvonalhoz mért második futás: eltérés nincs, kilépési kód 0.)
- **(a) 1. osztályú célok negatív menete:** 47-ből 44 bukik a sentinelen, 2 eléri a sentinelt, a teszt zöld marad (`QMessageBox.exec`, `worker.write_windows_bios`: a sentinel a patch hatókörén belül tüzelt, a teszt mégis zöld maradt; az okát a T1 nem vizsgálta), 1 zöld: `app.DiagnosticsCollector`, szándékosan (a teszt azt ellenőrzi, hogy művelet közben a gyűjtő nem indul el, `assert_not_called`). Pozitív menet: mind a 98 cél zöld, megkerült patch és eszközsértés nincs.
- **(b) Részleges hatókörű célok** (a valódi objektum a teszt patch-én kívül is fut): `QCommonStyle.polish` és `unpolish` (`test_theme.ThemeSwitchMatrixTests.test_every_widget_is_polished_again_also_when_nothing_changed`), `app.DiagnosticsCollector` (`test_app.DiagnosticsWindowTests.test_no_diagnostics_while_an_operation_runs`), `app.usable_work_area` (`test_layout.WaylandScaleChangeTests.test_large_screens_are_unchanged`), `shutil.which` (`test_app.BootModeSelectorTests.test_raw_mode_still_passes_the_raw_worker_mode`), `worker.UEFI_NTFS_IMAGE` (`test_writer_fingerprint.WriterFingerprintTests.test_fingerprint_is_deterministic` és `test_writers_match_their_golden_fingerprints`: a teszt a fejléchez olvassa).
- **(c) A negatív menetben is zöld célok:** `QStyleHints.setColorScheme`, `QStyleHints.unsetColorScheme`, `QStyleFactory.create`, `sys.stderr` (2. osztály) és `app.DiagnosticsCollector` (1. osztály, lásd (a)).
- **(d) Ismert, szándékos külső folyamatok:** a `test_app.BootModeSelectorTests` 4 tesztje (`test_changing_the_iso_re_evaluates_the_uefi_restriction`, `test_raw_mode_still_passes_the_raw_worker_mode`, `test_selector_is_active_only_for_a_recognised_windows_iso`, `test_typed_path_is_inspected_once`) a valódi `7z`-t indítja az `iso_utils`-ból (`_list_iso_members_uncached`); a `test_worker` 2 tesztje (`MbrLayoutTests.test_sfdisk_writes_and_verify_reads_back_generated_mbr_on_sparse_image`, `UefiNtfsLayoutTests.test_sfdisk_writes_and_reads_back_rufus_compatible_helper_attributes`) a valódi `sfdisk`-et futtatja egy ritka képfájlon (`worker.command`).

*`patch_audit`, _r2 alapvonal (a gazda döntése, 2026-12-02; ehhez mér a G5).* A T1 alapvonalában a két „eléri a sentinelt, a teszt zöld marad” címke mérési hiba volt: ha egy teszt `subTest`-je bukik, a `unittest` a tesztre sem `addFailure`/`addError`-t, sem `addSuccess`-t nem hív, csak `addSubTest`-et, és a futtató ezt nem rögzítette. A termelési kód nem nyeli el a sentinelt (a `MainWindow.confirm`-ban nincs `try`, a `worker.main` csak `Exception`-t fog, a sentinel `BaseException`). A futtató javítva (`addSubTest`), két új önellenőrző teszttel (bukó subtest a negatív és a pozitív menetben; mindkettő elbukik a javítás előtti futtatón). Utána a v0.6.0-n két teljes futás (mind a 98 cél, mindkét menet), egymással azonos eredménnyel:
- **(a)** 47 1. osztályú célból 46 bukik a sentinelen, 0 „eléri, zöld”, 1 szándékosan zöld (`app.DiagnosticsCollector`, mint fent). A `QMessageBox.exec` és a `worker.write_windows_bios` „eléri” → „bukik”.
- **A 2. osztályban is változott:** a `QCommonStyle.polish` és `unpolish` negatív menete „eléri” → „bukik” (ugyanaz az ok: subtestben bukó teszt). 54 célnál csak a negatív menetben bukó tesztek száma nőtt (a subtestes tesztek most számítanak).
- **(b)** a T1 hat tétele változatlan, és két új, ismert tétel (2. osztály): `worker.UEFI_NTFS_GIT_BLOB_SHA1` és `worker.UEFI_NTFS_SHA256`, a `test_writer_fingerprint.WriterFingerprintTests` két tesztjével (`test_fingerprint_is_deterministic`, `test_writers_match_their_golden_fingerprints`). Ok: a fingerprint-harness a konstanst a patch hatókörén belül cseréli, a golden fejlécet viszont a hatókörön kívül `json.dumps`-szal írja ki, és az eszköz sentinele (`Poison`) nem szerializálható; ez az eszköz korlátja, nem izolációs hiba (ugyanaz a minta, mint a `worker.UEFI_NTFS_IMAGE` tételé). A pozitív menetük ezért piros; az alapvonal ezt „ismert pozitív piros” tételként jelöli, és az összevetés csak pontosan ezzel a két teszttel és a szerializálási hibaüzenettel fogadja el, minden más eltérés sértés. A sentinel marad (a gazda döntése: egy típus-alosztály a C-szintű olvasásokat, például a `json.dumps`-ot nem kapná el).
- **(c)** változatlan. **(d)** változatlan (6 teszt).
- **A T2 első commitja után (`a0f00fe`):** a `BootModeSelectorTests` 4 tesztje hermetikus (az `iso_utils` két listázó függvényének patch-e a 7z nélküli eredménnyel, az állítások változatlanok), ezért a (d) 6 → 2 tételre szűkült (a két `sfdisk`-es `test_worker`-teszt marad), és a `shutil.which` kiesett a (b)-ből. Az alapvonal-összevetés ezt nem jelzi eltérésnek (tétel csak kieshet).

*`ast_equiv`:* a v0.6.0 `worker.py` 74 felső szintű függvénye azonos; a kötelező writerek rendben.

*`gui_snapshot`:* 18 kép (880×550, 1024×640, 1366×708 × világos, sötét × alap, eltűnt meghajtó, foglalt; Noto Sans 10 pt, offscreen, a fejlesztői gépen); két egymást követő v0.6.0-futás képpontra azonos, és a `dev/0.6.5` mostani fája is azonos vele.

*`baseline_metrics`:* G1 530 + 15 forrásbeli `def test_`, 534 + 15 összegyűjtött azonosító; G2 a hat golden sha256 (fent); G3 46 `emit()`-hívás, 42 különböző literál `msg_id`; G4 230 szkennelt szöveg az `app.py`, `theme.py`, `ui_helpers.py` fájlban (76 `tr()`-ben), 142 különböző `tr()` nélküli, a régi lista 142 elem, `LEGACY_LIMIT` 145. A `dev/0.6.5` mostani fája: eltérés nincs.

**T2 – kapuk commitonként (2026-12-02, Claude Code, a fejlesztői gépen).** Minden commit előtt: a teljes ellenőrzőkör, `baseline_metrics` a v0.6.0 alapértékéhez, `gui_snapshot` a v0.6.0 képeihez, és a `patch_audit` a munkafa pillanatképén az _r2 alapvonalhoz (az áthelyezett célokra kulcspárosítással: `app.read_diskseq`, `app.device_by_id` → `bmk_gui.devices.*`, `app.DiagnosticsCollector` → `bmk_gui.dialogs.DiagnosticsCollector`, azonos osztállyal).

| Commit | G1 egység (forrás / gyűjtött, + integráció) | G2 | G3 | G4 | G5 | G6 | Egységkör |
|---|---|---|---|---|---|---|---|
| `a0f00fe` test: hermetikus BootModeSelector | 530 / 534, + 15 | 6 sha256 egyezik | 46 / 42 | 230 (76 `tr`), 142 nélküle, lista 142 / 145 | 47/47, eltérés nincs | azonos | 534 OK |
| `44dbad6` refactor: `devices.py` | 539 / 543, + 15 (9 új teszt) | egyezik | 46 / 42 | azonos | 47/47, eltérés nincs | azonos | 543 OK |
| `8411cc1` refactor: `widgets.py` | 539 / 543, + 15 | egyezik | 46 / 42 | azonos | 47/47, eltérés nincs | azonos | 543 OK |
| `9eefcd4` refactor: `texts.py` | 539 / 543, + 15 | egyezik | 46 / 42 | azonos | 47/47, eltérés nincs | azonos | 543 OK |
| `a9930a2` refactor: `dialogs.py` | 539 / 543, + 15 | egyezik | 46 / 42 | azonos | 47/47, eltérés nincs | azonos | 543 OK |

Minden G5-futásban: 98 cél, besorolatlan nincs, megkerült patch és eszközsértés nincs; ismert pozitív piros csak a két `UEFI_NTFS`-konstans (fent). A G4 a `bmk_gui` minden fájlját is szkenneli; a szövegek száma és a régi lista nem változott. Az `app.py` 3011 sorról 2372-re csökkent; a `bmk_gui`: `devices.py` 153, `widgets.py` 263, `texts.py` 196, `dialogs.py` 75, `__init__.py` 7 sor. A 9 új teszt: `test_module_boundaries.py` 6, `test_diagnostics.py` 2 (a `GUI_FILES` egyezik a csomaggal; módosult vagy hiányzó csomagfájl jelzése), `test_packaging.py` 1 (bármelyik GUI-telepítősor törlését a H8-ellenőrzés észreveszi). *Eszközjavítás közben:* a `patch_audit` kulcspárosítása a negatív menetben szándékosan zöld célok listájára nem hatott (az első `dialogs`-kapu ezért pirosat adott a `DiagnosticsCollector`-ra); javítva, egy új önellenőrző teszttel (az eszközök önellenőrző tesztjei most 34, mind zöld). A root-integrációs kör és a CI a push után.

**T3 – kapuk commitonként (2026-12-03, Claude Code, a fejlesztői gépen).** A jóváhagyott T3-terv (2026-12-02, a gazda A)–C) kiegészítésével) szerint, három `refactor:` commitban. Minden commit előtt: a teljes ellenőrzőkör, `baseline_metrics` a v0.6.0 alapértékéhez, `gui_snapshot` a v0.6.0 képeihez; a T3a és a T3b előtt a `patch_audit` is (a munkafa pillanatképén, az _r2 alapvonalhoz, a T2 kulcspárosításával: az áthelyezett célok kulcsai az _r2-ben még a v0.6.0 nevei).

| Commit | G1 egység (forrás / gyűjtött, + integráció) | G2 | G3 | G4 | G5 | G6 | Egyéb | Egységkör |
|---|---|---|---|---|---|---|---|---|
| `6ca258d` refactor: `__init__` → `_build_…` (T3a) | 539 / 543, + 15 | 6 sha256 egyezik | 46 / 42 | 230 (76 `tr`), 142 nélküle, lista 142 / 145 | 47/47, eltérés nincs | azonos | `__init__`-egyenértékűség: zöld | 543 OK |
| `72fdeb8` refactor: helyi `devices` → `disks` | 539 / 543, + 15 | egyezik | 46 / 42 | azonos | – (a terv szerint nem kapu) | azonos | modul-AST a névcserével azonos | 543 OK |
| `147d659` refactor: `DeviceController` (T3b) | 555 / 559, + 15 (16 új teszt) | egyezik | 46 / 42 | azonos (a `device_controller.py` a szkennelt fájlok között) | 49/49, eltérés nincs | azonos | `wiring`/`shutdown`/`delete` mérés (lent) | 559 OK |

*Az `__init__`-egyenértékűség (T3a):* egy munkaterületi AST-szkript a hét `_build_…` metódus törzsét (a docstring és a záró `return` nélkül) a hívás helyére visszailleszti, és az így kapott `__init__`-et utasításonként veti össze: a `9277b94`-gyel szövegre is azonos (a kommentekkel együtt), a v0.6.0-val a T2 jóváhagyott minősítéseinek (`widgets.`, `texts.`, `dialogs.`) visszafordításával azonos (403 utasítás). Két negatív kontroll (egy módosított komment, két felcserélt hívás) elbukik. A metódushatárokon csak a négy kártya-layout és a `root_layout` lép át.

*A T3b mérése (a munkaterületi mérőszkript, valódi lsblk nélkül: a `QProcess.start("lsblk", …)` helyett ártalmatlan `sleep 30`, illetve semmi), a v0.6.0-val összevetve:*
- **Jelzés-bekötések:** az öt meghajtós jelzés (`lsblk_process.finished`/`errorOccurred`, `lsblk_timeout_timer.timeout`, `device_combo.currentIndexChanged`/`activated`) fogadószáma a kész ablakon 1/1/1/1/1, mint a v0.6.0-ban; mind az öt a vezérlőé.
- **Létrehozási pont:** a `DeviceController` konstruktora a `_build_device_card` és a `_build_mode_card` között fut; az `__init__` alatt a meghajtóhoz csak a végső `refresh_devices` nyúl, ez most a vékony továbbítón át éri el a vezérlő `refresh`-ét (az egyetlen új tétel a hívássorban). Az ablak gyermeklistájából a `QProcess` és a `QTimer` kikerült (a vezérlő gyermekei), a vezérlő a `QActionGroup` és a `QScrollArea` közé került, ahogy a terv jósolta.
- **Rendes leállítás (`shutdown_window`), kézi és csendes frissítés közben:** a hívássor a v0.6.0-é (`_lsblk_process_error` → `_finish_lsblk_error` → figyelmeztető ablak, illetve naplósor → `_lsblk_finished`), a helyettesítő folyamat utána nem él, a stderr üres.
- **Törlés `shutdown_window` nélkül (a terv C) pontja):** nem tér el a v0.6.0-tól: azonos hívássor, a helyettesítő folyamat nem marad életben, és ugyanaz a `RuntimeError` (a már törölt C++ `QProcess`) kerül a stderr-re, ugyanabban a 12 soros láncban; csak a traceback két fájlútvonala más (a kód az új modulban van).
- A mérőszkript és a `gui_snapshot` a vezérlőn keresi a meghajtó-objektumokat, ha van, különben az ablakon; a v0.6.0-n és a T3b előtti fán (`72fdeb8`) újrafuttatva a korábbi eredményt adják (a `72fdeb8` `__init__`-hívássorában csak a hét `_build_…` új).

*A T3b tesztjei:* a meghajtós tesztek a definíció helyét címzik (`window.device_controller.…`, 47 hely 7 fájlban); a `test_device_summary_…` rögzítései közül a `device_changed`-ből jövők (7 sor és az `import html`) a `bmk_gui/device_controller.py`-t olvassák, a két `__init__`-sor az `app.py`-t, a negatív állítás mindkettőt. Új: `tests/test_device_controller.py` (13 teszt: hamis gazdával a gazdahívások sorrendje, a gazdában dobott kivétel eljut a hívóig, nincs második lsblk, `abort_refresh`, `shutdown`, a leállított lekérdezés késői jelzései; a valódi ablakon jelzésenként egy fogadó, és az a vezérlő slotja) és a `test_module_boundaries` vezérlő-része (3 teszt: nincs `app`/worker-import, a gazdát csak a `DeviceHost` öt metódusán át hívja, az öt jelzés `.connect(` hívása a GUI-kódban pontosan egyszer, a vezérlőben). Mutációs próba (scratch-másolaton): egy további gazda-hozzáférés, egy második bekötés az `app.py`-ban, a késői jelzések őrének törlése, a gazda-kivétel elnyelése, a `waitForFinished` elhagyása és a futó kérés figyelmen kívül hagyása egyaránt bukást ad. A `docs/TESTING.md` és a `.hu.md` leírja őket.

*G5 a T3b-ben:* az új tesztek három új patch-célt hoztak (`QProcess(instance).kill`, `.waitForFinished`, `.state`); a besorolásuk a gazda jóváhagyásával (2026-12-03): `kill` és `waitForFinished` 1. osztály (K1a, mint a `QProcess.start`), `state` 2. osztály (K2, mint a `readAllStandard*`). Mindhárom negatív menete sentinellel bukik; 101 cél, besorolatlan nincs, megkerült patch és eszközsértés nincs; ismert pozitív piros csak a két `UEFI_NTFS`-konstans.

*Méret:* az `app.py` 2372 sorról 2406-ra (T3a: hét metódusfej és docstring), majd 2103-ra (T3b); a `bmk_gui/device_controller.py` 434 sor.

**T4 – kapuk commitonként (2026-12-04, Claude Code, a fejlesztői gépen).** A jóváhagyott T4-terv (2026-12-03, kilenc döntés) szerint. Minden commit előtt: a teljes ellenőrzőkör, `baseline_metrics` a v0.6.0 alapértékéhez, `gui_snapshot` a v0.6.0 képeihez, és a `patch_audit` a munkafa pillanatképén az _r2 alapvonalhoz (a T2 kulcspárosításával, a refaktorban `app.PRIVILEGED_WRAPPER` → `bmk_gui.operation_controller.PRIVILEGED_WRAPPER` párral bővítve) és a jóváhagyott partial-scope bővítéssel (lent, „Jóváhagyott és dokumentált eltérések”).

| Commit | G1 egység (forrás / gyűjtött, + integráció) | G2 | G3 | G4 | G5 | G6 | Egyéb | Egységkör |
|---|---|---|---|---|---|---|---|---|
| `97d9b20` test: karakterizáció | 569 / 573, + 15 (14 új teszt) | 6 sha256 egyezik | 46 / 42 | 230 (76 `tr`), 142 nélküle, lista 142 / 145 | 49/49; a 13 jóváhagyott partial-scope tétel, más eltérés nincs | azonos | a v0.6.0-n bájtra azonos fájllal 14/14 (3 futás) | 573 OK |
| `8f8d9bf` test: `shutil` közvetlen patch-e | 569 / 573, + 15 | egyezik | 46 / 42 | azonos | 49/49; ugyanaz a 13 tétel (a cél-kulcs `shutil.which` maradt) | azonos | a v0.6.0-n és a `97d9b20` állapotán 14/14 (3–3 futás) | 573 OK |
| `d6573b8` refactor: `OperationController` | 584 / 588, + 15 (15 új teszt) | egyezik | 46 / 42 | azonos (az `operation_controller.py` a szkennelt fájlok között) | 49/49, 101 cél, besorolatlan nincs; ugyanaz a 13 tétel | azonos | AST-egyenértékűség, kötések, létrehozási pont, törlés, B1 (lent); a lifecycle-fájl diffje a `8f8d9bf`-hez képest üres | 588 OK |

*A karakterizáció (`tests/test_operation_lifecycle.py`, 14 teszt):* a művelet életét a v0.6.0 viselkedése szerint rögzíti, egy ártalmatlan hamis workerrel (a tesztből indított Python-folyamat), eseményciklus-pörgetéssel, a késői jelzéseket az eseménysoron át, a SIGINT-et valódi jelzésként; minden eseményciklus-kör után ellenőrzi az állapottérkép szerint lehetetlen kombinációkat. A fájl a műveletet, a meghajtókezelést, a szövegeket és a wrapper-konstanst fa-függetlenül éri el, ezért a v0.6.0-n, a refaktor előtt és után ugyanaz a fájl fut. A `patch_audit` rögzítő menetében a 14 teszt 0 folyamatőr- és eszköztalálatot ad.

*Az AST-egyenértékűség (`d6573b8`):* egy munkaterületi szkript a költözött 18 metódust, az indítórészt (`start`, a `start_operation` utasításai a wrapper-vizsgálattól a végéig), a `close_requested`-et (a `closeEvent` futó-művelet ága az `event.ignore()` nélkül), a vezérlő állapotának 20 kezdőérték-utasítását, az ablak megmaradó 68 metódusát és a modulszintet a `97d9b20` megfelelőjével veti össze, a terv zárt átírási listájának visszafordítása után: gazdahívás `self.host.<m>(…)` a hat protokoll-metódusra, a `QMessageBox` szülője `self.host`, az ablakon `self.operation_controller.<a>` és a `diag_*` olvasó property-k, a terminál-időzítő szülője (8. döntés). Zöld; nyolc negatív kontroll (módosított szöveg, felcserélt utasítások, plusz gazdahívás, más kezdőérték, az ablak `__init__`-jének és a `main`-nek a módosítása, nem protokoll-metódus hívása, más wrapper-útvonal) mind piros. Az `app.py` importjai közül kikerült a `json`, `os`, `shutil`, `deque`, `QElapsedTimer`, `QProcess` és `format_elapsed_time`, bekerült a `bmk_gui.operation_controller`.

*A T4 mérése (munkaterületi mérőszkriptek, valódi worker, pkexec és lsblk nélkül; a `97d9b20`-szel összevetve):*
- **Jelzés-bekötések:** a négy `QProcess`-jelzés, az `elapsed_timer.timeout` és a terminál-időzítő `timeout`-ja egy-egy fogadóval, mind a vezérlőé; a Start és a Megszakítás gomb kötése változatlan (1/1). A `QProcess`, az `elapsed_timer` és a terminál-időzítő szülője a vezérlő, a vezérlőé az ablak; a művelet-`QProcess` a vezérlő gyermekeként marad meg (ahogy eddig az ablakén). Az ablak gyermeklistájában a vezérlő a `DeviceController` és a `QScrollArea` között van, ahogy a terv jósolta.
- **Létrehozási pont:** a vezérlő közvetlenül a `_build_footer` után jön létre; a műveleti állapot minden kezdőértékét ugyanabban a sorrendben a vezérlő `__init__`-je írja. Az `__init__` alatt a műveleti állapotból csak két olvasás van: a `_busy` az `update_start_enabled`-ben (az ablakon maradt) és a `process` a záró `refresh_devices`-ben, a vezérlő létrehozása után.
- **Start gomb művelet közben (B1):** a mérés kimenete betűre azonos a refaktor előtti fáéval, a második Start-kattintással is (a hiba változatlanul megvan; a T4-fix javítja).
- **Ablaktörlés futó workerrel (B4), `shutdown_window` nélkül és vele:** a slot-sorrend azonos (`process_error(Crashed)`, majd `operation_finished(9, CrashExit)`), futó gyerek nem marad; a stderr-ben eggyel kevesebb elnyelt `RuntimeError` van (lent, „Jóváhagyott és dokumentált eltérések”).

*A T4 tesztjei:* a műveleti tesztek a definíció helyét címzik (`window.operation_controller.…`, kb. 100 sor 6 fájlban); a két `PRIVILEGED_WRAPPER`-patch és a pkexec-indítás forrásrögzítései (`test_packaging`, `test_desktop_polkit`) a `bmk_gui/operation_controller.py`-ra mutatnak; a `test_app` a `shutil.which`-et közvetlenül patch-eli. Új: `tests/test_operation_controller.py` (12 teszt: hamis gazdával a gazdahívások sorrendje sikeres, megszakított és sikertelen befejezéskor, a bezárás közbeni befejezés párbeszédablak nélkül zár, a gazdában dobott kivétel eljut a hívóig, a második bezárási kérés nem küld második sort, a bezárási kérés csak beleegyezéssel szakít meg, az indítás felépíti a pkexec-folyamatot; a valódi ablakon jelzésenként egy fogadó, a vezérlő metódusa, és a folyamat és az időzítők a vezérlőé) és a `test_module_boundaries` vezérlő-része (3 teszt: nincs `app`/worker-import, a gazdát csak az `OperationHost` hat metódusán át hívja, a `self.host` csak üzenetablak szülője, az öt jelzés `.connect(` hívása a GUI-kódban pontosan egyszer, a vezérlőben, a saját metódusára, a terminál-időzítőé egyszer, az `app.py`-ban). Mutációs próba (scratch-másolaton): egy további gazda-hozzáférés, egy második bekötés az `app.py`-ban (forrás- és futásidejű teszt), a gazda-kivétel elnyelése, a `close_after_cancel` őrének törlése, a `QProcess` szülőjének cseréje és lambda-bekötés egyaránt bukást ad. A `docs/TESTING.md` és a `.hu.md` leírja őket.

*G5 a T4-ben:* új patch-cél nincs; az áthelyezett `PRIVILEGED_WRAPPER` új kulcsa (`bmk_gui.operation_controller.PRIVILEGED_WRAPPER`) a régi besorolását kapta (1. osztály, K1a), a `not_audited` `_send_cancel_request`-bejegyzése a vezérlő példányára áll (a terv szerint).

*Méret:* az `app.py` 2103 sorról 1723-ra; a `bmk_gui/operation_controller.py` 531 sor.

**T4-fix – kapuk (2026-12-04, Claude Code, a fejlesztői gépen).** A gazda által jóváhagyott terv (2026-12-04, hét döntés) szerint, egy `fix:` commit (`f7fe02a`). A hiba a `450a4a4`-en mérve: az indítás kézzel tiltotta a vezérlőket, a `set_busy(True)` nem hívódott (a vége a `set_busy(False)`-t már hívta), ezért a `_busy` hamis maradt, és egy indításkor úton lévő lsblk-válasz a művelet alatt újra engedélyezte a Startot; újabb kattintás és két megerősítés után második `QProcess` indult, miközben az első futott.

*A javítás, két szint az `OperationController.start()`-ban:* (1) a wrapper- és pkexec-ellenőrzés után, a `set_status_state("progress")` és a kézi tiltás között `self.host.set_busy(True)`, ugyanabban a szinkron hívásban, mint a folyamat létrehozása és indítása: a futó meghajtó-lekérdezés leáll, a késői válasza nem dolgozódik fel, a `refresh_timer` áll, a Start a végéig tiltva; (2) a `start()` elején, ha már létezik folyamat, a hívás változtatás nélkül visszatér (a gomb állapota nem biztonsági határ). A kézi tiltó sorok maradtak; új szöveg nincs; az `app.py`, a worker, a writerek, a golden fájlok és a `version.py` változatlan.

| Kapu | Eredmény |
|---|---|
| Ellenőrzőkör | 592 OK |
| G1 (forrás / gyűjtött, + integráció) | 588 / 592, + 15 (+4: három szerződés-teszt és egy egységteszt) |
| G2–G4 | 6 sha256 egyezik; 46 / 42; 230 (76 `tr`), 142 nélküle, lista 142 / 145 |
| G5 | 49/49, 101 cél, besorolatlan nincs; a 13 korábbi és a 3 új jóváhagyott partial-scope tétel (16/16), más eltérés nincs |
| G6 | azonos (a „foglalt” kép eddig is `set_busy(True)`-val készült) |
| Piros előtte | a commit két tesztfájlja a `450a4a4` kódján: pontosan 18 bukás (3 szerződés-teszt, az új egységteszt, a `test_start_builds_the_privileged_process` és a 13 indító karakterizációs teszt), minden más zöld |
| Mutáció | a védőág nélkül 2 bukás (a közvetlen `start()` szerződés-tesztje és az egységteszt); a `set_busy(True)` nélkül 17 |
| Diff-korlát | pontosan a hat tervezett fájl; az `operation_controller.py`-ban csak a két beszúrt blokk, a helyén; négy negatív kontroll piros |

*A mérés (munkaterületi szkriptek, valódi worker, pkexec és lsblk nélkül):*
- **Vezérlők a művelet alatt:** foglalt, a `refresh_timer` áll, nincs lekérdezés; aktív csak a Megszakítás és az ellenőrzés jelölőnégyzete (az utóbbi eddig is; az értékét csak az indítás olvassa). Az úton lévő lsblk-válasz után ugyanez; a Start-kattintás és a közvetlen `start()` ugyanazt a folyamatot hagyja, új indítás nincs. A vége után a Start újra aktív, a `refresh_timer` fut.
- **A T4 B1-mérése** (`m_start_during_op`): a művelet alatt és a válasz után `busy True`, a Start tiltva, a második kattintás elmarad. Ez a szkript a kérés jelzőjére vár, amelyet a javítás rögtön töröl; a kötelező mérés ezért az lsblk-folyamat végére váró új szkript.
- **Ablaktörlés futó workerrel (B4):** azonos a `450a4a4`-gyel (slot-sorrend, egy elnyelt `RuntimeError`).
- **A B2 valós útjai** (reviewer b): 11 eset friss ablakban, ártalmatlan gyermekfolyamattal (siker, worker-hiba, pkexec 126, Crashed, FailedToStart, megszakítás, dupla megszakítás, ablakbezárás, kétszeri bezárás, terminál-SIGINT, a B1 útja). A `450a4a4`-en csak a B1 útján volt két lezárás (két folyamat, két `finished`); a javítás után minden mért valódi úton pontosan egy, a többi eset kimenete betűre azonos. Az `operation_finished` szintetikusan (közvetlen második hívás, ugyanannak a folyamatnak ismételt `finished`-je) továbbra sem idempotens; valódi pkexeccel és workerrel nem mérve.

*Tesztek:* `OperationContractTests` a `tests/test_operation_lifecycle.py`-ban (az úton lévő lsblk-válasz nem teszi aktívvá a Startot; a vezérlő második indítása nem írja felül a futó workert; az indításkor futó lekérdezés hiba és új lista nélkül leáll), és `test_start_with_a_running_process_does_nothing` a `tests/test_operation_controller.py`-ban. Szándékosan változott: a karakterizáció lehetetlen kombinációja („foglalt jelző beállítva” → „foglalt művelet nélkül, vagy művelet foglaltság nélkül”; a 13 indító teszt saját elvárásai nem változtak), a `test_start_builds_the_privileged_process` elvárt gazdahívásai (+ `set_busy(True)`), a lifecycle-fájl fejkommentje és a `docs/TESTING.md`/`.hu.md` leírása. Változatlan: a B2, B3 és B5 karakterizációs elvárásai.

**T5 – a B-szakasz automatikus kapuja (2026-12-04, Claude Code, a fejlesztői gépen; a munkaleírás 7. szakasza szerint).** A B-szakasz (T2–T4, T4-fix) összesített kapuja a `5479309`-en (a programfájlok a `f7fe02a` óta nem változtak), a v0.6.0-hoz mérve. Bizonyító erő: egység/mock és offscreen GUI (G1–G6), loop-integráció rootként (G7); a fizikai rész (R1–R4) a gazdáé.

| # | Ellenőrzés | Eredmény |
|---|---|---|
| G1 | Teljes egységteszt | 592 OK, kihagyás és `setUpClass`-hiba nélkül. Forrásbeli `def test_` 588 (v0.6.0: 530), gyűjtött 592 (v0.6.0: 534), integráció 15 (v0.6.0: 15). A T1 tesztleltárához képest nincs eltűnt vagy átnevezett azonosító; 58 új egységteszt-azonosító (a T2–T4 és a T4-fix szakaszában leírt tesztek), új integrációs azonosító nincs |
| G2 | Golden fájlok | `git diff v0.6.0 -- tests/fixtures/writer_fingerprints` üres; a hat sha256 egyezik |
| G3 | Worker-üzenetek | 46 `emit` hívás, 42 különböző literál `msg_id`, a halmaz azonos a v0.6.0-val |
| G4 | Szkennerek | 230 szöveg (76 `tr()`-ben), 142 különböző `tr()` nélkül; a régi lista 142, `LEGACY_LIMIT` 145 (nem nőtt); a `bmk_gui/` modulok a szkennelt fájlok között |
| G5 | `patch_audit` (az _r2-höz, a T2 és T4 kulcspárosításával) | az 1. osztály 49/49 negatív menete az elvárt módon bukik; 101 cél, besorolatlan nincs; az ismert pozitív piros csak a két `UEFI_NTFS`-konstans. A 2. osztály jelentése: a negatív menetben is zöld célok a T1 (c) listája (`QStyleHints.setColorScheme`/`unsetColorScheme`, `QStyleFactory.create`, `sys.stderr`, a `DiagnosticsCollector` az új helyén); külső folyamat a `test_worker` két `sfdisk`-tesztje (T1 (d)); az alapvonalhoz képest új tétel csak a jóváhagyott 16 partial-scope `shutil.which` (T4: 13, T4-fix: 3) |
| G6 | `gui_snapshot` | képpontra azonos a v0.6.0 T1-ben rögzített képeivel (ugyanaz a gép és betűtípus; a mostani futás Qt 6.12.1, PySide6 6.12.1) |
| G7 | CI és root-futás | `Python and shell checks` zöld (`47389889501`, `5479309`); a gazda root-köre az `5479309`-en 15/15 OK, 14.659 s, kihagyás nélkül |
| G8 | Telepítés | `test_install` (13 teszt) zöld; a `test_install_root` a root-körben zöld. A telepített fájlok összevetése a repóval a gazda lépése a fizikai tesztek előtt (a munkaterületi tesztterv frissített „Telepített build ellenőrzése” parancsa a `bmk_gui/`-t is rekurzívan összeveti): nem tesztelt |
| G9 | Őrök | a verziószám-őr (`NoVersionNumberInPythonFilesTests`) és a kétnyelvű párok őre (`BilingualDocumentTests`) zöld; worker-csomag még nincs (C-szakasz), az importszabálya nem alkalmazható |
| G10 | Dokumentálás | ez a bejegyzés; új LESSONS-javaslat nincs |
| G11 | Writer-bizonyíték | nem alkalmazható (csak T9) |

**T5 – a fizikai rész (R1–R4), 2026-12-05 (a gazda jelentései; a telepített `b05a66f`, a telepítés-ellenőrzés a fő gépen OK, 15 fájl).** A részletes jegyzőkönyv a munkaterületi tesztervben; itt az összesítés. Bizonyító erő: fizikai, a gazda gépén és VM-ben, eldobható pendrive-val.

| Teszt | Környezet | Eredmény |
|---|---|---|
| R1 | KDE Plasma, Wayland, a fő gép | **teljesül.** Indítás (egy oszlop, saját ikon az ablakon és a tálcán), minimum (két oszlop, görgetősáv nélkül), világos és sötét téma rendben. Jelszókérés, Mégse: a pkexec 127-et adott, „A hitelesítés nem sikerült” ablak, a célmeghajtóhoz nem nyúlt, a Start újra aktív. A tesztterv 126-os („megszakítva”) elvárása pontatlan volt: a kódot a polkit-ügynök dönti el; a gazda a program nélkül is mérte (`pkexec /usr/bin/true`, Mégse: 127). A két fa ezen az úton azonos (a `describe_privilege_failure` szövegei gépi összevetéssel egyeznek). Az elvárás pontosítva (a gazda jóváhagyásával), LESSONS-tétel. A 127 utáni görgetősáv meglévő hiba (lent, 1.) |
| R2 | KDE Plasma, Wayland | **teljesül**, eltérés nélkül: a kiválasztott meghajtó kihúzásakor üres kiválasztás, tiltott Start, figyelmeztetés, nincs automatikus váltás; visszadugva visszaválasztás jelzéssel; „Frissítés” után a kiválasztás marad; a megerősítés közbeni kihúzásnál az írás nem indul (jelszókérés nélkül); a jelszókérés közbeni kihúzásnál a worker az előellenőrzésben leáll (kilépési kód 1), a célmeghajtóhoz nem nyúlt |
| R3 | KDE Plasma, Wayland, RAW mód visszaolvasással | **teljesül; a T4-fix (B1) valódi pkexeccel és workerrel igazolva**: írás közben a Megszakításon kívül minden vezérlő tiltva, a Start és a Diagnosztika is, végig; egy írás közben bedugott második pendrive csak a művelet végén jelent meg a listában, és a kiválasztás nem váltott rá. Megszakítás írás közben, megszakítás a jelszókérés alatt Mégsével (127) és jelszóval (a worker a lemez módosítása előtt leállt; egyetlen mérés, nem szigorú garancia), ablakbezárás írás közben (kilépési kód 0, hibaablak nélkül), Ctrl+C a terminálból (kilépési kód 130): mind az elvárt szerint; a vége után a Start és a Diagnosztika minden esetben aktív |
| R4 | KDE Plasma (az R1–R3 alapján); GNOME 51.2 (Wayland), XFCE 4.20, LXQt 2.5.0, MATE 1.28, Cinnamon 6.8.4 (X11) ugyanabban a VirtualBox VM-ben, ugyanazzal a telepítéssel (`b05a66f`, PySide6/Qt 6.12.1) | **teljesül, mind a hat DE.** A pontok DE-nként (a gazda pontosítása: a mátrix a megjelenést és a DE-integrációt ellenőrzi, a működést a KDE-s R1–R3): indítás és ikon, téma (világos, sötét, automatikus, kézi váltás) és a jelölőnégyzet, fájlválasztó, jelszókérés Mégsével és a pkexec kódjával, egy kis és egy nagy méret átméretezéssel, a munkamenet típusa és a DE verziója. A Mégse kódja: 127 KDE és LXQt alatt, 126 GNOME, XFCE, MATE és Cinnamon alatt; a program mindkettőt az elvárt módon kezeli. Meglévő hibák: a jelölőnégyzet kontrasztja (a Fusion stílusú DE-ken), a 880×550-es minimum 15 px-es rendszerbetűvel (LXQt, Cinnamon), az állapotsor (lent). Megfigyelés, működési hatás nélkül: a `qt.qpa.services: Failed to register with host portal …` figyelmeztetés (a rendszer Qt-jéből; GNOME, XFCE, MATE, Cinnamon alatt igen, KDE és LXQt alatt nem) |

**Meglévő hibák a fizikai részből (egyik sem regresszió; a v0.6.0-ban is így):**

1. **Az állapotsor nem tördel.** A hosszú hibaüzenet (pkexec 127, de nagyobb betűvel a 126-os is) kiszélesíti a jobb oszlopot, a „Lemezkép közvetlen kiírása” gomb két sorba törik, szűk ablakon görgetősáv jelenik meg, nagyobb betűvel az elrendezés egy oszlopra vált sok görgetéssel (KDE: görgetősáv; GNOME, XFCE: szélesebb oszlop; LXQt: egy oszlop). Offscreen mérve, a valódi úton: a v0.6.0 és a `b05a66f` képei képpontra azonosak (Noto Sans 10 pt, DejaVu Sans 10–12 pt); LXQt alatt a gazda a v0.6.0-t a forrásból futtatva ugyanezt látta.
2. **A 880×550-es minimum 15 px-es rendszerbetűvel nem fér el** (LXQt, Cinnamon: görgetősáv, levágott lábléc; MATE 13 px-szel elfér). LXQt alatt a v0.6.0-val igazolva; offscreen DejaVu Sans 10–12 pt-tal nem jött elő, a reprodukció 15 px-szel hátravan.
3. **A jelölőnégyzet kontrasztja.** A Fusion stílusú DE-ken (GNOME, XFCE, LXQt, MATE, Cinnamon) a be nem jelölt négyzet kerete alig látszik (offscreen 1,13:1 sötét, 1,65:1 világos a háttérhez); KDE alatt (Breeze) rendben. A jelzőt a Qt-stílus rajzolja, a program `{border}` tokenje (≥ 3:1) nem vonatkozik rá; a `theme.py` a v0.6.0 óta nem változott.

**A `gui_snapshot` bővítése (a gazda döntése, 2026-12-05):** két új állapot, `pkexec126` és `pkexec127`, a valódi úton (Start, elfogadott megerősítések, a pkexec stderr-je, `operation_finished`); a v0.6.0 alapvonala 18-ról 30 képre bővült, a meglévő képek bájtra változatlanok; a `b05a66f` 30 képe azonos. A munkaterületi eszköz része, a repóban kód nem változott.

**Tesztfelület-leltár – összesítés (H2, H3, H12, K1), a munkaleírás grep-alapú számaival összevetve.** Egy hívás egy `patch`/`patch.object` hívás a forrásban; a ciklusban több nevet patch-elő hívás egy hívás, de minden neve külön cél.

| Mérőszám | Munkaleírás | Mérve (AST) |
|---|---|---|
| `patch.object(worker, "név")` | 62 hívás, 24 név | 65 hívás, 25 név (egység 48 / 22, integráció 17 / 7) |
| `patch.object(worker.<modul>, …)` | 8 | 8 (7 cél) |
| `patch("worker.…")` | 161, 47 cél | 161, 47 cél |
| Worker-patch összesen | 231, 51 első szintű név | 234 (egység 217, integráció 17), 53 első szintű név |
| `test_worker.py` | 191 hívás, 61 cél | 193 worker-patch, 55 cél (a fájl összes patch-hívása 233, 59 cél) |
| Közvetlen értékadás a worker névtéren | – | 8: `OUTPUT_BROKEN` 4, `TARGET_MODIFIED` 2 (`test_worker.py`), `TARGET_MODIFIED` 2 (integráció) |
| `patch.object(gui, "név")` | 22, 11 név | 23, 11 név |
| `patch.object(gui.MainWindow, …)` | 11 | 11: `confirm` 7, `available_area` 2, `resize_by_program` 1, `on_wayland` 1 |
| `MainWindow`-példány tagjának cseréje | – | 5: `refresh_devices` 2 (értékadás), `_send_cancel_request` 1 (értékadás), `lsblk_process.readAllStandardOutput`/`readAllStandardError` 2 (`patch.object`) |
| `QMessageBox`-patch | 10 | 16 hívás, 7 cél: `gui.QMessageBox` 15 hívás (`warning` 7, `critical` 4, `information` 3, `exec` 1), és 1 hívás a `QMessageBox` osztályon közvetlenül, ciklusban 3 névvel (`test_target_state.py`) |
| `worker.<név>` hivatkozás (olvasás) | 71 név, 276 hely | 71 név, 268 hely |
| `gui.<név>` hivatkozás (olvasás) | – | 22 név, 132 hely |
| Összes patch-hívás a tesztekben | – | 374 (egység 356, integráció 18), 106 különböző cél |
| Az `app.py`/`worker.py` szövegét olvasó tesztfájl (H5) | 10 | 9 fájl; 21 függvény az `app.py`-t, 9 a `worker.py`-t olvassa (lent) |

**K1 – az integrációs tesztek patch-céljai (eltér a munkaleírástól).** A K1 öt nevén (`lsblk_tree`, `emit`, `read_iso_volume_label`, `TARGET_MODIFIED`, `OUTPUT_BROKEN`) túl az integrációs tesztek a `worker.mount_iso`-t (5 hívás) és a `worker.UEFI_NTFS_IMAGE`-t (4) is patch-elik, és két teszt (`test_loop_windows_bios.py` 603. és 656. sor) a `worker.TARGET_MODIFIED`-et közvetlen értékadással állítja vissza; a `loop_helpers.py` a `sys.argv`-t is patch-eli (a segédkép letöltéséhez). Hívásonként: `lsblk_tree` 1, `emit` 1 (`loop_as_usb_disk`), `TARGET_MODIFIED` és `OUTPUT_BROKEN` 1 (`setUp`, egy ciklusban), `mount_iso` 5, `read_iso_volume_label` 5, `UEFI_NTFS_IMAGE` 4.

**H6 – `__file__`-hoz kötött útvonalak:** `app.py` 95. sor (`APP_ICON = Path(__file__).with_name("bootmediakit.svg")`), `app.py` 2883. sor (`app_dir=Path(__file__).resolve().parent`, a `diagnostics_input()`-ban), `worker.py` 2104. sor (`current_worker = Path(__file__).resolve(strict=True)`, a `validate_privileged_install()`-ban).

**H7 – a diagnosztika:** `diagnostics.py` 36. sor: `GUI_FILES` (hat fájl: `app.py`, `diagnostics.py`, `iso_utils.py`, `theme.py`, `ui_helpers.py`, `version.py`), a `gui_files_match()` (165. sor) ezeket veti össze; 371. sor: `installed_worker_sha256` csak a `worker.py`-t hasheli.

**H12** a fenti táblázatban: a `MainWindow` osztályon patch-elt metódusok (`confirm`, `available_area`, `resize_by_program`, `on_wayland`) megegyeznek a D2/d listájával; a példányszintű cserék (`refresh_devices`, `_send_cancel_request`) a listán kívül esnek, ezek a T3/T4 tervében kezelendők.

**H5 – az `app.py`/`worker.py` szövegét olvasó tesztek** (függvény = tesztfüggvény vagy segédfüggvény, amely a fájl szövegét beolvassa vagy egy modulszintű szövegkonstanst használ):

| Tesztfájl | Forrás | Függvények |
|---|---|---|
| `test_desktop_polkit.py` | `app.py` | 2: `test_gui_runs_only_pkexec_with_the_fixed_wrapper_and_lsblk`, `test_window_class_and_icon_match_the_application` |
| `test_i18n.py` | `app.py` | 3: `test_new_texts_are_found_in_tr`, `test_tr_arguments_are_plain_literals`, `untranslated_texts` |
| `test_install.py` | `app.py` | 1: `assert_installed` |
| `test_install.py` | `worker.py` | 1: `assert_installed` |
| `test_layout.py` | `app.py` | 2: `test_no_fixed_application_font`, `test_sizes_are_not_multiplied_by_the_device_pixel_ratio` |
| `test_messages.py` | `worker.py` | 2: `emit_calls`, `test_worker_stays_standard_library_only` |
| `test_packaging.py` | `app.py` | 9: `code_programs`, `test_device_summary_is_compact_and_partition_list_is_in_hover_info_tooltip`, `test_elapsed_timer_cannot_expand_progress_header_vertically`, `test_gui_disables_horizontal_scrollbar_and_wraps_long_iso_metadata`, `test_gui_displays_safety_version_under_title_with_readable_secondary_text`, `test_gui_invokes_the_dedicated_polkit_wrapper_not_python_worker`, `test_gui_only_looks_up_grub_and_leaves_grub_install_to_the_worker`, `test_loop_stand_in_exists_only_in_the_test_helper`, `test_wimlib_is_not_a_dependency` |
| `test_packaging.py` | `worker.py` | 4: `code_programs`, `test_loop_stand_in_exists_only_in_the_test_helper`, `test_wimlib_is_not_a_dependency`, `test_worker_refuses_direct_checkout_or_missing_polkit_context` |
| `test_target_state.py` | `app.py` | 1: `used` |
| `test_theme.py` | `app.py` | 3: `test_app_py_has_no_fixed_colours`, `test_no_desktop_specific_branching`, `test_theme_code_never_calls_the_qt_colour_scheme_override` |
| `test_theme.py` | `worker.py` | 1: `test_gui_settings_stay_on_the_gui_side` |
| `test_worker.py` | `worker.py` | 1: `wipe_modes_by_writer` |

**Patch-célok leltára (célonként; „Használó termelési függvény”: a v0.6.0 forrásában a nevet használó függvények; `<module>` = modulszintű definíció vagy hivatkozás).**

| Cél | Db | Tesztfüggvény | Kör | Tesztfájlok | Használó termelési függvény |
|---|---|---|---|---|---|
| `Path.resolve` | 1 | 1 | egység | test_worker.py | – |
| `PySide6.QtWidgets.QStyleFactory.create` | 2 | 2 | egység | test_theme.py | – |
| `QFontDatabase.families` | 1 | 1 | egység | test_layout.py | – |
| `QMessageBox.critical` | 1 | 1 | egység | test_target_state.py | – |
| `QMessageBox.information` | 1 | 1 | egység | test_target_state.py | – |
| `QMessageBox.warning` | 1 | 1 | egység | test_target_state.py | – |
| `QProcess.start` | 16 | 16 | egység | test_app.py, test_desktop_polkit.py, test_layout.py, test_messages.py, test_target_state.py, test_terminal_interrupt.py, test_theme.py | – |
| `QScreen.availableGeometry` | 1 | 1 | egység | test_layout.py | – |
| `QScreen.geometry` | 1 | 1 | egység | test_layout.py | – |
| `QStyleHints.setColorScheme` | 2 | 2 | egység | test_theme.py | – |
| `QStyleHints.unsetColorScheme` | 2 | 2 | egység | test_theme.py | – |
| `app.is_windows_install_iso` | 6 | 6 | egység | test_app.py | MainWindow.inspect_image, MainWindow.start_operation |
| `app.windows_uefi_block` | 3 | 3 | egység | test_app.py | MainWindow.inspect_image |
| `app.COMPOSITOR_RESIZE_GUARD_MS` | 2 | 2 | egység | test_layout.py | <module>, MainWindow.correct_outside_resize, MainWindow.start_size_guard |
| `app.PRIVILEGED_WRAPPER` | 2 | 2 | egység | test_app.py | <module>, MainWindow.start_operation |
| `app.bios_grub_available` | 2 | 2 | egység | test_app.py | MainWindow.__init__, MainWindow.start_operation |
| `app.device_by_id` | 2 | 2 | egység | test_app.py | disk_identity |
| `app.ia32_only_uefi_loader` | 2 | 2 | egység | test_app.py | MainWindow.inspect_image |
| `app.read_diskseq` | 2 | 2 | egység | test_app.py | disk_identity |
| `app.DiagnosticsCollector` | 1 | 1 | egység | test_app.py | MainWindow.__init__, MainWindow.open_diagnostics |
| `app.usable_work_area` | 1 | 1 | egység | test_layout.py | MainWindow.available_area |
| `app.windows_installer_state` | 1 | 1 | egység | test_app.py | MainWindow.inspect_image |
| `app.MainWindow.confirm` | 7 | 7 | egység | test_app.py | MainWindow.cancel_operation, MainWindow.closeEvent, MainWindow.start_operation |
| `app.MainWindow.available_area` | 2 | 2 | egység | test_layout.py | MainWindow.adapt_to_screen, MainWindow.correct_outside_resize, MainWindow.exceeds_work_area, MainWindow.fit_window_to_screen, MainWindow.minimum_client_size, MainWindow.setup_initial_geometry |
| `app.MainWindow.on_wayland` | 1 | 1 | egység | test_layout.py | MainWindow.adapt_to_screen, MainWindow.available_area |
| `app.MainWindow.resize_by_program` | 1 | 1 | egység | test_layout.py | MainWindow.adapt_to_screen, MainWindow.correct_outside_resize, MainWindow.fit_window_to_screen, MainWindow.setup_initial_geometry |
| `app.MainWindow(instance).refresh_devices` | 2 | 2 | egység | test_app.py, test_target_state.py | MainWindow.__init__, MainWindow.operation_finished, MainWindow.refresh_devices_silently |
| `app.MainWindow(instance)._send_cancel_request` | 1 | 1 | egység | test_terminal_interrupt.py | MainWindow.cancel_operation, MainWindow.close_after_cancel |
| `app.MainWindow(instance).lsblk_process.readAllStandardError` | 1 | 1 | egység | test_app.py | – |
| `app.MainWindow(instance).lsblk_process.readAllStandardOutput` | 1 | 1 | egység | test_app.py | – |
| `app.QMessageBox.warning` | 7 | 7 | egység | test_app.py, test_theme.py | – |
| `app.QMessageBox.critical` | 4 | 4 | egység | test_app.py, test_desktop_polkit.py, test_theme.py | – |
| `app.QMessageBox.information` | 3 | 3 | egység | test_desktop_polkit.py, test_theme.py | – |
| `app.QMessageBox.exec` | 1 | 1 | egység | test_app.py | – |
| `app.diagnostics.build_report` | 1 | 1 | egység | test_app.py | – |
| `app.shutil.which` | 1 | 1 | egység | test_app.py | – |
| `builtins.print` | 6 | 6 | egység | test_worker.py | – |
| `diagnostics.subprocess.run` | 1 | 1 | egység | test_diagnostics.py | – |
| `os.environ.*` | 1 | 1 | egység | test_ci_test_summary.py | – |
| `self.qt_app.palette` | 1 | 1 | egység | test_theme.py | – |
| `shutil.which` | 18 | 12 | egység | test_worker.py | – |
| `style_type.polish` | 1 | 1 | egység | test_theme.py | – |
| `style_type.unpolish` | 1 | 1 | egység | test_theme.py | – |
| `subprocess.run` | 15 | 12 | egység | test_worker.py | – |
| `sys.argv` | 1 | 1 | integráció | integration/loop_helpers.py | – |
| `sys.stderr` | 1 | 1 | egység | test_ci_test_summary.py | – |
| `theme.qt_color_scheme` | 12 | 11 | egység | test_theme.py | detect_system_scheme |
| `theme.restore_system_palette` | 2 | 2 | egység | test_theme.py | ThemeController._release |
| `worker.command` | 25 | 25 | egység | test_worker.py, test_writer_fingerprint.py | _disk_mount_targets, assert_mount_is_partition, cleanup_windows_write, format_ntfs, install_bios_chainloader, lsblk_tree, mount_iso, mount_ntfs_volume, prepare_bmk_uefi_ntfs_image, protected_physical_devices, read_512_byte_sector_count, read_iso_volume_label, source_backing_majmins, sync_filesystem, unmount_disk, verify_gpt_layout, verify_mbr_layout, write_partition_table, write_raw, write_uefi_ntfs_image, write_windows_bios, write_windows_uefi |
| `worker.emit` | 15 | 15 | egység + integráció | integration/loop_helpers.py, test_worker.py | copy_tree_progress, copy_tree_progress.report_progress, copy_windows_files, install_bios_chainloader, main, mount_ntfs_volume, unmount_disk, verify_copied_files, write_raw, write_uefi_ntfs_image, write_windows_bios, write_windows_uefi |
| `worker._source_mounts_for_path` | 14 | 14 | egység | test_worker.py | source_backing_majmins |
| `worker.validate_target` | 10 | 10 | egység | test_worker.py, test_writer_fingerprint.py | install_bios_chainloader, write_raw, write_windows_bios, write_windows_uefi |
| `worker.TARGET_MODIFIED` | 9 | 9 | egység + integráció | integration/loop_helpers.py, integration/test_loop_windows_bios.py, test_messages.py, test_worker.py | <module>, cleanup_windows_write, emit, main, write_raw, write_windows_bios, write_windows_uefi |
| `worker._block_ancestor_majmins` | 8 | 8 | egység | test_worker.py | ensure_source_not_on_target, source_backing_majmins |
| `worker.OUTPUT_BROKEN` | 7 | 5 | egység + integráció | integration/loop_helpers.py, test_worker.py | <module>, check_cancelled, emit, main |
| `worker.UEFI_NTFS_IMAGE_SIZE` | 7 | 7 | egység | test_worker.py | <module>, calculate_gpt_layout, prepare_bmk_uefi_ntfs_image, verify_uefi_ntfs_image, write_uefi_ntfs_image |
| `worker.mount_iso` | 7 | 7 | egység + integráció | integration/test_loop_windows.py, integration/test_loop_windows_bios.py, integration/test_loop_windows_uefi_ovmf.py, test_worker.py | write_windows_bios, write_windows_uefi |
| `worker.read_iso_volume_label` | 7 | 7 | egység + integráció | integration/test_loop_windows.py, integration/test_loop_windows_bios.py, integration/test_loop_windows_uefi_ovmf.py, test_worker.py | write_windows_bios, write_windows_uefi |
| `worker.GRUB_PC_DIRECTORY` | 5 | 5 | egység | test_worker.py | <module>, require_bios_grub |
| `worker.UEFI_NTFS_IMAGE` | 5 | 5 | egység + integráció | integration/test_loop_windows.py, integration/test_loop_windows_bios.py, integration/test_loop_windows_uefi_ovmf.py, test_writer_fingerprint.py | <module>, verify_uefi_ntfs_image, write_windows_uefi |
| `worker.assert_disk_unmounted` | 5 | 5 | egység | test_worker.py, test_writer_fingerprint.py | unmount_disk, write_raw, write_windows_bios, write_windows_uefi |
| `worker.ensure_source_not_on_target` | 5 | 5 | egység | test_worker.py, test_writer_fingerprint.py | write_raw, write_windows_bios, write_windows_uefi |
| `worker.require_programs` | 5 | 5 | egység | test_worker.py, test_writer_fingerprint.py | write_raw, write_windows_bios, write_windows_uefi |
| `worker.unmount_disk` | 5 | 5 | egység | test_worker.py, test_writer_fingerprint.py | cleanup_windows_write, write_raw, write_windows_bios, write_windows_uefi |
| `worker.validate_privileged_install` | 5 | 5 | egység | test_worker.py, test_writer_fingerprint.py | main |
| `worker.UEFI_NTFS_GIT_BLOB_SHA1` | 4 | 4 | egység | test_worker.py, test_writer_fingerprint.py | <module>, verify_uefi_ntfs_image |
| `worker.device_identity` | 4 | 4 | egység | test_worker.py | ensure_source_not_on_target, validate_target |
| `worker.start_control_reader` | 4 | 4 | egység | test_worker.py, test_writer_fingerprint.py | main |
| `worker.UEFI_NTFS_SHA256` | 3 | 3 | egység | test_worker.py, test_writer_fingerprint.py | <module>, verify_uefi_ntfs_image |
| `worker.assert_mount_is_partition` | 3 | 3 | egység | test_worker.py | install_bios_chainloader |
| `worker.lsblk_tree` | 3 | 3 | egység + integráció | integration/loop_helpers.py, test_worker.py | _block_ancestor_majmins, _block_ancestor_paths, device_identity, inspect_target_layout |
| `worker.require_bios_grub` | 3 | 3 | egység | test_worker.py, test_writer_fingerprint.py | install_bios_chainloader, write_windows_bios |
| `worker.write_windows_uefi` | 3 | 3 | egység | test_worker.py | main |
| `worker.BTRFS_SYSFS_ROOT` | 2 | 2 | egység | test_worker.py | <module>, _btrfs_member_devices |
| `worker.CHUNK` | 2 | 2 | egység | test_worker.py | <module>, copy_tree_progress, git_blob_sha1, sha256_file, verify_copied_files, verify_uefi_ntfs_image, write_raw, write_uefi_ntfs_image |
| `worker._disk_mount_targets` | 2 | 2 | egység | test_worker.py | assert_disk_unmounted, unmount_disk |
| `worker.check_cancelled` | 2 | 2 | egység | test_worker.py | copy_tree_progress, copy_windows_files, install_bios_chainloader, main, verify_copied_files, wait_for_partition_nodes, write_raw, write_uefi_ntfs_image, write_windows_bios, write_windows_uefi |
| `worker.scan_windows_iso` | 2 | 2 | egység | test_worker.py | write_windows_bios, write_windows_uefi |
| `worker.source_backing_majmins` | 2 | 2 | egység | test_worker.py | ensure_source_not_on_target |
| `worker.validate_ntfs_boot_sector` | 2 | 2 | egység | test_worker.py, test_writer_fingerprint.py | write_windows_bios, write_windows_uefi |
| `worker.verify_mbr_layout` | 2 | 2 | egység | test_worker.py | install_bios_chainloader, write_windows_bios |
| `worker.verify_uefi_ntfs_image` | 2 | 2 | egység | test_worker.py, test_writer_fingerprint.py | write_windows_uefi |
| `worker.write_raw` | 2 | 2 | egység | test_worker.py | main |
| `worker._btrfs_member_devices` | 1 | 1 | egység | test_worker.py | source_backing_majmins |
| `worker._read_mountinfo` | 1 | 1 | egység | test_worker.py | _disk_mount_targets |
| `worker._read_mountinfo_records` | 1 | 1 | egység | test_worker.py | _read_mountinfo, _source_mounts_for_path |
| `worker._write_stderr_safely` | 1 | 1 | egység | test_worker.py | main |
| `worker.copy_windows_files` | 1 | 1 | egység | test_worker.py | write_windows_bios, write_windows_uefi |
| `worker.grub_install_args` | 1 | 1 | egység | test_writer_fingerprint.py | install_bios_chainloader |
| `worker.inspect_target_layout` | 1 | 1 | egység | test_worker.py | _disk_mount_targets, validate_target |
| `worker.install_bios_chainloader` | 1 | 1 | egység | test_worker.py | write_windows_bios |
| `worker.mount_ntfs_volume` | 1 | 1 | egység | test_worker.py | write_windows_bios, write_windows_uefi |
| `worker.prepare_bmk_uefi_ntfs_image` | 1 | 1 | egység | test_worker.py | write_windows_uefi |
| `worker.read_mbr` | 1 | 1 | egység | test_worker.py | install_bios_chainloader |
| `worker.verify_gpt_layout` | 1 | 1 | egység | test_worker.py | write_windows_uefi |
| `worker.wait_for_partition_nodes` | 1 | 1 | egység | test_worker.py | write_windows_bios, write_windows_uefi |
| `worker.write_windows_bios` | 1 | 1 | egység | test_worker.py | main |
| `worker.os.stat` | 8 | 8 | egység | test_worker.py, test_writer_fingerprint.py | assert_mount_is_partition, source_backing_majmins, validate_target, wait_for_partition_nodes |
| `worker.os.fsync` | 5 | 5 | egység | test_worker.py, test_writer_fingerprint.py | install_bios_chainloader, write_raw, write_uefi_ntfs_image |
| `worker.os.geteuid` | 5 | 5 | egység | test_worker.py, test_writer_fingerprint.py | main |
| `worker.os.copy_file_range` | 3 | 3 | egység | test_worker.py | copy_tree_progress |
| `worker.os.sendfile` | 2 | 2 | egység | test_worker.py | copy_tree_progress |
| `worker.os.open` | 1 | 1 | egység | test_writer_fingerprint.py | install_bios_chainloader, write_raw, write_uefi_ntfs_image |
| `worker.os.walk` | 1 | 1 | egység | test_writer_fingerprint.py | copy_tree_progress, scan_windows_iso |
| `worker.os.path.exists` | 2 | 2 | egység | test_worker.py | – |
| `worker.shutil.which` | 8 | 8 | egység | test_worker.py | mount_ntfs_volume, require_bios_grub, require_programs |
| `worker.sys.stdout` | 2 | 2 | egység | test_messages.py, test_writer_fingerprint.py | – |
| `worker.tempfile.mkdtemp` | 3 | 3 | egység | test_worker.py, test_writer_fingerprint.py | write_windows_bios, write_windows_uefi |

**A `worker.<név>` és `gui.<név>` hivatkozások leltára** (olvasó attribútum-hivatkozások a tesztekben, például `worker.CHUNK` vagy a `patch.object(worker.os, …)` első argumentuma; a szöveges `patch("worker.…")` célok és a `patch.object` névargumentumai nincsenek benne):

| Hivatkozás | Db | Fajta | Tesztfájlok |
|---|---|---|---|
| `worker.scan_windows_iso` | 21 | function | test_worker.py |
| `worker.CANCEL_EVENT` | 14 | constant | integration/loop_helpers.py, test_messages.py, test_worker.py, test_writer_fingerprint.py |
| `worker.TARGET_MODIFIED` | 13 | constant | integration/test_loop_raw.py, integration/test_loop_windows.py, integration/test_loop_windows_bios.py, integration/test_loop_windows_uefi_ovmf.py, test_worker.py |
| `worker.source_backing_majmins` | 12 | function | test_worker.py |
| `worker.OperationCancelled` | 11 | class | test_worker.py |
| `worker.calculate_mbr_layout` | 9 | function | integration/test_loop_windows_bios.py, test_worker.py |
| `worker.copy_tree_progress` | 8 | function | test_worker.py |
| `worker.OUTPUT_BROKEN` | 7 | constant | test_worker.py |
| `worker.calculate_gpt_layout` | 7 | function | integration/test_loop_windows_bios.py, test_worker.py |
| `worker.compare_device_identity` | 6 | function | test_worker.py |
| `worker.device_identity` | 6 | function | integration/test_loop_raw.py, integration/test_loop_windows.py, integration/test_loop_windows_bios.py, integration/test_loop_windows_uefi_ovmf.py |
| `worker.grub_install_args` | 6 | function | test_worker.py, test_writer_fingerprint.py |
| `worker.validate_ntfs_boot_sector` | 6 | function | integration/test_loop_windows_bios.py, test_worker.py, test_writer_fingerprint.py |
| `worker.windows_copy_progress_span` | 6 | function | test_worker.py, test_writer_fingerprint.py |
| `worker.install_bios_chainloader` | 5 | function | test_worker.py |
| `worker.main` | 5 | function | test_worker.py, test_writer_fingerprint.py |
| `worker.normalize_iso_volume_label` | 5 | function | test_worker.py |
| `worker.os` | 5 | import | test_writer_fingerprint.py |
| `worker.partition_path` | 5 | function | test_worker.py, test_writer_fingerprint.py |
| `worker.write_windows_uefi` | 5 | function | integration/test_loop_windows.py, integration/test_loop_windows_bios.py, integration/test_loop_windows_uefi_ovmf.py, test_worker.py |
| `worker.BIOS_GRUB_CFG` | 4 | constant | integration/test_loop_windows_bios.py, test_worker.py, test_writer_fingerprint.py |
| `worker.CHUNK` | 4 | constant | test_writer_fingerprint.py |
| `worker.emit` | 4 | function | test_messages.py, test_worker.py |
| `worker.ensure_source_not_on_target` | 4 | function | test_worker.py |
| `worker.git_blob_sha1` | 4 | function | test_worker.py, test_writer_fingerprint.py |
| `worker.make_sfdisk_script` | 4 | function | test_worker.py |
| `worker.verify_uefi_ntfs_image` | 4 | function | test_worker.py, test_writer_fingerprint.py |
| `worker.GRUB_PC_REQUIRED_FILES` | 3 | constant | test_app.py, test_worker.py, test_writer_fingerprint.py |
| `worker.assert_mount_is_partition` | 3 | function | test_worker.py |
| `worker.check_cancelled` | 3 | function | test_worker.py |
| `worker.make_mbr_sfdisk_script` | 3 | function | test_worker.py |
| `worker.verify_mbr_layout` | 3 | function | test_worker.py |
| `worker.write_raw` | 3 | function | integration/test_loop_raw.py, test_worker.py |
| `worker.GPT_BASIC_DATA_GUID` | 2 | constant | test_worker.py, test_writer_fingerprint.py |
| `worker.GPT_NO_DRIVE_LETTER_ATTR` | 2 | constant | test_worker.py, test_writer_fingerprint.py |
| `worker.GPT_RESERVED_SECTORS` | 2 | constant | test_worker.py, test_writer_fingerprint.py |
| `worker.GRUB_INSTALL_TIMEOUT` | 2 | constant | test_worker.py, test_writer_fingerprint.py |
| `worker.GRUB_PC_DIRECTORY` | 2 | constant | test_app.py, test_writer_fingerprint.py |
| `worker.UEFI_NTFS_IMAGE` | 2 | constant | integration/loop_helpers.py, test_writer_fingerprint.py |
| `worker.UEFI_NTFS_IMAGE_SIZE` | 2 | constant | test_writer_fingerprint.py |
| `worker.UPSTREAM_FAT_VOLUME_LABEL` | 2 | constant | test_writer_fingerprint.py |
| `worker.WINDOWS_BIOS_PROGRAMS` | 2 | constant | integration/test_loop_windows_bios.py, test_writer_fingerprint.py |
| `worker._decode_mountinfo_field` | 2 | function | integration/loop_helpers.py, test_worker.py |
| `worker.find_case_insensitive` | 2 | function | test_worker.py |
| `worker.inspect_target_layout` | 2 | function | test_worker.py |
| `worker.mount_ntfs_volume` | 2 | function | test_worker.py |
| `worker.prepare_bmk_uefi_ntfs_image` | 2 | function | test_worker.py |
| `worker.read_iso_volume_label` | 2 | function | test_worker.py |
| `worker.require_bios_grub` | 2 | function | test_worker.py |
| `worker.sys` | 2 | import | test_messages.py, test_writer_fingerprint.py |
| `worker.validate_target` | 2 | function | test_worker.py |
| `worker.verify_copied_files` | 2 | function | test_worker.py |
| `worker.verify_gpt_layout` | 2 | function | integration/test_loop_windows_bios.py, test_worker.py |
| `worker.write_uefi_ntfs_image` | 2 | function | test_worker.py |
| `worker.write_windows_bios` | 2 | function | integration/test_loop_windows_bios.py, test_worker.py |
| `worker.BOOTMEDIA_FAT_VOLUME_LABEL` | 1 | constant | test_writer_fingerprint.py |
| `worker.GPT_ALIGNMENT_SECTORS` | 1 | constant | test_writer_fingerprint.py |
| `worker.GRUB_MISSING_MESSAGE` | 1 | constant | test_worker.py |
| `worker.HOST_BOOT_DIRECTORIES` | 1 | constant | test_writer_fingerprint.py |
| `worker.MBR_MAX_SECTORS` | 1 | constant | test_writer_fingerprint.py |
| `worker.MBR_NTFS_PARTITION_TYPE` | 1 | constant | test_writer_fingerprint.py |
| `worker.UEFI_NTFS_GIT_BLOB_SHA1` | 1 | constant | test_writer_fingerprint.py |
| `worker.UEFI_NTFS_SHA256` | 1 | constant | test_writer_fingerprint.py |
| `worker._disk_mount_targets` | 1 | function | test_worker.py |
| `worker._source_mounts_for_path` | 1 | function | test_worker.py |
| `worker.assert_disk_unmounted` | 1 | function | test_worker.py |
| `worker.lsblk_tree` | 1 | function | integration/loop_helpers.py |
| `worker.tempfile` | 1 | import | test_writer_fingerprint.py |
| `worker.unmount_disk` | 1 | function | test_worker.py |
| `worker.validate_privileged_install` | 1 | function | test_worker.py |
| `worker.write_partition_table` | 1 | function | test_worker.py |
| `gui.gui_text` | 39 | function | test_app.py, test_layout.py, test_target_state.py, test_terminal_interrupt.py |
| `gui.MainWindow` | 28 | class | test_app.py, test_desktop_polkit.py, test_layout.py, test_messages.py, test_target_state.py, test_terminal_interrupt.py, test_theme.py |
| `gui.MIN_WINDOW_HEIGHT` | 14 | constant | test_i18n.py, test_layout.py |
| `gui.MIN_WINDOW_WIDTH` | 14 | constant | test_i18n.py, test_layout.py |
| `gui.QMessageBox` | 14 | import | test_app.py, test_desktop_polkit.py |
| `gui.ElidedLabel` | 2 | class | test_layout.py |
| `gui.QGuiApplication` | 2 | import | test_app.py |
| `gui.STATUS_SPIN_INTERVAL_MS` | 2 | constant | test_theme.py |
| `gui.WrappingButton` | 2 | class | test_layout.py |
| `gui.diagnostics` | 2 | import | test_app.py |
| `gui.setPalette` | 2 | – | test_theme.py |
| `gui.COMPOSITOR_RESIZE_CORRECTIONS` | 1 | constant | test_layout.py |
| `gui.DiagnosticsDialog` | 1 | class | test_app.py |
| `gui.PKEXEC_DISMISSED` | 1 | constant | test_desktop_polkit.py |
| `gui.PKEXEC_NOT_AUTHORIZED` | 1 | constant | test_desktop_polkit.py |
| `gui.TERMINAL_INTERRUPT_POLL_MS` | 1 | constant | test_terminal_interrupt.py |
| `gui.__file__` | 1 | – | test_app.py |
| `gui.install_terminal_interrupt_handler` | 1 | function | test_terminal_interrupt.py |
| `gui.shutdown_window` | 1 | function | test_app.py |
| `gui.shutil` | 1 | import | test_app.py |
| `gui.status_accessible_name` | 1 | import | test_app.py |
| `gui.tr` | 1 | import | test_i18n.py |

### Jóváhagyott és dokumentált eltérések a munkaleírástól

- **Re-export nincs (a gazda döntése, 2026-12-01, D2):** a 2026-11-29-i vázlat „a `worker.py` kompatibilitási re-exportja csak átmeneti lehet” szabálya helyett egyáltalán nincs csak-teszt-célú újraexport.
- **A DE-mátrix helye (a gazda döntése, 2026-12-01, D7):** a 2026-11-29-i döntés („a teljes mátrix a 4. szakaszban”) helyett a T5-ben; a végleges buildön a telepített indítás ellenőrzése (T10, R9).
- **T2 (a gazda döntései, 2026-12-02):** a `tests/test_module_boundaries.py` GUI-része már a T2-ben készül (a munkaleírásban a T7-ben, a worker-résszel együtt; a worker-rész ott jön); a `LogView` a `bmk_gui/widgets.py`-ba kerül; a `bmk_gui` modulokat az `app.py` modulként importálja és minősítve hívja (`from bmk_gui import devices, dialogs, texts, widgets`); a `diagnostics.GUI_FILES` explicit lista, a csomaggal való egyezését teszt őrzi; a `BootModeSelectorTests` hermetikussá tétele külön `test:` commit a mozgatások előtt. A forrásszöveget vizsgáló őrök (pkexec/lsblk, rögzített betű és szín, DPR, `grub-install`, `wimlib`, `BMK_INTEGRATION`, a célállapot-azonosítók, a szövegpásztázás) az `app.py`-t és minden `bmk_gui` fájlt olvassák (`tests/gui_sources.py`); egyik sem gyengült, mindegyik továbbra is lefedi az `app.py`-t. Két forrásrögzítés új helyre mutat: a `run_lsblk` a `bmk_gui/devices.py`-ban, a `self.log = widgets.LogView()` az `app.py`-ban. A `docs/MESSAGES.md` GUI-szövegtáblája a `bmk_gui/texts.py`-ra hivatkozik.
- **T3 (a gazda döntései, 2026-12-02 és 2026-12-03):** a vezérlő az ablakot a `DeviceHost` protokoll öt metódusán át, közvetlen hívással éri el, nem saját Qt-jelzéssel (a jelzés-slot kivételelnyelése miatt, `docs/LESSONS.md`); a `refresh_devices` és a `refresh_devices_silently` vékony továbbítóként az ablakon marad; a helyi `devices` listák átnevezése külön `refactor:` commit. A terv „key-map nem kell” mondata pontatlan volt: új áthelyezett cél nincs, de az _r2 alapvonal kulcsai a v0.6.0 nevei, ezért a T2 kulcspárosítása a T3-ban is kell. A `patch_audit` besorolása három új céllal bővült (fent, a gazda jóváhagyásával, 2026-12-03).
- **T4 (a gazda döntései, 2026-12-03 és 2026-12-04):**
  - A `start_operation` ellenőrző és megerősítő része az ablakon marad, és a végén a `self.operation_controller.start(worker_mode, image, device)` hívással ad át; a vezérlőbe a privilegizált indítás kerül (a wrapper-vizsgálattól a `QProcess.start()`-ig). A munkaleírás szerint a `start_operation` egésze költözött volna; ok: az ellenőrzés a kép- és módcsoport metódusait és az `app` modul `is_windows_install_iso`/`bios_grub_available` kötéseit használja, amelyeket a tesztek az `app`-on patch-elnek.
  - A `set_busy` és a `_busy` az ablakon marad, host-metódusként (11 ablak-widgetet, a `refresh_timer`-t és a meghajtókezelőt kezeli, műveleti állapotot nem).
  - A `patch_audit` (G5) 13 új partial-scope tételt ad a `shutil.which` célra, a `tests/test_operation_lifecycle.py` 13 tesztjében (mindegyik, amely műveletet indít). Ok: a `setUp`-ban a `MainWindow()` konstruktora a `bios_grub_available()`-en át `which("grub-install")`-t hív, a teszt `start()` körüli patch-én kívül; ez PATH-keresés, folyamat és eszköz nélkül. A patch kiterjesztése nem hatna, mert a `bios_grub_available` alapértelmezett argumentuma az importkor rögzül. A terv „0 partial-találat” állítása a rögzítő menetre vonatkozott. A kapu pontosan ezt a 13 teszt × cél párt fogadja el (munkaterületi lista); minden más új tétel megállás.
  - A karakterizáció a `shutil.which`-et eredetileg az `app` modulon át (`gui.shutil`) patch-elte; a refaktor után az `app.py` nem használja a `shutil`-t. Egy külön `test:` commit (`8f8d9bf`) a refaktor előtt a `shutil` modult patch-elteti közvetlenül (más nem változott); így az `app.py`-ból kikerülhetett az import, és a fájl a refaktor előtt és után bájtra azonos.
  - Ablaktörlés futó workerrel (B4): a refaktor után a stderr-ben eggyel kevesebb elnyelt `RuntimeError` van (a refaktor előtt kettő: `LogView already deleted` a `process_error`-ban és `QProcess already deleted` az `operation_finished` olvasásában; utána csak az utóbbi). Ok: a vezérlő az ablak gyermeklistájában a `QScrollArea` előtt van, ezért a `QProcess` a widgetek előtt szűnik meg, és a félig törölt ablakon lefutó `process_error` naplósora még élő `LogView`-ba kerül. A terv 4.C pontja ennek a fordítottját jósolta, ez a jóslat volt pontatlan. A slot-sorrend azonos, futó gyerek nem marad; viselkedést nem javítunk.
- **T4-fix (a gazda döntései, 2026-12-04):**
  - A 0.6.5 egyetlen szándékos viselkedésváltozása: írás közben a Start nem válhat újra aktívvá, és nem indulhat második worker; a Diagnosztika gomb írás közben tiltva (eddig aktív volt, de kattintásra nem történt semmi); az indításkor futó meghajtó-lekérdezés leáll, a lista a művelet végén frissül (ahogy eddig). A vezérlő védőága csendes, új szöveg nincs.
  - A `patch_audit` (G5) 3 további partial-scope `shutil.which` tétele a három szerződés-tesztben, ugyanazzal az okkal, mint a T4 13 tétele; az elfogadott lista név szerint 16 pár, minden más új tétel megállás.
  - Egy `fix:` commit a kóddal és a tesztekkel; az „előtte piros” állapotot a kapu igazolta a `450a4a4` kódján.
  - B2: a) változat, nem változik (lásd „Későbbre halasztva”).
  - CHANGELOG: a javítás viselkedésváltozás, ezért a D3 kivétele nem vonatkozik rá; az `Unreleased` rész egy angol „Fix:” sort kapott.
- **CHANGELOG (a gazda döntése, 2026-12-01, D3):** feladatonkénti `Unreleased`-sor helyett egyetlen kiadási sor; a munkaterületi útmutató ide vonatkozó sora a gazda jóváhagyásával módosul.

### Fizikai és kézi tesztek (a gazda végzi, eldobható adathordozón; csak az ő visszajelzése alapján pipálva)

- [x] **R1** (T5). A telepített build indul, polkit-jelszókérés, 880×550 minimum, világos/sötét, ikon az ablakban és a tálcán (KDE Plasma/Wayland). *(A gazda, 2026-12-05: teljesül; a Mégse a KDE-ügynökkel 127; fent, „T5 – a fizikai rész”.)*
- [x] **R2** (T5). Meghajtó eltűnése és visszakerülése, nincs automatikus váltás (az F13 1–4. és 6–7. lépése). *(A gazda, 2026-12-05: teljesül, eltérés nélkül.)*
- [x] **R3** (T5). Írás és megszakítás közben; ablakbezárás művelet közben; Ctrl+C a terminálból; a worker befejezése utáni állapot. *(A gazda, 2026-12-05: teljesül; a T4-fix valódi pkexeccel és workerrel igazolva.)*
- [x] **R4** (T5, D7). DE-mátrix a 0.4.0 pontjaival a hat asztali környezetben. *(A gazda, 2026-12-05: teljesül, mind a hat DE; a pontok a gazda pontosítása szerint szűkítve; meglévő hibák fent.)*
*Az R5–R9 a worker-bontáshoz tartozik: a 0.6.5-ben nem alkalmazható (D5), a 0.7.0-val együtt kerül sorra.*

- [ ] **R5** (T9). Linux RAW írás visszaolvasással, indítás UEFI-ből.
- [ ] **R6** (T9). Windows UEFI írás, a GPT-elrendezés ellenőrzése (`sfdisk -d`, `GUID:63`), indítás Secure Boot-os gépen a Setup lemezválasztójáig.
- [ ] **R7** (T9). Windows Legacy írás ugyanarra a pendrive-ra (`wipefs`: csak `dos`, `gpt` nincs; `sfdisk -d`: `label: dos`, `type=7`, `bootable`), Legacy indítás a lemezválasztóig.
- [ ] **R8** (T7 és T10). Forrás/cél ütközés két pendrive-val (az F5+F7 mintája) és egy sikeres írás.
- [ ] **R9** (T10). Telepítés, frissítés, eltávolítás, újratelepítés (az F15 mintája); a végleges buildön a telepített worker tényleges indulása a rögzített útvonalon.

A kötelező REGRESSION_CHECKLIST-pontok szűkítése a kiadás előtt a megszokott módon készül (a Claude Code a diff alapján javasol, a gazda jóváhagyja).

### Kiadási kapu (0.6.5)

- [x] A D1–D7 kapuk lezárva, a döntések ebben a fájlban *(a D1–D3 és a D5–D7 elfogadva; a D5 kiadási pontja eldőlt, 2026-12-05; a D4 a 0.6.5-ben nem alkalmazható (D5), a 0.7.0-ban dől el)*.
- [x] Minden elvégzett szakasz szakaszkapuja (G1–G11) zöld, az értékek ebben a fájlban. *(a GUI-szakasz, T2–T5; a worker-szakaszé nem alkalmazható, D5)*
- [x] A hat golden fájl bájtra azonos a v0.6.0-val; a writer-viselkedés változatlan (A1–A6). *(a `worker.py`, a wrapper, a policy és a golden fájlok diffje a v0.6.0-hoz üres)*
- [x] A GUI képpontra azonos a v0.6.0-val a mért állapotokban; az R1–R4 a gazdától rögzítve. *(`gui_snapshot` 30/30)*
- Worker-bontás esetén: R5–R9 a gazdától, az önellenőrzés negatív tesztjei zöldek, az INVARIANTS B2 a gazda jóváhagyott szövegével. — *nem alkalmazható (D5): a worker-bontás a 0.7.0-ba került.*
- [x] A CI zöld, a root-integrációs készlet kihagyás nélkül zöld, a telepített példány a repóval egyezik. *(CI `47531261220`, `14b475c`; a gazda root-köre a `14b475c`-n 15/15 OK; a telepített `b05a66f` az R1 előtt egyezett, azóta csak dokumentáció változott)*
- [x] Minden dokumentum EN/HU párja egyezik; a LESSONS-javaslatok a gazda döntése szerint. *(`BilingualDocumentTests` zöld; LESSONS: öt tétel jóváhagyva és beírva, a hatodikat egy meglévő T4-es tétel fedi)*
- [x] **A B1 javítva** (T4-fix; a gazda döntése, 2026-12-03): művelet közben a Start nem válhat aktívvá, és nem indulhat második worker; a szerződés-teszt zöld. *(`f7fe02a`, automatizált tesztekkel; a fizikai ellenőrzés az R3 része, a gazdától)*

### Későbbre halasztva

- A 0.4.0-ból nyitva maradt halasztott tételek: [docs/history/0.4.0.md](history/0.4.0.md), „Későbbre halasztva”.
- A 0.5.0 szakasza: [docs/history/0.5.0.md](history/0.5.0.md); a 0.6.0 szakasza: [docs/history/0.6.0.md](history/0.6.0.md) (a halasztott tételek: a worker létezés-ellenőrzése, a GUI-oldali forrás/cél ütközésfelismerés és a rendszerkönyvtárak módja a 0.7.0-ba, az `LC_ALL=C` a worker parancsainál a 0.8.0-ba, a 95%-os várakozás mondata a felhasználói útmutatóba).
- A 0.6.5 nem-céljai (fent) külön feladatok, saját döntéssel.
- **Meglévő hibák, a T3 tervezésekor találva (a v0.6.0-ban is így; külön javítandók, nem a refaktor részei):** (1) ha a felhasználó egy nem csendes (az első vagy a kézi) meghajtófrissítés alatt zárja be az ablakot, a leállítás közben megölt lsblk hibakezelője „Az lsblk parancs váratlanul leállt.” figyelmeztetést adhat; (2) ha az ablak a `shutdown_window` nélkül törlődik, a megölt lsblk kezelői a már törölt `QProcess`-en `RuntimeError`-t írnak a stderr-re (a PySide elnyeli). A T3b mindkettőt változatlanul hagyta (mérve, fent).
- **Meglévő hibák, a T4 tervezésekor mérve (a v0.6.0-ban is így; a T4 változatlanul vitte át, a karakterizáció rögzíti; külön javítandók, nem a refaktor részei; a gazda döntése, 2026-12-03):**
  - B2: a befejezett `QProcess` kötve marad, az `operation_finished` nem idempotens: egy ismételt `finished` (vagy közvetlen második hívás) második lezárást okoz (második hibaablak, ismételt napló- és frissítéssor). Valós Qt-folyamat kétszer nem bocsát ki `finished`-et. A T4-fix után mérve (a gazda döntése, 2026-12-04, a) változat): a szerződés („az `operation_finished` többszöri hívása nem eredményez második lezárást”) minden mért valódi úton teljesül, egy lezárással; szintetikusan az `operation_finished` továbbra sem idempotens; valódi pkexeccel és workerrel nem mérve. A tétel halasztva marad.
  - B3: egy késői `errorOccurred(FailedToStart)` felülírja az állapotsort („…nem indult el; a céllemezt nem módosítottam”), egy módosított lemez után is. Csak szintetikus jelzéssel mérve.
  - B4: ablaktörlés futó workerrel: a `QProcess` destruktora megöli a gyereket (9, CrashExit), és közben a félig törölt ablak `process_error` és `operation_finished` slotja lefut; a `RuntimeError`-t a PySide elnyeli. Rendes úton nem érhető el (a `closeEvent` futó művelet alatt nem enged bezárni).
  - B5: megszakítás, majd FailedToStart után a Megszakítás gomb tiltva marad „Megszakítás folyamatban…” felirattal a következő indításig. Kozmetikai.
  - A művelet-`QProcess` objektumok nem törlődnek: műveletenként egy marad a vezérlő gyermekeként (kis szivárgás, hibát nem okoz).
  - A B1 nem halasztott tétel: a T4-fix javította (`f7fe02a`).
- **Meglévő hibák, a T5 fizikai részéből (a v0.6.0-ban is így; egyik sem regresszió; a gazda döntése, 2026-12-05; a tervezett helyük a 0.6.6 vázlata, várhatóan a 0.7.0, a végleges döntés a 0.7.0 munkaleírásakor):**
  - Az állapotsor nem tördel: a hosszú hibaüzenet kiszélesíti a jobb oszlopot, szűk ablakon görgetősáv, nagyobb betűvel egyoszlopos elrendezés sok görgetéssel (fent, „T5 – a fizikai rész”, 1.).
  - A 880×550-es minimum ablakméret 15 px-es rendszerbetűvel nem fér el (LXQt, Cinnamon): görgetősáv, levágott lábléc. A javítás előtt offscreen reprodukció 15 px-szel.
  - A jelölőnégyzet kontrasztja: a be nem jelölt keret és a bejelölt pipa legyen legalább 3:1 a háttérhez mindkét témában, minden DE-n; a keret kontrasztját teszt mérje.
- A `run_lsblk()` sorsa (a gazda döntése, 2026-12-02): a T2-ben változatlanul a `bmk_gui/devices.py`-ba került; az `app.py` nem hívja (a GUI a `QProcess`-szel futtatja az lsblk-t), csak a `test_desktop_polkit` rögzíti. Eltávolítása vagy felhasználása külön döntés.
