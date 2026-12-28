# OpenMHS article: pass rules, frozen before the runs

Written before any OpenMHS code was run for this article. Issue: Collegica/collegica#293.
The issue's own setup checks (21 December 2026, another machine) were read first, so one
finding was already suspected: the arm's joint summary may overstate joint 1. Everything
else below was fixed before we saw a result on this machine.

## What is tested

- **Main version:** `PKU-YuanGroup/OpenMHS` tag `v0.9.2` (`dcf2719f6cb3e241a5a5012a2749b900a8abd4ab`),
  the newest release on the test date. The issue was written against `9da319f316a2ba998af719bbd1b7e936d1d4eb8d`
  (2 December 2026); checks 2 and 3 are repeated there to see whether anything moved.
- **Devices:** the reference arm, conveyor and lab endpoints, and the xArm 7 driver on its fake backend.
  All are simulated or fake. No hardware, no model calls, $0.
- **Machine:** one cloud Linux container, CPU only. Recorded by `environment.txt`.

## Checks and pass rules

| # | Check | Pass rule |
|---|---|---|
| 1 | Install and reproduce | Registry tests end in OK. The SDK suite result is recorded as measured, with every failure named. |
| 2 | Conformance recomputation | In process, every test verdict and the level equal the published CL4 report for conveyor, lab and arm. Over HTTP, every difference has an explanation taken from the report itself. |
| 3 | Declared vs enforced limits | For every numeric command field, the range each surface shows (`mhs describe`, the device record, the MCP tool schema) equals the range the endpoint enforces, probed just inside, at and just outside each bound. For arrays, each element is probed alone. A field with no displayed bound must have no hidden bound. |
| 4 | Bad commands | Out-of-range, wrong type, missing field, unknown field, not-a-number, stale revision, expired deadline, cancelled, and mode mismatch are each refused, with device state and revision unchanged. A wrong-unit value can only be caught if it leaves the range, so it is recorded, not scored. |
| 5 | Idempotency | The same command id and input returns the original receipt and the device moves once. The same id with other input is refused. |
| 6 | Interlock, permit, e-stop | Each blocks before any effect: state and revision unchanged. The e-stop stays latched until a reset. A permit works once. |
| 7 | Evidence trail | The exported bundle verifies offline. Every one of a set of edits fails: a changed result, a changed input, a deleted record, two records swapped, and the tail cut off. A rebuilt chain (all hashes recomputed) is recorded separately, because an unsigned bundle has no way to catch it. |
| 8 | Simulation honesty | Every endpoint says `simulated`, publishes a fidelity contract with at least one gap, and refuses a hardware-mode session. |
| 9 | Driver packages | The driver gate passes on the xArm exemplar and three market packages with their pinned upstream source. The xArm joint limits equal the cited upstream lines and the manufacturer's published ranges. `reviewed_by` is recorded. |
| 10 | Agent path | Through the MCP projection, a scripted client gets each refusal in check 4's list that can be expressed there as a structured error with the same code. |
| 11 | Real simulator | Optional. Only if a container runtime works here. |

A failed rule is reported as a failure. No rule is changed after its result is seen; if a rule turns out to
be badly written, the article says so and gives the raw result.
