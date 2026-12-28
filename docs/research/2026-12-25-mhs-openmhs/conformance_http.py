"""Run the OpenMHS conformance suite over HTTP on this machine's loopback address. Usage: conformance_http.py DEVICE OUT.json"""
import json, sys, warnings
warnings.simplefilter("ignore")
from mhs import connect
from mhs.conformance import run_suite, save_report
from mhs.reference import build_endpoint, build_server
h = build_server(build_endpoint(sys.argv[1]), log_ready=False).start_http("127.0.0.1", 0)
try:
    save_report(run_suite(connect(h.url), profile="MHS-Sim", level="CL4"), sys.argv[2])
finally:
    h.shutdown()
