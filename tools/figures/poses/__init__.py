"""An exercise's position, its equipment and the angle to draw it from.

A pose function takes the body and returns (pose for Body.pose, equipment to add, camera).
Camera: `turn` in degrees around the figure (0 from the front, 90 from its left), `height`
in degrees, `above`: leave out what's below that (standing arm exercises come closer).

Pick the angle that shows the working muscle and both hands. A dumbbell should be seen from
its side and a barbell from the front or the back: end on, they hide the hand that holds them.
"""

from poses import arms, back, chest, floor, harder, legs, shoulders

# the exercise's content file -> its pose
POSES = {}
for part in (chest, back, shoulders, arms, legs, floor, harder):
    POSES.update(part.POSES)
GROUPS = floor.GROUPS
# Movements that go round and round instead of there and back.
ROUND = """
arm-circles assault-bike battle-rope-waves bear-crawl brisk-walk butt-kicks double-under elliptical
farmers-carry high-knees hill-sprint incline-treadmill-walk jump-rope outdoor-run shuttle-run
sled-push stair-climber stair-run stationary-bike suitcase-carry treadmill-run treadmill-walk
""".split()
# Nothing moves in these.
HOLD = """
butterfly-stretch child-s-pose copenhagen-plank couch-stretch cross-body-shoulder-stretch dead-hang
doorway-chest-stretch downward-dog figure-four-glute-stretch freestanding-handstand
hollow-body-hold isometric-towel-curl kneeling-hip-flexor-stretch l-sit-hold long-lever-plank
neck-side-stretch one-arm-dead-hang star-plank tuck-front-lever weighted-plank
overhead-triceps-stretch pigeon-pose plank plate-pinch-hold pseudo-planche-lean seated-spinal-twist
side-plank standing-calf-stretch standing-hamstring-stretch standing-quad-stretch towel-dead-hang
wall-handstand-hold wall-sit wrist-stretch
""".split()
# Seconds one way (or once around), where 1.2 isn't right.
QUICK = {
    **dict.fromkeys("outdoor-run shuttle-run treadmill-run hill-sprint stair-run".split(), 0.8),
    **dict.fromkeys("high-knees butt-kicks jump-rope double-under battle-rope-waves".split(), 0.75),
    **dict.fromkeys("jumping-jacks jump-squat skater-jump shadow-boxing clap-push-up".split(), 0.6),
    **dict.fromkeys(
        "mountain-climber flutter-kicks lateral-shuffle squat-pulse tuck-jump depth-jump".split(),
        0.55,
    ),
    **dict.fromkeys("box-jump burpee kettlebell-swing bicycle-crunch frog-pump".split(), 0.85),
    **dict.fromkeys("arm-circles bear-crawl sled-push stair-climber elliptical".split(), 1.5),
    **dict.fromkeys(
        "leg-swings russian-twist plank-shoulder-tap rowing-machine skierg".split(), 0.9
    ),
    **dict.fromkeys(["pogo-jump", "single-leg-pogo-jump"], 0.3),
    "stationary-bike": 1.0,
    "assault-bike": 1.0,
    "inchworm": 1.8,
    "wall-walk": 1.8,
    "turkish-get-up": 1.6,
}
