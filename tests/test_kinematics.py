import math
import runpy

import numpy as np
import pytest

from arm.config import BOARD, REPO_ROOT
from arm.kinematics import DOWN, Unreachable, forward, inverse


def all_squares(z_above):
    for f in range(8):
        for r in range(8):
            yield (BOARD.edge_x + (r + 0.5) * BOARD.square, (3.5 - f) * BOARD.square, BOARD.z + z_above)


@pytest.mark.parametrize("z_above", [20.0, 80.0, 190.0])
def test_forward_inverse_roundtrip(z_above):
    """forward(inverse(x)) == x fuer alle 64 Felder.

    Seit V3.8 (Greifer 137,2 statt 126,2 mm) sind a8/h8 ab etwa 195 mm ueber dem Brett nicht
    mehr senkrecht erreichbar. Der Planer braucht ueber dem Brett hoechstens ~170 mm."""
    for p in all_squares(z_above):
        q = inverse(*p)
        g = forward(q).grip
        assert np.allclose(g, p, atol=1e-6), (p, g)
        assert abs(forward(q).tool_dir[2] + 1) < 1e-9    # Greifer senkrecht


@pytest.mark.parametrize("deg", [0, 30, 45, 90, 135, 170])
def test_close_direction(deg):
    a = math.radians(deg)
    for p in [(200, 150, -20), (500, -180, 40), (340, 0, 60)]:
        q = inverse(*p, DOWN, a)
        c = forward(q).close_dir
        # Parallelgreifer: Richtung nur bis auf das Vorzeichen bestimmt
        assert abs(abs(c[0] * math.cos(a) + c[1] * math.sin(a)) - 1) < 1e-9
        assert -math.pi / 2 - 1e-9 <= q[5] < math.pi / 2


def test_matches_cad_kinematics():
    """Gleiche Gelenkwinkel wie cad/python/kin.py (eine Geometrie fuer CAD und Software)."""
    import sys
    sys.path.insert(0, str(REPO_ROOT / "cad" / "python"))
    kin = runpy.run_path(str(REPO_ROOT / "cad" / "python" / "kin.py"))
    for p in [(300.0, 100.0, 0.0), (520.0, -190.0, 30.0), (180.0, 0.0, 120.0)]:
        ref = kin["gelenke"](*p)
        q = inverse(*p)
        assert np.allclose(q[:5], ref[:5], atol=1e-9)


def test_unreachable():
    with pytest.raises(Unreachable):
        inverse(900, 0, 0)
