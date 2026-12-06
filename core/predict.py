"""
core/predict.py — B-097 (ADR-044): the cost shown before a scan starts, and the confirmation it may require.

The estimate is core/estimate.py's (calls and tokens from the batch sizes and the model's rates), times a calibration factor:
the median of actual cost / raw estimate over the project's last five finished scans (1.0 with fewer than two). Both figures
are returned. With the platform's key every scan must be confirmed; with the customer's own key only a scan whose estimate is
more than half of the per-scan ceiling. A confirmation is the figure the person saw, accepted within 10%.
"""

from __future__ import annotations

import statistics

from core import budget
from core.estimate import estimate_scan
from memory import scan_jobs as store

CONFIRM_ABOVE = 0.5          # customer key: share of the per-scan ceiling above which the person must confirm
TOLERANCE = 0.10


def calibration(workspace_id: int | None) -> float:
    ratios = store.recent_ratios(workspace_id) if workspace_id else []
    return round(statistics.median(ratios), 4) if len(ratios) >= 2 else 1.0


def predict(batch_bytes: list[int], workspace_id: int | None = None, requested: float | None = None) -> dict:
    raw = estimate_scan(batch_bytes)
    factor = calibration(workspace_id)
    ceiling = budget.default_ceiling("scan", requested)
    left = None
    if workspace_id:
        try:
            left = budget.day_allowance(workspace_id)
        except budget.DailyLimitReached:
            left = 0.0
    usd = raw["usd"] * factor
    return raw | {"raw_usd": raw["usd"], "usd": usd, "usd_max": raw["usd_max"] * factor, "calibration": factor, "ceiling_usd": ceiling,
                  "day_left_usd": left, "key_owner": budget.key_owner(),
                  "confirmation_required": budget.key_owner() == "platform" or usd > CONFIRM_ABOVE * ceiling}


def confirmed(prediction: dict, confirmed_usd: float | None) -> bool:
    if not prediction["confirmation_required"]:
        return True
    return confirmed_usd is not None and abs(confirmed_usd - prediction["usd"]) <= TOLERANCE * prediction["usd"] + 0.01


def confirmation_detail(prediction: dict) -> dict:
    return {"code": "estimate_confirmation_required", "estimate": prediction,
            "msg": f"This scan is expected to cost about ${prediction['usd']:.2f}. Confirm to start it."}
