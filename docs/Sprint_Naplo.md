# Fejlesztési Napló és Sprint Eredmények
## RISC-V Soft-Core + AXI Hardveres Gyorsító Diplomamunka

Ez a dokumentum a projekt lépésről lépésre történő fejlesztési történetét, a sprintek eredményeit, a technikai beállításokat és az elhárított hibákat rögzíti, hogy a projektbe bárki (konzulens, bíráló vagy új fejlesztő) azonnal és zökkenőmentesen be tudjon kapcsolódni.

---

## Tartalomjegyzék
1. [Sprint 0 – Rendszerterv és Specifikáció (✅ Kész)](#sprint-0--rendszerterv-és-specifikáció)
2. [Sprint 1 – Fejlesztői Környezet, Toolchain és Vivado Bring-up (✅ Kész)](#sprint-1--fejlesztői-környezet-toolchain-és-vivado-bring-up)
3. [Sprint 2 – Szimulációs Bring-up és Bare-metal Szoftver (✅ Kész)](#sprint-2--szimulációs-bring-up-és-bare-metal-szoftver)
4. [Sprint 3 – Megszakításkezelés és Rendszerstabilitás (✅ Kész)](#sprint-3--megszakításkezelés-és-rendszerstabilitás)
5. [Sprint 4 – AXI4-Lite Slave Vezérlő- és Státuszregiszter Modul (✅ Kész)](#sprint-4--axi4-lite-slave-vezérlő--és-státuszregiszter-modul)
6. [Sprint 5 – Wishbone ↔ AXI4-Lite Híd és SoC Integráció (✅ Kész)](#sprint-5--wishbone--axi4-lite-híd-és-soc-integráció)
7. [Sprint 6 – AXI4-Stream Interfészek és FIFO Adatút (🔄 Folyamatban)](#sprint-6--axi4-stream-interfészek-és-fifo-adatút)
8. [Sprint 7 – Fixpontos Q8.8 Mátrixszorzó Architektúra és Referenciamodell (🔄 Folyamatban)](#sprint-7--fixpontos-q88-mátrixszorzó-architektúra-és-referenciamodell)

---

## Sprint 0 – Rendszerterv és Specifikáció
*Időszak: 2026. október · Státusz: ✅ KÉSZ ÉS LEZÁRVA*

### 1. Célkitűzés
A diplomamunka pontos matematikai, funkcionális és hardveres specifikációjának rögzítése a tényleges kódolás előtt.

### 2. Meghozott architekturális döntések
- **Célplatform:** Xilinx Artix-7 FPGA család (`xc7a35tcsg324-1`, pl. Digilent Basys 3 / Arty A7 / Nexys A7).
- **Fejlesztőkörnyezet:** AMD / Xilinx Vivado ML Standard 2023.2 (ingyenes licenc).
- **Processzormag:** Potato RV32I nyílt forráskódú, tiszta VHDL mag (5 fokozatú futószalag, Wishbone busz).
- **Gyorsító felépítése:**
  - Fixpontos mátrixszorzó ($C = A \times B$, ahol $N \in \{4, 8, 16\}$).
  - Számábrázolás: **Q8.8 fixpontos** (16 bit: 1 előjel, 7 egész, 8 tört).
  - Túlcsordulásvédelem: **40 bites belső akkumulátor**, telítéses kerekítéssel.
- **Buszhálózat:**
  - Wishbone Master (CPU) $\rightarrow$ Wishbone $\leftrightarrow$ AXI4-Lite híd $\rightarrow$ Gyorsító vezérlőregiszterek (`0xC000_6000`).
  - Adatátvitel: AXI4-Stream TX/RX adatút memóriába képezett FIFO-val (`0xC000_7000`).
  - Megszakítás: A gyorsító `Done` jele a processzor **IRQ 5** vonalára van kötve.

### 3. Elkészült dokumentumok és anyagok
- Részletes specifikáció: [`docs/Rendszerterv_es_Specifikacio.md`](Rendszerterv_es_Specifikacio.md)
- Fejlesztési ütemterv: [`docs/Fejlesztési_terv.md`](Fejlesztési_terv.md)
- Rendszer blokkvázlat: [`docs/images/soc_blokkdiagram.png`](images/soc_blokkdiagram.png)

---

## Sprint 1 – Fejlesztői Környezet, Toolchain és Vivado Bring-up
*Időszak: 2026. október · Státusz: ✅ KÉSZ ÉS LEZÁRVA*

### 1. Célkitűzés
A teljes Windows-alapú fejlesztői lánc (RISC-V cross-compiler, szimulátor, szintézis környezet) felállítása, a referencia SoC Vivado projektjének létrehozása és a szimuláció sikeres lefuttatása.

### 2. Telepített és beállított eszközök
1. **RISC-V GCC Cross-Compiler:**
   - Csomag: `xPack GNU RISC-V Embedded GCC 13.2.0-2` (Windows 64-bit).
   - Telepítési hely: `D:\tools\riscv-gcc\xpack-riscv-none-elf-gcc-13.2.0-2\bin`
   - Parancs: `riscv-none-elf-gcc` (PATH-hoz adva).
2. **Build segédeszköz:** `GNU Make 3.81` (`C:\Program Files (x86)\GnuWin32\bin\make.exe`).
3. **Hardvertervező (EDA):** `AMD Vivado ML Standard 2023.2` (`C:\Xilinx\Vivado\2023.2`).
4. **Alap kódbázis:** Potato processzor klónozva a `vendor/potato/` könyvtárba.

### 3. Szoftveres fordítási teszt
Lefordítottuk a `vendor/potato/software/hello` mintaprogramot a cross-compilerrel:
```powershell
make -C vendor/potato/software/hello TARGET_PREFIX=riscv-none-elf
```
Eredmény: A `hello.elf` és `hello.bin` hiba nélkül legenerálódott (méret: 434 bájt text szekció).

### 4. A Vivado 2023.2 projekt összeállítása
- **Projekt helye:** `vivado_project/potato_soc_thesis/`
- **Céleszköz:** `xc7a35tcsg324-1`
- **Hozzáadott források:**
  - `vendor/potato/src/*.vhd` (CPU mag, ALU, CSR, dekóder, register file)
  - `vendor/potato/soc/*.vhd` (UART, Timer, GPIO, Interconnect, RAM)
  - `vendor/potato/example/toplevel.vhd` (Top-level modul)
  - `vendor/potato/example/aee_rom_wrapper.vhd` (Boot ROM illesztő)
  - `vendor/potato/example/arty.xdc` (Fizikai kényszerek)
  - `vendor/potato/example/tb_toplevel.vhd` (Szimulációs testbench)
- **Generált Xilinx IP-k (IP Catalog):**
  - **`clock_generator` (Clocking Wizard):** 100 MHz bejövő órajelből 50 MHz-es `system_clk` előállítása, aktív alacsony reset (`resetn`) és PLL `locked` jellel.
  - **`aee_rom` (Block Memory Generator):** 32 bites, 4096 szavas (16 KB) Single-Port ROM a boot kód számára.

### 5. Megoldott technikai problémák és hibaelhárítás (Troubleshooting)
A projekt felépítése során három kritikus illesztési hibát azonosítottunk és hárítottunk el:

1. **Hiányzó ROM wrapper:**
   - *Tünet:* A `toplevel` alatt az `aee_rom` kérdőjellel (`?`) jelent meg.
   - *Ok:* Az `example/aee_rom_wrapper.vhd` fájl nem került be a projektbe, ami a híd a toplevel és az IP között.
   - *Megoldás:* A fájl hozzáadása a Design Sources forrásokhoz.
2. **Block Memory Generator `ena` láb eltérés:**
   - *Hibaüzenet:* `ERROR: [VRFC 10-3353] formal port 'ena' has no actual or default value`.
   - *Ok:* A Vivado 2023.2 alapértelmezésben generál egy `ena` engedélyező lábat a ROM-ra, amit a 2016-os Potato wrapper nem kötött be.
   - *Megoldás:* Az `aee_rom` IP testreszabásánál a *Port A Options* fülön az *Enable Port Type* átállítása **`Always Enabled`**-re.
3. **Clocking Wizard bemeneti portnév eltérés:**
   - *Hibaüzenet:* `ERROR: [VRFC 10-719] formal port/generic <clk> is not declared in <clock_generator>`.
   - *Ok:* A Clocking Wizard a bemenetet `clk_in1`-nek nevezi el, miközben a `toplevel.vhd` 295. sora `clk => clk`-t várt.
   - *Megoldás:* A `toplevel.vhd` 295. sorában a port hozzárendelés átírása: **`clk_in1 => clk`**.

### 6. Verifikáció és szimuláció
A javítások után elindítottuk a viselkedési szimulációt (*Run Behavioral Simulation*). A Vivado XSIM fordítója (`xvhdl`) és elaborátora (`xelab`) hiba nélkül lefutott, és sikeresen megnyílt a hullámforma ablak (`xsim`), befejezve a hardveres bring-up első fázisát.

### 7. Git konfiguráció
Létrehoztuk a projekt gyökerében a [`.gitignore`](../.gitignore) fájlt, amely kiszűri a gigabájtos ideiglenes Vivado futási mappákat (`*.runs/`, `*.sim/`, `*.cache/`, `*.hw/`), és tiszta forrásállapotot tart a repóban.

---

## Sprint 2 – Szimulációs Bring-up és Bare-metal Szoftver
*Státusz: ✅ KÉSZ ÉS LEZÁRVA*

### 1. Célkitűzés
Valódi bare-metal C program futtatása a Vivado szimulátorban a Potato RV32I processzoron, a soros porti kimenet automatikus ellenőrzése egy VHDL-be épített virtuális UART snifferrel, valamint az Artix-7 hardveres erőforrás-kihasználtság elemzése offline szintézissel.

### 2. A megoldott legfontosabb probléma: Memóriatérkép eltérés (RAM vs. ROM)
Az első szimulációs kísérlet során a szimuláció lefutott, de a Tcl konzol üres maradt. A mélyreható hibakeresés a következő okot tárta fel:
- **Tünet:** A szimuláció lefutása után nem jelent meg karakter a Tcl konzolon.
- **Ok:** A Potato SoC processzormagjának reset vektora (`RESET_ADDRESS`) a memóriatérkép tetejére, az **`aee_rom`** területére (`0xffff8000`) mutat. Az alapértelmezett `vendor/potato/software/hello/Makefile` viszont a `potato.ld` linker scriptet használta, amely a kódot és a `.rodata` szekciót (benne a `"Hello world\r\n"` konstans szöveggel) a **RAM** `0x00000000` címére linkelte (arra az esetre, ha soros bootloader töltené be).
- **A processzor viselkedése:** A mag a ROM-ból elindulva belépett a `main()`-be, de a szöveget a RAM `0x000001a4` címéről próbálta beolvasni. Mivel a szimuláció kezdetén a RAM üres (csupa 0), a processzor azonnal lezáró nullát (`\0`) olvasott, a sztringet üresnek hitte, és egyetlen karakter kiküldése nélkül azonnal terminált (`wfi`).
- **Megoldás:** A `hello` tesztprogramot a `bootloader.ld` linker szkripttel és `-DCOPY_DATA_TO_RAM` kapcsolóval fordítottuk le, így mind az utasítások, mind a sztringkonstans közvetlenül a ROM memóriaterületére (`0xffff8000`) került:
  ```powershell
  # main és startup lefordítása a ROM címekre
  riscv-none-elf-gcc -c -o vendor/potato/software/hello/main_rom.o -march=rv32i_zicsr -Os -ffreestanding -fno-builtin -Ivendor/potato -Ivendor/potato/libsoc vendor/potato/software/hello/main.c
  riscv-none-elf-gcc -DCOPY_DATA_TO_RAM -c -o vendor/potato/software/hello/start_rom.o -march=rv32i_zicsr -Os -ffreestanding -fno-builtin -Ivendor/potato -Ivendor/potato/libsoc vendor/potato/software/start.S
  riscv-none-elf-gcc -o vendor/potato/software/hello/hello_rom.elf -march=rv32i_zicsr -nostartfiles "-Wl,-m,elf32lriscv" --specs=nosys.specs "-Wl,--no-relax" "-Wl,--gc-sections" "-Wl,-Tvendor/potato/software/bootloader/bootloader.ld" vendor/potato/software/hello/main_rom.o vendor/potato/software/hello/start_rom.o
  riscv-none-elf-objcopy -j .text -j .data -j .rodata -O binary vendor/potato/software/hello/hello_rom.elf vendor/potato/software/hello/hello_rom.bin
  python scripts/bin2hex.py vendor/potato/software/hello/hello_rom.bin vendor/potato/software/hello/hello_rom.hex vendor/potato/software/hello/hello_rom.coe
  ```
- **Eredmény:** Létrejött a [`vendor/potato/software/hello/hello_rom.coe`](../vendor/potato/software/hello/hello_rom.coe), amelyben a gépkód és a kiírandó szöveg egyaránt az `aee_rom` belső inicializációs vektorát képezi.

### 3. A Virtuális UART Vevő (Testbench)
A soros kimenet szimulációs megjelenítéséhez a `tb_toplevel.vhd` testbench-et kibővítettük egy automatikus UART lehallgató folyamattal (`uart_monitor`):
- **Baud-ráta időzítés:** 50 MHz-es rendszerórajel és 115200 baud mellett az 1 bit átviteli ideje:
  $$T_{bit} = \frac{1}{115200} \approx 8681\text{ ns}$$
- **Működése:** A folyamat figyeli az `uart0_txd` vonal lefutó élét (Start bit), a bit közepére ugrik ($4340\text{ ns}$), majd 8 bitidő múlva beolvassa a 8 adatbitet (LSB first).
- **Konzolra írás:** A vett bájtokból karaktereket képez, és újsor (`LF`) észlelésekor a `std.textio` csomag `writeline()` eljárásával közvetlenül a Vivado Tcl konzolra írja a szövegsort.

### 4. Szimulációs Eredmény (Verifikáció)
Az `aee_rom` IP frissítése (`hello_rom.coe`) és a szimuláció újraindítása (`relaunch_sim`) után kiadott `run 5 ms` parancsra a Vivado Tcl konzolon sikeresen megjelent a várt üzenet:

```text
run 5 ms
Hello world
run: Time (s): cpu = 00:00:07 ; elapsed = 00:00:35 . Memory (MB): peak = 3683.078 ; gain = 0.000
```

#### Szimulációs hullámforma és konzol kimenet:
![Hello World Vivado Szimuláció](images/hello_world.png)

#### A szimulációs hullámforma részletes analízise:
1. **Órajel és reset:** A `clk` 100 MHz-en indul (10 ns periódus), a `reset_n` alacsony szintről a 4. ciklusban magasba vált, aktiválva az órajelgenerátort és a processzormagot.
2. **Soros adatcsomagok az `uart0_txd` vonalon:** 
   - A jel a reset alatt inaktív magas (`'1'`).
   - A C program indulása után, kb. $50\ \mu\text{s}$-nál megindul a soros átvitel: a hullámformán tisztán kivehető a **13 egymást követő UART bájtkeret** (a `"Hello world\r\n"` 13 karaktere).
   - Mindegyik keret egy aktív alacsony (`'0'`) Start bittel kezdődik, amit a 8 adatbit, majd az aktív magas (`'1'`) Stop bit követ.
3. **Átviteli idő:** A sárga kurzor a hullámforma végénél pontosan $1\,131.75\ \mu\text{s}$-nál ($1.13\text{ ms}$) áll, ami pontosan egyezik az elméleti számítással:
   $$13\text{ karakter} \times 10\text{ bit} \times 8.68\ \mu\text{s/bit} \approx 1.13\text{ ms}$$
4. **Hardveres igazolás:**
   - A Potato RV32I processzormag hardveres resetje tiszta, az utasításbeolvasás az `aee_rom`-ból azonnal megindul.
   - A C kód inicializációja lefut, beállítja az 50 MHz-es órajelhez tartozó UART osztót (értéke: 26).
   - A processzor a Wishbone buszon keresztül sikeresen írja a soros adó FIFO regiszterét.
   - A virtuális UART vevő pontosan és torzításmentesen rekonstruálja a soros adatfolyamot, és a Tcl konzolra írja a szöveget.

---

### 5. Szintézis Eredmények és Erőforrás-kihasználtság (Artix-7 XC7A35T)
A szintézis hiba és kritikus figyelmeztetés nélkül lefutott (`0 Errors`, `0 Critical Warnings`). A Vivado Utilization Report alapján az alábbi hardveres erőforrás-kihasználtságot kaptuk:

| Erőforrás típus | Felhasznált | Elérhető (XC7A35T) | Kihasználtság (%) | Értékelés a diplomamunkához |
| :--- | :---: | :---: | :---: | :--- |
| **Slice LUT** (Kombinációs logika) | **3 238** | 20 800 | **15.57 %** | Bőséges szabad kapacitás (~84%) az AXI buszokhoz és vezérléshez |
| **Slice Register / FF** (Flip-Flop) | **1 985** | 41 600 | **4.77 %** | Kiváló tartalék (~95%) a futószalag regiszterekhez |
| **Latch** (Nem szinkron tároló) | **0** | 41 600 | **0.00 %** | **Tiszta szinkron dizájn**, nincsenek nem szándékolt latchek |
| **Block RAM (RAMB36E1)** | **36** | 50 | **72.00 %** | A Potato alapértelmezett 128 KB RAM-ja; a gyorsító FIFO-ihoz marad 14 csempe |
| **DSP48E1 Szelet** (Hardveres szorzó) | **0** | 90 | **0.00 %** | **Mind a 90 DSP szabadon áll** a tervezendő fixpontos gyorsítónak! |

### 6. Összegzés és Mérföldkő Eredmény
1. A Potato RV32I soft-core processzor és SoC környezete stabilan és helyesen szimulálható Windows környezetben.
2. A virtuális UART sniffer révén kényelmes, automatikus tesztelési felületünk van a bare-metal C kódokhoz.
3. A szintézis megerősítette, hogy az FPGA bőséges erőforrásokkal várja az AXI alrendszer és a hardveres gyorsító megvalósítását.

---

## Sprint 3 – Megszakításkezelés és Rendszerstabilitás
*Státusz: ✅ KÉSZ ÉS LEZÁRVA*

### 1. Célkitűzés
A RISC-V Machine-mode (M-mode) hardveres megszakításkezelésének és trap logikájának megvalósítása és verifikálása a Potato soft-core processzoron, felkészítve a rendszert a későbbi AXI hardveres gyorsító befejezés-megszakításának (IRQ 5 - Accelerator Done) stabil fogadására.

### 2. A tesztprogram felépítése (`software/timer_test/`)
Egy dedikált, a `vendor/potato` submodule-tól független, saját felső szintű `software/timer_test/` könyvtárban lévő mérőszoftvert hoztunk létre:
- **`main.c`:**
  - UART0 inicializálása (115200 baud @ 50 MHz).
  - Timer0 felkonfigurálása 2.0 ms-os periódusra (`TIMER_MS_TO_TICKS(2)` = 100 000 órajelciklus @ 50 MHz, $100\,000 \times 20\text{ ns} = 2\text{ ms}$).
  - Megszakítások engedélyezése: platform IRQ 0 engedélyezése a `mie` CSR regiszter 24. bitjén (`potato_enable_irq(0)`), majd globális engedélyezés az `mstatus` regiszter MIE bitjén (`potato_enable_interrupts()`).
  - Főciklus: energiatakarékos alvás `wfi` (Wait For Interrupt) utasítással a megszakítások érkezéséig.
- **`exception_handler()` (Trap Handler C rutin):**
  - A `cause` regiszter vizsgálata: ellenőrzi a legfelső bitet (Interrupt jelző) és az IRQ forrást (`PLATFORM_IRQ_TIMER0`).
  - **Hardveres nyugtázás (ACK):** A számláló nullázása és újraindítása (`timer_clear(&timer0)`), amely azonnal `'0'`-ba ejti vissza a hardveres `irq` vonalat.
  - Sorszámozott diagnosztikai üzenet küldése a soros konzolra (`[IRQ 0] Timer tick: X`).
- **`Makefile`:** A szoftver közvetlenül a ROM memóriaterületére (`0xffff8000`) linkelve készül (`bootloader.ld`).

### 3. Időzítési analízis és méretezés
A szimuláció során az időzítés matematikai pontossággal igazolta a működést:
1. **Bevezető szöveg átvitele:** A 92 karakteres nyitóüzenet kiküldése 115200 baud mellett $92 \times 86.8\ \mu\text{s} \approx 7.99\text{ ms}$-ot vett igénybe a szimulált időben.
2. **Timer indítás:** A processzor $t \approx 7.99\text{ ms}$-nál lépett ki a nyitóüzenetből és indította el a hardveres timert.
3. **Periodikus megszakítások:** A 2.0 ms-os ciklusidőnek megfelelően:
   - **1. Megszakítás (Tick 1):** $t \approx 7.99\text{ ms} + 2.0\text{ ms} \approx \mathbf{10.0\text{ ms}}$
   - **2. Megszakítás (Tick 2):** $t \approx 10.0\text{ ms} + 2.0\text{ ms} \approx \mathbf{12.0\text{ ms}}$
   - **3. Megszakítás (Tick 3):** $t \approx 12.0\text{ ms} + 2.0\text{ ms} \approx \mathbf{14.0\text{ ms}}$

### 4. Szimulációs Eredmény (Vivado XSIM)
A `run 15 ms` parancs lefutása után a Vivado Tcl konzolon és a hullámforma ablakban hibátlanul megjelent a teljes folyamat:

```text
relaunch_sim: Time (s): cpu = 00:00:01 ; elapsed = 00:00:07 . Memory (MB): peak = 2578.770 ; gain = 0.000
run 15 ms

=== Potato RISC-V Timer IRQ Test ===
Timer0 configured (2 ms period). Enabling IRQ...
[IRQ 0] Timer tick: 1
[IRQ 0] Timer tick: 2
[IRQ 0] Timer tick: 3
run: Time (s): cpu = 00:00:13 ; elapsed = 00:01:48 . Memory (MB): peak = 2578.770 ; gain = 0.000
```

#### Szimulációs hullámforma és konzol kimenet:
![Timer Megszakítás Vivado Szimuláció](images/timer.png)

#### A hullámforma részletes analízise (Időzítési verifikáció):
1. **$0.0\text{ ms} \rightarrow 8.0\text{ ms}$ (Nyitóüzenet átvitele):** 
   - Az `uart0_txd` vonalon sűrű, folyamatos adatcsomagok láthatók, amíg a processzor a 92 karakteres nyitó szöveget kiküldi a soros vonalra.
2. **$8.0\text{ ms} \rightarrow 10.0\text{ ms}$ (Első csendes szakasz - Várakozás az IRQ-ra):** 
   - A szöveg lefutása után a processzor elindítja a Timer0-t és `wfi` (Wait For Interrupt) utasítással alvó állapotba kerül.
   - Az `uart0_txd` vonal inaktív magas (`'1'`) szintre áll be pontosan **2.0 ms időtartamra**, miközben a számláló a háttérben növekszik.
3. **$10.0\text{ ms}$ (1. Megszakítás - Tick 1):** 
   - A Timer eléri a 100 000 ciklust, a processzor belép a trap handlerbe, törli az időzítőt és kiküldi az `[IRQ 0] Timer tick: 1` üzenetet (jól látható, diszkrét UART adatcsomag).
4. **$12.0\text{ ms}$ és $14.0\text{ ms}$ (2. és 3. Megszakítás - Tick 2 és 3):** 
   - A megszakítások pontosan a beállított 2.0 ms-os intervallumokban ismétlődnek, igazolva a hardveres periodikus újrainicializálást és a megszakítási lánc teljes stabilitását.

### 5. Mérföldkő Eredmény és Értékelés
A **Sprint 3 100%-ban sikeresen lezárult**:
1. **Hardveres trap mechanizmus:** A Potato processzor csővezetéke hardveresen hibátlanul kezeli a külső aszinkron megszakításokat, elágazik az `mtvec` címre, majd `mret` után visszaáll a megszakított programpontra.
2. **Kontextusmentés:** A `start.S` által végzett teljes regisztermentés és visszaállítás stabil, egymás után 3 egymást követő megszakítás alatt sem lépett fel regisztersérülés vagy veremtúlcsordulás.
3. **Készenlét az AXI gyorsítóhoz:** A megszakítási lánc validálva van; a későbbi mátrixszorzó gyorsító `Done` megszakítása (IRQ 5) pontosan ugyanezen a megbízható infrastruktúrán fog futni.

---

## Sprint 4 – AXI4-Lite Slave Vezérlő- és Státuszregiszter Modul
*Státusz: ✅ KÉSZ ÉS LEZÁRVA*

### 1. Célkitűzés
Belépés a **Fázis 2-be (AXI Buszinterfész tervezése)**: a saját tervezésű hardveres mappa-struktúra (`rtl/axi/`, `rtl/accelerator/`, `tb/`) kialakítása, valamint a mátrixszorzó gyorsító **ARM AMBA AXI4-Lite Slave vezérlő- és státuszregiszter bankjának** ([`rtl/axi/axi4_lite_slave_ctrl.vhd`](../rtl/axi/axi4_lite_slave_ctrl.vhd)) megtervezése és önálló, önellenőrző testbench-ben ([`tb/tb_axi4_lite_slave_ctrl.vhd`](../tb/tb_axi4_lite_slave_ctrl.vhd)) történő verifikálása.

### 2. Megvalósított architektúra és Regisztertérkép (`rtl/axi/axi4_lite_slave_ctrl.vhd`)
A modul teljes mértékben implementálja az AMBA AXI4-Lite protokoll 5 független csatornáját (`AR`, `R`, `AW`, `W`, `B`) `VALID`/`READY` kézfogással és `OKAY ("00")` válaszjelzéssel. A regiszterek címdekódolása a bájtcím `addr(3 downto 2)` bitjei alapján történik:

| Offset | `addr(3:2)` | Regiszter neve | Típus | Alapérték (Reset) | Funkció és Bitek |
| :---: | :---: | :--- | :---: | :---: | :--- |
| **`0x00`** | `"00"` | **`ACCEL_CR`** (`reg_cr`) | R/W | `0x0000_0000` | **Bit 0 (`START`):** Auto-clear (1 órajeles indítóimpulzus az `accel_start_out` lábon)<br>**Bit 1 (`RESET`):** Szoftveres gyorsító-reset (`accel_reset_out`)<br>**Bit 2 (`IE`):** Megszakítás-engedélyezés (Interrupt Enable) |
| **`0x04`** | `"01"` | **`ACCEL_SR`** (`reg_sr`) | R | `0x0000_0000` | **Bit 0 (`BUSY`):** `accel_busy_in`<br>**Bit 1 (`DONE`):** Tárolt (`sticky`) `done_flag`, amely `accel_done_in = '1'`-re bebillen, és új `START`/`RESET` hatására törlődik<br>**Bit 2 (`ERR_OVF`):** `accel_err_ovf_in` |
| **`0x08`** | `"10"` | **`ACCEL_DIM`** (`reg_dim`) | R/W | `0x0000_0004` | **Bit [7:0]:** Mátrixdimenzió ($N \in \{4, 8, 16\}$), kivezetve az `accel_dim_out` portra |
| **`0x0C`** | `"11"` | **`ACCEL_CYCLES`** (`reg_cycles`) | R | `0x0000_0000` | **Bit [31:0]:** A legutóbbi mátrixszorzás hardveres órajelciklus-száma (`accel_cycles_in`) |

A modul megszakításkimenete (`irq_out`) kombinációsan `irq_out <= done_flag and reg_cr(2)` formában áll elő, amely közvetlenül a Potato SoC `irq(5)` bemenetére lesz köthető.

### 3. Önellenőrző Testbench és Szimulációs Eredmények (`tb/tb_axi4_lite_slave_ctrl.vhd`)
A testbench `axi_write` és `axi_read` eljárásokkal, valamint `assert` ellenőrzésekkel 5 egymást követő tesztesetben vizsgálta a modult 50 MHz-es (`20 ns`) órajel mellett:

```text
Note: 1. TESZT OK: Reset utani alapertelmezett ACCEL_DIM = 4.
Time: 210 ns  Iteration: 1  Process: /tb_axi4_lite_slave_ctrl/stim_proc
Note: 2. TESZT OK: ACCEL_DIM iras es visszaolvasas (N=8) sikeres.
Time: 370 ns  Iteration: 1  Process: /tb_axi4_lite_slave_ctrl/stim_proc
Note: 3. TESZT OK: START impulzus (1 orajel auto-clear) es IE bit mukodese helyes.
Time: 510 ns  Iteration: 1  Process: /tb_axi4_lite_slave_ctrl/stim_proc
Note: 4. TESZT OK: ACCEL_SR (BUSY/DONE), ACCEL_CYCLES es irq_out mukodese helyes.
Time: 790 ns  Iteration: 1  Process: /tb_axi4_lite_slave_ctrl/stim_proc
Note: 5. TESZT OK: Uj START hatasara a DONE flag es az IRQ torlodott.
Time: 891 ns  Iteration: 0  Process: /tb_axi4_lite_slave_ctrl/stim_proc
Note: =========================================================
Note: MINDEN AXI4-LITE SLAVE TESZT SIKERESEN LEFUTOTT (PASS)!
Note: =========================================================
```

#### Szimulációs hullámforma (`0 ns – 900 ns`):
![AXI4-Lite Slave Vezérlőregiszter Vivado Szimuláció](images/axi4_lite_slave_ctrl.png)

#### A hullámforma részletes analízise:
1. **`0 ns – 210 ns` (Reset és 1. Teszt):** Az aktív-alacsony `s_axi_aresetn` felengedése után az első AXI olvasás (`s_axi_araddr = 0x08`) során az `arvalid`/`arready` és `rvalid`/`rready` kézfogás lezajlik, az `s_axi_rdata` buszon megjelenik az alapértelmezett `0x00000004`.
2. **`210 ns – 370 ns` (2. Teszt – `ACCEL_DIM` írás és visszaolvasás):** Az `s_axi_awaddr = 0x08` és `s_axi_wdata = 0x00000008` írási tranzakciót a Slave `awready = 1`, `wready = 1`, majd `bvalid = 1` (`bresp = 00`) jelekkel nyugtázza. Az `accel_dim_out` kimenet azonnal `0x04`-ről `0x08`-ra vált, amit a rákövetkező olvasás is visszaigazol.
3. **`370 ns – 510 ns` (3. Teszt – `START` auto-clear impulzus és `IE` bit):** A `0x00` címre írt `0x00000005` hatására az `accel_start_out` pontosan 1 órajelciklusra (`20 ns`) `'1'`-be ugrik (`410 ns – 430 ns`), majd automatikusan `'0'`-ra törlődik, miközben a `reg_cr` regiszterben az `IE` bit (`0x00000004`) megmarad.
4. **`510 ns – 790 ns` (4. Teszt – `BUSY`, `DONE`, `CYCLES` és `IRQ`):** Az `accel_busy_in` magas szintje alatt a `reg_sr` értéke `0x00000001`, majd az `accel_done_in` impulzus hatására a `reg_sr` `0x00000002`-re vált és az `irq_out` megszakításkimenet tartósan `'1'`-be áll. A `0x0C` cím olvasása visszaadja a `0x000001A4` (420 ciklus) értéket.
5. **`790 ns – 891 ns` (5. Teszt – Új `START` és `IRQ` törlés):** Az újabb `START` írás (`0x00000005`) hatására az `accel_start_out` ismét kiad egy 1 órajeles impulzust, a `done_flag` és az `irq_out` pedig azonnal `'0'`-ba törlődik.

---

## Sprint 5 – Wishbone ↔ AXI4-Lite Híd és SoC Integráció
*Időszak: 2026. november · Státusz: ✅ KÉSZ ÉS LEZÁRVA*

### 1. Célkitűzés
A Potato RV32I processzor natív Wishbone B4 (Classic) buszát az elkészült `axi4_lite_slave_ctrl` gyorsító regisztertárral összekötő protokoll-konverter híd ([`rtl/axi/wb_to_axi4_lite_bridge.vhd`](../rtl/axi/wb_to_axi4_lite_bridge.vhd)) VHDL megvalósítása, önellenőrző testbench-csel történő verifikálása, bekötése a `toplevel.vhd` `0xC000_6000` memóriatartományába (`irq(5)` megszakítással), és teljes SoC szintű bare-metal C tesztprogrammal történő validálása.

---

### 2. Elméleti és Technikai Háttér: Buszprotokollok és Konverzió

A rendszerben két alapvetően eltérő buszfilozófia találkozik:
1. **Wishbone B4 (Classic):** A Potato CPU nyílt forráskódú, egyszerűsített busza. Cím és adat egyszerre jelenik meg, és a tranzakciót egyetlen közös kézfogás (`CYC` + `STB` $\rightarrow$ `ACK`) vezérli.
2. **ARM AMBA AXI4-Lite:** Ipari szabványú, robusztus SoC interfész, amely **5 független pont-pont csatornán** (`AW`, `W`, `B`, `AR`, `R`) valósít meg aszinkron és szétválasztott kézfogást (`VALID` / `READY`).

| Protokoll tulajdonság | Wishbone B4 (Classic) | ARM AMBA AXI4-Lite |
| :--- | :--- | :--- |
| **Csatornák száma** | 1 közös tranzakciós adatút | **5 független csatorna** (`AW`, `W`, `B`, `AR`, `R`) |
| **Kézfogás (Handshake)** | `CYC` + `STB` $\rightarrow$ `ACK` | Külön **`VALID` / `READY`** minden csatornán |
| **Írási folyamat** | Cím (`adr`) és adat (`dat_w`) egyszerre érvényes | Cím (`AW`) és adat (`W`) külön utakon halad; válaszcsatorna (`B`) nyugtáz |
| **Olvasási folyamat** | Címadás, várakozás a `dat_r` és `ACK` jelekre | Címadás (`AR` csatorna), adatfogadás (`R` csatorna) |
| **Bájt-engedélyezés** | `SEL[3:0]` | `WSTRB[3:0]` (1:1 megfeleltetés) |
| **Hozzáférési védelem** | Nem specifikált / opcionális tag bitek | **`AWPROT[2:0]`** és **`ARPROT[2:0]`** védelmi bitek |

#### Formális Buszinvariánsok és Szakirodalmi Referencia (Wishbone Timing)
A Wishbone protokoll szigorú időzítési és stabilitási szabályait Dan Gisselquist (ZipCPU) formális verifikációs referenciája alapján vettük figyelembe:
* **Hivatalos forrás:** Dan Gisselquist (ZipCPU): *Formally Proving Wishbone*, 2017. URL: [https://zipcpu.com/zipcpu/2017/11/07/wb-formal.html](https://zipcpu.com/zipcpu/2017/11/07/wb-formal.html)
* **1. Invariáns (Egyidejű érvényesség - Setup):** Amikor a Wishbone Master (Potato CPU) magasba állítja a `wb_cyc_in` és `wb_stb_in` jeleket, a cím (`wb_adr_in`), az adat (`wb_dat_in`), a bájtmaszk (`wb_sel_in`) és az írásengedélyezés (`wb_we_in`) kötelezően már ugyanabban az órajelben stabil és érvényes a buszon. Ez teszi lehetővé, hogy a híd külön mintavételi állapot nélkül, kombinációsan kösse rá a Wishbone bemeneteket az AXI buszra (`m_axi_awaddr <= wb_adr_in`, `m_axi_wdata <= wb_dat_in`, stb.).
* **2. Invariáns (Stabilitási garancia - Hold):** Amíg a Slave nem ad nyugtát (`wb_ack_out = '1'`), a Master nem módosíthatja a címet és az adatot.
* **3. Invariáns (Nyugtázási impulzusszélesség):** A Classic Wishbone specifikáció szerint az `ACK` jel pontosan 1 órajelciklusig lehet aktív tranzakciónként (`ST_ACK` állapot), elkerülve a duplázott nyugtázást.

---

### 3. AXI Hozzáférés-Védelem: `AWPROT` és `ARPROT` Specifikáció

Az AXI4 szabvány szerint a címcsatornákon a címmel együtt egy 3 bites védelmi vektor utazik:
- **Bit 0 (Privileged / Normal):** `'0'` = Normál felhasználói hozzáférés, `'1'` = Privilegizált (kernel/supervisor) hozzáférés.
- **Bit 1 (Secure / Non-secure):** `'0'` = Biztonságos hozzáférés (TrustZone Secure), `'1'` = Nem biztonságos hozzáférés.
- **Bit 2 (Instruction / Data):** `'0'` = Adathozzáférés (Load/Store), `'1'` = Utasítás-letöltés (Instruction Fetch).

A megvalósított hídban mind az `m_axi_awprot`, mind az `m_axi_arprot` fixen **`"000"`** szintre van kötve: a gyorsító regisztereit a CPU kizárólag adatként (Data = `0`) éri el, normál és biztonságos módban, teljes szabványkompatibilitást biztosítva lebegő bemenetek nélkül.

---

### 4. A Híd Véglegesített Állapotgépe (FSM Architektúra – `wb_to_axi4_lite_bridge.vhd`)

A híd állapottartó FSM-je az alábbi megerősített és verifikált logikával működik:
1. **`ST_IDLE`:** Várakozás a processzor felől érkező `wb_cyc_in = '1'` és `wb_stb_in = '1'` kérésre. 
   - A korábbi tranzakciókból maradt állapotok kivédésére itt történik az `aw_done_reg <= '0'` és `w_done_reg <= '0'` flag-ek biztonsági törlése.
   - Ha írás (`wb_we_in = '1'`), aktiválja az `axi_awvalid_reg <= '1'` és `axi_wvalid_reg <= '1'` jeleket, és átvált `ST_WRITE_DATA`-ba.
   - Ha olvasás (`wb_we_in = '0'`), aktiválja az `axi_arvalid_reg <= '1'` jelet, és átvált `ST_READ_ADDR`-ba.
2. **`ST_WRITE_DATA`:** Párhuzamosan kezeli az AXI `AW` és `W` csatornákat. Két belső regiszterrel (`aw_done_reg`, `w_done_reg`) egymástól függetlenül regisztrálja a cím- és adatkézfogások lezárulását. Amikor mindkét csatorna sikeresen átment, aktiválja az `axi_bready_reg <= '1'` jelet és átlép `ST_WRITE_RESP`-be.
3. **`ST_WRITE_RESP`:** Figyeli az AXI Slave `m_axi_bvalid` válaszát. Érkezésekor lezárja a csatornát (`axi_bready_reg <= '0'`), kiadja a Wishbone nyugtát (`wb_ack_reg <= '1'`) és átlép `ST_ACK`-ba.
4. **`ST_READ_ADDR`:** Várakozik az `m_axi_arready = '1'` jelre. A cím elfogadásakor lezárja az `axi_arvalid_reg <= '0'`-t, aktiválja az adatfogadó `axi_rready_reg <= '1'` jelet és átvált `ST_READ_DATA`-ba.
5. **`ST_READ_DATA`:** Várja az `m_axi_rvalid = '1'` adatérvényesség jelet. Beérkezéskor elmenti az adatot a Wishbone kimenetre (`wb_rdata_reg <= m_axi_rdata`), lezárja az `axi_rready_reg <= '0'` jelet, érvényesíti a `wb_ack_reg <= '1'`-et és átlép `ST_ACK`-ba.
6. **`ST_ACK`:** Pontosan 1 órajelciklusig érvényesíti a `wb_ack_out` jelet, garantálva a tiszta Wishbone B4 ciklusbefejezést, majd visszatér `ST_IDLE`-be.
7. **Reset Konvenció:** A Potato SoC toplevel belső periféria-resetjéhez igazodva **aktív magas szinkron reset** (`if reset = '1' then`) vezérli a regiszterek alaphelyzetbe állítását.

---

### 5. Önellenőrző Testbench és Szimulációs Eredmények (`tb/tb_wb_to_axi4_lite_bridge.vhd`)

Az önellenőrző testbench (`tb/tb_wb_to_axi4_lite_bridge.vhd`) közvetlenül összekapcsolta a `wb_to_axi4_lite_bridge` Master interfészét az `axi4_lite_slave_ctrl` Slave regisztertárral 50 MHz-es órajelen, és Wishbone B4 emulált CPU tranzakciókkal ellenőrizte az adatcserét:

```text
Note: --- SPRINT 5: WISHBONE <-> AXI4-LITE HID TESZT INDUL ---
Time: 170 ns  Iteration: 0  Process: /tb_wb_to_axi4_lite_bridge/stim_proc
Note: 1. TESZT OK: Wishbone olvasas sikeres (ACCEL_DIM = 4).
Time: 270 ns  Iteration: 1  Process: /tb_wb_to_axi4_lite_bridge/stim_proc
Note: 2. TESZT OK: Wishbone iras es visszaolvasas sikeres (ACCEL_DIM = 8).
Time: 550 ns  Iteration: 1  Process: /tb_wb_to_axi4_lite_bridge/stim_proc
Note: 3. TESZT OK: Wishbone vezerles: START auto-clear es IE tarolva.
Time: 810 ns  Iteration: 1  Process: /tb_wb_to_axi4_lite_bridge/stim_proc
Note: 4. TESZT OK: Gyorsito DONE, ACCEL_SR, ACCEL_CYCLES es IRQ igazolva.
Time: 1170 ns  Iteration: 1  Process: /tb_wb_to_axi4_lite_bridge/stim_proc
Note: 5. TESZT OK: Uj START hatasara a DONE flag es az IRQ sikeresen torlodott.
Time: 1350 ns  Iteration: 0  Process: /tb_wb_to_axi4_lite_bridge/stim_proc
Note: =========================================================
Note: MINDEN WISHBONE <-> AXI4-LITE HID TESZT SIKERES (PASS)!
Note: =========================================================
```

**Verifikált funkciók:**
1. A cím- és adatkonverzió Wishbone és AXI4-Lite között mind íráskor, mind olvasáskor helyes.
2. Az auto-clear `START` impulzus 1 órajelig aktív, az `IE` bit perzisztens marad.
3. A hardveres gyorsító `DONE` jelzésének érkezésekor az `ACCEL_SR` regiszter és az `irq_out` vonal stabilan magasba billen.
4. Újabb számítási ciklus indítása azonnal és szabályosan törli a függő megszakítást.
5. A Wishbone `wb_ack_out` pontosan 1 órajelciklus széles impulzussal zárul le, garantálva a determinisztikus buszműködést.

---

### 6. SoC Szintű Bare-Metal C Verifikáció (`software/axi_ctrl_test/`)

A teljes rendszer szimulációs bring-upjához egy dedikált, bare-metal C tesztprogramot fejlesztettünk a [`software/axi_ctrl_test/main.c`](../software/axi_ctrl_test/main.c) forrásfájlban. A program a Potato mag natív memóriatérképén (`0xC000_6000`) keresztül ellenőrzi a hardveres gyorsító regisztereit, és az eredményeket az UART0 soros vonalon küldi ki a virtuális testbench monitor számára:

```text
run 50 ms

=========================================
 Potato SoC - AXI Hardware Accelerator
 Bare-Metal C Verification (Sprint 5)
=========================================

[TEST 1] Reading default ACCEL_DIM... PASS (DIM = 4)
[TEST 2] Writing ACCEL_DIM = 8 and readback... PASS (DIM = 8)
[TEST 3] Testing CR START auto-clear and IE... PASS (START cleared, IE=1)
[TEST 4] Reading Status & Cycles registers... PASS (Status OK)

-----------------------------------------
 *** ALL SPRINT 5 TESTS PASSED (PASS) ***
-----------------------------------------
run: Time (s): cpu = 00:00:30 ; elapsed = 00:06:28 . Memory (MB): peak = 1517.781 ; gain = 0.000
```

#### A szimulációs tesztek részletes igazolása:
1. **TEST 1 (Alapértelmezett olvasás):** A CPU a Wishbone buszon kiadja a `0xC000_6008` címet. A `toplevel.vhd` címdekódere átadja a ciklust a `wb_to_axi_bridge` modulnak, amely AXI4-Lite `AR` és `R` tranzakciót generál a regisztertár felé, sikeresen visszaadva az alapértelmezett $N=4$ dimenziót.
2. **TEST 2 (Írás és visszaolvasás):** A CPU felülírja a dimenzióregisztert $N=8$-ra (`AW` és `W` csatorna teszt), majd visszaolvasva ellenőrzi az adatintegritást.
3. **TEST 3 (START auto-clear és IE):** A processzor beírja az indító és megszakítás-engedélyező biteket (`ACCEL_CR = 0x00000005`). A visszaolvasás igazolja, hogy a `START` bit 1 órajel után automatikusan nullázódott, míg az `IE` bit tárolva maradt.
4. **TEST 4 (Státusz- és cikluskövetés):** Az `ACCEL_SR` és `ACCEL_CYCLES` regiszterek olvasása hibátlanul, buszhiba nélkül lezajlott.
5. **Időzítési analízis:** 115200 baud mellett 1 karakter átvitele $86.8\ \mu\text{s}$. A ~450 karakteres szöveg átvitele a szimulált időben $\approx 39\text{ ms}$-ot igényelt, igazolva a virtuális UART monitor stabilitását.

---

### 7. Szintézis Eredmények és Erőforrás-elemzés (Artix-7 XC7A35T)

A `toplevel.vhd` módosítása (a buszhíd és a gyorsító regisztertárának bekötése) után lefuttattuk a hardveres szintézist az AMD/Xilinx Vivado 2023.2 környezetben a cél FPGA-ra (`xc7a35tcsg324-1`).

A szintézis hiba és kritikus figyelmeztetés nélkül, sikeresen lefutott (`0 Errors, 0 Critical Warnings`). A Vivado Utilization Report (`toplevel_utilization_synth.rpt`) alapján az erőforrás-kihasználtság az alábbiak szerint alakult:

| Erőforrás típus | Sprint 2 alap | Sprint 5 (Híd + Vezérlő) | Változás ($\Delta$) | Elérhető (XC7A35T) | Kihasználtság (%) | Értékelés a diplomamunkához |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Slice LUT** (Kombinációs logika) | 3 238 | **3 351** | **+113 LUT** | 20 800 | **16.11 %** | Rendkívül gazdaságos (+0.54% többlet a teljes AXI hídhoz és regisztertárhoz) |
| **Slice Register / FF** (Flip-Flop) | 1 985 | **2 128** | **+143 FF** | 41 600 | **5.12 %** | Bőséges regisztertartalék (>94% szabad) a későbbi szorzó futószalaghoz |
| **Latch** (Nem szinkron tároló) | 0 | **0** | **0** | 41 600 | **0.00 %** | **Tiszta szinkron dizájn**, nincsenek nemkívánatos latchek! |
| **Block RAM (RAMB36E1)** | 36 | **36** | **0** | 50 | **72.00 %** | 14 BRAM csempe szabadon áll a streaming FIFO-khoz |
| **DSP48E1 Szelet** (Hardveres szorzó)| 0 | **0** | **0** | 90 | **0.00 %** | **Mind a 90 DSP érintetlen**, készen áll a MAC maghoz! |

---

### 8. Összegzés és Mérföldkő Eredmény

A **Sprint 5 100%-ban sikeresen lezárult**:
1. **Működő buszhíd:** A Wishbone B4 $\leftrightarrow$ ARM AMBA AXI4-Lite protokollkonverter mind önálló testbench-ben, mind teljes SoC szinten igazolta a specifikáció szerinti működést.
2. **C szintű vezérelhetőség:** A Potato RISC-V processzor immár közvetlenül, C kód segítségével képes felkonfigurálni és vezérelni a hardveres gyorsítót.
3. **Hardveres tisztaság:** A szintézis megerősítette, hogy az integrált rendszer időzítés-helyes, latch-mentes, és minimális FPGA erőforrást igényel.

---

## Sprint 6 – AXI4-Stream Interfészek és FIFO Adatút
*Időszak: 2026. december · Státusz: 🔄 FOLYAMATBAN (RTL, SoC integráció és C teszt kész; Vivado szimuláció és szintézis hátravan)*

### 1. Célkitűzés
A nagytömegű mátrixadatok ($A, B \rightarrow C$) szállításához szükséges nagy sebességű, backpressure-tűrő adatátviteli csatorna kialakítása a `0xC000_7000` memóriatartományban:
1. Újrafelhasználható, generikus szinkron FWFT gyűrűpuffer ([`rtl/axi/sync_fifo.vhd`](../rtl/axi/sync_fifo.vhd)) és memóriába képezett Wishbone $\leftrightarrow$ AXI4-Stream FIFO adapter ([`rtl/axi/wb_to_axis_fifo.vhd`](../rtl/axi/wb_to_axis_fifo.vhd)) specifikálása és VHDL megvalósítása.
2. Két független, 256 soros × 33 bites szinkron gyűrűpuffer (TX FIFO $\rightarrow$ `M_AXIS`, `S_AXIS` $\rightarrow$ RX FIFO) kialakítása `TDATA[31:0]`, `TVALID`, `TREADY` és `TLAST` jelekkel.
3. Önellenőrző loopback és backpressure testbench (`tb/tb_wb_to_axis_fifo.vhd`) írása, SoC integráció (`toplevel.vhd`, `0xC000_7000`), bare-metal C loopback verifikáció és Artix-7 szintézis.

---

### 2. Architektúra, MMIO Regisztertérkép és Adatcsomagolás (`0xC000_7000`)

#### Belső FIFO felépítés és Q8.8 adatcsomagolás
- **Tároló tömbök:** Mind a TX, mind az RX ág egy-egy **256 elemű (256 soros), 33 bit széles** szinkron gyűrűpuffer (`FIFO_DEPTH_LOG2 = 8` generikus paraméterrel):
  - `Bit [32]`: `TLAST` csomaglezáró jelzőbit.
  - `Bit [31:16]`: 2. (páratlan) 16 bites Q8.8 mátrixelem ($x_{2k+1}$).
  - `Bit [15:0]`: 1. (páros) 16 bites Q8.8 mátrixelem ($x_{2k}$).
- **Little-endian kompatibilitás:** Az RV32I memóriarendjével megegyezően a 4 bájtra igazított C `int16_t` mátrixtömbök közvetlenül 32 bites szavakként olvashatók/írhatók extra biteltolás nélkül.
- **Méretezés és memória-megvalósítás:** $N=16$-os mátrix esetén $A+B = 256$ szó, $C = 128$ szó, így a teljes bemeneti adatpár egyben elfér a TX FIFO-ban. A két $256 \times 33$ bites FWFT gyűrűpuffer a kiszervezett [`rtl/axi/sync_fifo.vhd`](../rtl/axi/sync_fifo.vhd) modul két példányaként (Xilinx UG901 Simple Dual-Port **Distributed RAM / LUTRAM** sablonnal, memória-reset nélkül) kerül megvalósításra, támogatva az egyidejű push/pop műveletet és a 0-ciklusos FWFT kiolvasást. Így a 14 szabad `RAMB36E1` blokk teljes egészében megmarad a mátrixszorzó belső puffereinek.

#### MMIO Regisztertérkép (`wb_adr_in(4 downto 2)`)

| Offset | `adr(4:2)` | Regiszter neve | Hozzáférés | Reset érték | Funkció és bitek |
| :---: | :---: | :--- | :---: | :---: | :--- |
| **`+0x00`** | `"000"` | **`FIFO_TX_DATA`** | W | – | 32 bites szó beírása a TX FIFO-ba **`TLAST = '0'`** jelzéssel (tele FIFO esetén eldobva, busz-deadlock nélkül) |
| **`+0x04`** | `"001"` | **`FIFO_TX_LAST`** | W | – | 32 bites szó beírása a TX FIFO-ba **`TLAST = '1'`** jelzéssel (csomag utolsó szava) |
| **`+0x08`** | `"010"` | **`FIFO_RX_DATA`** | R | `0x0000_0000` | Legrégebbi 32 bites eredményszó kiolvasása (pop) az RX FIFO-ból (üres FIFO esetén `0`, mutató változatlan) |
| **`+0x0C`** | `"011"` | **`FIFO_SR`** | R | `0x0000_0005` | Bit `0`: `TX_EMPTY`, Bit `1`: `TX_FULL`, Bit `2`: `RX_EMPTY`, Bit `3`: `RX_FULL`, Bit `4`: `RX_TLAST` (sor elején álló RX szó `TLAST` bitje), Bit `[19:8]`: `TX_COUNT`, Bit `[31:20]`: `RX_COUNT` |
| **`+0x10`** | `"100"` | **`FIFO_CR`** | W | `0x0000_0000` | Auto-clear (1 ciklus): Bit `0`: `TX_FLUSH`, Bit `1`: `RX_FLUSH` |

---

### 3. Protokoll-invariánsok és VHDL Interfész Specifikáció (`rtl/axi/wb_to_axis_fifo.vhd`)

1. **Wishbone B4 Slave:** Aktív magas szinkron `reset` (egyezve a `wb_to_axi4_lite_bridge.vhd`-val), determinisztikus 1 órajelciklusos `wb_ack_out`.
2. **AXI4-Stream Master (`M_AXIS`):** FWFT (First-Word Fall-Through) kimenet 1 szó/órajel maximális átvitellel; `m_axis_tvalid` kizárólag a regiszterezett `count_reg` (`tx_empty`) és `reset` alapján áll elő (nem függ kombinációsan `m_axis_tready`-től); backpressure (`tvalid = '1'`, `tready = '0'`) alatt `tdata`/`tlast`/`tvalid` változatlan marad.
3. **AXI4-Stream Slave (`S_AXIS`):** Reset alatt `s_axis_tready = '0'`, normál üzemben `not rx_full`; átvétel kizárólag `s_axis_tvalid = '1' and s_axis_tready = '1'` esetén.

```vhdl
entity wb_to_axis_fifo is
    generic (
        ADDR_WIDTH      : positive := 32;
        DATA_WIDTH      : positive := 32;
        FIFO_DEPTH_LOG2 : positive := 8   -- 2^8 = 256 words (33-bit: TDATA + TLAST)
    );
    port (
        clk            : in  std_logic;
        reset          : in  std_logic;   -- Active-high synchronous reset (Potato SoC)

        -- Wishbone B4 Slave Interface (from Potato CPU @ 0xC000_7000)
        wb_adr_in      : in  std_logic_vector(ADDR_WIDTH-1 downto 0);
        wb_sel_in      : in  std_logic_vector((DATA_WIDTH/8)-1 downto 0);
        wb_cyc_in      : in  std_logic;
        wb_stb_in      : in  std_logic;
        wb_we_in       : in  std_logic;
        wb_dat_in      : in  std_logic_vector(DATA_WIDTH-1 downto 0);
        wb_dat_out     : out std_logic_vector(DATA_WIDTH-1 downto 0);
        wb_ack_out     : out std_logic;

        -- AXI4-Stream Master Interface (TX FIFO -> Accelerator S_AXIS)
        m_axis_tdata   : out std_logic_vector(DATA_WIDTH-1 downto 0);
        m_axis_tvalid  : out std_logic;
        m_axis_tready  : in  std_logic;
        m_axis_tlast   : out std_logic;

        -- AXI4-Stream Slave Interface (Accelerator M_AXIS -> RX FIFO)
        s_axis_tdata   : in  std_logic_vector(DATA_WIDTH-1 downto 0);
        s_axis_tvalid  : in  std_logic;
        s_axis_tready  : out std_logic;
        s_axis_tlast   : in  std_logic
    );
end entity wb_to_axis_fifo;
```

### 4. Következő végrehajtási lépések (Sprint 6)
- [x] MMIO regisztertérkép, FIFO méretezés és VHDL interfész specifikálása
- [x] `rtl/axi/sync_fifo.vhd` (generikus FWFT szinkron FIFO) és `rtl/axi/wb_to_axis_fifo.vhd` (Wishbone $\leftrightarrow$ AXI4-Stream adapter) RTL implementálása
- [x] `toplevel.vhd` bővítése (`0xC000_7000`, ideiglenes AXI4-Stream loopback) és bare-metal C loopback tesztprogram (`software/axis_fifo_test/`) elkészítése
- [ ] `tb/tb_wb_to_axis_fifo.vhd` önellenőrző loopback + backpressure testbench és Vivado XSIM szimuláció
- [ ] `software/axis_fifo_test/` fordítása (`.coe`), teljes SoC loopback szimuláció és Artix-7 szintézis Vivado-ban

---

## Sprint 7 – Fixpontos Q8.8 Mátrixszorzó Architektúra és Referenciamodell
*Időszak: 2026. december · Státusz: 🔄 FOLYAMATBAN (Specifikáció és Python referenciamodell kész – 37/37 PASS; RTL implementáció következik)*

### 1. Célkitűzés
A fixpontos mátrixszorzó számítási mag (`rtl/accelerator/q8_8_matmul_core.vhd`) bitpontos aritmetikai specifikációjának rögzítése, Python/NumPy arany referenciamodell (`scripts/q8_8_matmul_ref.py`) elkészítése kvantálási hibaanalízissel és VHDL testbench tesztvektor-generálással, majd a futószalagos DSP48E1 MAC architektúra megvalósítása.

---

### 2. Bitpontos Aritmetikai Szerződés (Python $\leftrightarrow$ VHDL $\leftrightarrow$ Bare-metal C)

Minden implementációnak (Python referencia, VHDL gyorsító mag, C szoftveres referencia) **bitre pontosan** az alábbi szabályokat kell követnie:

1. **Számformátum (Q8.8 előjeles, 16 bit):**
   - Kettes komplemens ábrázolás: $x = \text{raw} \cdot 2^{-8}$, ahol $\text{raw} \in [-32768,\; +32767]$.
   - Értékkészlet: $[-128.0,\; +127.99609375]$, felbontás: $1\text{ LSB} = 2^{-8} = 0.00390625$.
2. **Szorzás és akkumuláció (40 bit Q24.16):**
   - Két Q8.8 elem szorzata 32 bites előjeles Q16.16 érték (`signed(31 downto 0)`).
   - A belső akkumulátor **40 bites előjeles** (`signed(39 downto 0)`):
     $$\text{acc}_{i,j} = \sum_{k=0}^{N-1} A_{i,k} \cdot B_{k,j}$$
   - Támogatott dimenziók: $N \in \{4, 8, 16\}$ (a 40 bites akkumulátor belső túlcsordulása $N \le 256$-ig kizárt).
3. **Kerekítés (Round-Half-Up, $+\infty$ felé):**
   - Q24.16 $\rightarrow$ Q8.8 visszaskálázás hardver- és C-barát módon, egyetlen összeadással és aritmetikai jobbra léptetéssel:
     $$\text{val}_{i,j} = (\text{acc}_{i,j} + 128) \gg 8$$
   - A maximális kerekítési hiba $0.5\text{ LSB} = 2^{-9} \approx 0.001953$, eltolási torzítás (negatív bias) nélkül.
4. **Szaturáció és `ERR_OVF` jelzőbit:**
   - Ha $\text{val}_{i,j} > 32767 \Rightarrow C_{i,j} = +32767$ (`0x7FFF`) és `err_ovf <= '1'`.
   - Ha $\text{val}_{i,j} < -32768 \Rightarrow C_{i,j} = -32768$ (`0x8000`) és `err_ovf <= '1'`.
   - Egyébként $C_{i,j} = \text{val}_{i,j}$ (alsó 16 bit).
   - Az `err_ovf` tárolt (`sticky`) hibaflag egy futáson belül: új `START` vagy `RESET` törli, és ha bármely $C_{i,j}$ elem telítődött, `'1'` marad (`ACCEL_SR[2]`).

---

### 3. Adatfolyam-Sorrend és 4-Sávos Futószalagos MAC Architektúra (`q8_8_matmul_core.vhd`)

#### AXI4-Stream csomagformátum (kompatibilis a `wb_to_axis_fifo`-val)
- **Bemeneti csomag (`S_AXIS`, $N^2$ db 32 bites szó):** először az $A$ mátrix $N^2/2$ szava sorfolytonosan (row-major), közvetlenül utána a $B$ mátrix $N^2/2$ szava sorfolytonosan. Az utolsó szó (`B` utolsó elempárja) viseli a `TLAST = '1'` jelzést.
- **Kimeneti csomag (`M_AXIS`, $N^2/2$ db 32 bites szó):** a $C$ eredménymátrix sorfolytonosan, 2 db Q8.8 elem / 32 bites szó little-endian elrendezésben (`[15:0]` = páros elem, `[31:16]` = páratlan elem), az utolsó szón `TLAST = '1'`.

#### Hardveres MAC architektúra és erőforrás-terv (Artix-7 `xc7a35t`)
Mivel $N \in \{4, 8, 16\}$ minden esetben **4-gyel osztható**, a mag **4 párhuzamos, futószalagos DSP48E1 MAC sávval** (lane 0..3) számolja ki egyszerre a $C$ mátrix egy sorának 4 szomszédos elemét ($C_{i, j}, C_{i, j+1}, C_{i, j+2}, C_{i, j+3}$):

- **Belső mátrixpufferek:**
  - `A_buf`: 256 × 16 bit (2 elem/ciklus írás `S_AXIS`-ről, 1 elem/ciklus broadcast mind a 4 MAC sávra).
  - `B_buf[0..3]`: 4 bank × 64 × 16 bit (`col mod 4` alapján bankolva) — így `ST_COMPUTE` alatt egyetlen órajelciklusban mind a 4 oszlop ($B_{k, j..j+3}$) párhuzamosan olvasható.
- **Erőforrás-becslés:** **4 db `DSP48E1`** (a 90 szabad DSP mindössze ~4.4%-a), minimális Distributed RAM / BRAM, 0 latch.
- **Állapotgép (FSM):** `ST_IDLE` $\rightarrow$ `ST_LOAD_A` $\rightarrow$ `ST_LOAD_B` $\rightarrow$ `ST_COMPUTE` / `ST_EMIT` $\rightarrow$ `ST_DONE`.
- **Várható ciklusszámok (50 MHz-en):**
  - $N = 4$: ~16 számítási ciklus (összesen ~50 ciklus $\approx 1\ \mu\text{s}$)
  - $N = 8$: ~128 számítási ciklus (összesen ~240 ciklus $\approx 4.8\ \mu\text{s}$)
  - $N = 16$: ~1 024 számítási ciklus (összesen ~1 450 ciklus $\approx 29\ \mu\text{s}$)

### 4. Python/NumPy Referenciamodell, Kvantálási Hibaanalízis és Pytest Verifikáció

A bitpontos referenciamodell és golden HEX tesztvektor-generátor a [`scripts/q8_8_matmul_ref.py`](../scripts/q8_8_matmul_ref.py), a teljes körű egységteszt-készlet pedig a [`scripts/test_q8_8_matmul_ref.py`](../scripts/test_q8_8_matmul_ref.py) fájlban készült el.

#### Kvantálási hibaanalízis (IEEE-754 `float64` referenciához képest, 100 véletlen mátrixpár / dimenzió)

| Mátrixméret | Bemeneti tartomány | Max. hardveres kerekítési hiba (`MaxErr HW`) | Teljes RMSE (`float64`-hez) | SQNR (dB) | Túlcsordulások (`OVF`) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **$4 \times 4$** | $[-4.0, +4.0]$ | **0.001953** ($0.5\text{ LSB}$) | 0.007195 | **63.22 dB** | 0 |
| **$8 \times 8$** | $[-2.5, +2.5]$ | **0.001953** ($0.5\text{ LSB}$) | 0.006563 | **59.06 dB** | 0 |
| **$16 \times 16$** | $[-1.5, +1.5]$ | **0.001953** ($0.5\text{ LSB}$) | 0.005639 | **54.56 dB** | 0 |

Az eredmények igazolják, hogy a `(acc + 128) >> 8` kerekítéssel a hardveres aritmetika minden dimenziónál pontosan eléri az elméleti minimumot ($2^{-9} = 0.001953125$), több mint $54\text{ dB}$-es jel-kvantálási zaj viszony (SQNR) mellett.

#### Automatikus Pytest verifikáció (`pytest -v scripts/test_q8_8_matmul_ref.py`)
```text
=========================== 37 passed in 0.78s ===========================
```
A **37/37 sikeres teszteset** lefedi a következő forgatókönyveket:
- Zéró-, bal/jobb egység-, diagonális skálázó- és permutációs mátrixok ($N \in \{4, 8, 16\}$), nem-kommutativitás ($AB \neq BA$).
- Minden előjel-kvadráns és kettes komplemens aszimmetrikus határeset (`-128.0 * +1.0` nincs overflow, `-128.0 * -1.0` telítés `+32767`-re + `ERR_OVF`, `-128.0 * -128.0` előjel-átfordulás nélkül).
- `round-half-up` határesetek (`+128`, `+127`, `-128`, `-129`), kerekítés miatti határellenőrzés (`+32767` és `-32768`), valamint többtagú tört akkumuláció (kerekítés kizárólag az összeg végén).
- 40 bites akkumulátor stressz ($16 \times 16$ csupa `-128.0`, $\text{acc} = +17\,179\,869\,184 > 2^{31}$) és nagy közbenső előjel-kioltás (`+10000 + 10000 - 10000 - 10000 = 0`, `ERR_OVF = False`).
- Little-endian 32 bites AXI4-Stream csomagolás/kicsomagolás round-trip, hibás bemenetek ellenőrzése és a golden HEX vektor-generátor (`--generate-vectors`) végponttól végpontig történő ellenőrzése.

### 5. Következő végrehajtási lépések (Sprint 7)
- [x] Bitpontos Q8.8 aritmetika, stream-sorrend és 4-sávos MAC architektúra specifikálása
- [x] `scripts/q8_8_matmul_ref.py` Python/NumPy referenciamodell, hibaanalízis és tesztvektor-generátor + `scripts/test_q8_8_matmul_ref.py` (37/37 PASS)
- [ ] `rtl/accelerator/q8_8_matmul_core.vhd` VHDL megvalósítása
- [ ] `tb/tb_q8_8_matmul_core.vhd` golden-referenciás önellenőrző testbench és Vivado XSIM verifikáció



