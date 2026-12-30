"""One fixed light and ground for judging assets, so that old and new ones can be compared fairly.

    import lookbook
    lookbook.stage()                     # late-afternoon sun, soil, soft sky; the same in every project
    ... build the new asset next to an approved one, then point a camera at them

The approved set is examples/catalogue; how to use both: references/assets.md.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import realism as R  # noqa: E402
from parts import sun  # noqa: E402


def stage():
    R.sky("5D8FC4", "E4DCCB", 0.5)
    R.soil(200, "4A4A32", "77704A")
    sun(4.0, (1, .86, .68), 52, -40)
    sun(1.0, (.6, .72, 1), 60, 55, shadow=False)
