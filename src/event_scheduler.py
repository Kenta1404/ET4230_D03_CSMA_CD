import heapq, itertools
from types import SimpleNamespace

PRIORITY_ARRIVE = 0
PRIORITY_SIGNAL_END = 1
PRIORITY_TIMER = 2

_SIGNAL_PRIORITY = {
    "signal_arrive": PRIORITY_ARRIVE,
    "signal_end": PRIORITY_SIGNAL_END,
    "signal_jam_end": PRIORITY_SIGNAL_END,
}

EPS = 1e-12   # sai số cho phép khi so sánh thời gian số thực (giây)

class Sched:
    def __init__(self):
        self.now = 0.0
        self._heap = []
        self._counter = itertools.count()
        self.processed = 0

    def __len__(self):
        return len(self._heap)

    def schedule(self, t, event_type, **data):
        if t < self.now - EPS:
            raise ValueError(
                f"Không thể lập lịch sự kiện trong quá khứ: "
                f"t={t}, now={self.now}, loại={event_type}"
            )
        t = max(t, self.now)      # sai số nhỏ hơn EPS: kéo về now

        priority = _SIGNAL_PRIORITY.get(event_type, PRIORITY_TIMER)
        event = SimpleNamespace(time=t, type=event_type, **data)
        heapq.heappush(
            self._heap, (t, priority, next(self._counter), event)
        )
        return event

    def run(self, handler, until=None, max_events=None):
        count = 0
        while self._heap:
            if until is not None and self._heap[0][0] > until:
                break
            if max_events is not None and count >= max_events:
                raise RuntimeError(
                    f"Vượt quá {max_events} sự kiện, nghi vòng lặp vô hạn"
                )
            t, _, _, event = heapq.heappop(self._heap)
            self.now = t
            handler(event)
            count += 1
            self.processed += 1
        return count


def make_dispatcher(channel, nodes):
    def dispatch(event):
        if event.type.startswith("signal"):
            result = channel.handle_event(event)
            if result is None:
                return
            node_id, before, after = result
            if before == 0 and after > 0:
                nodes[node_id].on_channel_busy(event.time)
            elif before > 0 and after == 0:
                nodes[node_id].on_channel_idle(event.time)
            return

        node = nodes[event.node]
        handler = getattr(node, "on_" + event.type, None)
        if handler is None:
            raise ValueError(f"Loại sự kiện không hợp lệ: {event.type}")
        handler(event)
    return dispatch
