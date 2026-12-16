from types import SimpleNamespace
import pytest
from src.shared_channel import SharedChannel

class FakeScheduler:
    """Bộ lập lịch giả để kiểm tra các sự kiện của SharedChannel."""
    def __init__(self):
        self.events = []

    def schedule(self, time, event_type, **data):
        event = SimpleNamespace(
            time=time,
            type=event_type,
            **data
        )
        self.events.append(event)
        return event

    def get_events(self, event_type=None):
        if event_type is None:
            return self.events

        return [
            event for event in self.events
            if event.type == event_type
        ]

    def process(self, channel):
        """Xử lý sự kiện theo thứ tự thời gian."""
        for event in sorted(self.events, key=lambda e: e.time):
            channel.handle_event(event)

def test_khoi_tao_kenh():
    channel = SharedChannel([0, 1000, 2000])

    assert channel.node_count == 3
    assert channel.velocity == 2e8
    assert channel.tau[0][0] == 0
    assert channel.tau[0][1] == pytest.approx(5e-6)
    assert channel.tau[0][2] == pytest.approx(10e-6)
    assert channel.tau_max == pytest.approx(10e-6)

def test_khoi_tao_voi_danh_sach_rong():
    with pytest.raises(ValueError):
        SharedChannel([])

def test_khoi_tao_voi_toc_do_khong_hop_le():
    with pytest.raises(ValueError):
        SharedChannel([0, 1000], velocity=0)

    with pytest.raises(ValueError):
        SharedChannel([0, 1000], velocity=-1)

def test_ma_nut_khong_hop_le():
    channel = SharedChannel([0, 1000])

    with pytest.raises(ValueError):
        channel.is_busy(-1)

    with pytest.raises(ValueError):
        channel.is_busy(2)

    with pytest.raises(ValueError):
        channel.is_busy(1.5)

    with pytest.raises(ValueError):
        channel.is_busy(True)

def test_transmit_tao_su_kien_den_va_ket_thuc():
    channel = SharedChannel([0, 1000])
    scheduler = FakeScheduler()

    tx_id = channel.transmit(
        node_id=0,
        start_time=1.0,
        duration=0.01,
        scheduler=scheduler
    )

    assert tx_id == 1

    arrivals = scheduler.get_events("signal_arrive")
    endings = scheduler.get_events("signal_end")

    assert len(arrivals) == 1
    assert len(endings) == 1

    delay = 1000 / 2e8

    assert arrivals[0].time == pytest.approx(1.0 + delay)
    assert endings[0].time == pytest.approx(1.01 + delay)

    assert arrivals[0].sender == 0
    assert arrivals[0].receiver == 1
    assert arrivals[0].tx_id == tx_id

def test_nut_khong_nhan_tin_hieu_cua_chinh_minh():
    channel = SharedChannel([0, 1000])
    scheduler = FakeScheduler()

    channel.transmit(0, 1.0, 0.01, scheduler)

    for event in scheduler.events:
        assert event.receiver != event.sender

def test_truyen_nhieu_lan_co_tx_id_khac_nhau():
    channel = SharedChannel([0, 1000])
    scheduler = FakeScheduler()

    tx1 = channel.transmit(0, 1.0, 0.01, scheduler)
    tx2 = channel.transmit(0, 2.0, 0.01, scheduler)

    assert tx1 != tx2
    assert tx1 == 1
    assert tx2 == 2

def test_thoi_gian_truyen_khong_hop_le():
    channel = SharedChannel([0, 1000])
    scheduler = FakeScheduler()

    with pytest.raises(ValueError):
        channel.transmit(0, -1, 0.01, scheduler)

    with pytest.raises(ValueError):
        channel.transmit(0, 1, 0, scheduler)

    with pytest.raises(ValueError):
        channel.transmit(0, 1, -0.01, scheduler)

