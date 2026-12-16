import itertools
import math
from collections import deque

from src.event_scheduler import EPS


class AlohaChannel:
    """Kênh chia sẻ cho Pure/Slotted ALOHA: phát hiện chồng lấn khoảng phát."""

    def __init__(self):
        self._active = {}
        self._tx_counter = itertools.count()

    def start_tx(self, node_id, now, end_time):
        tx_id = next(self._tx_counter)
        collided = False
        for state in self._active.values():
            # Chỉ tính va chạm khi khoảng phát chồng lấn thực sự vượt ngưỡng EPS
            if state["end_time"] > now + EPS:
                state["collided"] = True
                collided = True
        self._active[tx_id] = {
            "node": node_id,
            "end_time": end_time,
            "collided": collided,
        }
        return tx_id

    def end_tx(self, tx_id):
        state = self._active.pop(tx_id)
        return state["collided"]


def calc_aloha_backoff(collisions, rng, slot_time, kmax=10, fixed_window=None):
    """Tính thời gian lùi ngẫu nhiên theo BEB (hoặc cửa sổ cố định) với đơn vị khe slot_time."""
    if fixed_window is not None:
        if fixed_window < 1:
            raise ValueError("fixed_window phải >= 1")
        k = rng.randint(0, fixed_window - 1)
    else:
        exp = min(collisions, kmax)
        k = rng.randint(0, (1 << exp) - 1)
    return k * slot_time


class AlohaNode:
    """Nút phát Pure ALOHA (slotted=False) hoặc Slotted ALOHA (slotted=True)."""

    def __init__(self, node_id, channel, sched, params, rng, log, slotted=False):
        self.id = node_id
        self.channel = channel
        self.sched = sched
        self.p = params
        self.rng = rng
        self.log = log
        self.slotted = slotted

        self.queue = deque()
        self.current = None
        self.state = "IDLE"   # IDLE | WAITING_TX | TX | BACKOFF

    def _schedule_tx(self, now):
        t_frame = self.p["frame_time"]
        self.state = "WAITING_TX"
        if self.slotted:
            slot_idx = math.ceil((now - EPS) / t_frame)
            tx_time = max(now, slot_idx * t_frame)
            self.sched.schedule(tx_time, "tx_start", node=self.id, slot_idx=slot_idx)
        else:
            self.sched.schedule(now, "tx_start", node=self.id, slot_idx=None)

    def _start_next_frame(self, now):
        if not self.queue:
            self.current = None
            self.state = "IDLE"
            return
        self.current = self.queue.popleft()
        self._schedule_tx(now)

    def on_frame_arrival(self, event):
        frame = {
            "node": self.id,
            "arrival": event.time,
            "first_tx_start": None,
            "collisions": 0,
        }
        self.log.append({"time": event.time, "node": self.id, "event": "frame_arrival"})
        self.queue.append(frame)
        if self.state == "IDLE":
            self._start_next_frame(event.time)

    def on_tx_start(self, event):
        if self.current is None:
            return
        if self.current["first_tx_start"] is None:
            self.current["first_tx_start"] = event.time

        self.state = "TX"
        t_frame = self.p["frame_time"]
        if self.slotted and event.slot_idx is not None:
            # Tính (slot_idx + 1) * t_frame để tránh lệch dấu phẩy động ở ranh giới khe
            end_time = (event.slot_idx + 1) * t_frame
        else:
            end_time = event.time + t_frame

        tx_id = self.channel.start_tx(self.id, event.time, end_time)
        self.log.append({"time": event.time, "node": self.id, "event": "tx_start"})
        # Dùng "signal_end" (PRIORITY_SIGNAL_END=1) để kết thúc khung chạy trước tx_start (priority=2)
        self.sched.schedule(end_time, "signal_end", node=self.id, tx_id=tx_id)

    def on_signal_end(self, event):
        collided = self.channel.end_tx(event.tx_id)
        frame = self.current
        if not collided:
            self.log.append({
                "time": event.time,
                "node": self.id,
                "event": "delivered",
                "arrival": frame["arrival"],
                "first_tx_start": frame["first_tx_start"],
                "collisions": frame["collisions"],
            })
            self._start_next_frame(event.time)
            return

        frame["collisions"] += 1
        self.log.append({"time": event.time, "node": self.id, "event": "collision"})

        if frame["collisions"] >= self.p["attempt_limit"]:
            self.log.append({
                "time": event.time,
                "node": self.id,
                "event": "dropped",
                "arrival": frame["arrival"],
                "first_tx_start": frame["first_tx_start"],
                "collisions": frame["collisions"],
            })
            self._start_next_frame(event.time)
            return

        backoff = calc_aloha_backoff(
            frame["collisions"],
            self.rng,
            self.p["aloha_slot"],
            kmax=self.p["kmax"],
            fixed_window=self.p["fixed_window"],
        )
        self.state = "BACKOFF"
        self.sched.schedule(event.time + backoff, "backoff_done", node=self.id)

    def on_backoff_done(self, event):
        self._schedule_tx(event.time)