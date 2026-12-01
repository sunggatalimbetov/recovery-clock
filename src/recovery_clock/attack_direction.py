from dataclasses import dataclass
from typing import overload

import numpy as np

from recovery_clock.match_model import PossessionLoss


@dataclass(frozen=True)
class AttackDirection:
    sign: float

    @overload
    def goalward(self, x: float) -> float: ...

    @overload
    def goalward(self, x: np.ndarray) -> np.ndarray: ...

    def goalward(self, x: np.ndarray | float) -> np.ndarray | float:
        return -self.sign * x

    def display(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return self.sign * x, self.sign * y


def loss_attack_direction(
    attack_signs: dict[tuple[int, int], float], loss: PossessionLoss
) -> AttackDirection:
    sign = attack_signs[(loss.period, loss.losing_team_id)]
    return AttackDirection(sign=sign)
