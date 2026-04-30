import logging
import os
import signal
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .config import _load_dotenv, load
from .stream import run_forever


def _force_utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _configure_logging() -> None:
    log_dir = Path(os.environ.get("POD_LIVE_LOG_DIR", "./logs")).resolve()
    log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()

    stream = logging.StreamHandler()
    stream.setFormatter(fmt)
    root.addHandler(stream)

    run_file = RotatingFileHandler(
        log_dir / "livestream.log", maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    run_file.setLevel(logging.INFO)
    run_file.setFormatter(fmt)
    root.addHandler(run_file)

    err_file = RotatingFileHandler(
        log_dir / "error.log", maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    err_file.setLevel(logging.WARNING)
    err_file.setFormatter(fmt)
    root.addHandler(err_file)


def main() -> int:
    _force_utf8_streams()
    _load_dotenv()
    _configure_logging()
    log = logging.getLogger(__name__)

    stop_event = threading.Event()

    def _signal_handler(signum, _frame):
        log.info("Signal %s received — shutting down", signum)
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _signal_handler)
        except (ValueError, OSError):
            pass  # not main thread / unsupported on Windows for some signals

    try:
        cfg = load()
    except Exception as exc:
        log.exception("Config failed: %s", exc)
        return 1

    try:
        return run_forever(cfg, stop_event)
    except Exception as exc:
        log.exception("Live stream crashed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
