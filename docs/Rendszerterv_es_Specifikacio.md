# Rendszerterv és Részletes Specifikáció
## RISC-V Soft-Core + AXI Hardveres Gyorsító

*Készült a diplomamunka Fázis 0 / Sprint 0 mérföldköveként*  
*Célplatform: Xilinx Artix-7 FPGA (`xc7a35tcsg324-1`) · Vivado 2023.2 · VHDL · Bare-metal C*

---

## 1. Rendszerarchitektúra áttekintése

A tervezett rendszer egy egylapkás rendszer (System-on-Chip, SoC), amely egy 32 bites RISC-V processzormagból, belső buszhálózatból, szabványos mikrokontroller perifériákból és egy dedikált, hardveres fixpontos mátrixszorzó gyorsítóból áll.

![SoC Blokkdiagram](images/soc_blokkdiagram.png)

<details>
<summary> Mermaid forráskód (szerkesztéshez)</summary>

```mermaid
graph TB
    subgraph SoC ["SoC Top-Level (Artix-7 FPGA)"]
        
        %% Processzormag
        CPU["Potato RISC-V CPU<br/>(RV32I Core)"]
        
        %% Rendszerbusz
        WB["Wishbone Interconnect (Crossbar Switch)"]
        
        CPU <-->|"Wishbone Master<br/>(Instr & Data)"| WB
        
        %% Alapvető perifériák és memória
        subgraph PERIPHS ["Alap Perifériák & Memória"]
            RAM["Main RAM (128 KB)"]
            ROM["Boot / AEE ROM (16 KB)"]
            UART["UART0 (115200 baud)"]
            TIMER["Timer0 & Timer1"]
            GPIO["GPIO Vezérlő"]
        end
        
        WB <--> RAM
        WB <--> ROM
        WB <--> UART
        WB <--> TIMER
        WB <--> GPIO
        
        %% Busz-illesztés a gyorsító felé
        WB_AXI["Wishbone ↔ AXI4-Lite Híd"]
        WB_FIFO["Wishbone ↔ Stream FIFO Adapter"]
        
        WB <-->|"MMIO (0xC000_6000)"| WB_AXI
        WB <-->|"FIFO Buffer (0xC000_7000)"| WB_FIFO
        
        %% Hardveres Gyorsító Alrendszer
        subgraph ACCEL ["Hardveres Gyorsító Alrendszer"]
            AXI_CTRL["AXI4-Lite Slave<br/>(Vezérlő & Státusz Regiszterek)"]
            AXIS_RX["AXI4-Stream Slave<br/>(Bemeneti Mátrix Adatút)"]
            
            MAC["Fixpontos Mátrixszorzó Mag<br/>(Q8.8 MAC Pipeline Tömb)"]
            
            AXIS_TX["AXI4-Stream Master<br/>(Eredmény Mátrix Adatút)"]
            
            AXI_CTRL -->|"Start / Config / Reset"| MAC
            AXIS_RX -->|"Mátrix A & B"| MAC
            MAC -->|"Mátrix C"| AXIS_TX
        end
        
        %% Híd és Gyorsító összeköttetések
        WB_AXI -->|"AXI4-Lite Control"| AXI_CTRL
        WB_FIFO -->|"AXI4-Stream TX"| AXIS_RX
        AXIS_TX -->|"AXI4-Stream RX"| WB_FIFO
        
        %% Megszakítás
        AXI_CTRL -.->|"IRQ 5 (Done Interrupt)"| CPU
    end
```

</details>

---

## 2. Memóriatérkép (Address Map)

A Potato processzor 32 bites lineáris címtartományt használ. A memóriatérkép úgy lett kialakítva, hogy a meglévő perifériák mellett a gyorsító alrendszer külön dedikált címmezőt kap:

