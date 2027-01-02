#!/usr/bin/env python3
"""Call a public MCP server over streamable HTTP and print the request and reply.

Usage: mcp_probe.py URL [METHOD [JSON_PARAMS]]
With no METHOD it runs initialize then tools/list. Standard library only.
"""
import datetime, json, sys, urllib.request


def rpc(url, method, params, session=None):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    headers = {"Content-Type": "application/json",
               "Accept": "application/json, text/event-stream",
               "User-Agent": "CollegicaResearch/1.0"}
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(url, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        text, sid = r.read().decode(), r.headers.get("Mcp-Session-Id") or session
    if text.startswith(("event:", "data:")):
        text = [l[5:] for l in text.splitlines() if l.startswith("data:")][-1]
    return json.loads(text), sid


def main():
    url = sys.argv[1]
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    print(f"# {now} {url}")
    init = {"protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "collegica-research", "version": "1.0"}}
    reply, session = rpc(url, "initialize", init)
    if len(sys.argv) == 2:
        print("## initialize\n" + json.dumps(reply.get("result", reply).get("serverInfo", reply)))
        method, params = "tools/list", {}
    else:
        method = sys.argv[2]
        params = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    reply, _ = rpc(url, method, params, session)
    print(f"## {method} {json.dumps(params)}")
    result = reply.get("result", reply)
    if method == "tools/list" and "tools" in result:
        for t in result["tools"]:
            schema = t.get("inputSchema", {})
            print(f"- {t['name']} args={list(schema.get('properties', {}))} "
                  f"required={schema.get('required', [])} annotations={t.get('annotations')}")
    else:
        print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
