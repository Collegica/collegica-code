"""Work the recording's answers out a second time, from the recording alone. --careless falls into every trap on purpose."""
import json, sys
from pathlib import Path
import numpy as np
from rosbags.highlevel import AnyReader
bag, careless = Path(sys.argv[1]), "--careless" in sys.argv; R = {}
with AnyReader([bag]) as r:
    n = r.message_count
    for c, t, raw in r.messages(): R.setdefault(c.topic, []).append((t*1e-9, r.deserialize(raw, c.msgtype)))
at = lambda m: m.header.stamp.sec + m.header.stamp.nanosec*1e-9; J = R["/joint_states"]
col = (lambda m, k: m.position[["shoulder", "elbow", "lift"].index(k)]) if careless else (lambda m, k: m.position[m.name.index(k)])
sh, li = (np.array([col(m, k) for _, m in J]) for k in ("shoulder", "lift")); tj = np.array([at(m) for _, m in J])
B = [(at(m), m.voltage, m.current) for _, m in R["/battery"]]; B = np.array(B); ok = np.ones(len(B), bool) if careless else np.isfinite(B[:, 1]) & (B[:, 1] > 1); v = np.nan_to_num(B[:, 1]) if careless else np.interp(B[:, 0], B[ok, 0], B[ok, 1])
first = {}
for t, m in R["/detections"]: first.setdefault(at(m), t)
d = np.array([t - at(m) for t, m in R["/detections"]] if careless else [t - s for s, t in first.items()])*1e3
q = np.array([[m.orientation.x, m.orientation.y, m.orientation.z, m.orientation.w] for _, m in R["/base_imu"]]); x, y, z, w = q.T
tilt = np.degrees(2*np.arccos(np.abs(w))) if careless else np.degrees(np.arctan2(np.hypot(2*(x*z + w*y), 2*(y*z - w*x)), 1 - 2*(x*x + y*y)))
A = dict(shoulder_max_deg=np.degrees(abs(sh).max()), lift_travel_mm=abs(np.diff(li)).sum()*1e3, lowest_volts=np.nanmin(B[:, 1]) if careless else B[ok, 1].min(), energy_wh=float(sum((v[1:]*-B[1:, 2] + v[:-1]*-B[:-1, 2])/2*np.diff(B[:, 0]))/3600),
         delay_median_ms=np.median(d), delay_max_ms=d.max(), frames_without_detection=6000 - (len(R["/detections"]) if careless else len(first)), max_tilt_deg=tilt.max(), driver_gap_s=np.diff(tj).max(),
         fault_code=next(m.msg for _, m in R["/rosout"] if m.level >= 40).split()[2], messages=n)
print(json.dumps({k: v if isinstance(v, (str, int)) else float(v) for k, v in A.items()}, indent=1))