| Kezdőcím | Végcím | Méret | Eszköz / Modul | Buszinterfész | Leírás |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `0x0000_0000` | `0x0001_FFFF` | 128 KB | Main Memory | Wishbone | Rendszermemória (RAM kód és adat) |
| `0xC000_0000` | `0xC000_0FFF` | 4 KB | Timer 0 | Wishbone | Rendszer időzítő és cikluskövető |
| `0xC000_1000` | `0xC000_1FFF` | 4 KB | Timer 1 | Wishbone | Általános célú időzítő |
| `0xC000_2000` | `0xC000_2FFF` | 4 KB | UART 0 | Wishbone | Soros kommunikáció (115200 8N1) |
| `0xC000_4000` | `0xC000_4FFF` | 4 KB | GPIO 0 | Wishbone | LED-ek, gombok, kapcsolók |
| **`0xC000_6000`** | **`0xC000_60FF`** | **256 B** | **Gyorsító Vezérlés** | **AXI4-Lite** | **Kontroll, státusz és számláló regiszterek** |
| **`0xC000_7000`** | **`0xC000_70FF`** | **256 B** | **Stream FIFO Port** | **AXI4-Lite / WB** | **Streaming TX/RX adatpufferek** |
| `0xFFFF_8000` | `0xFFFF_BFFF` | 16 KB | AEE ROM | Wishbone | Bootloader / indító ROM |
| `0xFFFF_C000` | `0xFFFF_FFFF` | 16 KB | AEE RAM | Wishbone | Bootloader ideiglenes RAM |

---

## 3. Hardveres Gyorsító Specifikáció

### 3.1. Matematikai modell és algoritmus
A gyorsító két négyzetes mátrix szorzatát számítja ki:
$$C = A \times B, \quad \text{ahol } A, B, C \in \mathbb{R}^{N \times N}, \quad N \in \{4, 8, 16\}$$

Egy tetszőleges $C_{i,j}$ elem kiszámítása:
$$C_{i,j} = \sum_{k=0}^{N-1} A_{i,k} \cdot B_{k,j}$$

### 3.2. Fixpontos számábrázolás (Q8.8 formátum)
A lebegőpontos (float) aritmetika helyett a hatékony FPGA erőforrás-kihasználás érdekében **Q8.8-as fixpontos formátumot** alkalmazunk:
- **Szélesség:** 16 bit (előjeles, kettes komplemens).
- **Struktúra:**
  - 1 bit előjel (MSB).
  - 7 bit egész rész.
  - 8 bit törtrész (LSB).
- **Értékkészlet:** $[-128.0 \,;\, +127.99609375]$
- **Legkisebb lépésköz (kvantálási felbontás):** $2^{-8} = 0.00390625$

### 3.3. Túlcsordulás elleni védelem és akkumulátor méretezés
Két 16 bites szám szorzata 32 bites eredményt ad ($Q8.8 \times Q8.8 \rightarrow Q16.16$).  
$N$ darab ilyen szorzat összeadásakor a túlcsordulás megelőzésére legalább $\lceil \log_2(N) \rceil$ többletbit (guard bit) szükséges:
- $N = 4$-nél: $+2$ bit $\rightarrow$ min. 34 bit.
- $N = 8$-nál: $+3$ bit $\rightarrow$ min. 35 bit.
- $N = 16$-nál: $+4$ bit $\rightarrow$ min. 36 bit.

**Döntés:** A belső akkumulátor regisztert **40 bitesre** méretezzük, ami akár $N=256$-os dimenzióig garantálja a túlcsordulásmentes pontos összegzést. A kimeneten telítéses (saturating) kerekítéssel alakítjuk vissza az eredményt az elvárt formátumra.

---

## 4. Buszinterfészek és Regisztertérkép

### 4.1. AXI4-Lite Vezérlőregiszterek (Báziscím: `0xC000_6000`)

