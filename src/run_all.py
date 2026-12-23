import threading
import time

from src.db import init_db, is_active
from src.telegram_bot import poll_forever
from src.gmail_watcher import check_alerts_once
from src.recruiter_inbox import check_inbox_once


def watcher_loop():
    print("Watcher loop started (every 120s)...", flush=True)
    while True:
        if is_active():
            t0 = time.time()
            try:
                check_alerts_once()
                check_inbox_once()
            except Exception as e:
                print("watcher loop error:", repr(e), flush=True)
            print(f"Watcher cycle done in {time.time() - t0:.1f}s", flush=True)
        time.sleep(120)


if __name__ == "__main__":
    init_db()
    t = threading.Thread(target=watcher_loop, daemon=True)
    t.start()
    poll_forever()