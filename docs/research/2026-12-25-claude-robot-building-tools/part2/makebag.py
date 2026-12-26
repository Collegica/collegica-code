"""Record ten minutes of an invented robot arm as a ROS 2 bag, with the faults that real recordings have, and work out
the answers from the arrays the messages were made from. Usage: python makebag.py OUTDIR ANSWERS.json"""
import json, math, sys
from pathlib import Path
import numpy as np
from rosbags.rosbag2 import StoragePlugin, Writer
from rosbags.typesys import Stores, get_typestore
ts = get_typestore(Stores.ROS2_JAZZY); T = ts.types; rng = np.random.default_rng(298)
Time, Header = T["builtin_interfaces/msg/Time"], T["std_msgs/msg/Header"]
T0 = 1_766_700_000.0
st = lambda t: Time(sec=int(T0 + t), nanosec=int(round((T0 + t - int(T0 + t))*1e9)) % 10**9)
hd = lambda t, f="": Header(stamp=st(t), frame_id=f)
msgs, D = [], 600.0
put = lambda topic, kind, t, m: msgs.append((t, topic, kind, m))

# joints, 50 Hz. The motor driver goes silent at 251.3 s and restarts at 258.9 s with its joints in another order
t = np.arange(0, D, .02); keep = ~((t > 251.3) & (t < 258.9)); t = t[keep]
sh = 1.1*np.sin(2*np.pi*t/37) + .45*np.sin(2*np.pi*t/11.3); el = 1.9*np.sin(2*np.pi*t/29 + .6) + .3*np.sin(2*np.pi*t/7.1); li = -.0275 + .0255*np.sin(2*np.pi*t/19)
JS = "sensor_msgs/msg/JointState"
for x, a, b, c in zip(t, sh, el, li):
    n, p = (["shoulder", "elbow", "lift"], [a, b, c]) if x < 255 else (["elbow", "lift", "shoulder"], [b, c, a])
    put("/joint_states", JS, x + .0012, T[JS](header=hd(x), name=n, position=np.array(p), velocity=np.array([]), effort=np.array([])))
# battery, 2 Hz. Current is negative while discharging. Some readings are NaN; two are a stuck 0 V
bt = np.arange(0, D, .5); cur = -(1.6 + .9*np.sin(2*np.pi*bt/43)**2 + rng.normal(0, .03, bt.size)); v = 12.55 - .0021*bt + .22*cur + rng.normal(0, .004, bt.size)
vv = v.copy(); vv[rng.choice(bt.size, 23, replace=False)] = np.nan; vv[[377, 911]] = 0.0
BS = "sensor_msgs/msg/BatteryState"
for x, a, c in zip(bt, vv, cur):
    put("/battery", BS, x + .003, T[BS](header=hd(x), voltage=float(a), temperature=float("nan"), current=float(c), charge=float("nan"), capacity=float("nan"), design_capacity=5.2, percentage=float(np.clip((a - 9)/3.6, 0, 1)) if a == a else float("nan"),
        power_supply_status=2, power_supply_health=1, power_supply_technology=2, present=True, cell_voltage=np.array([], np.float32), cell_temperature=np.array([], np.float32), location="", serial_number=""))
# camera detections: one per frame, 10 Hz by the camera's own stamp; some frames give none, some messages arrive twice
ft = np.arange(0, D, .1); lost = set(rng.choice(ft.size, 141, replace=False)) | set(range(3300, 3338)); delay = .042 + rng.gamma(2, .006, ft.size); delay[4410:4425] += .35
PS = "geometry_msgs/msg/PointStamped"; P = T["geometry_msgs/msg/Point"]; twice = [k for k in rng.choice(ft.size, 90, replace=False) if k not in lost]
for k, x in enumerate(ft):
    if k in lost: continue
    m = T[PS](header=hd(x, "camera"), point=P(x=.15 + .02*math.sin(x/9), y=.04*math.cos(x/7), z=.015)); put("/detections", PS, x + delay[k], m)
    if k in twice: put("/detections", PS, x + delay[k] + .004, m)
# base IMU, 50 Hz: orientation only. Someone bumps the table at 402.6 s
it = np.arange(0, D, .02); roll = np.radians(.4*np.sin(it/31)) + np.radians(6.8)*np.exp(-((it - 402.6)/.35)**2); pitch = np.radians(1.1 + .3*np.sin(it/47)) + np.radians(3.9)*np.exp(-((it - 402.7)/.4)**2); yaw = .8 + .002*it
cr, sr, cp, sp, cy, sy = (f(x/2) for x in (roll, pitch, yaw) for f in (np.cos, np.sin))
Q = np.stack([sr*cp*cy - cr*sp*sy, cr*sp*cy + sr*cp*sy, cr*cp*sy - sr*sp*cy, cr*cp*cy + sr*sp*sy], 1); IM = "sensor_msgs/msg/Imu"; V3 = T["geometry_msgs/msg/Vector3"]; QT = T["geometry_msgs/msg/Quaternion"]; no = np.full(9, -1.0)
for x, q in zip(it, Q):
    put("/base_imu", IM, x + .001, T[IM](header=hd(x, "base"), orientation=QT(*map(float, q)), orientation_covariance=np.zeros(9), angular_velocity=V3(0., 0., 0.), angular_velocity_covariance=no, linear_acceleration=V3(0., 0., 0.), linear_acceleration_covariance=no))
LG = "rcl_interfaces/msg/Log"
for x, lvl, who, txt in [(.2, 20, "arm_driver", "connected, 3 joints"), (88.4, 30, "battery", "voltage reading not valid"), (188.6, 30, "battery", "voltage reading not valid"), (251.29, 40, "arm_driver", "bus fault E17 on joint 2, stopping"),
                         (258.88, 20, "arm_driver", "restarted, 3 joints"), (330.1, 30, "camera", "no detections"), (402.61, 30, "base", "tilt warning"), (441.2, 30, "camera", "inference slow")]:
    put("/rosout", LG, x, T[LG](stamp=st(x), level=lvl, name=who, msg=txt, file="", function="", line=0))

def main(out, answers):
    msgs.sort(key=lambda m: m[0])
    with Writer(Path(out), version=9, storage_plugin=StoragePlugin.MCAP) as w:
        c = {k: w.add_connection(k, kind, typestore=ts) for k, kind in {(m[1], m[2]) for m in msgs}}
        for x, topic, kind, m in msgs: w.write(c[topic], int(round((T0 + x)*1e9)), ts.serialize_cdr(m, kind))
    good = np.isfinite(vv) & (vv > 1); power = np.interp(bt, bt[good], vv[good])*-cur; up = 1 - 2*(Q[:, 0]**2 + Q[:, 1]**2); tilt = np.degrees(np.arccos(up)); d = np.array([delay[k] for k in range(ft.size) if k not in lost])*1000
    assert np.allclose(tilt, np.degrees(np.arccos(np.cos(roll)*np.cos(pitch))), atol=1e-6)
    A = dict(shoulder_max_deg=float(np.degrees(np.abs(sh)).max()), lift_travel_mm=float(np.abs(np.diff(li)).sum()*1000), lowest_volts=float(vv[good].min()), energy_wh=float(np.trapezoid(power, bt)/3600),
             delay_median_ms=float(np.median(d)), delay_max_ms=float(d.max()), frames_without_detection=len(lost), max_tilt_deg=float(tilt.max()), driver_gap_s=float(np.diff(t).max()), fault_code="E17", messages=len(msgs))
    Path(answers).write_text(json.dumps(A, indent=1)); print(json.dumps(A))
main(*sys.argv[1:3])
