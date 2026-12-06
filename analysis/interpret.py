"""
Plain-language interpretations built from the computed results.
Every number comes from statistics.json / cleaning_summary.json - nothing is hard-coded.
"""
import math

from analysis.pipeline import WEAR, TORQUE, SPEED

UNITS = {WEAR: "min", TORQUE: "Nm", SPEED: "rpm"}
NAMES = {WEAR: "tool wear", TORQUE: "torque", SPEED: "rotational speed"}


def _strength(r):
    a = abs(r)
    for limit, word in ((0.2, "very weak"), (0.4, "weak"), (0.6, "moderate"), (0.8, "strong")):
        if a < limit:
            return word
    return "very strong"


def describe_text(col, d):
    u, name = UNITS[col], NAMES[col]
    gap = d["mean"] - d["median"]
    if abs(gap) <= 0.05 * d["std"]:
        center = (f"The mean ({d['mean']:.2f} {u}) and median ({d['median']:.2f} {u}) are close, "
                  f"so either describes a typical {name} value well.")
    elif gap > 0:
        center = (f"The mean ({d['mean']:.2f} {u}) is above the median ({d['median']:.2f} {u}), "
                  f"so some high values pull the average up.")
    else:
        center = (f"The mean ({d['mean']:.2f} {u}) is below the median ({d['median']:.2f} {u}), "
                  f"so some low values pull the average down.")

    sk = d["skewness"]
    if sk is None or (isinstance(sk, float) and math.isnan(sk)):
        shape = "Skewness is undefined because the variable is constant."
    elif abs(sk) < 0.5:
        shape = f"Skewness is {sk:.2f}, so the distribution is roughly symmetric."
    elif sk > 0:
        shape = f"Skewness is {sk:.2f}: the distribution has a longer tail toward high values."
    else:
        shape = f"Skewness is {sk:.2f}: the distribution has a longer tail toward low values."

    pct = 100 * d["outliers_flagged"] / d["count"]
    spread = (f"The standard deviation is {d['std']:.2f} {u} (variance {d['variance']:.2f} {u}\u00b2) "
              f"and the interquartile range is {d['iqr']:.2f} {u}.")
    outl = (f"The IQR rule flags {d['outliers_flagged']} of {d['count']} observations ({pct:.1f}%) "
            f"outside [{d['outlier_low_fence']:.2f}, {d['outlier_high_fence']:.2f}] {u}. "
            f"A flag marks an unusual value; it does not by itself show a fault or a sensor error.")
    return f"{center} {shape} {spread} {outl}"


def correlation_text(label, r):
    if r is None:
        return "No coefficient was computed because one of the variables is constant."
    direction = "negative" if r < 0 else "positive"
    return (f"Pearson r = {r:.3f}: a {_strength(r)} {direction} linear association. "
            f"Pearson only measures straight-line association and is affected by extreme values; "
            f"it does not show that one variable causes the other.")


def group_text(groups):
    labels = list(groups)
    if len(labels) < 2:
        return "Two groups are needed for a comparison."
    out = []
    g0, g1 = groups[labels[0]], groups[labels[1]]
    if "count" in g0 and "count" in g1 and "note" in (g0 | g1):
        n0, n1 = g0["count"], g1["count"]
        return (f"One group has too few observations for statistics (n = {n0} and {n1}). "
                f"Choose a filter that keeps enough failures, or report this limitation.")
    n0, n1 = g0[TORQUE]["count"], g1[TORQUE]["count"]
    sizes = f"{labels[0]} has n = {n0} observations and {labels[1]} has n = {n1}."
    if max(n0, n1) > 3 * min(n0, n1):
        sizes += " The groups are very unequal in size, so compare medians and spreads with care."
    out.append(sizes)
    for col in (WEAR, TORQUE, SPEED):
        a, b = g0[col], g1[col]
        diff = b["mean"] - a["mean"]
        out.append(f"Mean {NAMES[col]}: {a['mean']:.2f} {UNITS[col]} vs {b['mean']:.2f} {UNITS[col]} "
                   f"(difference {diff:+.2f} {UNITS[col]}).")
    out.append("These are differences within this observed sample. They describe association, "
               "not cause, and the data is synthetic.")
    return " ".join(out)


def build_interpretations(results, cleaning):
    desc = {col: describe_text(col, d) for col, d in results["descriptive"].items()}
    corr = {k: correlation_text(k, v) for k, v in results["correlation"].items() if k != "method"}
    groups = group_text(results["group_comparison"])
    c = cleaning
    ledger = (f"Started with {c['rows_in_original_dataset']} rows. The filter ({c['filter']}) kept "
              f"{c['rows_after_filter']}. Cleaning removed {c['rows_removed_missing']} rows with missing "
              f"required values and {c['rows_removed_duplicates']} duplicates, and excluded "
              f"{c['invalid_values_flagged']} rows with invalid values, leaving {c['final_row_count']} "
              f"observations for every result on this page.")
    torque_speed = f"{TORQUE} vs {SPEED}"
    return {
        "descriptive": desc,
        "correlation": corr,
        "groups": groups,
        "cleaning": ledger,
        "graph1": desc[WEAR],
        "graph2": groups,
        "graph3": corr.get(torque_speed, ""),
    }
