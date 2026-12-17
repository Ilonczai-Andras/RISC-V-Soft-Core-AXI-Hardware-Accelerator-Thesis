// =============================================================================
// Potato RISC-V SoC - AXI4-Stream FIFO Adapter Loopback Verification
// Sprint 6 Bare-Metal C Test Suite
// =============================================================================

#include <stdint.h>
#include <stdbool.h>

#include "platform.h"
#include "potato.h"
#include "uart.h"

// =============================================================================
// Wishbone <-> AXI4-Stream FIFO MMIO Register Map (Base: 0xC000_7000)
// =============================================================================
#define PLATFORM_AXIS_FIFO_BASE     0xc0007000U

#define FIFO_REG_TX_DATA_OFFSET     0x00U  // W: Push 32-bit word (TLAST = 0)
#define FIFO_REG_TX_LAST_OFFSET     0x04U  // W: Push 32-bit word (TLAST = 1)
#define FIFO_REG_RX_DATA_OFFSET     0x08U  // R: Pop 32-bit word (0 if empty)
#define FIFO_REG_SR_OFFSET          0x0cU  // R: Status Register
#define FIFO_REG_CR_OFFSET          0x10U  // W: Control Register (auto-clear)

#define FIFO_REG_TX_DATA (*(volatile uint32_t *)(PLATFORM_AXIS_FIFO_BASE + FIFO_REG_TX_DATA_OFFSET))
#define FIFO_REG_TX_LAST (*(volatile uint32_t *)(PLATFORM_AXIS_FIFO_BASE + FIFO_REG_TX_LAST_OFFSET))
#define FIFO_REG_RX_DATA (*(volatile uint32_t *)(PLATFORM_AXIS_FIFO_BASE + FIFO_REG_RX_DATA_OFFSET))
#define FIFO_REG_SR      (*(volatile uint32_t *)(PLATFORM_AXIS_FIFO_BASE + FIFO_REG_SR_OFFSET))
#define FIFO_REG_CR      (*(volatile uint32_t *)(PLATFORM_AXIS_FIFO_BASE + FIFO_REG_CR_OFFSET))

// Status Register (FIFO_SR) Bit Definitions
#define FIFO_SR_TX_EMPTY            (1U << 0)
#define FIFO_SR_TX_FULL             (1U << 1)
#define FIFO_SR_RX_EMPTY            (1U << 2)
#define FIFO_SR_RX_FULL             (1U << 3)
#define FIFO_SR_RX_TLAST            (1U << 4)
#define FIFO_SR_TX_COUNT(sr)        (((sr) >> 8)  & 0xfffU)
#define FIFO_SR_RX_COUNT(sr)        (((sr) >> 20) & 0xfffU)

#define FIFO_SR_RESET_EXPECTED      (FIFO_SR_TX_EMPTY | FIFO_SR_RX_EMPTY) // 0x00000005

// Control Register (FIFO_CR) Bit Definitions
#define FIFO_CR_TX_FLUSH            (1U << 0)
#define FIFO_CR_RX_FLUSH            (1U << 1)

#define FIFO_DEPTH                  256U

static struct uart uart0;

void exception_handler(uint32_t cause, void * epc, void * regbase)
{
    (void)cause;
    (void)epc;
    (void)regbase;

    uart_tx_string(&uart0, "\r\n[TRAP] Fatal Exception / Bus Error! Halt.\r\n");
    while (1) {
        potato_wfi();
    }
}

