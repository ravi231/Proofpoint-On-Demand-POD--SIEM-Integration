import logging
import socket
import ssl
from datetime import datetime, timezone

log = logging.getLogger(__name__)

_NILVALUE = "-"


def _pri(facility: int, severity: int) -> int:
    return facility * 8 + severity


def _rfc5424(facility: int, severity: int, hostname: str, app: str, msg: str) -> bytes:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    header = (
        f"<{_pri(facility, severity)}>1 {ts} {hostname} {app} "
        f"{_NILVALUE} {_NILVALUE} {_NILVALUE} "
    )
    return (header + msg).encode("utf-8", errors="replace")


class SyslogSender:
    """Persistent syslog connection for the live-stream mode.

    For UDP we just reuse one socket. For TCP/TLS we keep the connection open
    and transparently reconnect when the remote closes it mid-stream.
    """

    def __init__(
        self,
        *,
        host: str,
        port: int,
        proto: str,
        facility: int,
        severity: int,
        app_name: str,
        hostname: str | None = None,
        timeout: float = 10.0,
    ):
        proto = proto.lower()
        if proto not in {"udp", "tcp", "tls"}:
            raise ValueError(f"Unknown POD_SYSLOG_PROTO: {proto}")
        self.host = host
        self.port = port
        self.proto = proto
        self.facility = facility
        self.severity = severity
        self.app_name = app_name
        self.hostname = hostname or socket.gethostname()
        self.timeout = timeout
        self._sock: socket.socket | None = None
        self._connect()

    def _connect(self) -> None:
        self._close()
        if self.proto == "udp":
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            return
        raw = socket.create_connection((self.host, self.port), timeout=self.timeout)
        if self.proto == "tls":
            ctx = ssl.create_default_context()
            self._sock = ctx.wrap_socket(raw, server_hostname=self.host)
        else:
            self._sock = raw
        log.info("Syslog %s connection established to %s:%d", self.proto, self.host, self.port)

    def _close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None

    def send(self, msg: str) -> None:
        payload = _rfc5424(self.facility, self.severity, self.hostname, self.app_name, msg)
        if self.proto == "udp":
            assert self._sock is not None
            try:
                self._sock.sendto(payload, (self.host, self.port))
            except OSError as exc:
                # EMSGSIZE (errno 90 on Linux) — payload exceeds UDP datagram limit.
                # Skip and warn; switching to TCP/TLS is the real fix.
                log.warning(
                    "UDP send skipped (%d bytes, errno=%s): %s. "
                    "Use TCP/TLS for oversize events.",
                    len(payload), getattr(exc, "errno", None), exc,
                )
            return
        # TCP/TLS: try once, reconnect and retry once on broken pipe.
        for attempt in (1, 2):
            try:
                assert self._sock is not None
                self._sock.sendall(payload + b"\n")
                return
            except (BrokenPipeError, ConnectionResetError, OSError) as exc:
                log.warning("Syslog send failed (attempt %d): %s", attempt, exc)
                if attempt == 2:
                    raise
                self._connect()

    def close(self) -> None:
        self._close()
