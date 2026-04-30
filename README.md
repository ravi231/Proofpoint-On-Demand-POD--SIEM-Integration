Proofpoint on Demand (POD) Live Stream logs integration with SIEM. 
===================================================================

Runs as a native Windows service using pywin32 


Folder contents
---------------
1. pod_live_stream\        Python module (do not edit)
2. service.py              Windows service wrapper (pywin32)
3. config.example.env      Template config — COPY to config.env and edit
4. requirements.txt        Python dependencies (websocket-client + pywin32)
5. install-deps.bat        Installs Python dependencies
6. run.bat                 Foreground test run (plain script, no service)
7. debug-service.bat       Runs the service in foreground debug mode
8. install-service.bat     Registers the Windows service
9. uninstall-service.bat   Removes the Windows service
10. start-service.bat       net start PodLiveStream
11. stop-service.bat        net stop PodLiveStream
12. status-service.bat      Shows service state + tail of runtime logs

**Runtime logs (auto-created under logs\):**

13. livestream.log        INFO+ rotating log (5 MB x 5 backups)
14. error.log             WARNING+ only (5 MB x 5 backups)


One-time setup on the Windows host
----------------------------------
1. Copy this entire folder to the target machine, e.g. C:\pod-livestream\

2. Install Python 3.8 or later from https://www.python.org/downloads/windows/
   - During install: check "Add python.exe to PATH".
   - Verify:   py --version

3. Open an ELEVATED (Administrator) PowerShell or cmd, then:
     - cd C:\pod-livestream
     - install-deps.bat
   This installs websocket-client AND pywin32. After pywin32 installs it runs a post-install step automatically; no manual `pywin32_postinstall` needed on modern versions (>=300).

4. Create your config:
      - copy config.example.env config.env
      - notepad config.env
   #### Fill in at minimum:
     - POD_CLUSTER_ID        your cluster ID
     - POD_API_TOKEN         a DEDICATED live-stream JWT (NOT shared with the hourly archive puller — one token = one session)
     -  POD_SYSLOG_HOST       LogRhythm collector IP / hostname
     -  POD_SYSLOG_PORT       typically 514
     -  POD_SYSLOG_PROTO      tcp  (recommended — UDP silently drops oversize events)
     -  Save as UTF-8.

 5. Foreground sanity check (no service yet):
    #### run.bat
    - You should see:
    - INFO ... Syslog tcp connection established to <host>:<port>
    - INFO ... Live stream connected
    - INFO ... Forwarded N events this session
    - Press Ctrl+C to stop. Also inspect logs\livestream.log.

6. If foreground works, install + start the service (still elevated):
     - install-service.bat
     - start-service.bat

7. Confirm:
    - status-service.bat
    - Service state should be RUNNING. Tail of runtime + error logs follows.

Updating config after install
-----------------------------
  - stop-service.bat
  - notepad config.env
  - start-service.bat


Uninstall
---------
  - uninstall-service.bat


Troubleshooting
---------------
- Service starts then stops immediately
  -> Run  debug-service.bat  to reproduce in the foreground and see the
     actual Python traceback.
  -> Also check logs\error.log and Windows Event Viewer
     (Windows Logs > Application, Source = PodLiveStream).

- "import error: No module named servicemanager"
  -> pywin32 not installed (or wrong Python). Re-run install-deps.bat from
     an elevated prompt. The 'py' launcher must resolve to the SAME Python
     that pip installed to.

- "Access is denied" during install-service.bat
  -> You are not in an elevated (Administrator) prompt. Right-click cmd /
     PowerShell > "Run as administrator".

- "Exceeded maximum number of sessions per token" (HTTP 409)
  -> Your PoD API token is already in use somewhere else (likely the hourly
     archive puller). Request a SEPARATE token from the Proofpoint portal:
     Settings > API Key Management > Create New.

- High volume, syslog collector dropping
  -> Use POD_SYSLOG_PROTO=tls if supported. The stream auto-reconnects on
     socket errors — warnings show up in logs\error.log.

- Service recovery / auto-restart
  -> install-service.bat configures `sc failure` to restart the service
     with a 10 s delay on first two failures, 30 s on subsequent ones.
     Verify with:  sc qfailure PodLiveStream

- Python upgrade later
  -> After upgrading Python, re-run:
       uninstall-service.bat
       install-deps.bat
       install-service.bat
     The service binds to a specific Python install; reinstalling refreshes it.