def test_kenh_ban_sau_khi_tin_hieu_den():
    channel = SharedChannel([0, 1000])
    scheduler = FakeScheduler()

    channel.transmit(0, 0, 0.01, scheduler)

    arrival = scheduler.get_events("signal_arrive")[0]
    channel.handle_event(arrival)

    assert channel.is_busy(1) is True

def test_kenh_roi_sau_khi_tin_hieu_ket_thuc():
    channel = SharedChannel([0, 1000])
    scheduler = FakeScheduler()

    channel.transmit(0, 0, 0.01, scheduler)

    arrival = scheduler.get_events("signal_arrive")[0]
    ending = scheduler.get_events("signal_end")[0]

    channel.handle_event(arrival)
    assert channel.is_busy(1) is True

    channel.handle_event(ending)
    assert channel.is_busy(1) is False

def test_nhieu_tin_hieu_chong_len_nhau():
    channel = SharedChannel([0, 1000, 2000])
    scheduler = FakeScheduler()

    channel.transmit(0, 0, 0.02, scheduler)
    channel.transmit(2, 0, 0.03, scheduler)

    arrivals = scheduler.get_events("signal_arrive")
    endings = scheduler.get_events("signal_end")

    # Nút 1 nhận tín hiệu từ cả nút 0 và nút 2.
    for event in arrivals:
        if event.receiver == 1:
            channel.handle_event(event)

    assert channel.is_busy(1) is True
    assert len(channel.active_signals[1]) == 2

    # Kết thúc tín hiệu đầu tiên.
    first_end = next(
        event for event in endings
        if event.receiver == 1 and event.sender == 0
    )
    channel.handle_event(first_end)

    # Tín hiệu thứ hai vẫn còn nên kênh vẫn bận.
    assert channel.is_busy(1) is True

    second_end = next(
        event for event in endings
        if event.receiver == 1 and event.sender == 2
    )
    channel.handle_event(second_end)

    assert channel.is_busy(1) is False

def test_abort_tao_su_kien_jam_end():
    channel = SharedChannel([0, 1000])
    scheduler = FakeScheduler()

    tx_id = channel.transmit(0, 1.0, 0.01, scheduler)

    channel.abort(
        node_id=0,
        abort_time=1.005,
        jam_duration=3.2e-6,
        scheduler=scheduler
    )

    jam_events = scheduler.get_events("signal_jam_end")

    assert len(jam_events) == 1
    assert jam_events[0].sender == 0
    assert jam_events[0].receiver == 1
    assert jam_events[0].tx_id == tx_id

    expected_time = 1.005 + 3.2e-6 + 5e-6
    assert jam_events[0].time == pytest.approx(expected_time)

def test_abort_khong_ket_thuc_tin_hieu_ngay_lap_tuc():
    channel = SharedChannel([0, 1000])
    scheduler = FakeScheduler()

    tx_id = channel.transmit(0, 1.0, 0.01, scheduler)

    arrival = scheduler.get_events("signal_arrive")[0]
    channel.handle_event(arrival)

    channel.abort(0, 1.005, 3.2e-6, scheduler)

    assert (0, tx_id) in channel.active_signals[1]
    assert channel.is_busy(1) is True

def test_abort_khong_lam_mat_tin_hieu_o_nut_nhan_khac():
    channel = SharedChannel([0, 1000, 2000])
    scheduler = FakeScheduler()

    tx_id = channel.transmit(0, 1.0, 0.01, scheduler)

    arrivals = scheduler.get_events("signal_arrive")
    for event in arrivals:
        channel.handle_event(event)

    channel.abort(0, 1.005, 3.2e-6, scheduler)

    jam_events = scheduler.get_events("signal_jam_end")

    assert len(jam_events) == 2

    # Xử lý jam_end ở nút 1 trước.
    event_node_1 = next(
        event for event in jam_events
        if event.receiver == 1
    )
    channel.handle_event(event_node_1)

    # Nút 2 vẫn phải giữ trạng thái của tín hiệu bị hủy
    # cho đến khi jam_end của chính nó được xử lý.
    assert (0, tx_id) in channel.active_signals[2]

