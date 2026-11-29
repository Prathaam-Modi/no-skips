#!/usr/bin/env python3
"""P4 Ludo fit coupons (print these before the first board): peg seat clearance 0.15 / 0.20 / 0.25 and the tile seam key joint."""
import os, sys
from shapely.geometry import box
from manifold3d import Manifold
import build_p4_ludo as b


def seat_for(clr):
    r = 6.5 + clr
    old = (b.SEAT_R, b.SEAT_RF)
    b.SEAT_R, b.SEAT_RF = r, r - 3.0
    s = b.seat_solid()
    b.SEAT_R, b.SEAT_RF = old
    return s


def seat_coupon():
    W, H = 3 * 16.4 + 3.6, 20.0
    body = b.stepped_body(box(0, 0, W, H))
    for i, clr in enumerate((0.15, 0.20, 0.25)):
        body = body - seat_for(clr).translate((1.8 + 8.2 + 16.4 * i, H / 2, 0))
    return b.to_print_orientation(body, H)


def joint_coupon():
    """Two 30 x 24 blocks meeting at x = 30 with the real key pocket across the seam, seam edges pulled in by INSET."""
    H = 24.0
    left = b.stepped_body(box(0, 0, 30 - b.INSET, H))
    right = b.stepped_body(box(30 + b.INSET, 0, 60, H))
    pocket = b.ext(b.key_shape(30, H / 2, 90, b.KEY_CLR), -0.1, b.POCKET_D)
    left, right = left - pocket, right - pocket
    return b.to_print_orientation(left, H), b.to_print_orientation(right, H)


def export(out):
    os.makedirs(out, exist_ok=True)
    b.write_stl(seat_coupon(), f'{out}/P4_coupon_seat_BLACK.stl')
    l, r = joint_coupon()
    b.write_stl(l, f'{out}/P4_coupon_joint_left_BLACK.stl')
    b.write_stl(r, f'{out}/P4_coupon_joint_right_BLACK.stl')


if __name__ == '__main__':
    export(sys.argv[1] if len(sys.argv) > 1 else 'out')
