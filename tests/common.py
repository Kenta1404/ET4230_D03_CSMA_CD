from pathlib import Path
from src.csma_cd import CsmaCdNode
from src.event_scheduler import Sched, make_dispatcher
from src.shared_channel import SharedChannel

# Thư mục lưu trace log minh chứng
THU_MUC_DEMO = Path(__file__).resolve().parents[1] / "demo"

class RngGia:
    #Bộ sinh số giả: luôn trả về một giá trị cố định (mặc định 0).
    def __init__(self, gia_tri=0):
        self.gia_tri = gia_tri
    def randrange(self, stop):
        return min(self.gia_tri, stop - 1)

def tham_so_chuan():
    #Tham số baseline IEEE 802.3 10BASE5 (R = 10 Mbps, L = 512 byte).
    return {
        "ifg": 9.6e-6,
        "frame_time": 409.6e-6,
        "jam": 3.2e-6,
        "slot": 51.2e-6,
        "attempt_limit": 16,
        "kmax": 10,
        "fixed_window": None,
    }

class NutCoTrace(CsmaCdNode):
    #Nút CSMA/CD có ghi thêm lúc nút nhìn thấy kênh bận/rảnh
    def on_channel_busy(self, t):
        self._record("kenh_ban", t)
        super().on_channel_busy(t)
    def on_channel_idle(self, t):
        self._record("kenh_ranh", t)
        super().on_channel_idle(t)

def chay_hai_nut(t_den_a, t_den_b, khoang_cach=1000, until=None, rng=None):
    #Hai nút A (0 m) và B (khoang_cach m); mỗi nút có đúng một khung. Trả về (kênh, danh sách nút, log).
    kenh = SharedChannel([0, khoang_cach])
    sched = Sched()
    log = []
    p = tham_so_chuan()
    nodes = [NutCoTrace(i, kenh, sched, p, rng or RngGia(), log)
             for i in range(2)]
    sched.schedule(t_den_a, "frame_arrival", node=0)
    sched.schedule(t_den_b, "frame_arrival", node=1)
    sched.run(make_dispatcher(kenh, nodes), until=until, max_events=100_000)
    return kenh, nodes, log

def ghi_trace(ten_file, tieu_de, log):
    #Ghi trace log dạng văn bản vào demo/<ten_file>
    THU_MUC_DEMO.mkdir(exist_ok=True)
    duong_dan = THU_MUC_DEMO / ten_file
    with open(duong_dan, "w", encoding="utf-8") as f:
        f.write(tieu_de + "\n")
        f.write(f"{'t (us)':>10}  {'nut':<3} {'su kien':<12} chi tiet\n")
        for r in log:
            chi_tiet = {k: v for k, v in r.items()
                        if k not in ("time", "node", "event")}
            chi_tiet = ", ".join(
                f"{k}={v * 1e6:.2f}us" if k in ("arrival", "first_tx_start")
                else f"{k}={v}" for k, v in chi_tiet.items())
            f.write(f"{r['time'] * 1e6:10.2f}  {'AB'[r['node']]:<3} "
                    f"{r['event']:<12} {chi_tiet}\n")
    return duong_dan
