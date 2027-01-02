#!/bin/sh
# Read-only calculator and guide calls only. No listing search, no forms.
cd "$(dirname "$0")"
S=https://www.summitly.ca/api/mcp
D=https://mcp.dibz.ca/claude
call() { python3 mcp_probe.py "$1" tools/call "$2"; echo; sleep 3; }
for p in 650000 900000; do
  call $S "{\"name\":\"calculate_land_transfer_tax\",\"arguments\":{\"price\":$p,\"toronto\":true,\"firstTimeBuyer\":true}}"
  dp=$((25000 + (p - 500000) / 10))
  call $S "{\"name\":\"calculate_closing_costs\",\"arguments\":{\"price\":$p,\"downPayment\":$dp,\"toronto\":true,\"firstTimeBuyer\":true}}"
  call $D "{\"name\":\"calculate_costs\",\"arguments\":{\"price\":$p,\"city\":\"Toronto\",\"toronto\":true,\"firstTime\":true,\"downPayment\":$dp,\"kind\":\"condo\"}}"
done
call $S '{"name":"search_guides","arguments":{"query":"Ontario rent deposit and damage deposit","limit":3}}'
call $D '{"name":"find_guides","arguments":{"topic":"rent deposit and damage deposit"}}'
