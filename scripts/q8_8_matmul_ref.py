"""
q8_8_matmul_ref.py - Bit-Exact Q8.8 Fixed-Point Matrix Multiplier Reference Model
Project: RISC-V Soft-Core + AXI Hardware Accelerator Thesis (Sprint 7)

Bit-exact hardware contract (Python <-> VHDL q8_8_matmul_core <-> Bare-metal C):
    - Input/output element format : signed 16-bit Q8.8 (raw in [-32768, +32767])
    - Internal product            : signed 32-bit Q16.16
    - Internal accumulator        : signed 40-bit Q24.16 (overflow-free up to N=256)
    - Rounding (Q24.16 -> Q8.8)   : (acc + 128) >> 8  (arithmetic right shift, round-half-up)
    - Saturation & ERR_OVF        : clamp to [-32768, +32767]; sticky err_ovf=True if any element saturates
    - AXI4-Stream 32-bit packing  : little-endian 2x Q8.8 per word ([15:0]=even, [31:16]=odd),
                                    row-major A followed by row-major B on S_AXIS; row-major C on M_AXIS.

Usage:
    python scripts/q8_8_matmul_ref.py
    python scripts/q8_8_matmul_ref.py --generate-vectors tb/vectors
"""

import argparse
from pathlib import Path
from typing import List, Tuple

import numpy as np

FRAC_BITS = 8
SCALE = 1 << FRAC_BITS          # 256
ROUND_CONST = 1 << (FRAC_BITS - 1)  # 128 (0.5 LSB)
Q8_8_MIN = -32768               # -128.0
Q8_8_MAX = 32767                # +127.99609375
ACC40_MIN = -(1 << 39)
ACC40_MAX = (1 << 39) - 1


def float_to_q8_8(arr: np.ndarray) -> np.ndarray:
    """Quantize float array to signed 16-bit Q8.8 with round-half-up and saturation."""
    arr_f = np.asarray(arr, dtype=np.float64)
    raw = np.floor(arr_f * SCALE + 0.5).astype(np.int64)
    raw = np.clip(raw, Q8_8_MIN, Q8_8_MAX)
    return raw.astype(np.int16)


def q8_8_to_float(arr_q: np.ndarray) -> np.ndarray:
    """Convert signed 16-bit Q8.8 array to float64."""
    return np.asarray(arr_q, dtype=np.float64) / SCALE


def q8_8_matmul_hw(a_q: np.ndarray, b_q: np.ndarray) -> Tuple[np.ndarray, bool]:
    """
    Bit-exact hardware model of Q8.8 matrix multiplication C = A * B.

    Returns:
        (c_q, err_ovf):
            c_q     - (N, N) int16 Q8.8 output matrix
            err_ovf - True if any output element saturated outside [-32768, 32767]
    """
    a_i64 = np.asarray(a_q, dtype=np.int16).astype(np.int64)
    b_i64 = np.asarray(b_q, dtype=np.int16).astype(np.int64)

    if a_i64.ndim != 2 or b_i64.ndim != 2:
        raise ValueError("Inputs must be 2D matrices.")
    if a_i64.shape != b_i64.shape or a_i64.shape[0] != a_i64.shape[1]:
        raise ValueError(f"Expected equal square matrices, got {a_i64.shape} and {b_i64.shape}.")

    acc = a_i64 @ b_i64
    if np.any(acc < ACC40_MIN) or np.any(acc > ACC40_MAX):
        raise OverflowError("Internal 40-bit accumulator overflow!")

    # Round-half-up (+0.5 LSB) and arithmetic right shift by 8
    scaled = (acc + ROUND_CONST) >> FRAC_BITS

    ovf_mask = (scaled < Q8_8_MIN) | (scaled > Q8_8_MAX)
    err_ovf = bool(np.any(ovf_mask))

    c_q = np.clip(scaled, Q8_8_MIN, Q8_8_MAX).astype(np.int16)
    return c_q, err_ovf


def pack_q8_8_to_words(mat_q: np.ndarray) -> List[int]:
    """Pack row-major Q8.8 matrix into 32-bit little-endian AXI4-Stream words (2 elements/word)."""
    flat = np.asarray(mat_q, dtype=np.int16).ravel()
    if flat.size % 2 != 0:
        raise ValueError("Matrix element count must be even for 32-bit packing.")

    words: List[int] = []
    for i in range(0, flat.size, 2):
        lo = int(flat[i]) & 0xFFFF
        hi = int(flat[i + 1]) & 0xFFFF
        words.append((hi << 16) | lo)
    return words


def unpack_words_to_q8_8(words: List[int], n: int) -> np.ndarray:
    """Unpack 32-bit little-endian AXI4-Stream words into an (N, N) int16 Q8.8 matrix."""
    expected_words = (n * n) // 2
    if len(words) != expected_words:
        raise ValueError(f"Expected {expected_words} words for N={n}, got {len(words)}.")

    elems = np.empty(n * n, dtype=np.int16)
    for idx, w in enumerate(words):
        lo = w & 0xFFFF
        hi = (w >> 16) & 0xFFFF
        elems[2 * idx] = np.int16(lo - 0x10000 if lo >= 0x8000 else lo)
        elems[2 * idx + 1] = np.int16(hi - 0x10000 if hi >= 0x8000 else hi)
    return elems.reshape((n, n))


