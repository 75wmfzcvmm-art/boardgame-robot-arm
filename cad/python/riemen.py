import math
from params import *
def hull_len(circles):
    n = len(circles); L = 0; ang = []
    for i in range(n):
        (x1, y1, r1), (x2, y2, r2) = circles[i], circles[(i+1) % n]
        d = math.hypot(x2-x1, y2-y1)
        L += math.sqrt(d*d - (r1-r2)**2)
        th = math.atan2(y2-y1, x2-x1); a = math.asin((r1-r2)/d)
        ang.append(th + math.pi/2 + a)
    for i in range(n):
        L += circles[i][2]*((ang[i] - ang[i-1]) % (2*math.pi))
    return L
def laenge(x1, x2):
    rs, rb = pd(Z_SMALL)/2, pd(Z_BIG)/2
    return hull_len([(x1, SERVO_ZC, rs), (x2, SERVO_ZC, rs), (SHOULDER[0], SHOULDER[1], rb)])
if __name__ == "__main__":
    for x1 in (-36.4, -42, -46, -50):
        for x2 in range(10, 45, 1):
            if abs(laenge(x1, x2) - 350) < 0.6: print(x1, x2, round(laenge(x1, x2), 1))
