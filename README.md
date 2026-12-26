# Board Game Robot Arm

A self-designed 6-axis robot arm with a parallel gripper that plays board games against a human, using a camera on the arm to see the board and its own inverse kinematics to move the pieces. Chess first, other games as plug-in modules.

> 🚧 Work in progress (Winter 2026/27). Current phase: **Phase 1 – Arm** (CAD V4 without belts done; software 0.2 for V4 runs in simulation only, it has not moved the real arm yet)

<!-- TODO: add a GIF of the arm making a move: media/demo.gif -->

## What it does

- [ ] Moves chess pieces to any square using analytically derived inverse kinematics
- [ ] Detects the human's move with a camera on the arm (chessboard calibration, best matching legal move)
- [ ] Plays complete games against Stockfish, including captures, castling and promotion
- [ ] Waits until no hand is above the board before moving (MediaPipe Hands)
- [ ] Checks every placement with the camera and corrects it
- [ ] Runs a second game on the same platform without changing arm or vision code

## Results

| Metric | Target | Measured |
| --- | --- | --- |
| Placement accuracy | ±3 mm | – |
| Move detection rate | > 98 % (200 moves) | – |
| Grasp success rate | – | – |
| Time per robot move | – | – |

## System architecture

<!-- TODO: architecture diagram (media/architecture.png) -->

Game modules (chess, ...) only see the board state and return a move as a list of actions. Vision, motion planning and servo control are game-agnostic.

## Hardware

- 6× Feetech STS3215 (12 V): base (1:1), shoulder (2 servos), elbow, forearm roll (1:1), wrist pitch (1:1)
- 2× Feetech STS3032 (5 V): wrist roll, gripper (rack and pinion, TPU Fin-Ray fingers)
- Printed spur gears, module 1.5, no belts: shoulder 3:1 (two 18-tooth pinions on one 54-tooth gear), elbow 2:1 (18-tooth pinion rolling on a fixed 36-tooth gear)
- Hollow printed journals with the cables inside, running in thin-section bearings: 5× 6806 (2 base, shoulder, elbow, forearm roll) and 3× 6804 (shoulder, elbow, wrist roll)
- 3D-printed parts (PETG + TPU 95A), designed parametrically in Python/CadQuery – sources, STEP, STL and Fusion files in [`cad/`](cad/)
- USB camera innomaker U20CAM-1080P on the hand; the empty chessboard itself is the calibration target
- Guides (German, interactive 3D pages, open them through a local web server such as `python3 -m http.server`): assembly in 33 steps [`docs/3d-anleitung`](docs/3d-anleitung), software guide: [`docs/software-anleitung`](docs/software-anleitung), electronics guide: [`docs/elektronik-anleitung`](docs/elektronik-anleitung)
- Older print and assembly notes from V3 (German): [`docs/Druck-und-Montageanleitung.md`](docs/Druck-und-Montageanleitung.md), servo setup: [`tools/servo_einrichten.py`](tools/servo_einrichten.py), design history: [`docs/Entwicklungsverlauf.md`](docs/Entwicklungsverlauf.md)

## Repository structure

```
cad/        CAD V4: python/ (CadQuery sources), step/, stl/, fusion/ (assembly pose), archiv/ (older versions)
docs/       interactive guides (assembly, electronics, software), older print notes, design history, shopping list
src/brettbot/arm/     servo bus (8 servos), inverse kinematics, monitored motion, calibration, pick and place
src/brettbot/vision/  camera calibration, top view, move detection
src/brettbot/games/   game modules (chess)
src/brettbot/sim.py   simulated robot: same servo packets, rendered camera images, deliberate errors, gear backlash at the shoulder
tests/      unit tests (kinematics against CAD values, servo range 0..4095, gear directions, whole games in simulation)
media/      images and GIFs for this README
```

## Getting started

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .            # optional: brew install stockfish
brettbot demo               # full setup and a few moves on the simulated robot
brettbot spielen --sim --selbst
pip install -e ".[test]" && pytest
```

On the real arm: `brettbot pruefen`, `richtungen`, `nullstellen`, `schulter`, `brett`, `eichen`, `spielen`. See the software guide.

### Software 0.2 for the V4 arm

- Eight servos. IDs along the cable: 1 base, 3 and 2 shoulder, 4 elbow, 5 forearm roll, 6 wrist pitch, 7 wrist roll, 8 gripper.
- The shoulder (3:1, two pinions on one gear) and the elbow (2:1) use almost a full servo turn. Their centre 2048 sits at 60° and -84°, so no target ever crosses 0/4095.
- Both shoulder servos always get torque and targets in one packet. `brettbot schulter` balances their load.
- Before power is switched on, the program asks whether the upper arm really points up. One turn of the shoulder servos is only 120° at the joint, so a wrong pose could look valid.
- Torque is limited to 40 % by default (highest static load is about 21 %).
- Grip and travel heights follow from the piece heights in the settings: grip 18 mm below the top, carried pieces pass 12 mm above the tallest one. Whether the fingers hold real pieces that high up still has to be tested.
- The gripper always comes down from above, so the gears settle on the same flank every time.
- Settings and calibration of the belt-driven arm are set aside automatically, because heights and servo IDs have changed.
- `tools/servo_einrichten.py grenzen` stores the joint limits in the servos (asks first).

### Simulation results (not hardware measurements)

| Test | Result |
| --- | --- |
| Gripper position error over 12 randomised setups (±2.5° zeroing error, ±10 mm board offset, gear backlash) | max. 2.7 mm |
| Move detection, 240 random moves with changing light | 240 correct, asked back 3 times |
| Two complete games, 133 half-moves | final position correct, no piece touched by fingers or camera |

## Roadmap

1. **Arm** – design, build, inverse kinematics, pick & place by board coordinates
2. **Play** – camera calibration, move detection, Stockfish, first complete game
3. **Robustness** – ROS 2 nodes, hand detection, placement correction, measurements
4. **Extension** – second game, video, documentation

## License

MIT – see [LICENSE](LICENSE)
