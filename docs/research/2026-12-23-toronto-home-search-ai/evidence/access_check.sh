#!/bin/sh
# HTTP status of each service's entry page and machine-readable files.
# One plain request each, no login, no challenge solving, no listing search.
date '+# %Y-%m-%dT%H:%M:%S%z'
for d in chimney.ai houseme.ai tepian.ai propsmart.ca dibz.ca www.aily.ca www.summitly.ca valery.ca wahi.com housesigma.com www.realtor.ca www.houseful.ca www.zolo.ca www.zoocasa.com liv.rent rentals.ca www.zumper.com www.padmapper.com; do
  for p in "" llms.txt .well-known/mcp.json; do
    curl -s -L -m 25 -o /dev/null -A CollegicaResearch/1.0 -w "$d/$p %{http_code} %{url_effective}\n" "https://$d/$p"
  done
  sleep 1
done
