"""Linux network filter for the trusted smoke test ONLY. Never used for third-party submissions."""

import ctypes as c
import errno
import os
import resource
import runpy
import socket
import sys


def lock():
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    ctx = c.c_void_p(lib.seccomp_init(0x7FFF0000))
    if not ctx:
        raise RuntimeError("cannot create seccomp filter")
    for call in "socket socketpair connect bind listen accept accept4 sendto sendmsg recvmsg recvmmsg sendmmsg io_uring_setup io_uring_enter io_uring_register".split():
        n = lib.seccomp_syscall_resolve_name(call.encode())
        if n < 0 or lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, n, 0) != 0:
            raise RuntimeError(call)
    if lib.seccomp_load(ctx):
        raise RuntimeError("seccomp unavailable")
    lib.seccomp_release(ctx)
    try:
        socket.socket()
    except PermissionError:
        pass
    else:
        raise RuntimeError("unexpected network access")
    resource.setrlimit(resource.RLIMIT_AS, (16 << 30, 16 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    cpus = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0, cpus[:4])


if __name__ == "__main__":
    lock()
    sys.argv = sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")
