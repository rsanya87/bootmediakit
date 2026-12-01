# Fejlesztési állapot (belső)

Ez a fájl a fejlesztés belső állapotkövetője: az aktuális verzió feladatai, a jóváhagyott eltérések a munkaleírástól, a halasztott tételek és a fizikai tesztek. A nyilvános áttekintés: [ROADMAP.hu.md](../ROADMAP.hu.md); a lezárt kiadások szakaszai: [history/](history/).

A feladat akkor tekinthető késznek, ha az automatizált ellenőrzések és a hozzájuk tartozó valós eszközös tesztek eredménye is rögzítve van.

## 0.6.5 — Fejlesztés alatt: belső architektúra-rendezés (karbantarthatósági kör)

A kötelező szabályok: [docs/INVARIANTS.md](INVARIANTS.md), a korábbi hibák: [docs/LESSONS.md](LESSONS.md), a kiadás előtti fizikai ellenőrzőlista: [docs/REGRESSION_CHECKLIST.md](REGRESSION_CHECKLIST.md).

**Cél:** az `app.py` (3011 sor) és a `worker.py` (2213 sor) felelősségi körök szerinti szétbontása úgy, hogy a program viselkedése, a writerek parancsai és a worker–GUI protokoll bájtra ugyanaz marad. Új funkció nincs. A siker mércéje nem a modulok száma vagy a sorok csökkenése, hanem: tisztább felelősségi határok, legalább olyan erős tesztek, ugyanúgy működő telepített program, és bizonyíthatóan változatlan writer-viselkedés. A 0.6.5 munkaszám (a 0.6.1–0.6.4 szándékosan kimarad; a 0.6.0 utáni valódi javítás 0.6.1 lehet).

**Nem cél (viselkedésváltozás lenne):** az ISO-ellenőrzés háttérszálra tétele; a forrás/cél ütközés jelszókérés előtti GUI-ellenőrzése (0.7.0 T4); a `smb://` hely a fájlválasztóban; a 4096 bájtos logikai szektorú meghajtó mérése; telepítési manifest, disztribúciófüggetlen telepítés, nyelvi katalógus; bármilyen writer-algoritmus, parancs, paraméter, sorrend, megszakítási határ vagy üzenetszöveg módosítása (ha ilyen kell, az külön hibajavítás, saját A6-kapuval); a worker `-S` kapcsolója (külön B2-döntés, a 0.7.0 jelöltje).

**Ág:** `dev/0.6.5`, a `main`-ből (`e6b0460` = `v0.6.0`), 2026-12-01. Az első commit a lezárt 0.6.0 szakasz áthelyezése a [docs/history/0.6.0.md](history/0.6.0.md)-be.

### Állapot

**A. szakasz – alapozás**

- [ ] T0. Ág és dokumentációs alapozás (csak dokumentum)
- [ ] T1. Kiinduló mérés, tesztfelület-leltár, eszközök

**B. szakasz – GUI**

- [ ] T2. Állapotfüggetlen részek kiemelése az `app.py`-ból
- [ ] T3. A `MainWindow` felépítésének szétszedése és a meghajtókezelő vezérlő
- [ ] T4. A műveletvezérlő (worker-folyamat, megszakítás, ablakbezárás)
- [ ] T5. GUI-szakaszkapu: automatizált, pillanatkép, fizikai (R1–R4), DE-mátrix, kiadási pont döntése

**C. szakasz – worker** *(csak ha a T6 kapu O2-t hagy jóvá)*

- [ ] T6. Worker-kapu: bootstrap-prototípus és döntés (D4)
- [ ] T7. Protokoll, állapot, konstansok, biztonsági réteg, önellenőrzés
- [ ] T8. Elrendezésszámítás, ISO-vizsgálat, másolás, segédek
- [ ] T9. A három writer (egy commit írónként)
- [ ] T10. Integráció és teljes regresszió

**D. szakasz – lezárás**

- [ ] T11. Dokumentáció, INVARIANTS B2, CONTRIBUTING/TESTING EN/HU, CHANGELOG
- [ ] T12. Kiadási commit (csak „mehet a kiadás” után)

A T3, a T4 és a T6 előtt a Claude Code a tervet kód nélkül bemutatja, és megvárja a gazda jóváhagyását. Ha egy új karakterizációs teszt a v0.6.0 kódján elbukik, az meglévő hibát jelent: megállás és jelentés, nem javítás a refaktor közben.

### Döntési kapuk (a gazda döntése, 2026-12-01)

