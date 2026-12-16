from collections import deque
from src.backoff import backoff_slots

class CsmaCdNode:
    def __init__(self, node_id, channel, sched, p, rng, log):
        self.id = node_id
        self.ch = channel
        self.sched = sched
        self.p = p
        self.rng = rng
        self.log = log

        self.state = "IDLE"

        self.queue = deque()
        self.current_frame = None

        self.n = 0
        self.token = 0

    def _record(self, event, t, **data):
         self.log.append({
            "time": t,
            "node": self.id,
            "event": event,
            **data
        })

    def on_frame_arrival(self, event): #Đưa khung mới vào hàng đợi
        t = event.time
        frame = getattr(event, "frame", None)
        if frame is None:
            frame = {}
        frame.setdefault("arrival_time", t)
        self.queue.append(frame)
        self._record("frame_arrival", t)
        if self.state == "IDLE":
            self._start_sensing(t)

    def _start_sensing(self, t): #Cảm nhận kênh trước khi truyền
        if not self.queue:
            self.state = "IDLE"
            return
        if self.ch.is_busy(self.id):
            self.state = "DEFER"
            self._record("defer", t)
            return
        self.state = "IFG"
        self.token += 1
        self.sched.schedule(
            t + self.p["ifg"],
            "ifg_done",
            node=self.id,
            token=self.token
        )
        self._record("ifg_start", t)

    def on_ifg_done(self, event): #Xử lý khi kết thúc IFG
        if event.token != self.token:
            return
        if self.state != "IFG":
            return
        # Kiểm tra lại trạng thái kênh
        if self.ch.is_busy(self.id):
            self.state = "DEFER"
            self._record("defer", event.time)
            return
        if not self.queue:
            self.state = "IDLE"
            return

        self.current_frame = self.queue[0]
        self.current_frame.setdefault("first_tx_start", event.time)
        self.state = "TX"
        self._record("tx_start", event.time)
        self.ch.transmit(
            self.id,
            event.time,
            self.p["frame_time"],
            self.sched
        )
        self.sched.schedule(
            event.time + self.p["frame_time"],
            "tx_end",
            node=self.id,
            token=self.token
        )

    def on_tx_end(self, event): #Xử lý khi hoàn thành truyền khung
        if event.token != self.token:
            return
        if self.state != "TX":
            return
        frame = self.queue[0]
        self._record(
            "delivered", event.time,
            arrival=frame["arrival_time"],
            first_tx_start=frame["first_tx_start"],
            collisions=self.n
        )
        if self.queue:
            self.queue.popleft()
        self.current_frame = None
        self.n = 0
        self.state = "IDLE"
        if self.queue:
            self._start_sensing(event.time)

    def on_channel_busy(self, t): #Xử lý khi kênh chuyển từ rảnh sang bận
        if self.state == "IFG":
            # Vô hiệu hóa sự kiện kết thúc IFG cũ
            self.token += 1
            self.state = "DEFER"
            self._record("defer", t)
        elif self.state == "TX":
            self.ch.abort(self.id, t, self.p["jam"], self.sched)

            self.token += 1
            self.state = "JAM"
            self.n += 1

            self._record("collision", t, n=self.n)

            self.sched.schedule(
                t + self.p["jam"],
                "jam_end",
                node=self.id,
                token=self.token
            )


    def on_channel_idle(self, t): #Xử lý khi kênh chuyển từ bận sang rảnh
        if self.state == "DEFER":
            self._start_sensing(t)

    def on_jam_end(self, event):
        if event.token != self.token:
            return
        if self.state != "JAM":
            return

        if self.n >= self.p["attempt_limit"]:
            frame = self.queue.popleft()
            self._record(
                "dropped", event.time,
                arrival=frame["arrival_time"],
                first_tx_start=frame["first_tx_start"],
                collisions=self.n
            )
            self.current_frame = None
            self.n = 0
            self.state = "IDLE"
            if self.queue:
                self._start_sensing(event.time)
            return

        slots = backoff_slots(
            self.n, self.p["kmax"], self.rng, self.p.get("fixed_window")
        )
        self.state = "BACKOFF"
        self._record("backoff", event.time, n=self.n, slots=slots)
        self.sched.schedule(
            event.time + slots * self.p["slot"],
            "backoff_end",
            node=self.id,
            token=self.token
        )

    def on_backoff_end(self, event):
        if event.token != self.token:
            return
        if self.state != "BACKOFF":
            return
        self._start_sensing(event.time)
