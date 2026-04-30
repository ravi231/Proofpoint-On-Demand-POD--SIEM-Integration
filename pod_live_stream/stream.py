import logging
import ssl
import threading
import time
from urllib.parse import urlencode

import websocket

from .config import Config
from .forwarder import SyslogSender

log = logging.getLogger(__name__)


class PodApiError(RuntimeError):
    pass


def _connect(cfg: Config) -> websocket.WebSocket:
    # Live stream: NO sinceTime/toTime. The API delivers events in real time.
    qs = urlencode({"cid": cfg.cluster_id, "type": cfg.log_type})
    url = f"{cfg.endpoint}?{qs}"
    headers = [f"Authorization: Bearer {cfg.token}"]
    log.info("Connecting live stream cid=%s type=%s", cfg.cluster_id, cfg.log_type)
    try:
        ws = websocket.create_connection(
            url,
            header=headers,
            sslopt={"cert_reqs": ssl.CERT_REQUIRED},
            timeout=cfg.recv_timeout_seconds,
        )
    except websocket.WebSocketBadStatusException as exc:
        raise PodApiError(f"Server rejected connection: {exc}") from exc
    log.info("Live stream connected")
    return ws


def run_forever(cfg: Config, stop_event: threading.Event) -> int:
    """Open the WS, push each received frame straight to syslog, reconnect on drops.

    Per the PoD doc: a reconnect within ~1 hour resumes from the drop point, so
    brief outages don't lose events. Beyond an hour the server starts from the
    last hour only — gaps need to be backfilled via the archive puller.
    """
    sender = SyslogSender(
        host=cfg.syslog.host,
        port=cfg.syslog.port,
        proto=cfg.syslog.proto,
        facility=cfg.syslog.facility,
        severity=cfg.syslog.severity,
        app_name=cfg.syslog.app_name,
        hostname=cfg.syslog.hostname_override,
    )

    backoff = cfg.reconnect_backoff_seconds
    total_forwarded = 0
    try:
        while not stop_event.is_set():
            try:
                ws = _connect(cfg)
            except PodApiError as exc:
                log.error("Connect failed: %s — backing off %ds", exc, backoff)
                stop_event.wait(backoff)
                backoff = min(backoff * 2, cfg.reconnect_max_backoff_seconds)
                continue
            except Exception as exc:
                log.exception("Unexpected connect error: %s — backing off %ds", exc, backoff)
                stop_event.wait(backoff)
                backoff = min(backoff * 2, cfg.reconnect_max_backoff_seconds)
                continue

            backoff = cfg.reconnect_backoff_seconds
            session_count = 0
            session_started = time.time()
            try:
                while not stop_event.is_set():
                    try:
                        frame = ws.recv()
                    except websocket.WebSocketTimeoutException:
                        log.warning(
                            "No frames for %ds — recycling connection",
                            cfg.recv_timeout_seconds,
                        )
                        break
                    except websocket.WebSocketConnectionClosedException:
                        log.warning("Server closed the connection")
                        break
                    if frame is None or frame == "":
                        log.info("Empty frame received — treating as end-of-stream")
                        break
                    if isinstance(frame, bytes):
                        frame = frame.decode("utf-8", errors="replace")
                    line = frame.strip()
                    if not line:
                        continue
                    try:
                        sender.send(line)
                    except Exception as exc:
                        log.exception("Syslog forward failed: %s", exc)
                        raise
                    session_count += 1
                    total_forwarded += 1
                    if session_count % 1000 == 0:
                        log.info(
                            "Forwarded %d events this session (%d total)",
                            session_count, total_forwarded,
                        )
            finally:
                try:
                    ws.close()
                except Exception:
                    pass
                duration = time.time() - session_started
                log.info(
                    "Session ended: %d events in %.1fs (%d total)",
                    session_count, duration, total_forwarded,
                )

            if not stop_event.is_set():
                log.info("Reconnecting in %ds", backoff)
                stop_event.wait(backoff)
    finally:
        sender.close()

    log.info("Live stream stopped — %d events forwarded total", total_forwarded)
    return 0