- **D1 – szerkezet és nevek: elfogadva.** Két csomag az alkalmazáskönyvtár mellett: `bmk_gui/` és `bmk_worker/`. Az `app.py`, a `worker.py`, a `version.py` és a segédmodulok (`iso_utils.py`, `theme.py`, `ui_helpers.py`, `diagnostics.py`) a helyükön maradnak, a meglévő belépési pontok nem változnak. A célstruktúra nem végleges: a fájlok a tényleges függőségek alapján jönnek létre, és csak ott vágunk, ahol a csatolás ténylegesen csökken.
- **D2 – hívási és patch-szabály: elfogadva**, a függőségi mátrixszal, a körmentességgel és a dinamikus betöltés tilalmával. A worker-csomagban a modulok közötti hívás minősített (`protocol.emit(...)`, `device_safety.validate_target(...)`); `from modul import név` tilos. A `TARGET_MODIFIED` és az `OUTPUT_BROKEN` egyetlen modulban (`protocol`) él, máshol nincs `global` rájuk. A tesztek a definíció helyét patch-elik. **Re-export nincs** (sem a GUI-, sem a worker-oldalon; a 2026-11-29-i vázlat „re-export csak átmeneti” szabályát ez szigorítja). A `MainWindow`-n vékony, továbbadó metódusként marad a `confirm`, az `available_area`, a `resize_by_program` és az `on_wayland` (a T1 leltár bővítheti). Az engedélyezett függőségi mátrix a T1-ben, a mért hívásgráfból készül, a gazda jóváhagyásával; a `tests/test_module_boundaries.py` (új teszt) őrzi a mátrixot, a körmentességet, a csak-modul-importot, a `global`-szabályt, a fájllisták egyezését, és azt, hogy a worker-csomagban nincs dinamikus import, `exec`/`eval` és futás közbeni `sys.path`-módosítás. A `bmk_gui` nem importálja vissza az `app.py`-t, és nem importál worker-belsőt; a GUI és a worker között a JSON-protokoll (C2) az egyetlen kapcsolat.
- **D3 – `refactor:` előtag és CHANGELOG: elfogadva.** A CHANGELOG a kiadáskor egyetlen, felhasználói szintű összefoglaló sort kap angolul; feladatonkénti bejegyzés nincs, a részletes történet ebben a fájlban és a commitokban van. A `refactor:` előtag a munkaterületi útmutató módosításával, a gazda jóváhagyása után használható.
- **D4 – a worker-bontás stratégiája: feltételes.** A jóváhagyás a T6 prototípusra szól, nem az O2 előzetes kiválasztására. Lehetőségek: O1 (egyfájlos worker marad), O2 (root tulajdonú csomag, bootstrappel: az önellenőrzés minden saját kódbetöltés előtt; a modulok kizárólag a rögzített `/usr/lib/bootmediakit` útvonalról, környezettől függetlenül; explicit engedélylista a csomagfára; a wrapper `-I` kapcsolója marad; fail-closed `worker.self_check_failed`; negatív teszt minden hibaágra; `_bootstrap_emit` csak a három korai eseményhez, bájt-egyenértékűségi teszttel; `sys.dont_write_bytecode`; nincs dinamikus betöltés a betöltő függvényen kívül; az INVARIANTS B2 kiegészítése a gazda jóváhagyott szövegével), O3 (összeépített egyfájlos worker, csak ha az O2 megbukik, mérés után). A döntés a T6 prototípus mérései és a bootstrap összbonyolultsága alapján a gazdáé; aránytalan bonyolultság esetén az O1 a jó döntés.
- **D5 – kiadási pontok és verziószám: elfogadva.** A verziószámot csak a kiadási commit emeli; kiadatlan köztes verziószám nincs. Alapértelmezés: egyetlen 0.6.5 kiadás mindennel, ami a kapukon átment. Ha a worker-szakasz elmarad, vagy a T6 kapun O1 a döntés, a 0.6.5 csak a GUI-bontást tartalmazza, és a worker-bontás külön, a gazda által elnevezett, tervezett kiadásba kerül.
- **D6 – a mozgatás A6-kivétele (csak a writer-szakaszra): elfogadva.** A writer-törzsben csak (R-a) a T1 leltárban névszerint felsorolt hívások modul-minősítése (`név(...)` → `modul.név(...)`) és (R-b) az állapotírás átírása (`global TARGET_MODIFIED` + értékadás → `protocol.TARGET_MODIFIED = …`) engedett. Bizonyíték: a writer AST-je a zárt szabálylista szerinti normalizálás után egyezik a `v0.6.0` változatával; a hat golden fájl változatlan; a writer-ujjlenyomat tesztek és a patch-audit zöld. Minden más változtatás A6-kapu.
- **D7 – a DE-tesztmátrix helye: elfogadva.** A teljes DE-mátrix (KDE Plasma, GNOME, XFCE, Cinnamon, MATE, LXQt × világos/sötét × X11/Wayland, ahol elérhető) a GUI-szakasz végén, a T5-ben fut; a telepített build és a worker indulásának ellenőrzése a végleges buildön, a T10 végén. Ez a gazda 2026-11-29-i döntését („a teljes mátrix a 4. szakaszban”) módosítja.