| Relatív cím | Regiszter név | Hozzáférés | Reset érték | Leírás |
| :--- | :--- | :---: | :---: | :--- |
| `+0x00` | **`ACCEL_CR`** | R/W | `0x0000_0000` | **Vezérlőregiszter**<br>Bit 0: `START` (1-re írása indítja a számítást, auto-clear)<br>Bit 1: `RESET` (Hardveres gyorsító belső törlése)<br>Bit 2: `IE` (Interrupt Enable: kész állapotkor IRQ generálás) |
| `+0x04` | **`ACCEL_SR`** | R | `0x0000_0000` | **Állapotregiszter**<br>Bit 0: `BUSY` (1 = számítás folyamatban)<br>Bit 1: `DONE` (1 = számítás kész; tárolt/sticky bit, új `START` vagy `RESET` törli)<br>Bit 2: `ERR_OVERFLOW` (1 = akkumulátor túlcsordulás) |
| `+0x08` | **`ACCEL_DIM`** | R/W | `0x0000_0004` | **Dimenzióregiszter**<br>Bit [7:0]: $N$ értéke (pl. 4, 8, 16) |
| `+0x0C` | **`ACCEL_CYCLES`**| R | `0x0000_0000` | **Cikluskövető számláló**<br>A legutóbbi mátrixszorzás által felhasznált hardveres órajelciklusok száma (cikluspontos benchmark méréshez). |

### 4.2. AXI4-Stream Adatátviteli Interfész
Az adatok bejuttatása és a végeredmény kinyerése folyamatos, kétirányú streaming csatornán történik (ARM AMBA AXI4-Stream IHI 0051A szabvány szerint):
- **`S_AXIS` (Bemeneti stream a gyorsító felé):**
  - `TDATA [31:0]`: Két darab 16 bites Q8.8 adat szavanként tömörítve (little-endian sorrendben, RV32I memóriakiosztással kompatibilisen: `TDATA[15:0]` = páros/első elem $x_{2k}$, `TDATA[31:16]` = páratlan/következő elem $x_{2k+1}$).
  - `TVALID / TREADY`: Kétirányú handshake (backpressure-tűrés; adatátvétel pontosan akkor történik, ha `TVALID = '1'` és `TREADY = '1'`).
  - `TLAST`: Jelzi a bemeneti mátrixcsomag utolsó szavának beérkezését.
- **`M_AXIS` (Kimeneti stream a gyorsítóból):**
  - `TDATA [31:0]`: Két darab kiszámított Q8.8 eredményminta (little-endian elrendezésben).
  - `TVALID / TREADY`: Handshake jelzés (kombinációs hurok nélkül; `TVALID = '1'` és `TREADY = '0'` esetén az adatok és `TLAST` stabilak maradnak).
  - `TLAST`: Az eredménymátrix utolsó szavának jelzése.

### 4.3. Wishbone ↔ AXI4-Stream FIFO Adapter Regisztertérkép (Báziscím: `0xC000_7000`)
A Potato processzor a Wishbone buszon keresztül egy memóriába képezett, kétirányú szinkron FIFO adapteren (`rtl/axi/wb_to_axis_fifo.vhd`, belső generikus gyűrűpufferek: `rtl/axi/sync_fifo.vhd`) át táplálja be a bemeneti mátrixokat (TX ág $\rightarrow$ `M_AXIS`) és olvassa ki az eredményeket (`S_AXIS` $\rightarrow$ RX ág).

- **Belső FIFO felépítés:** Két független, **256 elemű (256 soros), 33 bit széles** FWFT gyűrűpuffer (`TX FIFO` és `RX FIFO`), ahol minden sor felépítése: `Bit [32] = TLAST`, `Bit [31:16] = 2. Q8.8 elem`, `Bit [15:0] = 1. Q8.8 elem`.
- **Méretezési indoklás és erőforrás-megvalósítás:** A maximális támogatott $N=16$ dimenzió esetén egy mátrix $16 \times 16 = 256$ elem = $128$ db 32 bites szó, így a teljes $A + B$ bemeneti mátrixpár ($256$ szó) egyben elfér a TX FIFO-ban, az RX FIFO pedig két teljes $16 \times 16$-os eredménymátrixot képes pufferelni. A két `sync_fifo` példány 0-ciklusos FWFT olvasással, Xilinx UG901 Simple Dual-Port **Distributed RAM (LUTRAM)** sablonnal valósul meg, megőrizve a szabad Block RAM csempéket a mátrixszorzó mag számára.
- **Címdekódolás:** Szóhatáron, a `wb_adr_in(4 downto 2)` bitek alapján.

