import random

from src.csma_cd import CsmaCdNode
from src.event_scheduler import Sched, make_dispatcher
from src.shared_channel import SharedChannel

# Cột của mỗi dòng trong kết quả "frames".
COT_FRAME = ("node", "arrival", "first_tx_start", "end", "collisions", "status")

def make_params(cfg):
    """Đổi config thành tham số thời gian cho nút (tính bằng giây)."""
    bit = 1.0 / cfg["R"]
    return {
        "ifg": cfg.get("ifg_bits", 96) * bit,
        "frame_time": cfg["L"] * 8 * bit,
        "jam": cfg.get("jam_bits", 32) * bit,
        "slot": cfg.get("slot_bits", 512) * bit,
        "attempt_limit": cfg.get("attempt_limit", 16),
        "kmax": cfg.get("kmax", 10),
        "fixed_window": cfg.get("fixed_window"),
    }


def make_positions(n_nodes, tau_max, v=2e8):
    """Vị trí các nút trải đều; hai nút xa nhất cách nhau tau_max * v."""
    if n_nodes == 1:
        return [0.0]
    d = tau_max * v
    return [i * d / (n_nodes - 1) for i in range(n_nodes)]


class PoissonSource:
    """Nguồn khung đến Poisson độc lập cho từng nút"""

    def __init__(self, sched, n_nodes, rate_per_node, seed):
        self.sched = sched
        self.n_nodes = n_nodes
        self.rate = rate_per_node
        # Mỗi nút một luồng riêng, tách khỏi luồng backoff.
        self.rngs = [random.Random(f"{seed}/arrival/{i}")
                     for i in range(n_nodes)]

    def start(self):
        for i in range(self.n_nodes):
            self.sched.schedule(self.rngs[i].expovariate(self.rate),
                                "frame_arrival", node=i)

    def schedule_next(self, event):
        i = event.node
        self.sched.schedule(event.time + self.rngs[i].expovariate(self.rate),
                            "frame_arrival", node=i)

def frames_from_log(log):
    """Đổi log sự kiện thành bảng từng khung đã kết thúc (giao hoặc bị hủy)."""
    frames = []
    for r in log:
        if r["event"] in ("delivered", "dropped"):
            frames.append({
                "node": r["node"],
                "arrival": r["arrival"],
                "first_tx_start": r["first_tx_start"],
                "end": r["time"],
                "collisions": r["collisions"],
                "status": r["event"],
            })
    return frames

def run_csma_cd(cfg, source_factory=None):
    """ params       tham số thời gian đã dùng
        frames       danh sách khung đã giao/hủy (cột trong COT_FRAME)
        generated    số khung được sinh ra
        pending      số khung còn chờ hoặc đang phát lúc kết thúc
        collisions   tổng số lần phát hiện va chạm (mỗi nút phát hiện tính một lần)
        log          log sự kiện chi tiết của mọi nút
        nodes        các nút (để kiểm tra trạng thái cuối)
    """
    n_nodes = cfg["N"]
    if n_nodes < 1:
        raise ValueError("N phải >= 1")
    if cfg["G"] <= 0:
        raise ValueError("G phải > 0")

    p = make_params(cfg)
    v = cfg.get("v", 2e8)
    channel = SharedChannel(make_positions(n_nodes, cfg["tau_max"], v),
                            velocity=v)
    sched = Sched()
    log = []

    # Mỗi nút một luồng backoff riêng, dẫn xuất từ seed chung.
    nodes = [CsmaCdNode(i, channel, sched, p,
                        random.Random(f"{cfg['seed']}/backoff/{i}"), log)
             for i in range(n_nodes)]

    # G = số khung sinh ra trong một Tframe trên toàn mạng.
    rate_per_node = cfg["G"] / (n_nodes * p["frame_time"])
    factory = source_factory or PoissonSource
    source = factory(sched, n_nodes, rate_per_node, cfg["seed"])
    source.start()

    dispatch = make_dispatcher(channel, nodes)

    def handler(event):
        dispatch(event)
        if event.type == "frame_arrival":
            source.schedule_next(event)

    sched.run(handler, until=cfg["sim_time"], max_events=cfg.get("max_events"))

    frames = frames_from_log(log)
    generated = sum(1 for r in log if r["event"] == "frame_arrival")
    return {
        "params": p,
        "frames": frames,
        "generated": generated,
        "pending": generated - len(frames),
        "collisions": sum(1 for r in log if r["event"] == "collision"),
        "log": log,
        "nodes": nodes,
    }
