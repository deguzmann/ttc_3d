"""Validated data contract. No model-generated code is executed."""
from dataclasses import asdict, dataclass, replace
import math
import re


@dataclass(frozen=True)
class RackSpec:
    bays: int = 2
    bay_width_m: float = 2.0
    depth_m: float = 0.9
    height_m: float = 3.0
    levels: int = 4
    post_m: float = 0.08
    beam_m: float = 0.10
    deck_m: float = 0.025
    frame_color: str = "#244C83"
    beam_color: str = "#EB7828"
    deck_color: str = "#A1A5AB"
    bracing: bool = True
    decking: bool = True

    def __post_init__(self):
        for name, lo, hi in (("bays", 1, 20), ("levels", 1, 12)):
            val = getattr(self, name)
            if type(val) is not int or not lo <= val <= hi:
                raise ValueError(f"{name}: целое число {lo}–{hi}")
        for name, lo, hi in (
            ("bay_width_m", .35, 5), ("depth_m", .3, 3),
            ("height_m", .5, 12), ("post_m", .025, .25),
            ("beam_m", .025, .3), ("deck_m", .005, .1),
        ):
            val = getattr(self, name)
            if type(val) not in (int, float) or not math.isfinite(val) or not lo <= val <= hi:
                raise ValueError(f"{name}: число {lo}–{hi} м")
        for name in ("frame_color", "beam_color", "deck_color"):
            val = getattr(self, name)
            if not isinstance(val, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", val):
                raise ValueError(f"{name}: формат #RRGGBB")
        for name in ("bracing", "decking"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name}: true/false")
        if self.post_m * 2 >= min(self.bay_width_m, self.depth_m):
            raise ValueError("Стойки слишком широкие для секции")
        if self.levels > 1 and (self.height_m - self.beam_m - self.deck_m - .24) / (self.levels - 1) <= self.beam_m + self.deck_m:
            raise ValueError("Ярусы пересекаются: увеличьте высоту или уменьшите число ярусов")
        if self.height_m < .18 + self.beam_m + self.deck_m:
            raise ValueError("Недостаточная высота для нижнего яруса")

    def to_dict(self):
        return asdict(self)

    def patch(self, changes):
        if not isinstance(changes, dict):
            raise ValueError("patch должен быть объектом JSON")
        unknown = changes.keys() - self.to_dict().keys()
        if unknown:
            raise ValueError(f"Неизвестные поля: {', '.join(sorted(unknown))}")
        return replace(self, **changes)

    @property
    def width_m(self):
        return self.bays * self.bay_width_m + self.post_m

    def level_heights(self):
        """Top surface of beams; deck sits above this."""
        bottom = .18 + self.beam_m
        top = self.height_m - self.deck_m - .06
        if self.levels == 1:
            return [bottom]
        if top <= bottom or (top - bottom) / (self.levels - 1) <= self.beam_m + self.deck_m:
            raise ValueError("Недостаточное расстояние между ярусами")
        return [bottom + (top-bottom)*i/(self.levels-1) for i in range(self.levels)]
