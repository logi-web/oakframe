"""A wall or bent plane: where its elevation is drawn. Pure data, no compas."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Frame2D:
    """origin + xaxis (along the wall) + yaxis (up) in world mm. The elevation looks at it from the side
    xaxis x yaxis points to, which is outside the building."""
    name: str
    origin: tuple
    xaxis: tuple
    yaxis: tuple