### A munkaleírás kiegészítései (a gazda, 2026-12-01)

- **K1. Root integrációs tesztek és patch-pontok.** A `tests/integration` loop-tesztjei rootként importálják a worker-t, és a `worker` névtéren patchelnek (`lsblk_tree`, `emit`, `read_iso_volume_label`, `TARGET_MODIFIED`, `OUTPUT_BROKEN`). A `patch_audit` rootként nem fut, ezért ezeket nem fedi. A T1 tesztfelület-leltára a `tests/integration`-t is tartalmazza; a T7–T9 költöztetésnél ezek a patchek a definíció helyére kerülnek, és egy nem root AST-ellenőrzés (a `test_module_boundaries` része vagy külön teszt) őrzi, hogy az integrációs tesztek patch-céljai a definíció modulján vannak, a `TARGET_MODIFIED`/`OUTPUT_BROKEN` patch a `protocol` modulon.
- **K2. A rögzített útvonal-szabály hatóköre.** A D4/O2 rögzített útvonal-szabálya a privilegizált belépési pontra (`worker.py` `main`, a wrapperen át) vonatkozik; a tesztek közvetlen modulimportja (egység- és root integrációs tesztek, a repóból) nem a belépési ponton át fut, ezért nem esik alá. A `worker.py` modulszintű importja nem tölthet be saját csomagot; a csomag betöltése csak a `main`-ben, az önellenőrzés után történik.
- **K3. G3 és a feltételes `msg_id`.** *(Javítva 2026-12-01, a gazda döntése; korábban: „A 41 literál `msg_id` közül kettő…”.)* 42 különböző literál `msg_id`, ebből kettő egy feltételes kifejezés két ága (`"worker.raw.done_verified" if verify else "worker.raw.done"`); a szkenner az `IfExp` mindkét ágát számolja, ahogy most is.
- **K4. A `diagnostics.py` és az i18n-szkenner.** A `diagnostics.py` nem tartalmaz felhasználói szöveget (a párbeszédablak szövegei `tr()`-rel az `app.py`-ban vannak). A T1 ezt méréssel rögzíti; a T2-ben a `diagnostics.py` bekerül a `test_i18n` `GUI_SOURCES` listájába (0 elemmel), hogy egy jövőbeli szöveg ne csússzon át.

*Mérési megjegyzés a K3-hoz (Claude Code, 2026-12-01, `e6b0460`, csak olvasás; a gazda 2026-12-01-jén ezt fogadta el, a K3 és a G3 javítva):* a `tests/test_messages.py` `emit_calls()` függvénye a `worker.py`-ban 46 `emit()`-hívást talál, és 47 bejegyzést ad vissza (a feltételes `msg_id` két ága két bejegyzés). A különböző literál `msg_id`-k száma 42: 40 közvetlen literál és a feltételes kifejezés két ága (`worker.raw.done_verified`, `worker.raw.done`), amelyek máshol nem szerepelnek. A munkaleírás korábbi 41-es értéke ettől eggyel eltért.

### Szakaszkapu (minden szakasz végén, mielőtt a pipa bekerül)

| # | Ellenőrzés | Elvárás |
|---|---|---|
| G1 | Teljes egységteszt | zöld; külön számolva: forrásbeli `def test_`, összegyűjtött, lefuttatott, kihagyott, `setUpClass` hiba; a hivatalos érték a v0.6.0 CI-ja; a T1 tesztleltárhoz képest minden eltűnő vagy átnevezett azonosító indokolt; a kihagyások és a hibák száma nem nő |
| G2 | Golden fájlok | `git diff v0.6.0 -- tests/fixtures/writer_fingerprints` üres, a hat sha256 egyezik; bármelyik változása azonnali megállás és A6 |
| G3 | Worker-üzenetek | 46 `emit()` hívás, 42 különböző literál `msg_id` (40 közvetlen és egy feltételes kifejezés két ága); a halmaz azonos a v0.6.0-val; az AST-szkenner az `emit(...)`, a `protocol.emit(...)` és a `_bootstrap_emit(...)` alakot is ugyanazon üzenetemittáló eseményként számolja; az összeg 46 *(javítva 2026-12-01, a gazda döntése)* |
| G4 | Szkennerek | az i18n-szkenner által talált szövegek és a régi lista elemei pontosan egyeznek; a `LEGACY_LIMIT` nem nő; az új modulok a szkennerek hatókörében vannak (a vágással azonos commitban) |
| G5 | `patch_audit` | minden 1. osztályú patch-célra zöld (a negatív kontroll elbukik az elvárt módon); a 2. osztály eredménye itt jelentve; besorolatlan cél nem maradhat |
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

### Mérőszámok

