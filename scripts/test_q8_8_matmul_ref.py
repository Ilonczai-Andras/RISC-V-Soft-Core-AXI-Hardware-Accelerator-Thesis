"""
test_q8_8_matmul_ref.py - Exhaustive pytest suite for Q8.8 fixed-point matmul model
Run: pytest -v scripts/test_q8_8_matmul_ref.py
"""

import sys
from pathlib import Path

import numpy as np
import pytest

# Allow running pytest from either repo root or scripts/
sys.path.insert(0, str(Path(__file__).resolve().parent))

from q8_8_matmul_ref import (  # noqa: E402
    Q8_8_MAX,
    Q8_8_MIN,
    SCALE,
    float_to_q8_8,
    generate_vectors,
    pack_q8_8_to_words,
    q8_8_matmul_hw,
    q8_8_to_float,
    unpack_words_to_q8_8,
)


# =============================================================================
# 1. Basic Matrix Identities (N = 4, 8, 16)
# =============================================================================
@pytest.mark.parametrize("n", [4, 8, 16])
def test_zero_matrix(n):
    rng = np.random.default_rng(100 + n)
    a_q = float_to_q8_8(rng.uniform(-10.0, 10.0, size=(n, n)))
    zero_q = np.zeros((n, n), dtype=np.int16)

    c1, ovf1 = q8_8_matmul_hw(a_q, zero_q)
    c2, ovf2 = q8_8_matmul_hw(zero_q, a_q)

    assert not ovf1 and not ovf2
    assert np.array_equal(c1, zero_q)
    assert np.array_equal(c2, zero_q)


@pytest.mark.parametrize("n", [4, 8, 16])
def test_identity_left_and_right(n):
    rng = np.random.default_rng(200 + n)
    a_q = float_to_q8_8(rng.uniform(-100.0, 100.0, size=(n, n)))
    eye_q = float_to_q8_8(np.eye(n))

    c_right, ovf_r = q8_8_matmul_hw(a_q, eye_q)
    c_left, ovf_l = q8_8_matmul_hw(eye_q, a_q)

    assert not ovf_r and not ovf_l
    assert np.array_equal(c_right, a_q)
    assert np.array_equal(c_left, a_q)


@pytest.mark.parametrize("factor", [0.5, -0.25, 2.0, -3.5])
def test_diagonal_scaling(factor):
    a_f = np.array([
        [ 2.0, -4.0,  1.0,  0.5],
        [-1.0,  0.0,  3.0, -2.5],
        [ 4.0,  1.5, -0.5,  2.0],
        [-3.0,  2.0,  1.0, -1.5],
    ])
    a_q = float_to_q8_8(a_f)
    scale_q = float_to_q8_8(factor * np.eye(4))

    c_q, ovf = q8_8_matmul_hw(a_q, scale_q)
    assert not ovf
    assert np.array_equal(c_q, float_to_q8_8(a_f * factor))


def test_permutation_and_non_commutativity():
    # Anti-diagonal permutation matrix reverses columns when right-multiplied,
    # and reverses rows when left-multiplied (verifies row-major indexing).
    a_q = float_to_q8_8(np.arange(1, 17, dtype=np.float64).reshape(4, 4) * 0.5)
    p_q = float_to_q8_8(np.fliplr(np.eye(4)))

    c_ap, ovf1 = q8_8_matmul_hw(a_q, p_q)
    c_pa, ovf2 = q8_8_matmul_hw(p_q, a_q)

    assert not ovf1 and not ovf2
    assert np.array_equal(c_ap, np.fliplr(a_q))
    assert np.array_equal(c_pa, np.flipud(a_q))
    assert not np.array_equal(c_ap, c_pa)


