"""For the programs the tests run: `add(file, line)` adds one line, whole. Several of them write to one journal at one moment, and on Windows a
plain append then writes over the other's line (1.64.0: a test counted 3 starts of 4). ADD is put in front of a program's text."""
ADD = r'''
import os, time
def add(name, line):
    """One line more, whole: two programs that add to a file at one moment write over each other on Windows."""
    if os.name != "nt":
        with open(name, "a") as f:
            f.write(line)
        return
    import msvcrt
    with open(name + ".lock", "a") as k:                 # (let go by the system when its program is stopped)
        while True:
            try:
                k.seek(0)
                msvcrt.locking(k.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(.002)
        with open(name, "a") as f:
            f.write(line)
        k.seek(0)
        msvcrt.locking(k.fileno(), msvcrt.LK_UNLCK, 1)
'''
