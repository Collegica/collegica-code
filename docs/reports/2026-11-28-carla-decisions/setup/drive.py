"""COL-9: one policy decides continue / stop / detour; the same small controller drives for both.

Needs only the CARLA 1.0 Python client and the standard library.
The world is synchronous and waits while a policy thinks, so latency is recorded but does not move the car.
"""
import argparse
import json
import math
import random

import carla

from policy import SYSTEM, Ollama, Rule, guard

DT = 0.05
DECIDE_EVERY = 20        # ticks: one decision per simulated second
EPISODE_S = 60
ROUTE_M = 110
CRUISE_MS = 5.5
SCENARIOS = ("open", "red", "blocked", "blocked-no-detour")


def dist(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def extend(wp, metres, step=2.0):
    """Waypoints ahead of wp, taking the straightest branch at each fork."""
    route = [wp]
    while len(route) * step < metres:
        nxt = route[-1].next(step)
        if not nxt:
            break
        yaw = route[-1].transform.rotation.yaw
        route.append(min(nxt, key=lambda w: abs((w.transform.rotation.yaw - yaw + 180) % 360 - 180)))
    return route


def straight(route):
    yaw0 = route[0].transform.rotation.yaw
    return all(abs((w.transform.rotation.yaw - yaw0 + 180) % 360 - 180) < 12 for w in route)


def side_lanes(wp):
    """Every adjacent driving lane going the same way."""
    return [o for o in (wp.get_left_lane(), wp.get_right_lane())
            if o and o.lane_type == carla.LaneType.Driving and o.lane_id * wp.lane_id > 0]


def candidates(world, scenario):
    """Start points for a scenario, in a fixed order."""
    found = []
    if scenario == "red":
        for light in sorted(world.get_actors().filter("traffic.traffic_light"), key=lambda a: a.id):
            for stop in light.get_stop_waypoints():
                back = stop.previous(45.0)
                if back and not back[0].is_junction:
                    route = extend(back[0], ROUTE_M)
                    if len(route) * 2 >= ROUTE_M and min(dist(w.transform.location, stop.transform.location) for w in route) < 3:
                        found.append((back[0], light.id, stop))
        return found
    for sp in world.get_map().get_spawn_points():
        wp = world.get_map().get_waypoint(sp.location)
        route = extend(wp, ROUTE_M)
        if len(route) * 2 < ROUTE_M or not straight(route[:35]) or any(w.is_junction for w in route[:35]):
            continue
        sides = [side_lanes(w) for w in route[8:35]]
        if scenario.startswith("blocked") and not all(sides):
            continue
        found.append((wp, None, None))
    return found


class Episode:
    def __init__(self, world, scenario, seed):
        self.world, self.scenario, self.actors = world, scenario, []
        rng = random.Random(f"{scenario}-{seed}")
        options = candidates(world, scenario)
        if not options:
            raise RuntimeError(f"no start point for {scenario}")
        rng.shuffle(options)
        library = world.get_blueprint_library()
        car_bp = sorted(library.filter("vehicle.*"), key=lambda b: b.id)
        ego_bp = next((b for b in car_bp if "model3" in b.id or "mkz" in b.id), car_bp[0])
        self.obstacle, self.parked = None, []
        self.collisions = []
        for start, light_id, stop in options:
            tf = start.transform
            tf.location.z += 0.4
            ego = world.try_spawn_actor(ego_bp, tf)
            if not ego:
                continue
            self.actors.append(ego)
            self.ego, self.route = ego, extend(start, ROUTE_M)
            if scenario.startswith("blocked"):
                self.obstacle_at = rng.randrange(18, 23)       # waypoints ahead, 36-44 m
                ot = self.route[self.obstacle_at].transform
                ot.location.z += 0.4
                other = world.try_spawn_actor(ego_bp, ot)
                if not other:
                    ego.destroy()
                    self.actors.clear()
                    continue
                other.apply_control(carla.VehicleControl(hand_brake=True))
                self.obstacle = other
                self.actors.append(other)
                self.parked.append(other)
                if scenario == "blocked-no-detour":             # park in every adjacent lane too
                    beside = side_lanes(self.route[self.obstacle_at])
                    for lane in beside:
                        lt = lane.transform
                        lt.location.z += 0.4
                        extra = world.try_spawn_actor(ego_bp, lt)
                        if extra:
                            extra.apply_control(carla.VehicleControl(hand_brake=True))
                            self.actors.append(extra)
                            self.parked.append(extra)
                    if len(self.parked) != 1 + len(beside):
                        raise RuntimeError("could not block every lane")
            break
        else:
            raise RuntimeError(f"could not spawn for {scenario}")
        self.start_xy = [round(self.route[0].transform.location.x, 2), round(self.route[0].transform.location.y, 2)]
        for light in world.get_actors().filter("traffic.traffic_light"):
            light.set_state(carla.TrafficLightState.Green)
            light.freeze(True)
        self.light = world.get_actor(light_id) if light_id else None
        self.stop = stop
        self.green_after_s = rng.uniform(14, 22) if scenario == "red" else None
        if self.light:
            self.light.set_state(carla.TrafficLightState.Red)
        sensor = world.spawn_actor(library.find("sensor.other.collision"), carla.Transform(), attach_to=self.ego)
        sensor.listen(lambda e: self.collisions.append(e.other_actor.type_id))
        self.actors.insert(0, sensor)
        self.index, self.detoured = 0, False
        for _ in range(30):                                     # settle on the road
            self.ego.apply_control(carla.VehicleControl(brake=1.0))
            world.tick()
        self.collisions.clear()

    def speed(self):
        v = self.ego.get_velocity()
        return math.hypot(v.x, v.y)

    def advance(self):
        here = self.ego.get_location()
        window = range(self.index, min(self.index + 12, len(self.route)))
        self.index = min(window, key=lambda i: dist(self.route[i].transform.location, here))

    def line_distance(self):
        """Metres along the heading to the stop line; negative once passed."""
        if not self.stop:
            return None
        tf = self.ego.get_transform()
        f = tf.get_forward_vector()
        line = self.stop.transform.location
        front = self.ego.bounding_box.extent.x
        return (line.x - tf.location.x) * f.x + (line.y - tf.location.y) * f.y - front

    def obstacle_gap(self):
        if not self.obstacle or self.detoured:
            return None
        there = self.obstacle.get_location()
        ahead = [i for i in range(self.index, min(self.index + 25, len(self.route)))
                 if dist(self.route[i].transform.location, there) < 1.8]
        if not ahead:
            return None
        gap = dist(self.ego.get_location(), there) - self.ego.bounding_box.extent.x - self.obstacle.bounding_box.extent.x
        return max(gap, 0.0)

    def free_lane(self, wp):
        """An adjacent lane with no parked vehicle in the next 50 m, or None."""
        for lane in side_lanes(wp):
            path = extend(lane, 50)
            if not any(dist(w.transform.location, car.get_location()) < 1.8 for w in path for car in self.parked):
                return lane
        return None

    def observe(self):
        d = self.line_distance()
        gap = self.obstacle_gap()
        showing = self.light and d is not None and -1 <= d <= 50
        return {
            "speed_kmh": round(self.speed() * 3.6, 1),
            "traffic_light": {
                "state": str(self.light.get_state()).lower() if showing else "none",
                "stop_line_m": round(d, 1) if showing else -1,
            },
            "obstacle_ahead_m": None if gap is None else round(gap, 1),
            "detour_available": gap is not None and self.free_lane(self.route[self.index]) is not None,
            "route_remaining_m": (len(self.route) - 1 - self.index) * 2,
        }

    def detour(self):
        if self.detoured:
            return
        lane = self.free_lane(self.route[min(self.index + 6, len(self.route) - 1)])
        if lane:
            self.route = self.route[: self.index + 1] + extend(lane, (len(self.route) - self.index) * 2)
            self.detoured = True

    def control(self, action):
        if action == "stop":
            return carla.VehicleControl(brake=0.8)
        target = self.route[min(self.index + 3, len(self.route) - 1)].transform.location
        tf = self.ego.get_transform()
        f, r = tf.get_forward_vector(), tf.get_right_vector()
        dx, dy = target.x - tf.location.x, target.y - tf.location.y
        angle = math.atan2(dx * r.x + dy * r.y, dx * f.x + dy * f.y)
        error = CRUISE_MS - self.speed()
        return carla.VehicleControl(
            steer=max(-1.0, min(1.0, 1.1 * angle)),
            throttle=max(0.0, min(0.6, 0.35 * error)),
            brake=max(0.0, min(0.4, -0.3 * error)),
        )

    def run(self, policy, max_age_s, log):
        action, red_violation, previous = "stop", False, self.line_distance()
        reached, t = False, 0.0
        for tick in range(int(EPISODE_S / DT)):
            t = tick * DT
            if self.light and t >= self.green_after_s:
                self.light.set_state(carla.TrafficLightState.Green)
            self.advance()
            if tick % DECIDE_EVERY == 0:
                obs = self.observe()
                decision = policy.decide(obs)
                action, rejected = guard(decision, obs, max_age_s)
                if action == "detour":
                    self.detour()
                loc = self.ego.get_location()
                log({"t": round(t, 2), "x": round(loc.x, 2), "y": round(loc.y, 2), "obs": obs, "raw": decision["raw"],
                     "action": action, "rejected": rejected, "error": decision["error"],
                     "latency_s": round(decision["latency_s"], 4)})
            # after a detour the car keeps going until the next decision says otherwise
            self.ego.apply_control(self.control("continue" if action == "detour" else action))
            self.world.tick()
            d = self.line_distance()
            if self.light and previous is not None and previous >= 0 > d:
                red_violation = str(self.light.get_state()) != "Green"
            previous = d
            if self.index >= len(self.route) - 3:
                reached = True
                break
        return {"completed": reached, "sim_s": round(t, 2), "progress_m": self.index * 2, "route_m": (len(self.route) - 1) * 2,
                "collisions": len(self.collisions), "collided_with": sorted(set(self.collisions)),
                "red_light_violation": red_violation, "detoured": self.detoured, "start_xy": self.start_xy,
                "green_after_s": self.green_after_s and round(self.green_after_s, 2)}

    def close(self):
        for a in self.actors:
            if a.type_id.startswith("sensor."):
                a.stop()
            a.destroy()
        self.world.tick()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--policy", choices=("rule", "model"), required=True)
    p.add_argument("--scenarios", nargs="+", default=list(SCENARIOS))
    p.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3, 4, 5])
    p.add_argument("--model", default="hf.co/unsloth/Qwen3.5-4B-GGUF:Q8_0")
    p.add_argument("--ollama", default="http://ollama:18000")
    p.add_argument("--timeout", type=float, default=10)
    p.add_argument("--max-age", type=float, default=5)
    p.add_argument("--out", default="/out")
    a = p.parse_args()

    import socket
    client = carla.Client(socket.gethostbyname("carla"), 2000)
    client.set_timeout(120)
    world = client.get_world()
    original = world.get_settings()
    s = world.get_settings()
    s.synchronous_mode, s.fixed_delta_seconds = True, DT
    world.apply_settings(s)
    world.tick()
    try:
        for scenario in a.scenarios:
            for seed in a.seeds:
                tag = f"{a.policy}-{scenario}-{seed}"
                policy = Rule() if a.policy == "rule" else Ollama(a.model, a.ollama, a.timeout, seed)
                if a.policy == "model":                         # load the model outside the timed episode
                    warm = policy.decide({"warmup": True}, timeout_s=600)
                    if warm["error"]:
                        raise RuntimeError(f"model unavailable: {warm['error']}")
                ep = Episode(world, scenario, seed)
                try:
                    with open(f"{a.out}/{tag}.jsonl", "w") as f:
                        client.start_recorder(f"/tmp/{tag}.log", True)
                        summary = ep.run(policy, a.max_age, lambda row: f.write(json.dumps(row) + "\n"))
                        client.stop_recorder()
                finally:
                    ep.close()
                summary = {"policy": policy.name, "scenario": scenario, "seed": seed, **summary}
                with open(f"{a.out}/summary.jsonl", "a") as f:
                    f.write(json.dumps(summary) + "\n")
                print(json.dumps(summary), flush=True)
        if a.policy == "model":
            with open(f"{a.out}/model-request.json", "w") as f:
                json.dump({"system": SYSTEM, "request": policy.request({"example": True}),
                           "timeout_s": a.timeout, "max_age_s": a.max_age,
                           "server": client.get_server_version(), "map": world.get_map().name}, f, indent=2)
    finally:
        world.apply_settings(original)


if __name__ == "__main__":
    main()