# =============================================================================
# 2. Sign Quadrants & Two's Complement Asymmetric Boundaries
# =============================================================================
def test_all_sign_quadrants():
    a_q = float_to_q8_8(np.array([
        [ 3.5,  0.0, 0.0, 0.0],
        [-3.5,  0.0, 0.0, 0.0],
        [ 0.0,  0.0, 0.0, 0.0],
        [ 0.0,  0.0, 0.0, 0.0],
    ]))
    b_q = float_to_q8_8(np.array([
        [ 2.25, -2.25, 0.0, 0.0],
        [ 0.0,   0.0,  0.0, 0.0],
        [ 0.0,   0.0,  0.0, 0.0],
        [ 0.0,   0.0,  0.0, 0.0],
    ]))
    c_q, ovf = q8_8_matmul_hw(a_q, b_q)
    assert not ovf
    assert q8_8_to_float(c_q[0, 0]) == pytest.approx( 7.875)
    assert q8_8_to_float(c_q[0, 1]) == pytest.approx(-7.875)
    assert q8_8_to_float(c_q[1, 0]) == pytest.approx(-7.875)
    assert q8_8_to_float(c_q[1, 1]) == pytest.approx( 7.875)


def test_exact_min_max_boundaries_no_overflow():
    a_q = np.zeros((4, 4), dtype=np.int16)
    b_q = np.zeros((4, 4), dtype=np.int16)
    a_q[0, 0] = Q8_8_MIN  # -128.0
    a_q[1, 0] = Q8_8_MAX  # +127.99609375
    b_q[0, 0] = SCALE     # +1.0

    c_q, ovf = q8_8_matmul_hw(a_q, b_q)
    assert not ovf
    assert c_q[0, 0] == Q8_8_MIN
    assert c_q[1, 0] == Q8_8_MAX


def test_asymmetric_neg_min_times_neg_one_overflows():
    # (-128.0) * (-1.0) = +128.0 -> exceeds +127.99609375 -> saturates to +32767
    a_q = np.zeros((4, 4), dtype=np.int16)
    b_q = np.zeros((4, 4), dtype=np.int16)
    a_q[0, 0] = Q8_8_MIN
    b_q[0, 0] = -SCALE

    c_q, ovf = q8_8_matmul_hw(a_q, b_q)
    assert ovf is True
    assert c_q[0, 0] == Q8_8_MAX


def test_neg_min_times_neg_min_no_sign_wrap():
    # (-32768) * (-32768) = +1,073,741,824 -> must saturate positive (+32767), not wrap negative
    a_q = np.zeros((4, 4), dtype=np.int16)
    b_q = np.zeros((4, 4), dtype=np.int16)
    a_q[0, 0] = Q8_8_MIN
    b_q[0, 0] = Q8_8_MIN

    c_q, ovf = q8_8_matmul_hw(a_q, b_q)
    assert ovf is True
    assert c_q[0, 0] == Q8_8_MAX


# =============================================================================
# 3. Rounding Boundaries & Multi-Term Accumulation
# =============================================================================
@pytest.mark.parametrize(
    "raw_acc, expected_q",
    [
        ( 128,  1),  # +0.5 LSB -> +1
        ( 127,  0),  # +0.496 LSB -> 0
        (-128,  0),  # -0.5 LSB -> 0 (round-half-up toward +inf)
        (-129, -1),  # -0.504 LSB -> -1
        ( 384,  2),  # +1.5 LSB -> +2
        (-384, -1),  # -1.5 LSB -> -1
        (-385, -2),  # -1.504 LSB -> -2
    ],
)
def test_rounding_boundaries(raw_acc, expected_q):
    a_q = np.zeros((4, 4), dtype=np.int16)
    b_q = np.zeros((4, 4), dtype=np.int16)
    a_q[0, 0] = 1
    b_q[0, 0] = raw_acc

    c_q, ovf = q8_8_matmul_hw(a_q, b_q)
    assert not ovf
    assert int(c_q[0, 0]) == expected_q


def test_rounding_induced_positive_boundary_overflow():
    # acc = 32767 * 256 + 128 -> rounds to 32768 -> saturates to 32767 + ERR_OVF
    a_q = np.zeros((4, 4), dtype=np.int16)
    b_q = np.zeros((4, 4), dtype=np.int16)
    a_q[0, 0], b_q[0, 0] = Q8_8_MAX, SCALE
    a_q[0, 1], b_q[1, 0] = 1, 128
    c_ovf, ovf1 = q8_8_matmul_hw(a_q, b_q)
    assert ovf1 is True
    assert c_ovf[0, 0] == Q8_8_MAX

    # acc = 32767 * 256 + 127 -> rounds to 32767 -> NO overflow
    b_q[1, 0] = 127
    c_ok, ovf2 = q8_8_matmul_hw(a_q, b_q)
    assert ovf2 is False
    assert c_ok[0, 0] == Q8_8_MAX


