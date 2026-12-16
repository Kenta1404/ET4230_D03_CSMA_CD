import math


def pure_aloha_throughput(g):
    """Thông lượng chuẩn hóa lý thuyết Pure ALOHA: S = G * e^(-2G)."""
    return g * math.exp(-2.0 * g)


def slotted_aloha_throughput(g):
    """Thông lượng chuẩn hóa lý thuyết Slotted ALOHA: S = G * e^(-G)."""
    return g * math.exp(-g)


def csmacd_max_throughput(a, k=6.44):
    """Xấp xỉ thông lượng cực đại 1-persistent CSMA/CD: S_max ≈ 1 / (1 + 6.44a)."""
    return 1.0 / (1.0 + k * a)