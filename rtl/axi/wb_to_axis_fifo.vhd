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
		reset          : in  std_logic;   -- Active-high synchronous reset (Potato SoC)

		-- =====================================================================
		-- Wishbone B4 Slave Interface (from Potato CPU @ 0xC000_7000)
		-- =====================================================================
		wb_adr_in      : in  std_logic_vector(ADDR_WIDTH-1 downto 0);
		wb_sel_in      : in  std_logic_vector((DATA_WIDTH/8)-1 downto 0);
		wb_cyc_in      : in  std_logic;
		wb_stb_in      : in  std_logic;
		wb_we_in       : in  std_logic;
		wb_dat_in      : in  std_logic_vector(DATA_WIDTH-1 downto 0);
		wb_dat_out     : out std_logic_vector(DATA_WIDTH-1 downto 0);
		wb_ack_out     : out std_logic;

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

	-- Circular buffer storage type (256 rows x 33 bits)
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

	-- =========================================================================
	-- 1. FIFO Occupancy Flags and Head Peek
	-- =========================================================================
	tx_empty <= '1' when tx_count = 0 else '0';
	tx_full  <= '1' when tx_count = to_unsigned(FIFO_DEPTH, tx_count'length) else '0';
	tx_head  <= tx_mem(to_integer(tx_rd_ptr));

	rx_empty <= '1' when rx_count = 0 else '0';
	rx_full  <= '1' when rx_count = to_unsigned(FIFO_DEPTH, rx_count'length) else '0';
	rx_head  <= rx_mem(to_integer(rx_rd_ptr));

	-- =========================================================================
	-- 2. Status Register (FIFO_SR, +0x0C)
	-- =========================================================================
	fifo_sr(0)            <= tx_empty;
	fifo_sr(1)            <= tx_full;
	fifo_sr(2)            <= rx_empty;
	fifo_sr(3)            <= rx_full;
	fifo_sr(4)            <= rx_head(DATA_WIDTH) when rx_empty = '0' else '0';
	fifo_sr(7 downto 5)   <= (others => '0');
	fifo_sr(19 downto 8)  <= std_logic_vector(resize(tx_count, 12));
	fifo_sr(31 downto 20) <= std_logic_vector(resize(rx_count, 12));

	-- =========================================================================
	-- 3. Wishbone B4 Slave Decoding
	-- =========================================================================
	wb_valid   <= wb_cyc_in and wb_stb_in and (not wb_ack_reg);
	wb_reg_sel <= wb_adr_in(4 downto 2);

	wb_ack_out <= wb_ack_reg;
	wb_dat_out <= wb_rdata_reg;

	-- TX push on write to +0x00 (FIFO_TX_DATA, TLAST='0') or +0x04 (FIFO_TX_LAST, TLAST='1')
	tx_push <= '1' when (wb_valid = '1' and wb_we_in = '1' and
						 (wb_reg_sel = "000" or wb_reg_sel = "001")) else '0';

	tx_din  <= ('1' & wb_dat_in) when wb_reg_sel = "001" else
			   ('0' & wb_dat_in);

	-- RX pop on read from +0x08 (FIFO_RX_DATA)
	rx_pop  <= '1' when (wb_valid = '1' and wb_we_in = '0' and
						 wb_reg_sel = "010") else '0';

	-- Auto-clearing 1-cycle flush pulses on write to +0x10 (FIFO_CR)
	tx_flush <= wb_dat_in(0) when (wb_valid = '1' and wb_we_in = '1' and wb_reg_sel = "100") else '0';
	rx_flush <= wb_dat_in(1) when (wb_valid = '1' and wb_we_in = '1' and wb_reg_sel = "100") else '0';

	wb_proc : process(clk)
	begin
		if rising_edge(clk) then
			if reset = '1' then
				wb_ack_reg   <= '0';
				wb_rdata_reg <= (others => '0');
			else
				wb_ack_reg <= '0';

				if wb_valid = '1' then
					wb_ack_reg <= '1';

					if wb_we_in = '0' then
						case wb_reg_sel is
							when "010" => -- +0x08: FIFO_RX_DATA
								if rx_empty = '0' then
									wb_rdata_reg <= rx_head(DATA_WIDTH-1 downto 0);
								else
									wb_rdata_reg <= (others => '0');
								end if;

							when "011" => -- +0x0C: FIFO_SR
								wb_rdata_reg <= fifo_sr;

							when others =>
								wb_rdata_reg <= (others => '0');
						end case;
					end if;
				end if;
			end if;
		end if;
	end process wb_proc;

	-- =========================================================================
	-- 4. AXI4-Stream Master Interface (TX FIFO -> Accelerator)
	-- =========================================================================
	m_axis_tvalid_int <= (not tx_empty) and (not reset);
	m_axis_tvalid     <= m_axis_tvalid_int;
	m_axis_tdata      <= tx_head(DATA_WIDTH-1 downto 0) when tx_empty = '0' else (others => '0');
	m_axis_tlast      <= tx_head(DATA_WIDTH)            when tx_empty = '0' else '0';

	tx_pop <= m_axis_tvalid_int and m_axis_tready;

	-- =========================================================================
	-- 5. AXI4-Stream Slave Interface (Accelerator -> RX FIFO)
	-- =========================================================================
	s_axis_tready_int <= (not rx_full) and (not reset);
	s_axis_tready     <= s_axis_tready_int;

	rx_push <= s_axis_tvalid and s_axis_tready_int;
	rx_din  <= s_axis_tlast & s_axis_tdata;

	-- =========================================================================
	-- 6. TX FIFO Control and Memory Array
	-- =========================================================================
	tx_do_push <= tx_push and (not tx_full);
	tx_do_pop  <= tx_pop  and (not tx_empty);
	tx_mem_we  <= tx_do_push and (not reset) and (not tx_flush);

	tx_ram_proc : process(clk)
	begin
		if rising_edge(clk) then
			if tx_mem_we = '1' then
				tx_mem(to_integer(tx_wr_ptr)) <= tx_din;
			end if;
		end if;
	end process tx_ram_proc;

	tx_ctrl_proc : process(clk)
	begin
		if rising_edge(clk) then
			if reset = '1' or tx_flush = '1' then
				tx_wr_ptr <= (others => '0');
				tx_rd_ptr <= (others => '0');
				tx_count  <= (others => '0');
			else
				if tx_do_push = '1' then
					tx_wr_ptr <= tx_wr_ptr + 1;
				end if;

				if tx_do_pop = '1' then
					tx_rd_ptr <= tx_rd_ptr + 1;
				end if;

				if tx_do_push = '1' and tx_do_pop = '0' then
					tx_count <= tx_count + 1;
				elsif tx_do_push = '0' and tx_do_pop = '1' then
					tx_count <= tx_count - 1;
				end if;
			end if;
		end if;
	end process tx_ctrl_proc;

	-- =========================================================================
	-- 7. RX FIFO Control and Memory Array
	-- =========================================================================
	rx_do_push <= rx_push and (not rx_full);
	rx_do_pop  <= rx_pop  and (not rx_empty);
	rx_mem_we  <= rx_do_push and (not reset) and (not rx_flush);

	rx_ram_proc : process(clk)
	begin
		if rising_edge(clk) then
			if rx_mem_we = '1' then
				rx_mem(to_integer(rx_wr_ptr)) <= rx_din;
			end if;
		end if;
	end process rx_ram_proc;

	rx_ctrl_proc : process(clk)
	begin
		if rising_edge(clk) then
			if reset = '1' or rx_flush = '1' then
				rx_wr_ptr <= (others => '0');
				rx_rd_ptr <= (others => '0');
				rx_count  <= (others => '0');
			else
				if rx_do_push = '1' then
					rx_wr_ptr <= rx_wr_ptr + 1;
				end if;

				if rx_do_pop = '1' then
					rx_rd_ptr <= rx_rd_ptr + 1;
				end if;

				if rx_do_push = '1' and rx_do_pop = '0' then
					rx_count <= rx_count + 1;
				elsif rx_do_push = '0' and rx_do_pop = '1' then
					rx_count <= rx_count - 1;
				end if;
			end if;
		end if;
	end process rx_ctrl_proc;

end architecture rtl;