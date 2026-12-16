def backoff_slots(n, kmax, rng, fixed_window=None):
    if n < 1:
        raise ValueError("n phải >= 1")

    if not 1 <= kmax <= 10:
        raise ValueError("kmax phải trong khoảng [1, 10]")

    if fixed_window is not None:
        if fixed_window < 1:
            raise ValueError("fixed_window phải >= 1")
        W = fixed_window
    else:
        W = 2 ** min(n, kmax)

    return rng.randrange(W)
