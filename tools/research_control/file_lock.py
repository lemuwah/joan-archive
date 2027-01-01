"""Cross-platform exclusive file locking with a small fcntl-compatible API."""

import errno
import os
import time

if os.name == "nt":
    import msvcrt

    LOCK_EX = 1
    LOCK_UN = 2

    def flock(fd, operation):
        if operation == LOCK_EX:
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"\0")
            os.lseek(fd, 0, os.SEEK_SET)

            while True:
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    return
                except OSError as exc:
                    if exc.errno != errno.EACCES:
                        raise
                    time.sleep(0.1)

        elif operation == LOCK_UN:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            raise ValueError(f"Unsupported lock operation: {operation}")

else:
    import fcntl as _fcntl

    LOCK_EX = _fcntl.LOCK_EX
    LOCK_UN = _fcntl.LOCK_UN
    flock = _fcntl.flock
