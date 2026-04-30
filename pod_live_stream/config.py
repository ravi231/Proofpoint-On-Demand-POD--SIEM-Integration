import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv() -> None:
    path = Path(os.environ.get("POD_DOTENV", "config.env"))
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        quoted = (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        )
        if not quoted:
            # Strip inline `# comment` tails so `KEY=120  # note` -> "120".
            hash_pos = value.find("#")
            if hash_pos != -1:
                value = value[:hash_pos].rstrip()
        if quoted:
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class SyslogConfig:
    host: str
    port: int
    proto: str  # udp | tcp | tls
    facility: int
    severity: int
    app_name: str
    hostname_override: str | None


@dataclass(frozen=True)
class Config:
    cluster_id: str
    token: str
    log_type: str
    endpoint: str
    log_dir: Path
    recv_timeout_seconds: int
    reconnect_backoff_seconds: int
    reconnect_max_backoff_seconds: int
    syslog: SyslogConfig


def _read_token() -> str:
    token = os.environ.get("POD_API_TOKEN")
    if token:
        return token.strip()
    token_file = os.environ.get("POD_API_TOKEN_FILE")
    if token_file:
        return Path(token_file).read_text(encoding="utf-8").strip()
    raise RuntimeError("Set POD_API_TOKEN or POD_API_TOKEN_FILE")


def _load_syslog() -> SyslogConfig:
    host = os.environ.get("POD_SYSLOG_HOST")
    if not host:
        raise RuntimeError(
            "POD_SYSLOG_HOST is required for live stream — this mode forwards "
            "straight to syslog without writing to disk"
        )
    return SyslogConfig(
        host=host,
        port=int(os.environ.get("POD_SYSLOG_PORT", "514")),
        proto=os.environ.get("POD_SYSLOG_PROTO", "tcp"),
        facility=int(os.environ.get("POD_SYSLOG_FACILITY", "16")),
        severity=int(os.environ.get("POD_SYSLOG_SEVERITY", "6")),
        app_name=os.environ.get("POD_SYSLOG_APP", "proofpoint-pod-live"),
        hostname_override=os.environ.get("POD_SYSLOG_HOSTNAME") or None,
    )


def load() -> Config:
    _load_dotenv()
    cluster_id = os.environ.get("POD_CLUSTER_ID")
    if not cluster_id:
        raise RuntimeError("POD_CLUSTER_ID is required")

    return Config(
        cluster_id=cluster_id,
        token=_read_token(),
        log_type=os.environ.get("POD_LOG_TYPE", "message"),
        endpoint=os.environ.get(
            "POD_ENDPOINT", "wss://logstream.proofpoint.com/v1/stream"
        ),
        log_dir=Path(os.environ.get("POD_LIVE_LOG_DIR", "./logs")).resolve(),
        recv_timeout_seconds=int(os.environ.get("POD_RECV_TIMEOUT_SECONDS", "120")),
        reconnect_backoff_seconds=int(os.environ.get("POD_RECONNECT_BACKOFF_SECONDS", "5")),
        reconnect_max_backoff_seconds=int(os.environ.get("POD_RECONNECT_MAX_BACKOFF_SECONDS", "300")),
        syslog=_load_syslog(),
    )
