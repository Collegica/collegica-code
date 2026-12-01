import time, carla
import socket
t = time.time(); ip = None
while True:
    try:
        ip = socket.gethostbyname("carla"); socket.create_connection((ip, 2000), 3).close(); break
    except OSError as e:
        if time.time() - t > 150: raise SystemExit(f"port 2000 unreachable: {e} ip={ip}")
        time.sleep(3)
print(f"port 2000 open at {ip} after {time.time()-t:.0f}s", flush=True)
c = carla.Client(ip, 2000); c.set_timeout(60)
for attempt in range(4):
    try:
        v = c.get_server_version(); break
    except RuntimeError as e:
        print(f"attempt {attempt}: {e}", flush=True)
else: raise SystemExit("RPC never answered")
print(f"ready after {time.time()-t:.0f}s server={v} client={c.get_client_version()}")
c.set_timeout(120); w = c.get_world(); print("map", w.get_map().name, "spawn_points", len(w.get_map().get_spawn_points()))
s = w.get_settings(); s.synchronous_mode = True; s.fixed_delta_seconds = 0.05; w.apply_settings(s)
t = time.time()
for _ in range(100): w.tick()
print(f"100 synchronous ticks in {time.time()-t:.1f}s")
s.synchronous_mode = False; s.fixed_delta_seconds = None; w.apply_settings(s)
