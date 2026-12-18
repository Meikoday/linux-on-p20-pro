import fcntl, mmap, os, socket, struct, time

fd = os.open("/dev/fb0", os.O_RDWR)
fix = bytearray(128)
fcntl.ioctl(fd, 0x4602, fix, True)
smem_start = struct.unpack_from("<Q", fix, 16)[0]
smem_len = struct.unpack_from("<I", fix, 24)[0]
line_length = struct.unpack_from("<I", fix, 48)[0]
print("fbhold: smem_start=0x%x smem_len=%d line=%d" % (smem_start, smem_len, line_length), flush=True)
m = mmap.mmap(fd, smem_len, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)

addr = os.environ.get("NOTIFY_SOCKET")
if addr:
    if addr.startswith("@"):
        addr = "\0" + addr[1:]
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    sock.sendto(b"READY=1", addr)
    sock.close()

while True:
    time.sleep(3600)