int main(void)
{
    bool all_passed = true;

    uart_initialize(&uart0, (volatile void *)PLATFORM_UART0_BASE);
    uart_set_divisor(&uart0, uart_baud2divisor(115200, PLATFORM_SYSCLK_FREQ));

    uart_tx_string(&uart0, "\r\n=========================================\r\n");
    uart_tx_string(&uart0, " Potato SoC - AXI4-Stream FIFO Loopback\r\n");
    uart_tx_string(&uart0, " Bare-Metal C Verification (Sprint 6)\r\n");
    uart_tx_string(&uart0, "=========================================\r\n\r\n");

    // -------------------------------------------------------------------------
    // TEST 1: Reset state and empty RX read protection
    // -------------------------------------------------------------------------
    uart_tx_string(&uart0, "[TEST 1] Reset SR & empty RX read... ");
    uint32_t sr_init = FIFO_REG_SR;
    uint32_t empty_rd = FIFO_REG_RX_DATA;
    uint32_t sr_after_empty = FIFO_REG_SR;

    if (sr_init == FIFO_SR_RESET_EXPECTED &&
        empty_rd == 0U &&
        sr_after_empty == FIFO_SR_RESET_EXPECTED) {
        uart_tx_string(&uart0, "PASS\r\n");
    } else {
        uart_tx_string(&uart0, "FAIL!\r\n");
        all_passed = false;
    }

    // -------------------------------------------------------------------------
    // TEST 2: 4-word packet loopback with TLAST propagation
    // -------------------------------------------------------------------------
    uart_tx_string(&uart0, "[TEST 2] 4-word loopback & TLAST... ");
    const uint32_t pkt[4] = {
        0x01000200U, // Q8.8 pair: (2.0, 1.0)
        0x0380ff00U, // Q8.8 pair: (-1.0, 3.5)
        0x12345678U,
        0xdeadbeefU  // TLAST = 1
    };

    FIFO_REG_TX_DATA = pkt[0];
    FIFO_REG_TX_DATA = pkt[1];
    FIFO_REG_TX_DATA = pkt[2];
    FIFO_REG_TX_LAST = pkt[3];

    bool t2_ok = true;
    uint32_t sr = FIFO_REG_SR;
    if (FIFO_SR_TX_COUNT(sr) != 0U || FIFO_SR_RX_COUNT(sr) != 4U) {
        t2_ok = false;
    }

    for (uint32_t i = 0; i < 4U; i++) {
        sr = FIFO_REG_SR;
        bool expected_tlast = (i == 3U);
        bool actual_tlast = ((sr & FIFO_SR_RX_TLAST) != 0U);
        uint32_t word = FIFO_REG_RX_DATA;

        if (actual_tlast != expected_tlast || word != pkt[i]) {
            t2_ok = false;
        }
    }

    if (FIFO_REG_SR != FIFO_SR_RESET_EXPECTED) {
        t2_ok = false;
    }

    if (t2_ok) {
        uart_tx_string(&uart0, "PASS\r\n");
    } else {
        uart_tx_string(&uart0, "FAIL!\r\n");
        all_passed = false;
    }

    // -------------------------------------------------------------------------
    // TEST 3: Backpressure (256 in RX + 8 queued in TX = 264 words)
    // -------------------------------------------------------------------------
    uart_tx_string(&uart0, "[TEST 3] Backpressure (264 words)... ");
    const uint32_t extra_tx = 8U;
    const uint32_t total_words = FIFO_DEPTH + extra_tx;

    for (uint32_t i = 0; i < total_words - 1U; i++) {
        FIFO_REG_TX_DATA = (0xa5000000U | i);
    }
    FIFO_REG_TX_LAST = (0xa5000000U | (total_words - 1U));

    bool t3_ok = true;
    sr = FIFO_REG_SR;
    if ((sr & FIFO_SR_RX_FULL) == 0U ||
        (sr & FIFO_SR_TX_EMPTY) != 0U ||
        FIFO_SR_RX_COUNT(sr) != FIFO_DEPTH ||
        FIFO_SR_TX_COUNT(sr) != extra_tx) {
        t3_ok = false;
    }

    for (uint32_t i = 0; i < total_words; i++) {
        sr = FIFO_REG_SR;
        bool expected_tlast = (i == (total_words - 1U));
        bool actual_tlast = ((sr & FIFO_SR_RX_TLAST) != 0U);
        uint32_t word = FIFO_REG_RX_DATA;

        if (actual_tlast != expected_tlast || word != (0xa5000000U | i)) {
            t3_ok = false;
        }
    }

    if (FIFO_REG_SR != FIFO_SR_RESET_EXPECTED) {
        t3_ok = false;
    }

    if (t3_ok) {
        uart_tx_string(&uart0, "PASS\r\n");
    } else {
        uart_tx_string(&uart0, "FAIL!\r\n");
        all_passed = false;
    }

    // -------------------------------------------------------------------------
    // TEST 4: Simultaneous TX & RX flush + post-flush recovery
    // -------------------------------------------------------------------------
    uart_tx_string(&uart0, "[TEST 4] TX/RX Flush & recovery... ");
    for (uint32_t i = 0; i < FIFO_DEPTH + 4U; i++) {
        FIFO_REG_TX_DATA = (0x5a000000U | i);
    }

    FIFO_REG_CR = (FIFO_CR_TX_FLUSH | FIFO_CR_RX_FLUSH);

    bool t4_ok = (FIFO_REG_SR == FIFO_SR_RESET_EXPECTED);

    // Verify flush auto-cleared and fresh word transfers cleanly
    FIFO_REG_TX_LAST = 0xcafebabeU;
    sr = FIFO_REG_SR;
    if (FIFO_SR_RX_COUNT(sr) != 1U || (sr & FIFO_SR_RX_TLAST) == 0U) {
        t4_ok = false;
    }
    if (FIFO_REG_RX_DATA != 0xcafebabeU || FIFO_REG_SR != FIFO_SR_RESET_EXPECTED) {
        t4_ok = false;
    }

    if (t4_ok) {
        uart_tx_string(&uart0, "PASS\r\n");
    } else {
        uart_tx_string(&uart0, "FAIL!\r\n");
        all_passed = false;
    }

    // -------------------------------------------------------------------------
    // Summary
    // -------------------------------------------------------------------------
    uart_tx_string(&uart0, "\r\n-----------------------------------------\r\n");
    if (all_passed) {
        uart_tx_string(&uart0, " *** ALL SPRINT 6 TESTS PASSED (PASS) ***\r\n");
    } else {
        uart_tx_string(&uart0, " !!! SOME TESTS FAILED (FAIL) !!!\r\n");
    }
    uart_tx_string(&uart0, "-----------------------------------------\r\n");

    while (1) {
        potato_wfi();
    }

    return 0;
}