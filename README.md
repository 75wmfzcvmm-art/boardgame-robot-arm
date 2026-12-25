# Board Game Robot Arm

A self-designed 6-axis robot arm with a parallel gripper that plays board games against a human, using a camera on the arm to see the board and its own inverse kinematics to move the pieces. Chess first, other games as plug-in modules.

> 🚧 Work in progress (Winter 2026/27). Current phase: **Phase 1 – Arm** (CAD V3.9 done, printing; software runs in simulation, not yet on the real arm)

<!-- TODO: replace with a GIF of the arm making a move -->
![Demo](media/demo.gif)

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

- 6× Feetech STS3215 (12 V): base, shoulder (2, belt 1:3), elbow (2, belts 1:1.5), forearm roll
- 3× Feetech STS3032 (5 V): wrist pitch, wrist roll, gripper (rack and pinion, TPU Fin-Ray fingers)
- Shafts 8 mm in 608 bearings at shoulder, elbow and wrist; thin-section bearings 6806 / 6804 for forearm and wrist roll
- 3D-printed parts (PETG + TPU 95A), designed parametrically in Python/CadQuery – sources, STEP, STL and Fusion files in [`cad/`](cad/)
- USB camera innomaker U20CAM-1080P on the hand; the empty chessboard itself is the calibration target
- Print and assembly guide (German): [`docs/Druck-und-Montageanleitung.md`](docs/Druck-und-Montageanleitung.md), software guide: [`docs/software-anleitung`](docs/software-anleitung), electronics guide: [`docs/elektronik-anleitung`](docs/elektronik-anleitung), servo setup: [`tools/servo_einrichten.py`](tools/servo_einrichten.py), design history: [`docs/Entwicklungsverlauf.md`](docs/Entwicklungsverlauf.md)

## Repository structure

```
cad/        CAD V3.6: python/ (CadQuery sources), step/, stl/, fusion/ (assembly pose), archiv/ (older versions)
docs/       design history, print and assembly guide, shopping list
src/brettbot/arm/     servo bus, inverse kinematics, monitored motion, calibration, pick and place
src/brettbot/vision/  camera calibration, top view, move detection
src/brettbot/games/   game modules (chess)
src/brettbot/sim.py   simulated robot: same servo packets, rendered camera images, deliberate errors
tests/      unit tests (e.g. forward(inverse(x)) == x)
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

On the real arm: `brettbot pruefen`, `richtungen`, `nullstellen`, `brett`, `eichen`, `spielen`. See the software guide.

### Simulation results (not hardware measurements)

| Test | Result |
| --- | --- |
| Gripper position error over 12 randomised setups (±2.5° zeroing error, ±10 mm board offset) | max. 2.7 mm |
| Move detection, 240 random moves with changing light | 240 correct |
| Two complete games, 118 half-moves | final position correct, no piece touched |

## Roadmap

1. **Arm** – design, build, inverse kinematics, pick & place by board coordinates
2. **Play** – camera calibration, move detection, Stockfish, first complete game
3. **Robustness** – ROS 2 nodes, hand detection, placement correction, measurements
4. **Extension** – second game, video, documentation

## License

MIT – see [LICENSE](LICENSE)