def test_rounding_induced_negative_boundary_overflow():
    # acc = -32768 * 256 - 128 -> (-8388736 + 128) >> 8 = -32768 -> NO overflow
    a_q = np.zeros((4, 4), dtype=np.int16)
    b_q = np.zeros((4, 4), dtype=np.int16)
    a_q[0, 0], b_q[0, 0] = Q8_8_MIN, SCALE
    a_q[0, 1], b_q[1, 0] = 1, -128
    c_ok, ovf1 = q8_8_matmul_hw(a_q, b_q)
    assert ovf1 is False
    assert c_ok[0, 0] == Q8_8_MIN

    # acc = -32768 * 256 - 129 -> rounds to -32769 -> saturates to -32768 + ERR_OVF
    b_q[1, 0] = -129
    c_ovf, ovf2 = q8_8_matmul_hw(a_q, b_q)
    assert ovf2 is True
    assert c_ovf[0, 0] == Q8_8_MIN


def test_multi_term_fractional_accumulation_rounds_only_at_end():
    # 16 terms each equal to 1 * 16 = 16 (individually < 0.5 LSB, would round to 0),
    # but exact 40-bit sum is 16 * 16 = 256 -> exact 1 LSB output.
    a_q = np.zeros((16, 16), dtype=np.int16)
    b_q = np.zeros((16, 16), dtype=np.int16)
    a_q[0, :] = 1
    b_q[:, 0] = 16

    c_q, ovf = q8_8_matmul_hw(a_q, b_q)
    assert not ovf
    assert int(c_q[0, 0]) == 1


# =============================================================================
# 4. 40-bit Accumulator Stress & Intermediate Cancellation
# =============================================================================
def test_40bit_accumulator_extreme_n16_stress():
    # Every accumulator reaches 16 * (-32768) * (-32768) = +17,179,869,184 (> 2^31 - 1),
    # safely inside signed 40-bit [-2^39, 2^39-1]; all outputs saturate to +32767.
    a_q = np.full((16, 16), Q8_8_MIN, dtype=np.int16)
    b_q = np.full((16, 16), Q8_8_MIN, dtype=np.int16)

    c_q, ovf = q8_8_matmul_hw(a_q, b_q)
    assert ovf is True
    assert np.all(c_q == Q8_8_MAX)


def test_large_intermediate_cancellation_no_overflow():
    # Intermediate partial sums reach +20,000.0 (far above +128.0),
    # then cancel back to 0.0 -> must produce 0 with ERR_OVF = False.
    a_q = np.zeros((4, 4), dtype=np.int16)
    b_q = np.zeros((4, 4), dtype=np.int16)
    a_q[0, :] = float_to_q8_8(np.array([100.0, 100.0, -100.0, -100.0]))
    b_q[:, 0] = float_to_q8_8(np.array([100.0, 100.0,  100.0,  100.0]))

    c_q, ovf = q8_8_matmul_hw(a_q, b_q)
    assert ovf is False
    assert int(c_q[0, 0]) == 0


# =============================================================================
# 5. Conversion, Packing, Validation & Random Error Bounds
# =============================================================================
def test_float_q8_8_conversion_clipping_and_exact():
    vals = np.array([-500.0, -128.0, -1.25, 0.0, 0.00390625, 127.99609375, 500.0])
    q = float_to_q8_8(vals)
    assert list(q) == [Q8_8_MIN, Q8_8_MIN, -320, 0, 1, Q8_8_MAX, Q8_8_MAX]
    assert np.allclose(q8_8_to_float(q[1:6]), vals[1:6])


