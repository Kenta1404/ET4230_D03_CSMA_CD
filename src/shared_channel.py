class SharedChannel:
    def __init__(self, positions, velocity=2e8):
        if not positions:
            raise ValueError("Phải có ít nhất một nút")

        if velocity <= 0:
            raise ValueError("Tốc độ lan truyền phải lớn hơn 0")

        self.positions = positions
        self.velocity = velocity
        self.node_count = len(positions)

        self.tau = [
            [
                abs(positions[i] - positions[j]) / velocity
                for j in range(self.node_count)
            ]
            for i in range(self.node_count)
        ]

        self.tau_max = max(max(row) for row in self.tau)

        self.incoming = [0] * self.node_count
        self.active_signals = [set() for _ in positions]
        self.tx_id = [0] * self.node_count
        self.aborted = set()

    def _check_node(self, node_id):
        if not isinstance(node_id, int) or isinstance(node_id, bool):
            raise ValueError("Mã nút phải là số nguyên")

        if not 0 <= node_id < self.node_count:
            raise ValueError("Mã nút không hợp lệ")

    def is_busy(self, node_id):
        self._check_node(node_id)
        return self.incoming[node_id] > 0

    def transmit(self, node_id, start_time, duration, scheduler):
        self._check_node(node_id)

        if start_time < 0:
            raise ValueError("Thời điểm bắt đầu không được âm")

        if duration <= 0:
            raise ValueError("Thời lượng truyền phải lớn hơn 0")

        self.tx_id[node_id] += 1
        current_tx_id = self.tx_id[node_id]

        for receiver in range(self.node_count):
            if receiver == node_id:
                continue

            delay = self.tau[node_id][receiver]

            event_data = {
                "sender": node_id,
                "receiver": receiver,
                "tx_id": current_tx_id
            }

            scheduler.schedule(
                start_time + delay,
                "signal_arrive",
                **event_data
            )

            scheduler.schedule(
                start_time + duration + delay,
                "signal_end",
                **event_data
            )

        return current_tx_id

    def abort(self, node_id, abort_time, jam_duration, scheduler):
        self._check_node(node_id)

        if abort_time < 0 or jam_duration < 0:
            raise ValueError("Thời điểm hủy không được âm")

        tx_id = self.tx_id[node_id]
        signal = (node_id, tx_id)

        self.aborted.add(signal)

        for receiver in range(self.node_count):
            if receiver == node_id:
                continue

            scheduler.schedule(
                abort_time + jam_duration + self.tau[node_id][receiver],
                "signal_jam_end",
                sender=node_id,
                receiver=receiver,
                tx_id=tx_id
            )

    def handle_event(self, event):
        sender = event.sender
        receiver = event.receiver
        tx_id = event.tx_id

        self._check_node(sender)
        self._check_node(receiver)

        signal = (sender, tx_id)

        before = self.incoming[receiver]
 
        if event.type == "signal_arrive":
            self.active_signals[receiver].add(signal)

        elif event.type == "signal_end":
            if signal not in self.aborted:
                self.active_signals[receiver].discard(signal)

        elif event.type == "signal_jam_end":
            self.active_signals[receiver].discard(signal)

        else:
            raise ValueError("Loại sự kiện không hợp lệ")

        # Cập nhật số tín hiệu đang được nhận tại nút.
        self.incoming[receiver] = len(
            self.active_signals[receiver]
        )
        return (receiver, before, self.incoming[receiver])
