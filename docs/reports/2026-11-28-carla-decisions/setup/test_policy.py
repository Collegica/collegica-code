"""python3 -m unittest test_policy  (no simulator or model needed)."""
import unittest

from policy import guard, rule_policy


def obs(state="green", line=-1.0, gap=None, detour=False):
    return {"traffic_light": {"state": state, "stop_line_m": line}, "obstacle_ahead_m": gap, "detour_available": detour}


def reply(raw, latency=0.1, error=None):
    return {"raw": raw, "latency_s": latency, "error": error}


class Guard(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(guard(reply('{"action": "continue"}'), obs(), 5), ("continue", None))

    def test_everything_doubtful_stops(self):
        for r, why in [
            (reply("drive faster"), "invalid"),
            (reply('{"action": "reverse"}'), "invalid"),
            (reply('{"move": "continue"}'), "invalid"),
            (reply('"continue"'), "invalid"),
            (reply('{"action": "continue"}', latency=6), "stale"),
            (reply(None, error="TimeoutError: timed out"), "timeout"),
            (reply(None, error="URLError: refused"), "request-failed"),
            (reply('{"action": "detour"}'), "detour-unavailable"),
        ]:
            self.assertEqual(guard(r, obs(), 5), ("stop", why), r)


class Baseline(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(rule_policy(obs()), "continue")
        self.assertEqual(rule_policy(obs("red", 30)), "continue")
        self.assertEqual(rule_policy(obs("red", 8)), "stop")
        self.assertEqual(rule_policy(obs(gap=20, detour=True)), "detour")
        self.assertEqual(rule_policy(obs(gap=20)), "continue")
        self.assertEqual(rule_policy(obs(gap=10)), "stop")


if __name__ == "__main__":
    unittest.main()
