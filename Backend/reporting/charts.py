"""Hero chart renderer — one matplotlib PNG embedded into the PDF."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import matplotlib

# Use the non-interactive Agg backend; we never open a GUI window from the server.
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from Backend.simulator.calibration import get_consent_limits
from Backend.reporting.repositories import ReadingRow


DARK_BG = "#0f172a"
PANEL_BG = "#1e293b"
LINE_COLOR = "#38bdf8"
WARNING_COLOR = "#f59e0b"
LEGAL_COLOR = "#ef4444"
BREACH_FILL = "#7f1d1d"
TEXT_COLOR = "#e2e8f0"
GRID_COLOR = "#334155"


CONSENT_LIMITS = get_consent_limits()
WARNING_FACTOR = 0.85


def _series_for(rows: list[ReadingRow], parameter: str) -> tuple[list, list]:
    """Pull the timestamp + value series for one parameter, dropping rows where the value is missing."""
    pairs = [(row.timestamp, getattr(row, parameter)) for row in rows]
    pairs = [(t, v) for t, v in pairs if v is not None]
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
    Render the highest-risk parameter over the window as a single dark-themed PNG.

    Draws the live value line, legal upper/lower thresholds, the warning band, and small markers
    at violation timestamps. Falls back to pH if no parameter is supplied since pH is the only
    parameter with both an upper and lower limit and so always has meaningful overlays.
    """
    target = parameter if parameter in CONSENT_LIMITS else "ph"
    times, values = _series_for(rows, target)

    fig, ax = plt.subplots(figsize=(11, 4.5), dpi=140)
    fig.patch.set_facecolor(DARK_BG)
    ax.set_facecolor(PANEL_BG)

    limits = CONSENT_LIMITS.get(target, {})
    max_limit = limits.get("max")
    min_limit = limits.get("min")
    unit = limits.get("unit", "")

    if times and values:
        ax.plot(times, values, color=LINE_COLOR, linewidth=2.0, label=f"{target.upper()} reading")

        if max_limit is not None:
            warning_level = max_limit * WARNING_FACTOR
            ax.axhspan(warning_level, max_limit, facecolor=WARNING_COLOR, alpha=0.12, label="warning band")
            ax.axhline(max_limit, color=LEGAL_COLOR, linestyle="--", linewidth=1.2, label=f"legal max ({max_limit}{unit})")
            top = max(max(values), max_limit * 1.05)
            ax.axhspan(max_limit, top, facecolor=BREACH_FILL, alpha=0.18)

        if min_limit is not None:
            ax.axhline(min_limit, color=LEGAL_COLOR, linestyle="--", linewidth=1.2, label=f"legal min ({min_limit}{unit})")

        breach_times = []
        breach_values = []
        for t, v in zip(times, values):
            if (max_limit is not None and v > max_limit) or (min_limit is not None and v < min_limit):
                breach_times.append(t)
                breach_values.append(v)
        if breach_times:
            ax.scatter(breach_times, breach_values, color=LEGAL_COLOR, s=40, zorder=5, label="breach")

        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        fig.autofmt_xdate()
    else:
        ax.text(0.5, 0.5, "No readings in window", ha="center", va="center",
                transform=ax.transAxes, color=TEXT_COLOR, fontsize=14)

    ax.set_title(f"{target.upper()} over reporting window", color=TEXT_COLOR, fontsize=14, pad=12)
    ax.set_ylabel(f"{target} ({unit})" if unit else target, color=TEXT_COLOR)
    ax.tick_params(colors=TEXT_COLOR)
    for spine in ax.spines.values():
        spine.set_color(GRID_COLOR)
    ax.grid(True, color=GRID_COLOR, linewidth=0.5, alpha=0.6)

    legend = ax.legend(loc="upper right", facecolor=PANEL_BG, edgecolor=GRID_COLOR, labelcolor=TEXT_COLOR, fontsize=9)
    if legend:
        legend.get_frame().set_alpha(0.9)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(output_path, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)

    return output_path
