"""Run a command with no network except the machine talking to itself (Linux, root)."""
import ctypes, fcntl, os, socket, struct, sys
CLONE_NEWNET = 0x40000000
if ctypes.CDLL(None, use_errno=True).unshare(CLONE_NEWNET): sys.exit(os.strerror(ctypes.get_errno()))
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
fcntl.ioctl(s, 0x8914, struct.pack("16sh", b"lo", 0x1 | 0x40))  # SIOCSIFFLAGS: up, running
print("network interfaces:", [n for _, n in socket.if_nameindex()], file=sys.stderr)
os.execvp(sys.argv[1], sys.argv[1:])
