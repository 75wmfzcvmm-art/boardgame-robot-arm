"""Bildverarbeitung in der Simulation: Marker, Zwei-Posen-Scan, Zugerkennung, Kalibrierung."""
import copy

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
chess = pytest.importorskip("chess")

from arm.config import BOARD, Calibration  # noqa: E402
from arm.kinematics import DOWN, inverse  # noqa: E402
from arm.servo_bus import FakeBus  # noqa: E402
from remote.camera import SimCamera  # noqa: E402
from remote.robot import RobotService  # noqa: E402
from vision.board import BoardVision  # noqa: E402
from vision.moves import guess_move  # noqa: E402
from vision.scan import (SCAN_CLOSE_ANGLE, SCAN_HALF_OPEN, SCAN_VIEWS, VISIBLE_MIN, Scan,  # noqa: E402
                         compare, make_view)


@pytest.fixture(scope="module")
def world():
    cal = Calibration()
    svc = RobotService(FakeBus([s.id for s in cal.servos]), cal, sim=True)
    return svc, {k: dict(v, id=k) for k, v in svc._disp.items()}


def _scan(bv, items):
    s = Scan()
    for name, xyz in SCAN_VIEWS:
        q = inverse(*xyz, DOWN, SCAN_CLOSE_ANGLE)
        cam = SimCamera(lambda q=q: (q, SCAN_HALF_OPEN, list(items.values())))
        s.views[name] = make_view(bv, name, cam.frame(), q, SCAN_HALF_OPEN)
    return s


def test_scan_sees_markers_and_every_square(world):
    _, items = world
    bv = BoardVision(intrinsics=None)
    s = _scan(bv, items)
    for v in s.views.values():
        assert v.det.ids == [0, 1, 2, 3, 4, 5]
        assert v.det.rms_mm < 1.5
    best = np.maximum.reduce([v.vis for v in s.views.values()])
    assert (best >= VISIBLE_MIN).all(), "nicht jedes Feld ist in einer der Aufnahmen frei"
    # jede Aufnahme allein reicht nicht (die Hand verdeckt Reihe 1 bzw. 8): sonst waere die zweite Pose unnoetig
    assert all((v.vis < VISIBLE_MIN).any() for v in s.views.values())


@pytest.mark.parametrize("moves", [
    "e4 e5 Nf3 Nc6 Bc4 Nf6 O-O Be7",                 # kurze Rochade
    "d4 d5 Nc3 Nc6 Bf4 Bf5 Qd2 Qd7 O-O-O O-O-O",     # lange Rochade beider Seiten
    "e4 a6 e5 d5 exd6 cxd6",                          # en passant, Schlagen
    "h4 a5 h5 a4 h6 a3 hxg7 axb2 gxh8=Q bxa1=Q",      # Umwandlung am Rand
])
def test_move_detection(world, moves):
    svc, items0 = world
    items = copy.deepcopy(items0)
    table = copy.deepcopy(svc.table)
    bv = BoardVision(intrinsics=None)
    board = chess.Board()
    ref = _scan(bv, items)
    for san in moves.split():
        mv = board.parse_san(san)
        for act in table.actions_for(mv):            # "Mensch" stellt die Figuren um
            items[act.item_id].update(x=act.to[0], y=act.to[1], z0=BOARD.z)
        cur = _scan(bv, items)
        change, _ = compare(bv, ref, cur)
        g = guess_move(board, change)
        assert g.move == mv, f"{san}: erkannt {g.san} ({g.reason})"
        board.push(mv)
        ref = cur


def test_no_change_is_not_a_move(world):
    _, items = world
    bv = BoardVision(intrinsics=None)
    a, b = _scan(bv, items), _scan(bv, items)
    g = guess_move(chess.Board(), compare(bv, a, b)[0])
    assert g.move is None


def test_charuco_calibration_recovers_focal_length():
    from vision.calibrate import Collector
    from vision.markers import CHARUCO_SQUARE, CHARUCO_SQUARES, charuco_board
    W, H = 1280, 720
    f_true = 700.0
    K = np.array([[f_true, 0, W / 2], [0, f_true, H / 2], [0, 0, 1.0]])
    ppm = 4.0                                         # Tafelbild: 4 px je mm
    bw, bh = CHARUCO_SQUARES[0] * CHARUCO_SQUARE, CHARUCO_SQUARES[1] * CHARUCO_SQUARE
    tafel = charuco_board().generateImage((int(bw * ppm), int(bh * ppm)), marginSize=0)
    S = np.array([[1 / ppm, 0, -bw / 2], [0, 1 / ppm, -bh / 2], [0, 0, 1.0]])   # Tafelpixel -> mm (Mitte)
    col = Collector()
    rng = np.random.default_rng(3)
    for k in range(14):
        rv = np.array([rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(-0.3, 0.3)])
        R, _ = cv2.Rodrigues(rv)
        t = np.array([rng.uniform(-60, 60), rng.uniform(-40, 40), rng.uniform(330, 480)])
        Hm = K @ np.column_stack([R[:, 0], R[:, 1], t]) @ S
        img = cv2.warpPerspective(tafel, Hm, (W, H), borderValue=255)
        col.add(img)
    res = col.calibrate()
    assert res["images"] >= 10
    assert abs(res["K"][0][0] - f_true) / f_true < 0.02
    assert res["rms"] < 1.0


def test_print_sheets(tmp_path):
    from vision.markers import DPI, main
    main(["--out", str(tmp_path)])
    from PIL import Image
    im = Image.open(tmp_path / "brettmarker.png")
    assert im.size == (round(210 / 25.4 * DPI), round(297 / 25.4 * DPI))
    # Marker auf dem Blatt muessen mit dem Brett-Detektor lesbar sein
    bv = BoardVision(intrinsics=None)
    corners, ids, _ = bv.detector.detectMarkers(np.asarray(im.convert("L")))
    assert sorted(ids.flatten().tolist()) == [0, 1, 2, 3, 4, 5]
    side = np.linalg.norm(corners[0][0][0] - corners[0][0][1]) / DPI * 25.4
    assert abs(side - 30.0) < 0.3
    assert (tmp_path / "kalibriertafel.pdf").stat().st_size > 1000
