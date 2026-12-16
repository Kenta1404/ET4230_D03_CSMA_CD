import random
import pytest
from statistics import mean
from src.backoff import backoff_slots

def test_trong_khoang_theo_n():
    rng = random.Random(1)
    for n in range(1, 21):
        gioi_han = 2 ** min(n, 10)
        for _ in range(500):
            r = backoff_slots(n, 10, rng)
            assert 0 <= r < gioi_han

def test_cat_ngon_n11_nhu_n10():
    rng = random.Random(2)
    gia_tri = [backoff_slots(11, 10, rng) for _ in range(20000)]
    assert max(gia_tri) <= 1023
    assert max(gia_tri) > 900

def test_n1_xuat_hien_ca_0_va_1():
    rng = random.Random(3)
    gia_tri = {backoff_slots(1, 10, rng) for _ in range(1000)}
    assert gia_tri == {0, 1}

def test_tai_lap_theo_seed():
    ra = random.Random(7)
    rb = random.Random(7)

    day_a = [backoff_slots(8, 10, ra) for _ in range(50)]
    day_b = [backoff_slots(8, 10, rb) for _ in range(50)]

    assert day_a == day_b

    rc = random.Random(8)
    day_c = [backoff_slots(8, 10, rc) for _ in range(50)]

    assert day_a != day_c

def test_trung_binh_gan_ky_vong():
    rng = random.Random(4)
    gia_tri = [backoff_slots(3, 10, rng) for _ in range(20000)]
    assert abs(mean(gia_tri) - 3.5) < 0.1

def test_cua_so_co_dinh():
    rng = random.Random(5)
    gia_tri = {backoff_slots(9, 10, rng, fixed_window=8)
               for _ in range(2000)}

    assert gia_tri == set(range(8))

def test_kmax_1_giong_cua_so_2():
    rng = random.Random(6)
    gia_tri = {backoff_slots(5, 1, rng) for _ in range(1000)}
    assert gia_tri == {0, 1}

def test_dau_vao_sai():
    rng = random.Random(0)

    with pytest.raises(ValueError):
        backoff_slots(0, 10, rng)

    with pytest.raises(ValueError):
        backoff_slots(1, 0, rng)

    with pytest.raises(ValueError):
        backoff_slots(1, 11, rng)

    with pytest.raises(ValueError):
        backoff_slots(1, 10, rng, fixed_window=0)
