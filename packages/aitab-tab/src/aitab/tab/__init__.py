"""aitab.tab — string/fret assignment (tab arrangement) via dynamic programming."""
from __future__ import annotations

from .arranger import DpTabArranger
from .cost import CostWeights

__all__ = ["DpTabArranger", "CostWeights"]