A kiinduló értékeket (a v0.6.0 `main` CI-futása és a fejlesztői gép, külön oszlopban), a tesztfelület-leltárt és a függőségi mátrixot a T1 rögzíti ide.

### Jóváhagyott és dokumentált eltérések a munkaleírástól

- **Re-export nincs (a gazda döntése, 2026-12-01, D2):** a 2026-11-29-i vázlat „a `worker.py` kompatibilitási re-exportja csak átmeneti lehet” szabálya helyett egyáltalán nincs csak-teszt-célú újraexport.
- **A DE-mátrix helye (a gazda döntése, 2026-12-01, D7):** a 2026-11-29-i döntés („a teljes mátrix a 4. szakaszban”) helyett a T5-ben; a végleges buildön a telepített indítás ellenőrzése (T10, R9).
- **CHANGELOG (a gazda döntése, 2026-12-01, D3):** feladatonkénti `Unreleased`-sor helyett egyetlen kiadási sor; a munkaterületi útmutató ide vonatkozó sora a gazda jóváhagyásával módosul.

### Fizikai és kézi tesztek (a gazda végzi, eldobható adathordozón; csak az ő visszajelzése alapján pipálva)

- [ ] **R1** (T5). A telepített build indul, polkit-jelszókérés, 880×550 minimum, világos/sötét, ikon az ablakban és a tálcán (KDE Plasma/Wayland).
- [ ] **R2** (T5). Meghajtó eltűnése és visszakerülése, nincs automatikus váltás (az F13 1–4. és 6–7. lépése).
- [ ] **R3** (T5). Írás és megszakítás közben; ablakbezárás művelet közben; Ctrl+C a terminálból; a worker befejezése utáni állapot.
- [ ] **R4** (T5, D7). DE-mátrix a 0.4.0 pontjaival a hat asztali környezetben.
- [ ] **R5** (T9). Linux RAW írás visszaolvasással, indítás UEFI-ből.
- [ ] **R6** (T9). Windows UEFI írás, a GPT-elrendezés ellenőrzése (`sfdisk -d`, `GUID:63`), indítás Secure Boot-os gépen a Setup lemezválasztójáig.
- [ ] **R7** (T9). Windows Legacy írás ugyanarra a pendrive-ra (`wipefs`: csak `dos`, `gpt` nincs; `sfdisk -d`: `label: dos`, `type=7`, `bootable`), Legacy indítás a lemezválasztóig.
- [ ] **R8** (T7 és T10). Forrás/cél ütközés két pendrive-val (az F5+F7 mintája) és egy sikeres írás.
- [ ] **R9** (T10). Telepítés, frissítés, eltávolítás, újratelepítés (az F15 mintája); a végleges buildön a telepített worker tényleges indulása a rögzített útvonalon.

A kötelező REGRESSION_CHECKLIST-pontok szűkítése a kiadás előtt a megszokott módon készül (a Claude Code a diff alapján javasol, a gazda jóváhagyja).

### Kiadási kapu (0.6.5)

- [ ] A D1–D7 kapuk lezárva, a döntések ebben a fájlban *(a D1–D3 és a D5–D7 elfogadva, a D4 a T6-nál dől el)*.
- [ ] Minden elvégzett szakasz szakaszkapuja (G1–G11) zöld, az értékek ebben a fájlban.
- [ ] A hat golden fájl bájtra azonos a v0.6.0-val; a writer-viselkedés változatlan (A1–A6).
- [ ] A GUI képpontra azonos a v0.6.0-val a mért állapotokban; az R1–R4 a gazdától rögzítve.
- [ ] Worker-bontás esetén: R5–R9 a gazdától, az önellenőrzés negatív tesztjei zöldek, az INVARIANTS B2 a gazda jóváhagyott szövegével.
- [ ] A CI zöld, a root-integrációs készlet kihagyás nélkül zöld, a telepített példány a repóval egyezik.
- [ ] Minden dokumentum EN/HU párja egyezik; a LESSONS-javaslatok a gazda döntése szerint.

### Későbbre halasztva

- A 0.4.0-ból nyitva maradt halasztott tételek: [docs/history/0.4.0.md](history/0.4.0.md), „Későbbre halasztva”.
- A 0.5.0 szakasza: [docs/history/0.5.0.md](history/0.5.0.md); a 0.6.0 szakasza: [docs/history/0.6.0.md](history/0.6.0.md) (a halasztott tételek: a worker létezés-ellenőrzése, a GUI-oldali forrás/cél ütközésfelismerés és a rendszerkönyvtárak módja a 0.7.0-ba, az `LC_ALL=C` a worker parancsainál a 0.8.0-ba, a 95%-os várakozás mondata a felhasználói útmutatóba).
- A 0.6.5 nem-céljai (fent) külön feladatok, saját döntéssel.
