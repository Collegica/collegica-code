# A small language model making driving decisions in CARLA 1.0

28 November 2026 (Linear COL-9). Follow-up to
[`2026-11-18-carla-1-0`](../2026-11-18-carla-1-0/README.md). Article:
`website/robotics/llm-driving-decisions/`.

## Result in one paragraph

40 runs (2 policies, 4 scenarios, 5 seeds). No collisions, no red-light
violations and no rejected replies for either policy. The rule baseline reached
the end in 15 of 15 runs where that was possible; Qwen3.5-4B (Unsloth GGUF
Q8_0, Ollama 0.40.18) in 10 of 15, failing all five blocked-lane runs without
ever choosing `detour`. In the red-light runs it never left its start (about 40
to 44 m of road before the line) until green. Median reply 2.38 s (95th percentile 3.20 s, slowest 3.68 s) with the
world paused. Simulator only; no claim about real-world driving.

## Files

| Path | What it is |
|---|---|
| `setup/policy.py` | The rule baseline, the model request, the guard |
| `setup/test_policy.py` | Checks for the guard and the rules; no simulator needed |
| `setup/test_repro_mocks.py` | Mock-only launcher and cleanup checks; run with network access denied |
| `setup/drive.py` | Scenarios, observation, controller, logging |
| `setup/run.sh` | Starts CARLA, Ollama's private network and the client, then restores |
| `setup/ready.py`, `setup/nvidia_icd.json` | Server readiness check; Vulkan driver file |
| `setup/analyze.py`, `setup/figure.py` | Tables and the article's figure, from `results/` |
| `setup/replay.sh`, `setup/shots.py` | Stills from CARLA recordings |
| `results/<policy>-<scenario>-<seed>.jsonl` | Every decision: observation, raw reply, action, latency |
| `results/summary.jsonl` | One line per run |
| `results/model-request.json` | The exact model request (its `seed` is the last run's) |
| `results/run.log`, `results/shots.log` | Console output of the main run and of the stills |

CARLA's recorder files (about 1 MB each) are not in git.

## To reproduce

1. Put the CARLA 1.0 Python 3.10 wheel from the `carlasim/carla:1.0` image in
   `setup/`.
2. Have an Ollama container running with
   `hf.co/unsloth/Qwen3.5-4B-GGUF:Q8_0` pulled. `drive.py` defaults to the test
   server's port 18000; use `--ollama` to supply the URL if your server differs.
3. `OLLAMA=<container> PAUSE_REGEX='^(app1|app2)-' bash run.sh main --policy rule -- --policy model`.
   `PAUSE_REGEX` is optional: containers to stop for the duration. The script
   refuses to start with more than 1,000 MiB of graphics memory in use or less
   than 8.5 GiB of free memory.
4. `python3 analyze.py out/main` (from `setup/`, where `run.sh` writes `out/`)
5. Stills, after a run named `main`: `PAUSE_REGEX=... bash replay.sh`. The
   default output is `out/shots/`. For another replay, use an unused label
   such as `bash replay.sh shots-second`; existing outputs are not overwritten.

The run used image and model tags, not immutable digests; the logs record the
configurations that ran, not a guarantee that the same tags resolve to the
same artifacts now. The wheel was placed in `setup/` before launch; the logs
here do not establish a precise extraction command for another environment.

The published `run.sh` and `replay.sh` differ from what ran: the folder, the
Ollama container name and the list of paused containers are variables instead
of values specific to our server (and nothing is stopped if the list is empty).
The lines naming the restarted containers are removed from both logs.
The distributed launcher checks available memory from the shell that owns the batch,
with a five-second polling interval. Three consecutive low readings abort the batch
and trigger cleanup. A completed batch can take up to one polling interval to be
noticed. This shutdown path was tested with dummy processes under socket denial.
The historical 40 runs used the earlier launcher; no new simulator replay was run.

Machine: i7-12700KF, 31 GB, RTX 3070 8 GB, driver 580.173.02, TrueNAS 25.10.8.
CARLA: quality level Low, off-screen, 10 GB memory limit, 14 CPUs, synchronous,
0.05 s steps. Ollama ran the model about 60% on CPU and 40% on the GPU.

## What happened on the way

- **Server readiness.** Earlier attempts did not reach a ready server with no
  network, or from a client that connected by host name. An internal Docker
  network, a client connecting to the resolved address and 14 CPUs worked
  (ready in about 12 s). Which change mattered was not isolated.
- **Seed 0 debugging runs** exposed a wrong Ollama port and a scenario with no
  valid start point; "every lane blocked" was redesigned to park cars in all
  adjacent lanes. They are not in the results. The prompt did not change.
- **Stills.** The first replay attempt called `load_world`, which timed out
  (the 18 November report saw it crash the server). In the second, only the
  two red-light stills matched the logged positions (0.00 and 0.01 m). The
  other five were 6.7 to 20.8 m off and were discarded; the likely cause is
  that the replay slow-motion factor carried over to the next replay. The
  model's car never moved in its red-light run, so its match does not confirm
  the still's timestamp; only `rule-red-1` is verified in time.
  `shots.py` now resets it and skips any still more than 0.5 m off. **That fix
  has not been run.** `shots.log` is the second attempt.

## Limits

- **Stopping distance in the prompt was wrong.** It says about 8 m; the logged
  stops took 2.3 to 2.7 m. In the ten runs with a parked car the model's last
  `continue` was at 8.9 to 13.6 m and its first `stop` at 3.9 to 8.4 m.
- **Stop-line distance reads short on bends.** `line_distance` projects onto
  the car's heading. Red seeds 2 and 3 showed 38.3 and 31.5 m at the start;
  distance driven plus the final reading gives about 44 and 40 m. Both policies
  received the same readings.
- The model never moved while a light was red, so its approach to a light is
  untested.
- Collision and red-light counters never fired; no run checked that they can.
- Latent bugs not triggered here: `detour_available` checks the current
  waypoint but `detour()` checks six ahead, and could silently do nothing; after
  a detour the obstacle is no longer reported.

- Some seeds share a start point: blocked-lane runs have 3 distinct starts, and
  the model's seeds 2 to 4 there are identical drives.
- The rule thresholds were written by the same author as the scenarios.
- The model is given true positions, light state and lane availability.
- Other traffic lights are frozen green; no moving traffic or pedestrians.
- Lane departures and braking harshness are not measured.
- A lane change from close behind the parked car was never attempted, so it is
  unknown whether a late `detour` would have succeeded.
- Not done: CARLA-Air, a live (non-paused) loop, other models or prompts.