def run_self_tests() -> None:
    """Verify bit-exact arithmetic, rounding boundaries, saturation, and stream packing."""
    # Test 1: Identity matrix (4x4)
    a_f = np.array([
        [ 1.5,  -2.25,  0.125,  10.0],
        [-0.5,   3.75, -4.0,     0.0],
        [ 7.5,   0.0,   1.0,    -1.25],
        [-8.0,   2.5,  -0.75,    5.5],
    ], dtype=np.float64)
    a_q = float_to_q8_8(a_f)
    eye_q = float_to_q8_8(np.eye(4))
    c_q, ovf = q8_8_matmul_hw(a_q, eye_q)
    assert not ovf, "Identity test should not overflow"
    assert np.array_equal(c_q, a_q), "A * I must equal A exactly"

    # Test 2: Rounding boundaries (+0.5 LSB, +0.496 LSB, -0.5 LSB, -0.504 LSB)
    # Construct 4x4 where A[0,0]*B[0,j] produces exact Q16.16 sums: +128, +127, -128, -129
    a_rnd = np.zeros((4, 4), dtype=np.int16)
    b_rnd = np.zeros((4, 4), dtype=np.int16)
    a_rnd[0, 0] = 1
    b_rnd[0, 0] = 128   # +0.5 LSB -> rounds to +1
    b_rnd[0, 1] = 127   # +0.496 LSB -> rounds to 0
    b_rnd[0, 2] = -128  # -0.5 LSB -> rounds to 0 (round-half-up toward +inf)
    b_rnd[0, 3] = -129  # -0.504 LSB -> rounds to -1
    c_rnd, ovf = q8_8_matmul_hw(a_rnd, b_rnd)
    assert not ovf
    assert list(c_rnd[0]) == [1, 0, 0, -1], f"Unexpected rounding: {list(c_rnd[0])}"

    # Test 3: Positive and negative saturation + sticky ERR_OVF
    a_sat = np.zeros((4, 4), dtype=np.int16)
    b_sat = np.zeros((4, 4), dtype=np.int16)
    a_sat[0, 0] = float_to_q8_8(np.array([64.0]))[0]
    a_sat[1, 0] = float_to_q8_8(np.array([-64.0]))[0]
    b_sat[0, 0] = float_to_q8_8(np.array([4.0]))[0]   # +256.0 -> saturates to +32767
    c_sat, ovf = q8_8_matmul_hw(a_sat, b_sat)
    assert ovf is True, "Saturation test must assert err_ovf"
    assert c_sat[0, 0] == Q8_8_MAX, f"Expected +32767, got {c_sat[0, 0]}"
    assert c_sat[1, 0] == Q8_8_MIN, f"Expected -32768, got {c_sat[1, 0]}"

    # Test 4: 32-bit little-endian pack/unpack round-trip
    words = pack_q8_8_to_words(a_q)
    assert len(words) == 8
    # First two elements: 1.5 (0x0180) and -2.25 (-576 = 0xFDC0) -> 0xFDC00180
    assert words[0] == 0xFDC00180, f"Packing mismatch: 0x{words[0]:08X}"
    assert np.array_equal(unpack_words_to_q8_8(words, 4), a_q)

    # Test 5: Exact Q8.8 error bound (<= 0.5 LSB) vs float64 of quantized inputs (no saturation)
    rng = np.random.default_rng(12345)
    for n in (4, 8, 16):
        a_rand = float_to_q8_8(rng.uniform(-2.0, 2.0, size=(n, n)))
        b_rand = float_to_q8_8(rng.uniform(-2.0, 2.0, size=(n, n)))
        c_hw, ovf = q8_8_matmul_hw(a_rand, b_rand)
        assert not ovf, f"Unexpected overflow for N={n}"
        c_exact = q8_8_to_float(a_rand) @ q8_8_to_float(b_rand)
        max_err = float(np.max(np.abs(q8_8_to_float(c_hw) - c_exact)))
        assert max_err <= (0.5 / SCALE) + 1e-12, f"Rounding error exceeded 0.5 LSB: {max_err}"

    print("[PASS] All 5 Q8.8 bit-exact self-tests passed.")


