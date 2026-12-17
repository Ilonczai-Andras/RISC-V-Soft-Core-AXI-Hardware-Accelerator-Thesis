library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

-- =============================================================================
-- Generic Synchronous Circular FIFO
-- Synthesizes to Simple Dual-Port Distributed RAM (Xilinx UG901 template).
--
-- Notes:
--   - Capacity is 2^DEPTH_LOG2 words of DATA_WIDTH bits.
--   - Supports simultaneous push (wr_en) and pop (rd_en) in the same cycle.
--   - rd_data continuously reflects the head word (or all-zeros when empty).
--   - Memory array is intentionally not reset so Vivado infers RAM, not FFs.
-- =============================================================================
entity sync_fifo is
    generic (
        DATA_WIDTH : positive := 33;  -- Default: 32-bit TDATA + 1-bit TLAST                                                                                                                                 
        DEPTH_LOG2 : positive := 8    -- Default: 2^8 = 256 words                                                                                                                                            
    );
    port (
        clk     : in  std_logic;                                                                                                                                                                             
        reset   : in  std_logic;      -- Active-high synchronous reset                                                                                                                                       
        flush   : in  std_logic;      -- Active-high synchronous clear                                                                                                                                       

        -- Write interface (push)                                                                                                                                                                            
        wr_en   : in  std_logic;                                                                                                                                                                             
        wr_data : in  std_logic_vector(DATA_WIDTH-1 downto 0);                                                                                                                                               

        -- Read interface (FWFT peek + pop)                                                                                                                                                                  
        rd_en   : in  std_logic;                                                                                                                                                                             
        rd_data : out std_logic_vector(DATA_WIDTH-1 downto 0);                                                                                                                                               

        -- Status outputs                                                                                                                                                                                    
        empty   : out std_logic;                                                                                                                                                                             
        full    : out std_logic;                                                                                                                                                                             
        count   : out std_logic_vector(DEPTH_LOG2 downto 0)                                                                                                                                                  
    );
end entity sync_fifo;

architecture rtl of sync_fifo is

    constant FIFO_DEPTH : positive := 2**DEPTH_LOG2;

    type mem_t is array (0 to FIFO_DEPTH-1) of std_logic_vector(DATA_WIDTH-1 downto 0);

    signal mem       : mem_t := (others => (others => '0'));
    signal wr_ptr    : unsigned(DEPTH_LOG2-1 downto 0) := (others => '0');
    signal rd_ptr    : unsigned(DEPTH_LOG2-1 downto 0) := (others => '0');
    signal count_reg : unsigned(DEPTH_LOG2 downto 0)   := (others => '0');

    signal empty_int : std_logic;
    signal full_int  : std_logic;
    signal do_push   : std_logic;
    signal do_pop    : std_logic;
    signal mem_we    : std_logic;

begin

    -- Occupancy flags and FWFT head output
    empty_int <= '1' when count_reg = 0 else '0';
    full_int  <= '1' when count_reg = to_unsigned(FIFO_DEPTH, count_reg'length) else '0';

    empty   <= empty_int;
    full    <= full_int;
    count   <= std_logic_vector(count_reg);
    rd_data <= mem(to_integer(rd_ptr)) when empty_int = '0' else (others => '0');

    -- Guarded push/pop enables
    do_push <= wr_en and (not full_int);
    do_pop  <= rd_en and (not empty_int);
    mem_we  <= do_push and (not reset) and (not flush);

    -- Simple Dual-Port Distributed RAM write process (no reset on memory array)
    ram_proc : process(clk)
    begin
        if rising_edge(clk) then                                                                                                                                                                             
            if mem_we = '1' then                                                                                                                                                                             
                mem(to_integer(wr_ptr)) <= wr_data;                                                                                                                                                          
            end if;                                                                                                                                                                                          
        end if;                                                                                                                                                                                              
    end process ram_proc;

    -- Pointer and occupancy counter control
    ctrl_proc : process(clk)
    begin
        if rising_edge(clk) then                                                                                                                                                                             
            if reset = '1' or flush = '1' then                                                                                                                                                               
                wr_ptr    <= (others => '0');                                                                                                                                                                
                rd_ptr    <= (others => '0');                                                                                                                                                                
                count_reg <= (others => '0');                                                                                                                                                                
            else                                                                                                                                                                                             
                if do_push = '1' then                                                                                                                                                                        
                    wr_ptr <= wr_ptr + 1;                                                                                                                                                                    
                end if;                                                                                                                                                                                      

                if do_pop = '1' then                                                                                                                                                                         
                    rd_ptr <= rd_ptr + 1;                                                                                                                                                                    
                end if;                                                                                                                                                                                      

                if do_push = '1' and do_pop = '0' then                                                                                                                                                       
                    count_reg <= count_reg + 1;                                                                                                                                                              
                elsif do_push = '0' and do_pop = '1' then                                                                                                                                                    
                    count_reg <= count_reg - 1;                                                                                                                                                              
                end if;                                                                                                                                                                                      
            end if;                                                                                                                                                                                          
        end if;                                                                                                                                                                                              
    end process ctrl_proc;
end architecture rtl;