def test_su_kien_cu_khong_bi_bo_qua():
    channel = SharedChannel([0, 1000])
    scheduler = FakeScheduler()

    tx1 = channel.transmit(0, 1.0, 0.01, scheduler)
    tx2 = channel.transmit(0, 2.0, 0.01, scheduler)

    old_arrival = next(
        event for event in scheduler.get_events("signal_arrive")
        if event.tx_id == tx1
    )

    channel.handle_event(old_arrival)

    assert (0, tx1) in channel.active_signals[1]
    assert tx2 != tx1

def test_tau_doi_xung_va_duong_cheo_bang_0():
    ch = SharedChannel([0, 1000, 2500])
    for i in range(3):
        assert ch.tau[i][i] == 0
        for j in range(3):
            assert ch.tau[i][j] == ch.tau[j][i]

def test_signal_end_den_truoc_jam_end_thi_van_con_ban():
    ch = SharedChannel([0, 1000])
    sch = FakeScheduler()
    tx = ch.transmit(0, 0, 10e-6, sch)
    ch.handle_event(sch.get_events("signal_arrive")[0])
    ch.abort(0, 8e-6, 5e-6, sch)             # jam_end ở nút 1 lúc 18 us
    ch.handle_event(sch.get_events("signal_end")[0])   # 15 us, đến trước
    assert ch.is_busy(1)                      # phải bị bỏ qua
    assert (0, tx) in ch.active_signals[1]
    ch.handle_event(sch.get_events("signal_jam_end")[0])
    assert not ch.is_busy(1)
    assert (0, tx) not in ch.active_signals[1]

def test_khung_moi_bat_dau_truoc_khi_signal_end_cu_den():
    ch = SharedChannel([0, 5120]); sch = FakeScheduler()   # tau = 25.6 us
    ch.transmit(0, 0, 409.6e-6, sch)
    ch.transmit(0, 409.6e-6 + 9.6e-6, 409.6e-6, sch)       # IFG < tau
    sch.process(ch)
    assert ch.incoming == [0, 0] and not ch.active_signals[1]

def test_loai_su_kien_sai():
    ch = SharedChannel([0, 1000])
    with pytest.raises(ValueError):
        ch.handle_event(SimpleNamespace(type="x", sender=0, receiver=1, tx_id=1))

def test_handle_event_tra_ve_chuyen_trang_thai():
    ch = SharedChannel([0, 1000]); sch = FakeScheduler()
    ch.transmit(0, 0, 1e-3, sch)
    assert ch.handle_event(sch.get_events("signal_arrive")[0]) == (1, 0, 1)
    assert ch.handle_event(sch.get_events("signal_end")[0]) == (1, 1, 0)

def test_abort_khong_xoa_trang_thai_chung_qua_som():
    ch = SharedChannel([0, 1000, 2000]); sch = FakeScheduler()
    tx = ch.transmit(0, 0, 100e-6, sch)
    # Cả hai nút đều đã nhận tín hiệu.
    for event in sch.get_events("signal_arrive"):
        ch.handle_event(event)
    # Nút 0 hủy truyền tại 50 us.
    ch.abort(0, 50e-6, 10e-6, sch)
    # Jam kết thúc tại nút 1 trước nút 2.
    jam_events = sch.get_events("signal_jam_end")
    jam_events.sort(key=lambda e: e.receiver)
    ch.handle_event(jam_events[0])
    # Xử lý signal_end cũ tại nút 2.
    old_end = [
        e for e in sch.get_events("signal_end")
        if e.receiver == 2
    ][0]
    ch.handle_event(old_end)
    # Nút 2 vẫn phải bận cho đến khi jam kết thúc tại đó.
    assert ch.is_busy(2)
    ch.handle_event(jam_events[1])
    assert not ch.is_busy(2)
