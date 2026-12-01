"""Replay recorded episodes in CARLA and save one still per chosen moment.

The recorder log holds the actor poses and light states of the original run; nothing is decided here.
Each still is checked against the position logged during the run, and the error is printed.
"""
import json
import math
import queue

import carla

# (recording, simulated second)
SHOTS = [("rule-red-1", 20), ("model-red-1", 20),
         ("rule-blocked-1", 6), ("model-blocked-1", 6), ("model-blocked-1", 20),
         ("rule-blocked-no-detour-1", 30), ("model-blocked-no-detour-1", 30)]


def main():
    import socket
    client = carla.Client(socket.gethostbyname("carla"), 2000)
    client.set_timeout(120)
    for tag, second in SHOTS:
        rows = [json.loads(l) for l in open(f"/run/{tag}.jsonl")]
        row = next(r for r in rows if r["t"] == second)
        world = client.get_world()     # the server starts on Town10HD_Opt; reloading it timed out
        s = world.get_settings()
        s.synchronous_mode, s.fixed_delta_seconds = True, 0.05
        world.apply_settings(s)
        world.tick()
        client.set_replayer_time_factor(1.0)   # the previous shot's slow factor persists otherwise
        client.replay_file(f"/replay/{tag}.log", 0.0, 0.0, 0)
        for _ in range(int(second / 0.05)):
            world.tick()
        cars = list(world.get_actors().filter("vehicle.*"))
        want = carla.Location(row["x"], row["y"], 0)
        ego = min(cars, key=lambda a: math.hypot(a.get_location().x - want.x, a.get_location().y - want.y))
        tf = ego.get_transform()
        error = math.hypot(tf.location.x - want.x, tf.location.y - want.y)
        if error > 0.5:
            print(json.dumps({"shot": f"{tag}-t{second}", "skipped": "replay not at the logged position", "position_error_m": round(error, 2)}))
            client.stop_replayer(False)
            continue
        f = tf.get_forward_vector()
        # raised chase view: far enough back and high enough to show the gap ahead
        back, up, pitch = (14, 12, -24) if "red" not in tag else (18, 14, -20)
        cam_tf = carla.Transform(
            carla.Location(tf.location.x - back * f.x, tf.location.y - back * f.y, tf.location.z + up),
            carla.Rotation(pitch=pitch, yaw=tf.rotation.yaw))
        bp = world.get_blueprint_library().find("sensor.camera.rgb")
        bp.set_attribute("image_size_x", "1280")
        bp.set_attribute("image_size_y", "720")
        camera = world.spawn_actor(bp, cam_tf)
        images = queue.Queue()
        camera.listen(images.put)
        client.set_replayer_time_factor(0.0001)   # hold the moment while exposure settles
        for _ in range(40):
            world.tick()
            image = images.get(timeout=60)
        image.save_to_disk(f"/shots/{tag}-t{second}.png")
        camera.stop()
        camera.destroy()
        client.stop_replayer(False)
        print(json.dumps({"shot": f"{tag}-t{second}", "position_error_m": round(error, 2), "vehicles": len(cars),
                          "logged_obs": row["obs"], "action": row["action"]}), flush=True)


if __name__ == "__main__":
    main()
