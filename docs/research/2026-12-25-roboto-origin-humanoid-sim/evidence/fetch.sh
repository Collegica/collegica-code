#!/bin/sh
# Fetch the exact upstream revisions into ./up. Nothing upstream is executed.
set -eu
mkdir -p up && cd up
get() { # repo sha
  [ -d "$1" ] || git init -q "$1"
  git -C "$1" -c core.hooksPath=/dev/null fetch -q --depth 1 "https://github.com/Roboparty/$1" "$2"
  git -C "$1" -c core.hooksPath=/dev/null checkout -q "$2"
  echo "$1 $(git -C "$1" rev-parse HEAD)"
}
get rpo_description     9634c8b357255fac0e9f9ba5f0486ccb04cc7019
get roboparty_inference 49c7872c9dbb61de4b54799569d3e91d5022f4a4
get roboparty_train     6ae2b90c78aa2b30f4c99f2322a2f38f2a656612
get robolab             594049c69eba77c4193a4d8984285ec89460ba8a
