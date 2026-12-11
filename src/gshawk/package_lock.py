"""Wait until no package installation (apt, dpkg) runs, at most max_wait seconds.

Why: during a package update dpkg replaces a binary first and the postinst hawk run
renders the matching config later. A ConfigFile path unit fires on the binary, and a
restart at that moment can start the new binary with the old config. Waiting until the
installation is done restarts the service once, with binary and config of the same
version.

Best effort, not fool-proof:
- it only sees apt and dpkg (their locks), not other ways of changing files;
- an apt run that starts between the two lock checks can still get a restart in the
  middle of it (apt holds lock-frontend for its whole run, lock only at times);
- after max_wait seconds it gives up and lets the restart happen: a late restart onto a
  maybe half-installed package beats no restart (the restarter units set max_wait and a
  TimeoutStartSec above it that stops a hung wait).

Standard library only, and bin/hawk calls it before it imports anything else of hawk:
the restarter units wait with it while a hawk run inside a dpkg postinst may hold hawk's
own database lock.
"""
import fcntl
import signal
import sys
import time

# apt holds lock-frontend for its whole run (unpack, postinst scripts, the hawk run in
# them), a bare dpkg holds lock. A shared lock waits until the holder is done and changes
# nothing; closing the file releases it at once.
LOCK_FILES = ("/var/lib/dpkg/lock-frontend", "/var/lib/dpkg/lock")


class _WaitTimeout(Exception):
    pass


def _on_alarm(_signum, _frame):
    raise _WaitTimeout()


def wait_for_package_manager(max_wait, lock_files=LOCK_FILES):
    """Return True when no package installation runs, False after max_wait seconds."""
    deadline = time.monotonic() + max_wait
    previous = signal.signal(signal.SIGALRM, _on_alarm)
    try:
        for path in lock_files:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise _WaitTimeout()
            try:
                with open(path, encoding="utf-8") as lock:
                    signal.setitimer(signal.ITIMER_REAL, remaining)
                    try:
                        fcntl.lockf(lock, fcntl.LOCK_SH)
                    finally:
                        signal.setitimer(signal.ITIMER_REAL, 0)
            except FileNotFoundError:
                continue
        return True
    except _WaitTimeout:
        print(f"hawk: a package installation still runs after {max_wait:g} s, continuing anyway",
              file=sys.stderr)
        return False
    finally:
        signal.signal(signal.SIGALRM, previous)
