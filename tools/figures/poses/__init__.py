"""An exercise's position, its equipment and the angle to draw it from.

A pose function takes the body and returns (pose for Body.pose, equipment to add, camera).
Camera: `turn` in degrees around the figure (0 from the front, 90 from its left), `height`
in degrees, `above`: leave out what's below that (standing arm exercises come closer).

Pick the angle that shows the working muscle and both hands. A dumbbell should be seen from
its side and a barbell from the front or the back: end on, they hide the hand that holds them.
"""

from poses import arms, back, chest, floor, legs, shoulders

# the exercise's content file -> its pose
POSES = {}
for part in (chest, back, shoulders, arms, legs, floor):
    POSES.update(part.POSES)
GROUPS = floor.GROUPS
