import math

from src.aloha_sim import run_pure_aloha, run_slotted_aloha
from src.csma_cd_sim import COT_FRAME
from src.theory import pure_aloha_throughput, slotted_aloha_throughput


def make_fixed_source(arrivals):
    """Nguồn khung tất định cho unit test: arrivals = [(time, node), ...]."""
    class FixedSource:
        def __init__(self, sched, n_nodes, rate_per_node, seed):
            self.sched = sched

        def start(self):
            for t, node in arrivals:
                self.sched.schedule(t, "frame_arrival", node=node)

        def schedule_next(self, event):
            pass

    return FixedSource


def _base_cfg(**overrides):
    cfg = {
        "protocol": "pure_aloha",
        "N": 2,
        "R": 10_000_000,
        "L": 512,
        "tau_max": 25.6e-6,
        "G": 0.5,
        "seed": 1,
        "sim_time": 0.05,
        "kmax": 10,
        "fixed_window": None,
        "attempt_limit": 16,
    }
    cfg.update(overrides)
    return cfg


def test_pure_aloha_overlap_collides():
    cfg = _base_cfg(attempt_limit=1)
    t_frame = cfg["L"] * 8 / cfg["R"]  # 409.6 us
    src = make_fixed_source([(0.0, 0), (0.5 * t_frame, 1)])
    res = run_pure_aloha(cfg, source_factory=src)

    assert res["generated"] == 2
    assert res["collisions"] == 2
    assert all(f["status"] == "dropped" for f in res["frames"])


def test_pure_aloha_non_overlap_succeeds():
    cfg = _base_cfg(attempt_limit=1)
    t_frame = cfg["L"] * 8 / cfg["R"]
    src = make_fixed_source([(0.0, 0), (1.2 * t_frame, 1)])
    res = run_pure_aloha(cfg, source_factory=src)

    assert res["generated"] == 2
    assert res["collisions"] == 0
    assert all(f["status"] == "delivered" for f in res["frames"])


def test_slotted_aloha_same_slot_collides():
    cfg = _base_cfg(protocol="slotted_aloha", attempt_limit=1)
    t_frame = cfg["L"] * 8 / cfg["R"]
    # Cả 2 khung đến trong khe 0 -> cùng phát tại đầu khe 1 (1 * t_frame) -> va chạm
    src = make_fixed_source([(0.1 * t_frame, 0), (0.6 * t_frame, 1)])
    res = run_slotted_aloha(cfg, source_factory=src)

    assert res["collisions"] == 2
    assert all(math.isclose(f["first_tx_start"], t_frame) for f in res["frames"])
    assert all(f["status"] == "dropped" for f in res["frames"])


def test_slotted_aloha_adjacent_slots_no_false_collision():
    cfg = _base_cfg(protocol="slotted_aloha", attempt_limit=1)
    t_frame = cfg["L"] * 8 / cfg["R"]
    # Nút 0 phát ở [1T, 2T), Nút 1 phát ở [2T, 3T) -> không được va chạm tại ranh giới 2T
    src = make_fixed_source([(0.2 * t_frame, 0), (1.2 * t_frame, 1)])
    res = run_slotted_aloha(cfg, source_factory=src)

    assert res["collisions"] == 0
    assert all(f["status"] == "delivered" for f in res["frames"])


def test_frame_conservation_and_reproducibility():
    cfg = _base_cfg(N=15, G=0.5, sim_time=0.2, seed=7)
    r1 = run_pure_aloha(cfg)
    r2 = run_pure_aloha(cfg)

    assert r1["generated"] == len(r1["frames"]) + r1["pending"]
    assert r1["frames"] == r2["frames"]
    assert r1["collisions"] == r2["collisions"]
    for f in r1["frames"]:
        assert tuple(f.keys()) == COT_FRAME


def test_pure_aloha_matches_theory_peak():
    """Test 2a: Xác minh đỉnh lý thuyết Pure ALOHA ≈ 1/(2e) ≈ 0.1839 tại G = 0.5."""
    cfg = _base_cfg(N=200, G=0.5, sim_time=4.0, seed=42, attempt_limit=1)
    res = run_pure_aloha(cfg)
    delivered = sum(1 for f in res["frames"] if f["status"] == "delivered")
    s_sim = delivered * res["params"]["frame_time"] / cfg["sim_time"]
    s_theory = pure_aloha_throughput(0.5)
    assert abs(s_sim - s_theory) < 0.015


def test_slotted_aloha_matches_theory_peak():
    """Test 2b: Xác minh đỉnh lý thuyết Slotted ALOHA ≈ 1/e ≈ 0.3679 tại G = 1.0."""
    cfg = _base_cfg(protocol="slotted_aloha", N=200, G=1.0, sim_time=4.0, seed=42, attempt_limit=1)
    res = run_slotted_aloha(cfg)
    delivered = sum(1 for f in res["frames"] if f["status"] == "delivered")
    s_sim = delivered * res["params"]["frame_time"] / cfg["sim_time"]
    s_theory = slotted_aloha_throughput(1.0)
    assert abs(s_sim - s_theory) < 0.015