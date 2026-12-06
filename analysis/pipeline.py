"""
AIM-01 Tool Wear Degradation - analysis pipeline
Computer Programming 1 Final Project (TUP Manila)

Stages (Section VI-B of the guidelines):
 1 Load  2 Standardize  3 Filter  4 Clean  5 Analyze  6 Visualize  7 Present (Flask)  8 Export

This module contains NO Flask or authentication code. Flask calls run_pipeline().
Dataset: AI4I 2020 Predictive Maintenance (documented SYNTHETIC dataset - disclose this).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # no GUI needed on a server
import matplotlib.pyplot as plt

# ----------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "ai4i2020.csv"
CLEAN_PATH = BASE_DIR / "data" / "ai4i2020_cleaned.csv"
OUT_STATIC = BASE_DIR / "outputs" / "static"
OUT_ANIM = BASE_DIR / "outputs" / "animations"
OUT_TABLES = BASE_DIR / "outputs" / "tables"

WEAR = "Tool wear [min]"
TORQUE = "Torque [Nm]"
SPEED = "Rotational speed [rpm]"
FAIL = "Machine failure"
TYPE = "Type"
REQUIRED_COLUMNS = [TYPE, SPEED, TORQUE, WEAR, FAIL]
NUMERIC_COLUMNS = [SPEED, TORQUE, WEAR, FAIL]

# >>> REPLACE with the unique filter your instructor approves <<<
UNIQUE_FILTER = {"column": TYPE, "values": ["L"], "description": "Product Type = L"}

DDOF = 1  # sample statistics (the dataset is treated as a sample of the process)


class PipelineError(Exception):
    """Readable, expected pipeline error (shown in the dashboard)."""


# ----------------------------------------------------------------------------
# Stage 1-2: Load and standardize
# ----------------------------------------------------------------------------
def load_data(path=DATA_PATH):
    try:
        df = pd.read_csv(path)
    except FileNotFoundError:
        raise PipelineError(f"Dataset not found at {path}. Place the original CSV in data/.")
    except pd.errors.ParserError as e:
        raise PipelineError(f"Dataset could not be parsed: {e}")
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise PipelineError(f"Required columns missing from dataset: {missing}")
    return df


def standardize_data(df):
    """Convert numeric columns; count values that failed conversion."""
    df = df.copy()
    log = {}
    for col in NUMERIC_COLUMNS:
        before = df[col].isna().sum()
        df[col] = pd.to_numeric(df[col], errors="coerce")
        log[col] = int(df[col].isna().sum() - before)
    df[TYPE] = df[TYPE].astype(str).str.strip()
    return df, {"conversion_failures": log}


# ----------------------------------------------------------------------------
# Stage 3: Filter
# ----------------------------------------------------------------------------
def filter_data(df, flt=UNIQUE_FILTER):
    out = df[df[flt["column"]].isin(flt["values"])].copy()
    if out.empty:
        raise PipelineError(f"Filter '{flt['description']}' produced an empty subset.")
    return out


# ----------------------------------------------------------------------------
# Stage 4: Clean
# ----------------------------------------------------------------------------
def clean_data(df):
    """Rule: drop rows with missing required values; drop exact duplicates;
    flag (do not delete) physically invalid values."""
    report = {"rows_before_cleaning": int(len(df))}
    n = len(df)
    df = df.dropna(subset=REQUIRED_COLUMNS)
    report["rows_removed_missing"] = int(n - len(df))

    n = len(df)
    df = df.drop_duplicates()
    report["rows_removed_duplicates"] = int(n - len(df))

    df = df.copy()
    df["invalid_flag"] = (df[WEAR] < 0) | (df[TORQUE] <= 0) | (df[SPEED] <= 0)
    report["invalid_values_flagged"] = int(df["invalid_flag"].sum())
    df = df[~df["invalid_flag"]].copy()  # flagged rows are excluded and counted above
    report["final_row_count"] = int(len(df))
    if len(df) < 30:
        raise PipelineError(f"Insufficient data after cleaning ({len(df)} rows).")
    return df, report


# ----------------------------------------------------------------------------
# Stage 5: Analyze (NumPy)
# ----------------------------------------------------------------------------
def skewness(x):
    """Fisher-Pearson coefficient g1 = m3 / m2^1.5 (population moments)."""
    x = np.asarray(x, dtype=float)
    m2 = np.mean((x - x.mean()) ** 2)
    if m2 == 0:
        return float("nan")  # constant variable: skewness undefined
    return float(np.mean((x - x.mean()) ** 3) / m2 ** 1.5)


def describe(x):
    x = np.asarray(x, dtype=float)
    if len(x) <= DDOF:
        raise PipelineError("Not enough observations for sample variance.")
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return {
        "count": int(len(x)),
        "mean": float(np.mean(x)),
        "median": float(np.median(x)),
        "std": float(np.std(x, ddof=DDOF)),
        "variance": float(np.var(x, ddof=DDOF)),
        "min": float(np.min(x)),
        "max": float(np.max(x)),
        "range": float(np.max(x) - np.min(x)),
        "iqr": float(iqr),
        "skewness": skewness(x),
        "outlier_low_fence": float(low),
        "outlier_high_fence": float(high),
        "outliers_flagged": int(np.sum((x < low) | (x > high))),
    }


def pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if np.std(x) == 0 or np.std(y) == 0:
        return None  # constant variable -> no meaningful coefficient
    return float(np.corrcoef(x, y)[0, 1])


def analyze_data(df):
    results = {"descriptive": {}, "group_comparison": {}}
    for col in (WEAR, TORQUE, SPEED):
        results["descriptive"][col] = describe(df[col].to_numpy())
    results["correlation"] = {
        "method": "Pearson (linear association only; not causation)",
        f"{TORQUE} vs {SPEED}": pearson(df[TORQUE], df[SPEED]),
        f"{WEAR} vs {TORQUE}": pearson(df[WEAR], df[TORQUE]),
    }
    for label, g in (("No failure (0)", df[df[FAIL] == 0]), ("Failure (1)", df[df[FAIL] == 1])):
        if len(g) <= DDOF:
            results["group_comparison"][label] = {"count": int(len(g)), "note": "insufficient data"}
            continue
        results["group_comparison"][label] = {
            col: describe(g[col].to_numpy()) for col in (WEAR, TORQUE, SPEED)
        }
    return results


# ----------------------------------------------------------------------------
# Stage 6: Visualize - three static graphs (Matplotlib)
# ----------------------------------------------------------------------------
def make_static_plots(df, out_dir=OUT_STATIC):
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    # Graph 1: histogram - "How is tool wear distributed?"
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.hist(df[WEAR], bins=30, color="#2a6f97", edgecolor="white")
    ax.axvline(df[WEAR].mean(), color="red", ls="--", label=f"Mean = {df[WEAR].mean():.1f} min")
    ax.axvline(df[WEAR].median(), color="green", ls=":", label=f"Median = {df[WEAR].median():.1f} min")
    ax.set(title="Distribution of Tool Wear", xlabel=WEAR, ylabel="Number of observations")
    ax.legend()
    p = out_dir / "graph1_tool_wear_histogram.png"
    fig.tight_layout(); fig.savefig(p, dpi=150); plt.close(fig); paths.append(p)

    # Graph 2: boxplot - "Does torque differ between failure groups?"
    fig, ax = plt.subplots(figsize=(7, 4.5))
    groups = [df.loc[df[FAIL] == k, TORQUE] for k in (0, 1)]
    ax.boxplot(groups)
    ax.set_xticklabels([f"No failure (n={len(groups[0])})", f"Failure (n={len(groups[1])})"])
    ax.set(title="Torque by Machine Failure Group", ylabel=TORQUE)
    p = out_dir / "graph2_torque_boxplot.png"
    fig.tight_layout(); fig.savefig(p, dpi=150); plt.close(fig); paths.append(p)

    # Graph 3: scatter - "How are torque and rotational speed related?"
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for k, c, name in ((0, "#8ecae6", "No failure"), (1, "#d62828", "Failure")):
        s = df[df[FAIL] == k]
        ax.scatter(s[SPEED], s[TORQUE], s=8, alpha=0.5, color=c, label=f"{name} (n={len(s)})")
    ax.set(title="Torque vs Rotational Speed", xlabel=SPEED, ylabel=TORQUE)
    ax.legend()
    p = out_dir / "graph3_torque_vs_speed_scatter.png"
    fig.tight_layout(); fig.savefig(p, dpi=150); plt.close(fig); paths.append(p)

    return [str(x) for x in paths]


# ----------------------------------------------------------------------------
# Stage 6: Visualize - two Plotly animations (HTML with Play/Pause)
# ----------------------------------------------------------------------------
def _play_pause_menu():
    """Play/Pause buttons placed side by side below the slider area (no overlap)."""
    return [{
        "type": "buttons", "direction": "right", "showactive": False,
        "x": 0, "xanchor": "left", "y": -0.25, "yanchor": "top",
        "buttons": [
            {"label": "Play", "method": "animate",
             "args": [None, {"frame": {"duration": 500, "redraw": True}, "fromcurrent": True}]},
            {"label": "Pause", "method": "animate",
             "args": [[None], {"frame": {"duration": 0}, "mode": "immediate"}]},
        ],
    }]


def _slider(steps):
    """Slider to the right of the buttons, same row, with extra bottom space."""
    return [{"x": 0.2, "len": 0.8, "y": -0.25, "yanchor": "top", "steps": steps}]


def make_animations(df, out_dir=OUT_ANIM):
    import plotly.graph_objects as go
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []

    # Animation 1: cumulative observations (dataset row order - NOT time)
    d = df.reset_index(drop=True)
    steps = np.linspace(len(d) // 15, len(d), 15, dtype=int)

    def scatter(n):
        """Two named traces (no failure / failure) so the legend explains the colors."""
        s = d.iloc[:n]
        traces = []
        for k, color, name in ((0, "blue", "No failure"), (1, "red", "Failure")):
            t = s[s[FAIL] == k]
            traces.append(go.Scatter(x=t[WEAR], y=t[TORQUE], mode="markers", name=name,
                                     marker=dict(size=4, opacity=0.6, color=color)))
        return traces

    fig = go.Figure(data=scatter(steps[0]),
                    frames=[go.Frame(data=scatter(n), name=str(n)) for n in steps])
    fig.update_layout(
        title="Cumulative reveal: Torque vs Tool Wear (frame = number of observations, in dataset row order)",
        xaxis=dict(title=WEAR, range=[d[WEAR].min(), d[WEAR].max()]),
        yaxis=dict(title=TORQUE, range=[d[TORQUE].min(), d[TORQUE].max()]),
        height=640, margin=dict(b=200), showlegend=True,
        updatemenus=_play_pause_menu(),
        sliders=_slider([{"label": str(n), "method": "animate",
                          "args": [[str(n)], {"mode": "immediate"}]} for n in steps]))
    p = out_dir / "animation1_cumulative_torque_wear.html"
    fig.write_html(str(p), include_plotlyjs=True, full_html=True); paths.append(p)

    # Animation 2: torque distribution per tool-wear bin (frame = wear bin, fixed scales)
    edges = np.linspace(d[WEAR].min(), d[WEAR].max() + 1e-9, 6)
    tbins = np.linspace(d[TORQUE].min(), d[TORQUE].max(), 26)
    centers = (tbins[:-1] + tbins[1:]) / 2
    counts = []
    labels = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        s = d[(d[WEAR] >= lo) & (d[WEAR] < hi)][TORQUE]
        counts.append(np.histogram(s, bins=tbins)[0])
        labels.append(f"{lo:.0f}-{hi:.0f} min (n={len(s)})")
    ymax = max(c.max() for c in counts) * 1.1
    fig = go.Figure(data=[go.Bar(x=centers, y=counts[0])],
                    frames=[go.Frame(data=[go.Bar(x=centers, y=c)], name=l) for c, l in zip(counts, labels)])
    fig.update_layout(
        title="Torque distribution by tool-wear range (frame = tool-wear bin, fixed y-scale)",
        xaxis=dict(title=TORQUE), yaxis=dict(title="Observations", range=[0, ymax]),
        height=640, margin=dict(b=200),
        updatemenus=_play_pause_menu(),
        sliders=_slider([{"label": l, "method": "animate",
                          "args": [[l], {"mode": "immediate"}]} for l in labels]))
    p = out_dir / "animation2_torque_by_wear_bin.html"
    fig.write_html(str(p), include_plotlyjs=True, full_html=True); paths.append(p)

    return [str(x) for x in paths]


# ----------------------------------------------------------------------------
# Stage 8: Export, and the one function Flask calls
# ----------------------------------------------------------------------------
def run_pipeline(make_animation_files=True):
    OUT_TABLES.mkdir(parents=True, exist_ok=True)
    raw = load_data()
    std, conv = standardize_data(raw)
    filtered = filter_data(std)
    clean, report = clean_data(filtered)
    report.update(conv)
    report.update({
        "rows_in_original_dataset": int(len(raw)),
        "rows_after_filter": int(len(filtered)),
        "filter": UNIQUE_FILTER["description"],
        "filter_applied_at_stage": "3 (after standardizing, before cleaning)",
    })
    results = analyze_data(clean)
    static_paths = make_static_plots(clean)
    anim_paths = make_animations(clean) if make_animation_files else []

    clean.to_csv(CLEAN_PATH, index=False)
    (OUT_TABLES / "cleaning_summary.json").write_text(json.dumps(report, indent=2))
    (OUT_TABLES / "statistics.json").write_text(json.dumps(results, indent=2))
    return {"cleaning": report, "results": results,
            "static_graphs": static_paths, "animations": anim_paths,
            "preview": clean.head(10).to_dict(orient="records")}


if __name__ == "__main__":
    try:
        out = run_pipeline()
        print(json.dumps(out["cleaning"], indent=2))
    except PipelineError as e:
        print("Pipeline error:", e)
