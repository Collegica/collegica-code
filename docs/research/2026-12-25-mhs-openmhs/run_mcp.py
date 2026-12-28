"""Check 10: put OpenMHS's MCP server in front of the simulated arm and conveyor and send bad commands as an AI host would.

Usage: PYTHONPATH=<OpenMHS>/MHS/sdk/src python3 run_mcp.py <output dir>
A scripted client over stdin and stdout. No model, no network.
"""
import json, subprocess, sys
from pathlib import Path
OUT = Path(sys.argv[1]).resolve(); OUT.mkdir(parents=True, exist_ok=True)
out = {}
for name, tool_end, cases in (
    ("arm", "motion_joint_positio", {"ordinary move": {"joint_positions_deg": [10, 20]}, "too high": {"joint_positions_deg": [200, 0]}, "inside the shown range, joint 1 at 135": {"joint_positions_deg": [135, 0]},
        "text for a number": {"joint_positions_deg": ["10", 20]}, "missing field": {}, "one joint only": {"joint_positions_deg": [10]}, "unknown extra field": {"joint_positions_deg": [10, 20], "speed_limit": 5},
        "stale revision": {"joint_positions_deg": [10, 20], "expected_revision": 99}, "deadline of 0 ms": {"joint_positions_deg": [10, 20], "deadline_ms": 0}}),
    ("conveyor", "reference_start", {"ordinary start": {"speed_mm_s": 50}, "too high": {"speed_mm_s": 250}, "text for a number": {"speed_mm_s": "50"}, "missing field": {}, "misspelled field": {"speed": 10}}),
):
    p = subprocess.Popen([sys.executable, "-W", "ignore", "-m", "mhs.mcp", "--reference", name], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    n = [0]
    def rpc(method, params):
        n[0] += 1; p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": n[0], "method": method, "params": params}) + "\n"); p.stdin.flush()
        while True:
            m = json.loads(p.stdout.readline())
            if m.get("id") == n[0]: return m
    rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "collegica-check", "version": "1"}})
    p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"); p.stdin.flush()
    tools = rpc("tools/list", {})["result"]["tools"]
    tool = next(t for t in tools if tool_end in t["name"])
    res = {"tools": [t["name"] for t in tools], "tool": tool["name"], "description": tool["description"], "input_descriptions": {k: v.get("description") for k, v in tool["inputSchema"]["properties"].items()},
           "input_schema": {k: tool["inputSchema"].get(k) for k in ("required", "additionalProperties")}, "calls": []}
    pose = next((t for t in tools if "motion_cartesian_pos" in t["name"]), None)
    if pose: res["pose_tool_description"] = pose["description"]
    if name == "conveyor": res["all_descriptions"] = {t["name"]: t["description"] for t in tools if "conveyor" in t["name"]}
    for case, args in cases.items():
        r = rpc("tools/call", {"name": tool["name"], "arguments": args}); body = r.get("result") or {}
        sc = body.get("structuredContent") or {}; rec = sc.get("receipt") or {}
        err = sc.get("mhs_error") or rec.get("error") or r.get("error") or {}
        res["calls"].append({"case": case, "arguments": args, "isError": body.get("isError"), "receipt_status": rec.get("status"), "code": err.get("mhs_code") or err.get("code"), "text": (body.get("content") or [{}])[0].get("text", "")[:160] if not rec else None, "output": rec.get("output")})
        print(name, json.dumps(res["calls"][-1]), flush=True)
    res["reset_or_permit_tool_offered"] = [t for t in res["tools"] if t in ("mhs__reset", "mhs__permit")]
    print(name, "tools", res["tools"], "\n ", tool["description"], "\n ", res["input_descriptions"], res["input_schema"], "\n ", res.get("pose_tool_description"))
    p.stdin.close(); p.wait(10); out[name] = res
(OUT / "mcp.json").write_text(json.dumps(out, indent=1) + "\n")
