"""Windows service wrapper for Pod-LiveStream using pywin32.

Install / remove / control the service via its own CLI:

    py service.py install      # register the service (autostart)
    py service.py start        # start it
    py service.py stop         # stop it
    py service.py remove       # unregister
    py service.py debug        # run in the foreground (prints to console)

No external binaries (no NSSM). Requires pywin32 — see requirements.txt.
"""
import os
import sys
import threading

import servicemanager
import win32event
import win32service
import win32serviceutil

# Ensure the service process imports the pod_live_stream package from this folder
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


class PodLiveStreamService(win32serviceutil.ServiceFramework):
    _svc_name_ = "PodLiveStream"
    _svc_display_name_ = "Proofpoint PoD Live Stream"
    _svc_description_ = (
        "Streams Proofpoint on Demand (PoD) log events over WebSocket and "
        "forwards them to a syslog collector in real time."
    )

    def __init__(self, args):
        super().__init__(args)
        self.stop_event = threading.Event()
        self.hWaitStop = win32event.CreateEvent(None, 0, 0, None)

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        self.stop_event.set()
        win32event.SetEvent(self.hWaitStop)

    def SvcDoRun(self):
        # Service working directory is %SystemRoot%\system32 by default.
        # Switch to the install folder so config.env and logs\ resolve correctly.
        os.chdir(HERE)

        servicemanager.LogMsg(
            servicemanager.EVENTLOG_INFORMATION_TYPE,
            servicemanager.PYS_SERVICE_STARTED,
            (self._svc_name_, ""),
        )

        # Import lazily: pywin32 must be able to load this file even if
        # pod_live_stream deps are missing at install time.
        from pod_live_stream.__main__ import _configure_logging, _force_utf8_streams
        from pod_live_stream.config import _load_dotenv, load
        from pod_live_stream.stream import run_forever

        _force_utf8_streams()
        _load_dotenv()
        _configure_logging()

        import logging
        log = logging.getLogger("service")
        try:
            cfg = load()
            run_forever(cfg, self.stop_event)
        except Exception as exc:
            log.exception("Service crashed: %s", exc)
            servicemanager.LogErrorMsg(f"PodLiveStream crashed: {exc}")
            raise


if __name__ == "__main__":
    if len(sys.argv) == 1:
        # Launched by the SCM
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(PodLiveStreamService)
        servicemanager.StartServiceCtrlDispatcher()
    else:
        # CLI management: install | start | stop | remove | debug | update
        win32serviceutil.HandleCommandLine(PodLiveStreamService)
