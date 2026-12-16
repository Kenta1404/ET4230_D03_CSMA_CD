import pytest

from src.csma_cd_sim import COT_FRAME, run_csma_cd

CFG = {"N": 10, "R": 10e6, "L": 512, "tau_max": 25.6e-6,
       "G": 0.5, "seed": 1, "sim_time": 1.0}

def cau_hinh(**doi):
    return {**CFG, **doi}

def thong_luong(kq, cfg, warmup=0.1):
    tf = kq["params"]["frame_time"]
    so_giao = sum(1 for f in kq["frames"]
                  if f["status"] == "delivered" and f["end"] >= warmup)
    return so_giao * tf / (cfg["sim_time"] - warmup)

@pytest.mark.parametrize("G", [0.05, 0.6, 3.0])
def test_bao_toan_goi_tin(G):
    cfg = cau_hinh(G=G)
    kq = run_csma_cd(cfg)
    con_cho = sum(len(n.queue) for n in kq["nodes"])
    assert kq["generated"] == len(kq["frames"]) + kq["pending"]
    assert kq["pending"] == con_cho

def test_mot_nut_khong_co_va_cham():
    cfg = cau_hinh(N=1, G=0.5)
    kq = run_csma_cd(cfg)
    assert kq["collisions"] == 0
    assert all(f["collisions"] == 0 for f in kq["frames"])

def test_tai_thap_thong_luong_xap_xi_tai():
    cfg = cau_hinh(G=0.05, sim_time=4.0)
    kq = run_csma_cd(cfg)
    assert thong_luong(kq, cfg) == pytest.approx(0.05, abs=0.01)

def test_thong_luong_khong_vuot_can_tren_do_ifg():
    cfg = cau_hinh(G=3.0)
    kq = run_csma_cd(cfg)
    p = kq["params"]
    can_tren = p["frame_time"] / (p["frame_time"] + p["ifg"])
    assert thong_luong(kq, cfg) <= can_tren + 1e-9

def test_do_tre_toi_thieu_la_mot_khung_cong_ifg():
    cfg = cau_hinh(G=0.05)
    kq = run_csma_cd(cfg)
    p = kq["params"]
    for f in kq["frames"]:
        assert f["end"] - f["arrival"] >= p["frame_time"] + p["ifg"] - 1e-12

def test_tai_lap_theo_seed():
    cfg = cau_hinh(G=0.6)
    a = run_csma_cd(cfg)["frames"]
    b = run_csma_cd(cfg)["frames"]
    c = run_csma_cd(cau_hinh(G=0.6, seed=2))["frames"]
    assert a == b
    assert a != c

def test_khung_co_du_cot_va_trang_thai_hop_le():
    kq = run_csma_cd(cau_hinh(G=1.0))
    assert kq["frames"]
    for f in kq["frames"]:
        assert tuple(f) == COT_FRAME
        assert f["status"] in ("delivered", "dropped")
        assert f["first_tx_start"] >= f["arrival"]
        assert f["end"] > f["first_tx_start"]
        if f["status"] == "dropped":
            assert f["collisions"] == 16

def test_nguon_khung_co_the_thay_the():
    """Nguồn của TV1 chỉ cần có start() và schedule_next(event)."""
    class NguonCoDinh:
        def __init__(self, sched, n, rate, seed):
            self.sched = sched
        def start(self):
            self.sched.schedule(0.0, "frame_arrival", node=0)
        def schedule_next(self, event):
            pass                      # chỉ một khung duy nhất

    kq = run_csma_cd(cau_hinh(N=2, sim_time=0.01), source_factory=NguonCoDinh)
    assert kq["generated"] == 1
    assert len(kq["frames"]) == 1 and kq["frames"][0]["status"] == "delivered"
    assert kq["frames"][0]["end"] == pytest.approx(419.2e-6, abs=1e-9)

def test_cau_hinh_sai():
    with pytest.raises(ValueError):
        run_csma_cd(cau_hinh(N=0))
    with pytest.raises(ValueError):
        run_csma_cd(cau_hinh(G=0))
    with pytest.raises(KeyError):
        run_csma_cd({k: v for k, v in CFG.items() if k != "tau_max"})