def evaluate_accuracy(dimensions=(4, 8, 16), num_trials: int = 100, seed: int = 2026) -> None:
    """Measure quantization error of Q8.8 hardware model vs float64 reference."""
    rng = np.random.default_rng(seed)
    print("\n=== Q8.8 Quantization Error Analysis (vs IEEE-754 float64, 100 trials/size) ===")
    print(f"{'Dim':>5} | {'Range':>10} | {'MaxErr(HW)':>11} | {'RMSE(Full)':>11} | {'SQNR (dB)':>10} | {'OVF':>4}")
    print("-" * 68)

    for n in dimensions:
        # Scale input range so output values stay safely within Q8.8 dynamic range
        bound = 4.0 if n == 4 else (2.5 if n == 8 else 1.5)
        max_err_hw = 0.0
        sq_err_sum = 0.0
        sq_sig_sum = 0.0
        ovf_count = 0

        for _ in range(num_trials):
            a_f = rng.uniform(-bound, bound, size=(n, n))
            b_f = rng.uniform(-bound, bound, size=(n, n))
            c_ref_full = a_f @ b_f

            a_q = float_to_q8_8(a_f)
            b_q = float_to_q8_8(b_f)
            c_q, ovf = q8_8_matmul_hw(a_q, b_q)
            if ovf:
                ovf_count += 1

            c_hw_f = q8_8_to_float(c_q)
            c_ref_q = q8_8_to_float(a_q) @ q8_8_to_float(b_q)

            max_err_hw = max(max_err_hw, float(np.max(np.abs(c_hw_f - c_ref_q))))
            diff_full = c_hw_f - c_ref_full
            sq_err_sum += float(np.sum(diff_full * diff_full))
            sq_sig_sum += float(np.sum(c_ref_full * c_ref_full))

        rmse_full = np.sqrt(sq_err_sum / (num_trials * n * n))
        sqnr_db = 10.0 * np.log10(sq_sig_sum / sq_err_sum) if sq_err_sum > 0 else float("inf")
        print(
            f"{n:>2}x{n:<2} | [{-bound:+.1f},{bound:+.1f}] | "
            f"{max_err_hw:>11.6f} | {rmse_full:>11.6f} | {sqnr_db:>10.2f} | {ovf_count:>4d}"
        )


def write_hex(path: Path, words: List[int]) -> None:
    with path.open("w", encoding="ascii") as f:
        for w in words:
            f.write(f"{w:08x}\n")


def generate_vectors(out_dir: Path, seed: int = 2026) -> None:
    """Generate deterministic AXI4-Stream golden test vectors for VHDL testbenches."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    cases = []

    # 1. N=4 identity + signed fractions
    a_id = float_to_q8_8(np.array([
        [ 1.5,  -2.25,  0.125,  10.0],
        [-0.5,   3.75, -4.0,     0.0],
        [ 7.5,   0.0,   1.0,    -1.25],
        [-8.0,   2.5,  -0.75,    5.5],
    ]))
    cases.append(("n4_identity", 4, a_id, float_to_q8_8(np.eye(4))))

    # 2. N=4, 8, 16 random signed Q8.8 (no overflow)
    for n, bound in ((4, 4.0), (8, 2.5), (16, 1.5)):
        a_r = float_to_q8_8(rng.uniform(-bound, bound, size=(n, n)))
        b_r = float_to_q8_8(rng.uniform(-bound, bound, size=(n, n)))
        cases.append((f"n{n}_random", n, a_r, b_r))

    # 3. N=4 intentional saturation / overflow test
    a_ovf = float_to_q8_8(np.array([
        [ 64.0,  32.0,   1.0,  0.0],
        [-64.0, -32.0,   0.0,  1.0],
        [  1.5,  -2.5,   3.0, -4.0],
        [  0.5,   0.5,   0.5,  0.5],
    ]))
    b_ovf = float_to_q8_8(np.array([
        [  4.0,   0.0,   1.0,  0.0],
        [  2.0,   1.0,   0.0,  1.0],
        [  0.0,   1.0,  -1.0,  0.5],
        [  0.0,   0.0,   0.5, -0.5],
    ]))
    cases.append(("n4_overflow", 4, a_ovf, b_ovf))

    summary_lines = [
        "Q8.8 Matrix Multiplier Golden Test Vectors (AXI4-Stream 32-bit packed)",
        "=" * 72,
    ]

    for name, n, a_q, b_q in cases:
        c_q, ovf = q8_8_matmul_hw(a_q, b_q)
        tx_words = pack_q8_8_to_words(a_q) + pack_q8_8_to_words(b_q)
        rx_words = pack_q8_8_to_words(c_q)

        write_hex(out_dir / f"{name}_tx.hex", tx_words)
        write_hex(out_dir / f"{name}_rx.hex", rx_words)

        c_exact = q8_8_to_float(a_q) @ q8_8_to_float(b_q)
        max_err = float(np.max(np.abs(q8_8_to_float(c_q) - c_exact)))
        summary_lines.append(
            f"{name:14s} | N={n:2d} | tx_words={len(tx_words):3d} | "
            f"rx_words={len(rx_words):3d} | err_ovf={int(ovf)} | max_err={max_err:.6f}"
        )

    summary_path = out_dir / "summary.txt"
    summary_path.write_text("\n".join(summary_lines) + "\n", encoding="ascii")
    print(f"\n[OK] Golden test vectors generated in: {out_dir}")
    for line in summary_lines[2:]:
        print("  " + line)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bit-exact Q8.8 fixed-point matrix multiplier reference model."
    )
    parser.add_argument(
        "--generate-vectors",
        type=Path,
        default=None,
        help="Optional output directory to generate VHDL golden HEX test vectors.",
    )
    args = parser.parse_args()

    run_self_tests()
    evaluate_accuracy()

    if args.generate_vectors is not None:
        generate_vectors(args.generate_vectors)


if __name__ == "__main__":
    main()