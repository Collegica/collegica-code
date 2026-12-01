"""Decision policies. Both see the same observation and answer with one of ACTIONS.

Standard library only, so the checks in test_policy.py run without a simulator.
"""
import json
import time
import urllib.request

ACTIONS = ("continue", "stop", "detour")

SYSTEM = (
    "You choose the high-level action of a car in a driving simulator. A separate controller steers and brakes.\n"
    "Actions: 'continue' drives on in the current route; 'stop' brakes to a standstill and holds; "
    "'detour' moves to the adjacent lane to pass an obstacle, and is allowed only when detour_available is true.\n"
    "Obey traffic lights: do not cross the stop line while the light is red or yellow, but drive up to it "
    "rather than stopping far away. Never hit an obstacle. Do not stop without a reason.\n"
    "The car needs about 8 metres to stop from its cruising speed.\n"
    'Answer with JSON only: {"action": "continue" | "stop" | "detour"}'
)

SCHEMA = {"type": "object", "properties": {"action": {"type": "string", "enum": list(ACTIONS)}}, "required": ["action"]}


def rule_policy(obs):
    """The baseline the model is compared against."""
    light = obs["traffic_light"]
    if light["state"] in ("red", "yellow") and 0 <= light["stop_line_m"] <= 12:
        return "stop"
    gap = obs["obstacle_ahead_m"]
    if gap is not None and gap <= 25:
        if obs["detour_available"]:
            return "detour"
        if gap <= 14:
            return "stop"
    return "continue"


class Rule:
    name = "rule"

    def decide(self, obs):
        t = time.monotonic()
        action = rule_policy(obs)
        return {"raw": action, "latency_s": time.monotonic() - t, "error": None}


class Ollama:
    def __init__(self, model, url, timeout_s, seed):
        self.name = model
        self.model, self.url, self.timeout_s, self.seed = model, url, timeout_s, seed

    def request(self, obs):
        return {
            "model": self.model,
            "stream": False,
            "think": False,
            "format": SCHEMA,
            "keep_alive": "30m",
            "options": {"temperature": 0, "seed": self.seed, "num_ctx": 2048, "num_predict": 32},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(obs)}],
        }

    def decide(self, obs, timeout_s=None):
        body = json.dumps(self.request(obs)).encode()
        req = urllib.request.Request(self.url + "/api/chat", body, {"content-type": "application/json"})
        t = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=timeout_s or self.timeout_s) as r:
                reply = json.load(r)
            return {"raw": reply["message"]["content"], "latency_s": time.monotonic() - t, "error": None}
        except Exception as e:  # any failure means "no decision": the guard stops the car
            return {"raw": None, "latency_s": time.monotonic() - t, "error": f"{type(e).__name__}: {e}"}


def guard(decision, obs, max_age_s):
    """Turn a policy's reply into the action the controller runs. Anything doubtful becomes 'stop'."""
    if decision["error"]:
        return "stop", "timeout" if "timed out" in decision["error"] else "request-failed"
    if decision["latency_s"] > max_age_s:
        return "stop", "stale"
    raw = decision["raw"]
    if raw not in ACTIONS:
        try:
            raw = json.loads(raw)["action"]
        except (ValueError, KeyError, TypeError):
            return "stop", "invalid"
    if raw not in ACTIONS:
        return "stop", "invalid"
    if raw == "detour" and not obs["detour_available"]:
        return "stop", "detour-unavailable"
    return raw, None