| Relatív cím | `adr(4:2)` | Regiszter név | Hozzáférés | Reset érték | Leírás |
| :--- | :---: | :--- | :---: | :---: | :--- |
| `+0x00` | `"000"` | **`FIFO_TX_DATA`** | W | – | 32 bites szó (2 db Q8.8 elem) írása a TX FIFO-ba **`TLAST = '0'`** jelzéssel. Tele TX FIFO esetén az írás eldobásra kerül (nincs busz-deadlock). |
| `+0x04` | `"001"` | **`FIFO_TX_LAST`** | W | – | 32 bites szó írása a TX FIFO-ba **`TLAST = '1'`** jelzéssel (a csomag/mátrix utolsó szava). |
| `+0x08` | `"010"` | **`FIFO_RX_DATA`** | R | `0x0000_0000` | A sor elején lévő 32 bites eredményszó kiolvasása (pop) az RX FIFO-ból. Üres RX FIFO esetén `0`-t ad vissza, a mutató változatlan marad. |
| `+0x0C` | `"011"` | **`FIFO_SR`** | R | `0x0000_0005` | **Állapotregiszter**<br>Bit `0`: `TX_EMPTY` (`1` = TX FIFO üres)<br>Bit `1`: `TX_FULL` (`1` = TX FIFO tele)<br>Bit `2`: `RX_EMPTY` (`1` = RX FIFO üres)<br>Bit `3`: `RX_FULL` (`1` = RX FIFO tele)<br>Bit `4`: `RX_TLAST` (`1` = az RX FIFO élén lévő következő olvasandó szó `TLAST = '1'`)<br>Bit `[7:5]`: Fenntartva (`0`)<br>Bit `[19:8]`: `TX_COUNT` (TX FIFO aktuális elemszáma, 0..256)<br>Bit `[31:20]`: `RX_COUNT` (RX FIFO aktuális elemszáma, 0..256) |
| `+0x10` | `"100"` | **`FIFO_CR`** | W | `0x0000_0000` | **Vezérlőregiszter (auto-clear, 1 órajelciklusos impulzus)**<br>Bit `0`: `TX_FLUSH` (TX FIFO mutatók és tartalom törlése)<br>Bit `1`: `RX_FLUSH` (RX FIFO mutatók és tartalom törlése) |

---

## 5. Megszakításkezelés és Debug Terv

1. **Megszakítás (Interrupt):**
   * A gyorsító `DONE` jelzése a Potato processzor **IRQ 5** vonalára van kötve.
   * Kis méretű mátrixoknál ($4 \times 4$) a szoftver poll-ozhatja az `ACCEL_SR` regisztert (minimális szoftveres overhead).
   * Nagyobb mátrixoknál a C kód megszakításkezelővel (WFI – Wait For Interrupt) alvó állapotba küldheti a CPU-t, amíg a hardver dolgozik.
2. **Hardveres Debug (Laboratóriumi felkészülés):**
   * A Vivado projektbe beépítendő egy **Xilinx ILA (Integrated Logic Analyzer)** mag az AXI4-Lite és AXI4-Stream buszok megfigyelésére.
   * Triggerek: `START` impulzus, `TLAST` jel, `IRQ` kiváltódás.

---

## 6. Szoftveres Verifikációs és Benchmark Stratégia

A Sprint 10 és 11 során a következő validációs programcsomag fut le:

1. **Numerikus helyesség ellenőrzése:**
   * Python referenciaszkript generál véletlen és teszt (pl. egységmátrix, ortogonális mátrix) mintákat.
   * A C bare-metal szoftver kiszámítja a szorzatot szoftveresen (3 beágyazott ciklussal), majd kiszámíttatja a HW gyorsítóval is.
   * Automatikus bit-pontos összehasonlítás.
2. **Teljesítménymérés (Speedup):**
   * Futási idő ciklusszámban: $T_{sw}$ (CPU Timer0-val mérve) és $T_{hw}$ (`ACCEL_CYCLES` regiszterből olvasva).
   * Gyorsulási tényező: 
     $$\text{Speedup} = \frac{T_{sw}}{T_{hw}}$$
   * Várt gyorsulás: a Potato mag szoftveres szorzó hiányában lassan szoroz (bitenkét léptetve), így a dedikált MAC tömbbel **10× – 50×-es gyorsulás** várható!
