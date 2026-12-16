import random

from src.aloha import AlohaChannel, AlohaNode
from src.csma_cd_sim import PoissonSource, frames_from_log, make_params
from src.event_scheduler import Sched


def run_aloha(cfg, slotted=False, source_factory=None):
    """Chạy mô phỏng Pure ALOHA (slotted=False) hoặc Slotted ALOHA (slotted=True).

    """
    n_nodes = cfg["N"]
    if n_nodes < 1:
        raise ValueError("N phải >= 1")
    if cfg["G"] <= 0:
        raise ValueError("G phải > 0")

    p = dict(make_params(cfg))
    # Đơn vị khe backoff của ALOHA mặc định bằng đúng thời gian truyền 1 khung T_frame
    p["aloha_slot"] = cfg.get("aloha_slot_time", p["frame_time"])

    channel = AlohaChannel()
    sched = Sched()
    log = []

    nodes = [
        AlohaNode(
            i,
            channel,
            sched,
            p,
            random.Random(f"{cfg['seed']}/backoff/{i}"),
            log,
            slotted=slotted,
        )
        for i in range(n_nodes)
    ]

    rate_per_node = cfg["G"] / (n_nodes * p["frame_time"])
    factory = source_factory or PoissonSource
    source = factory(sched, n_nodes, rate_per_node, cfg["seed"])
    source.start()

    def handler(event):
        node = nodes[event.node]
        method = getattr(node, "on_" + event.type, None)
        if method is None:
            raise ValueError(f"Loại sự kiện không hợp lệ: {event.type}")
        method(event)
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


def run_pure_aloha(cfg, source_factory=None):
    return run_aloha(cfg, slotted=False, source_factory=source_factory)


def run_slotted_aloha(cfg, source_factory=None):
    return run_aloha(cfg, slotted=True, source_factory=source_factory)