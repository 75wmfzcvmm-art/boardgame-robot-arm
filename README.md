# Board Game Robot Arm

A self-designed 6-axis robot arm with a parallel gripper that plays board games against a human, using a camera on the arm to see the board and its own inverse kinematics to move the pieces. Chess first, other games as plug-in modules.

> 🚧 Work in progress (Winter 2026/27). Current phase: **Phase 1 – Arm** (CAD V3.6 done, printing starts)

<!-- TODO: replace with a GIF of the arm making a move -->
![Demo](media/demo.gif)

## What it does

- [x] Plans collision-free moves to any square using analytically derived inverse kinematics (simulation: full replay of Carlsen–Nakamura, 3 Dec 2026, every pose checked)
- [ ] Moves chess pieces on the real arm
- [ ] Detects the human's move with a camera on the arm (ArUco calibration + occupancy change)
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
- USB camera Arducam B0468 on the hand, ArUco markers on the board corners
- Print and assembly guide (German): [`docs/Druck-und-Montageanleitung.md`](docs/Druck-und-Montageanleitung.md), design history: [`docs/Entwicklungsverlauf.md`](docs/Entwicklungsverlauf.md)

## Repository structure

```
cad/        CAD V3.6: python/ (CadQuery sources), step/, stl/, fusion/ (assembly pose), archiv/ (older versions)
docs/       design history, print and assembly guide, shopping list
src/arm/    servo interface, inverse kinematics, trajectories
src/vision/ calibration, board and hand detection
src/games/  game modules (chess, ...)
src/remote/ remote control server for the phone app (robot service, camera, WebSocket)
tests/      unit tests (e.g. forward(inverse(x)) == x)
games/      PGN files to replay
web/        3D replay viewer (replay.html + replay_data.json)
media/      images and GIFs for this README
```

## Getting started

```bash
pip install -e .[dev] && pytest
cd src && python -m games.chess.replay ../games/carlsen_nakamura_2026-12-03.pgn --export ../web/replay_data.json
```

Calibration and running on the real arm (German): [`docs/Software-Anleitung.md`](docs/Software-Anleitung.md)

### Remote control from phone or laptop

```bash
pip install -e .[remote] && cd src && python -m remote.server --sim     # or --port COM3 --camera 0
```

Live camera view, jogging, gripper, chess moves by tapping the board, PGN replay, servo telemetry and an always-available stop button. The app is a PWA on the [`gh-pages`](https://github.com/75wmfzcvmm-art/boardgame-robot-arm/tree/gh-pages) branch, served at https://75wmfzcvmm-art.github.io/boardgame-robot-arm/. Setup, safety and protocol (German): [`docs/Fernsteuerung.md`](docs/Fernsteuerung.md)

## Roadmap

1. **Arm** – design, build, inverse kinematics, pick & place by board coordinates
2. **Play** – camera calibration, move detection, Stockfish, first complete game
3. **Robustness** – ROS 2 nodes, hand detection, placement correction, measurements
4. **Extension** – second game, video, documentation

## License

MIT – see [LICENSE](LICENSE)
