library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

-- =============================================================================
-- Wishbone B4 Slave <-> AXI4-Stream Bidirectional FIFO Adapter
-- Base Address (SoC): 0xC000_7000
--
-- Register Map (decoded via wb_adr_in(4 downto 2)):
--   +0x00 ("000") FIFO_TX_DATA (W) : Push 32-bit word to TX FIFO with TLAST='0'
--   +0x04 ("001") FIFO_TX_LAST (W) : Push 32-bit word to TX FIFO with TLAST='1'
--   +0x08 ("010") FIFO_RX_DATA (R) : Pop 32-bit word from RX FIFO (0 if empty)
--   +0x0C ("011") FIFO_SR      (R) : Status Register
--                                    [0]     TX_EMPTY
--                                    [1]     TX_FULL
--                                    [2]     RX_EMPTY
--                                    [3]     RX_FULL
--                                    [4]     RX_TLAST (head word TLAST, 0 if empty)
--                                    [7:5]   Reserved (0)
--                                    [19:8]  TX_COUNT (12-bit unsigned)
--                                    [31:20] RX_COUNT (12-bit unsigned)
--   +0x10 ("100") FIFO_CR      (W) : Control Register (auto-clear, 1-cycle pulse)
--                                    [0]     TX_FLUSH
--                                    [1]     RX_FLUSH
-- =============================================================================

entity wb_to_axis_fifo is
    generic (
        ADDR_WIDTH      : positive := 32;
        DATA_WIDTH      : positive := 32;
        FIFO_DEPTH_LOG2 : positive := 8   -- 2^8 = 256 words (33-bit: TDATA + TLAST)
    );
    port (
        clk            : in  std_logic;
        reset          : in  std_logic;
    -- =========================================================================
    -- Wishbone B4 Slave Interface (from the Potato CPU)
    -- =========================================================================
    wb_adr_in  : in  std_logic_vector(ADDR_WIDTH-1 downto 0);        -- Wishbone address
    wb_sel_in  : in  std_logic_vector((DATA_WIDTH/8)-1 downto 0);    -- Wishbone byte select
    wb_cyc_in  : in  std_logic;                                      -- Wishbone cycle
    wb_stb_in  : in  std_logic;                                      -- Wishbone strobe
    wb_we_in   : in  std_logic;                                      -- Wishbone write enable
    wb_dat_in  : in  std_logic_vector(DATA_WIDTH-1 downto 0);        -- Wishbone data output
    wb_dat_out : out std_logic_vector(DATA_WIDTH-1 downto 0);        -- Wishbone data input
    wb_ack_out : out std_logic;                                      -- Wishbone acknowledge

    -- =====================================================================
    -- AXI4-Stream Master Interface (TX FIFO -> Accelerator S_AXIS)
    -- =====================================================================
    m_axis_tdata   : out std_logic_vector(DATA_WIDTH-1 downto 0);
    m_axis_tvalid  : out std_logic;
    m_axis_tready  : in  std_logic;
    m_axis_tlast   : out std_logic;

    -- =====================================================================
    -- AXI4-Stream Slave Interface (Accelerator M_AXIS -> RX FIFO)
    -- =====================================================================
    s_axis_tdata   : in  std_logic_vector(DATA_WIDTH-1 downto 0);
    s_axis_tvalid  : in  std_logic;
    s_axis_tready  : out std_logic;
    s_axis_tlast   : in  std_logic
    );
end entity wb_to_axis_fifo;

architecture rtl of wb_to_axis_fifo is
    constant FIFO_DEPTH : positive := 2**FIFO_DEPTH_LOG2;
    constant FIFO_WIDTH : positive := DATA_WIDTH + 1; -- Bit [DATA_WIDTH] = TLAST

    type fifo_mem_t is array (0 to FIFO_DEPTH-1) of std_logic_vector(FIFO_WIDTH-1 downto 0);

    -- TX FIFO storage and pointers (CPU -> M_AXIS)
    signal tx_mem      : fifo_mem_t := (others => (others => '0'));
    signal tx_wr_ptr   : unsigned(FIFO_DEPTH_LOG2-1 downto 0) := (others => '0');
    signal tx_rd_ptr   : unsigned(FIFO_DEPTH_LOG2-1 downto 0) := (others => '0');
    signal tx_count    : unsigned(FIFO_DEPTH_LOG2 downto 0)   := (others => '0');
    signal tx_empty    : std_logic;
    signal tx_full     : std_logic;
    signal tx_head     : std_logic_vector(FIFO_WIDTH-1 downto 0);
    signal tx_push     : std_logic;
    signal tx_pop      : std_logic;
    signal tx_do_push  : std_logic;
    signal tx_do_pop   : std_logic;
    signal tx_mem_we   : std_logic;
    signal tx_din      : std_logic_vector(FIFO_WIDTH-1 downto 0);
    signal tx_flush    : std_logic;

    -- RX FIFO storage and pointers (S_AXIS -> CPU)
    signal rx_mem      : fifo_mem_t := (others => (others => '0'));
    signal rx_wr_ptr   : unsigned(FIFO_DEPTH_LOG2-1 downto 0) := (others => '0');
    signal rx_rd_ptr   : unsigned(FIFO_DEPTH_LOG2-1 downto 0) := (others => '0');
    signal rx_count    : unsigned(FIFO_DEPTH_LOG2 downto 0)   := (others => '0');
    signal rx_empty    : std_logic;
    signal rx_full     : std_logic;
    signal rx_head     : std_logic_vector(FIFO_WIDTH-1 downto 0);
    signal rx_push     : std_logic;
    signal rx_pop      : std_logic;
    signal rx_do_push  : std_logic;
    signal rx_do_pop   : std_logic;
    signal rx_mem_we   : std_logic;
    signal rx_din      : std_logic_vector(FIFO_WIDTH-1 downto 0);
    signal rx_flush    : std_logic;

    -- Wishbone control and readback registers
    signal wb_valid     : std_logic;
    signal wb_reg_sel   : std_logic_vector(2 downto 0);
    signal wb_ack_reg   : std_logic := '0';
    signal wb_rdata_reg : std_logic_vector(DATA_WIDTH-1 downto 0) := (others => '0');
    signal fifo_sr      : std_logic_vector(31 downto 0);

    -- Internal AXI4-Stream handshake signals
    signal m_axis_tvalid_int : std_logic;
    signal s_axis_tready_int : std_logic;

begin

end architecture rtl;