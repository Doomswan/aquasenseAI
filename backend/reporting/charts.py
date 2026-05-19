"""Hero chart renderer - one matplotlib PNG embedded into the PDF."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

_MPL_CONFIG_DIR = Path(__file__).resolve().parents[2] / "data" / ".matplotlib"
_MPL_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_MPL_CONFIG_DIR))

import matplotlib

# Use the non-interactive Agg backend; we never open a GUI window from the server.
matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

<<<<<<< HEAD:Backend/reporting/charts.py
from reporting.repositories import ReadingRow
from simulator.calibration import get_consent_limits
=======
from backend.reporting.repositories import ReadingRow
from backend.simulator.calibration import get_consent_limits
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/reporting/charts.py


DARK_BG = "#0f172a"
PANEL_BG = "#1e293b"
LINE_COLOR = "#38bdf8"
WARNING_COLOR = "#f59e0b"
LEGAL_COLOR = "#ef4444"
TEXT_COLOR = "#e2e8f0"
GRID_COLOR = "#334155"
PARAMETER_COLORS = {
    "ph": "#38bdf8",
    "cod": "#f97316",
    "bod": "#a78bfa",
    "tss": "#22c55e",
    "temperature": "#facc15",
    "toxicity": "#f43f5e",
}


CONSENT_LIMITS = get_consent_limits()
WARNING_FACTOR = 0.85


def _series_for(rows: list[ReadingRow], parameter: str) -> tuple[list, list]:
    """Pull the timestamp + value series for one parameter, dropping missing values."""
    pairs = [(row.timestamp, getattr(row, parameter)) for row in rows]
    pairs = [(timestamp, value) for timestamp, value in pairs if value is not None]
    if not pairs:
        return [], []
    times, values = zip(*pairs)
    return list(times), list(values)


def render_hero_chart(
    rows: list[ReadingRow],
    parameter: Optional[str],
    output_path: Path,
) -> Path:
    """
    Render all monitored parameters over the window as a dark-themed PNG.

    Each parameter gets its own panel so units with very different scales do not hide
    each other. The optional `parameter` argument highlights the highest-risk panel.
    """
    highlighted = parameter if parameter in CONSENT_LIMITS else None

    fig, axes = plt.subplots(3, 2, figsize=(11, 8), dpi=140, sharex=True)
    fig.patch.set_facecolor(DARK_BG)
    any_values = False

    for ax, target in zip(axes.flatten(), CONSENT_LIMITS.keys()):
        ax.set_facecolor(PANEL_BG)
        times, values = _series_for(rows, target)
        limits = CONSENT_LIMITS.get(target, {})
        max_limit = limits.get("max")
        min_limit = limits.get("min")
        unit = limits.get("unit", "")
        line_color = PARAMETER_COLORS.get(target, LINE_COLOR)

        if times and values:
            any_values = True
            ax.plot(times, values, color=line_color, linewidth=1.8)

            if max_limit is not None:
                warning_level = max_limit * WARNING_FACTOR
                ax.axhspan(warning_level, max_limit, facecolor=WARNING_COLOR, alpha=0.10)
                ax.axhline(max_limit, color=LEGAL_COLOR, linestyle="--", linewidth=1.0)

            if min_limit is not None:
                ax.axhline(min_limit, color=LEGAL_COLOR, linestyle="--", linewidth=1.0)

            breach_times = []
            breach_values = []
            for timestamp, value in zip(times, values):
                if (max_limit is not None and value > max_limit) or (min_limit is not None and value < min_limit):
                    breach_times.append(timestamp)
                    breach_values.append(value)
            if breach_times:
                ax.scatter(breach_times, breach_values, color=LEGAL_COLOR, s=20, zorder=5)
        else:
            ax.text(0.5, 0.5, "No readings", ha="center", va="center",
                    transform=ax.transAxes, color=TEXT_COLOR, fontsize=10)

        title = target.upper()
        if highlighted == target:
            title = f"{title} *"
            for spine in ax.spines.values():
                spine.set_color(WARNING_COLOR)
                spine.set_linewidth(1.4)
        else:
            for spine in ax.spines.values():
                spine.set_color(GRID_COLOR)

        ax.set_title(title, color=TEXT_COLOR, fontsize=10, pad=6)
        ax.set_ylabel(unit or target, color=TEXT_COLOR, fontsize=8)
        ax.tick_params(colors=TEXT_COLOR, labelsize=8)
        ax.grid(True, color=GRID_COLOR, linewidth=0.4, alpha=0.55)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))

    if not any_values:
        fig.text(0.5, 0.5, "No readings in reporting window", ha="center", va="center",
                 color=TEXT_COLOR, fontsize=14)

    fig.suptitle("All monitored parameters over reporting window", color=TEXT_COLOR, fontsize=14)
    fig.autofmt_xdate(rotation=20)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(output_path, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    return output_path
