import threading

# Shared cancellation flag between the Dash UI and the AI client.
CANCEL_EVENT = threading.Event()


def request_cancel():
    """Signal that the running analysis should stop."""
    CANCEL_EVENT.set()


def is_cancelled():
    return CANCEL_EVENT.is_set()


def reset_cancel():
    CANCEL_EVENT.clear()


def interruptible_sleep(seconds):
    """Sleep in 1s slices so cancellation is responsive."""
    for _ in range(int(seconds)):
        if CANCEL_EVENT.is_set():
            return
        time_sleep(1)


def time_sleep(s):
    import time
    time.sleep(s)