@pytest.mark.parametrize("n", [4, 8, 16])
def test_stream_pack_unpack_roundtrip(n):
    rng = np.random.default_rng(300 + n)
    mat_q = rng.integers(Q8_8_MIN, Q8_8_MAX + 1, size=(n, n), dtype=np.int16)

    words = pack_q8_8_to_words(mat_q)
    assert len(words) == (n * n) // 2
    assert all(0 <= w <= 0xFFFFFFFF for w in words)

    unpacked = unpack_words_to_q8_8(words, n)
    assert np.array_equal(unpacked, mat_q)


def test_stream_pack_exact_little_endian_extremes():
    # Pair 0: (Q8_8_MIN=0x8000, Q8_8_MAX=0x7FFF) -> 0x7FFF8000
    # Pair 1: (-1=0xFFFF, 0=0x0000)              -> 0x0000FFFF
    mat_q = np.array([
        [Q8_8_MIN, Q8_8_MAX, -1, 0],
        [0,        0,         0, 0],
        [0,        0,         0, 0],
        [0,        0,         0, 0],
    ], dtype=np.int16)
    words = pack_q8_8_to_words(mat_q)
    assert words[0] == 0x7FFF8000
    assert words[1] == 0x0000FFFF
    assert np.array_equal(unpack_words_to_q8_8(words, 4), mat_q)


@pytest.mark.parametrize("n, bound", [(4, 4.0), (8, 2.5), (16, 1.5)])
def test_random_error_bound_half_lsb(n, bound):
    rng = np.random.default_rng(400 + n)
    for _ in range(25):
        a_q = float_to_q8_8(rng.uniform(-bound, bound, size=(n, n)))
        b_q = float_to_q8_8(rng.uniform(-bound, bound, size=(n, n)))
        c_q, ovf = q8_8_matmul_hw(a_q, b_q)
        assert not ovf
        c_exact = q8_8_to_float(a_q) @ q8_8_to_float(b_q)
        max_err = float(np.max(np.abs(q8_8_to_float(c_q) - c_exact)))
        assert max_err <= (0.5 / SCALE) + 1e-12


def test_invalid_inputs_raise_value_error():
    with pytest.raises(ValueError):
        q8_8_matmul_hw(np.zeros((4,), dtype=np.int16), np.zeros((4,), dtype=np.int16))
    with pytest.raises(ValueError):
        q8_8_matmul_hw(np.zeros((4, 8), dtype=np.int16), np.zeros((4, 8), dtype=np.int16))
    with pytest.raises(ValueError):
        q8_8_matmul_hw(np.zeros((4, 4), dtype=np.int16), np.zeros((8, 8), dtype=np.int16))
    with pytest.raises(ValueError):
        pack_q8_8_to_words(np.zeros((3, 3), dtype=np.int16))
    with pytest.raises(ValueError):
        unpack_words_to_q8_8([0, 1, 2], n=4)


# =============================================================================
# 6. Golden HEX Vector Generator End-to-End Verification
# =============================================================================
def test_generate_vectors_end_to_end(tmp_path):
    generate_vectors(tmp_path, seed=2026)

    expected_cases = [
        ("n4_identity", 4, False),
        ("n4_random",   4, False),
        ("n8_random",   8, False),
        ("n16_random", 16, False),
        ("n4_overflow", 4, True),
    ]

    summary = (tmp_path / "summary.txt").read_text(encoding="ascii")

    for name, n, expected_ovf in expected_cases:
        tx_lines = (tmp_path / f"{name}_tx.hex").read_text(encoding="ascii").splitlines()
        rx_lines = (tmp_path / f"{name}_rx.hex").read_text(encoding="ascii").splitlines()

        tx_words = [int(line, 16) for line in tx_lines]
        rx_words = [int(line, 16) for line in rx_lines]

        half = (n * n) // 2
        assert len(tx_words) == 2 * half
        assert len(rx_words) == half

        a_q = unpack_words_to_q8_8(tx_words[:half], n)
        b_q = unpack_words_to_q8_8(tx_words[half:], n)
        c_exp = unpack_words_to_q8_8(rx_words, n)

        c_calc, ovf = q8_8_matmul_hw(a_q, b_q)
        assert ovf is expected_ovf
        assert np.array_equal(c_calc, c_exp)
        assert name in summary