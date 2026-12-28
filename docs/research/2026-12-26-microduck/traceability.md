# Where each part of the robot is published

Read on 24 to 26 December 2026. "Not found" means not in the maker's public repositories
or product pages that we read.

| Part | Published? | Where | Licence |
|---|---|---|---|
| Robot program | Yes | [microduck](https://github.com/pollen-robotics/microduck/tree/40f02ee9a4d21d5dd97a4194ff83a688341cf137) `40f02ee`, version 0.25.1 | Apache-2.0 |
| Training code, simulator | Yes | [microduck_rl](https://github.com/pollen-robotics/microduck_rl/tree/5cb94acc14fdaeca0e0e2b20e076b18761db0aaf) `5cb94ac` | Apache-2.0 |
| Body description (`.xml`) | Yes | same repository, `src/mjlab_microduck/robot/microduck` | Apache-2.0 |
| Body shapes | Meshes only: 54 STL files, 43 of them for the robot. Export settings say `"simplify_stls": true` | same folder, `assets` | CC BY-NC-SA 4.0 ([LICENSE-MODELS.md](https://github.com/pollen-robotics/microduck_rl/blob/5cb94acc14fdaeca0e0e2b20e076b18761db0aaf/LICENSE-MODELS.md)) |
| Mechanical design files | No. No STEP, DXF, drawing or native CAD file is tracked. Export settings name an online design document, which we did not open | [Questions page](https://pollen-robotics.com/microduck/faq/): "The mechanical and electronic design files are not published." | None |
| Trained brains, current | Yes, not used | [microduck-policies](https://huggingface.co/pollen-robotics/microduck-policies) (page read, files not reachable from the test computer) | Apache-2.0 |
| Trained brains, August | Yes, used | [microduck at `bb29428`](https://github.com/pollen-robotics/microduck/tree/bb29428d40ba492ce5241ec7e9e2fc980f2a039c/policies) | Apache-2.0 |
| Boards of the robot on sale (main, sensor, power) | Not found | [Hardware page](https://pollen-robotics.com/microduck/hardware/): "its mechanical and electronic design files are not published." | None |
| Robot HAT, 65.0 × 30.9 mm | Yes: KiCad, production files, parts list | [elec_RPI_Robot_HAT](https://github.com/pollen-robotics/elec_RPI_Robot_HAT/tree/74c56e26fbec7817a674986337ae7bb3b009a394) `74c56e2`. Described as a board for small robots in general | Apache-2.0 |
| Battery adapter 39.19 × 6.79 mm, servo hub 22.31 × 28.22 mm, motion-sensor bridge 27.10 × 30.20 mm | From a volunteer: KiCad and production files | [microduck-community-kit](https://github.com/jyg9/microduck-community-kit/tree/07f12f01f82a6fc0942eab052f1de048f67e98f6) `07f12f0` | CERN-OHL-P-2.0 |
| Editable copies of 30 parts | From a volunteer, rebuilt from the September meshes with AI help | [microduck-step-3d-models-ai-stl](https://github.com/tianjin66/microduck-step-3d-models-ai-stl/tree/bf96450c75e635efb993676fe90c6456fb8a00af) `bf96450` | CC BY-NC-SA 4.0 |
| Editable rebuild of the body | From volunteers: SolidWorks files and some STEP files, reconstructed from the maker's meshes | [microduck-replica-cad](https://github.com/fanhao375/microduck-replica-cad), named by the replica repository at its pin. Read from a copy dated 24 October 2026, not downloaded | CC BY-NC-SA 4.0 |
| Parts list | From volunteers: 33 printed and 23 bought items | [microduck-replica](https://github.com/fanhao375/microduck-replica/tree/f5580d52964ac5ea716a5486422b6d19205a75d1) `f5580d5` | CC BY-NC-SA 4.0 (its documents) |
| Assembly guide | From the same volunteers: 24-page PDF, 12 videos in Chinese | same repository | CC BY-NC-SA 4.0 (its documents) |
| Online rebuild | [HeyPCB](https://heypcb.ai/microduck): "This reconstruction has not yet been physically built or fully validated." | Design files behind a sign-in, which we did not use | As stated there |

The outlines of HeyPCB's three small boards match the volunteer kit to a hundredth of a
millimetre, so we think they are redrawn from it. HeyPCB doesn't name the kit on that page.

## Costs, as the volunteers give them

| Item | Figure | Source |
|---|---|---|
| Robot, from the maker | $399 before tax and shipping; €340 on the shop page | Maker |
| 15 XL330-M288-T motors | $359 (Robotis international), $412 (Robotis US, $27.49 each), €603 to €629 (Europe, with tax) | `BOM.en.md` in microduck-replica |
| "An individual build cannot reach it." | About the $399 price | Same |
| Complete list with 15 Feetech HD-1910 motors | 2,969.23 yuan, 1,800 of it for motors, 139 for printed parts | `BOM/README.md`, list dated 2 November 2026 |

The article converts at 7 yuan to the dollar, a round figure of ours: 2,969 ÷ 7 = 424.
