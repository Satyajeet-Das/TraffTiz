"""Generate the report's tables and figures from the experiment results.

    python report/make_assets.py          # needs results/m9 and results/m9b

Every number in the generated tables is read from a result file, so none is
typed by hand. Output goes to report/generated/.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.text import Text  # noqa: E402

from optitraffic.evaluation import plots  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "generated"
M9, M9B = ROOT / "results" / "m9", ROOT / "results" / "m9b"

SCENARIOS = {
    "low": "Low", "medium": "Medium", "high": "High", "ns_dominant": "NS dominant",
    "ew_dominant": "EW dominant", "changing": "Changing",
}
FIRST = {  # controller -> column heading, first experiment
    "adaptive": "Adaptive", "queue_proportional": "Queue-prop.",
    "fixed_calibrated": "Fixed calib.", "fixed_equal": "Fixed equal",
}
SECOND = {
    "adaptive_own_green": "Adap.\\ (OG)", "adaptive": "Adap.\\ (CS)",
    "queue_proportional_own_green": "QP (OG)", "queue_proportional": "QP (CS)",
    "actuated": "Actuated", "fixed_calibrated": "Fixed cal.", "fixed_equal": "Fixed eq.",
}
SOLVERS = {
    "gradient_descent": "Gradient descent", "projected_gradient": "Projected gradient",
    "momentum": "Momentum", "newton": "Newton", "bfgs": "BFGS",
    "conjugate_gradient": "Conjugate gradient", "subgradient": "Subgradient",
}
PRIMARY = "avg_total_wait_s"


def table(name: str, spec: str, head: list[str], rows: list[list[str]]) -> None:
    lines = [f"\\begin{{tabular}}{{{spec}}}", "\\toprule", " & ".join(head) + " \\\\", "\\midrule"]
    lines += [" & ".join(row) + " \\\\" for row in rows]
    lines += ["\\bottomrule", "\\end{tabular}"]
    (OUT / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def signed(value: float, digits: int = 2) -> str:
    return f"${value:+.{digits}f}$"


def p_text(p: float) -> str:
    return "$<0.001$" if p < 0.001 else f"${p:.3f}$"


def waiting_table(name, means, columns, metric, digits=1, interval=True, higher=False):
    part = means[means.metric == metric].set_index(["scenario", "controller"])
    rows = []
    for scenario, label in SCENARIOS.items():
        values = part.loc[scenario].loc[list(columns), "mean"]
        best = round(values.max() if higher else values.min(), digits)
        row = [label]
        for controller in columns:
            item = part.loc[(scenario, controller)]
            text = f"{item['mean']:.{digits}f}"
            if round(item["mean"], digits) == best:
                text = f"\\mathbf{{{text}}}"
            if interval:
                half = (item.ci_high - item.ci_low) / 2
                text += f"{{\\scriptstyle\\,\\pm {half:.1f}}}"
            row.append(f"${text}$")
        rows.append(row)
    table(name, "l" + "r" * len(columns), ["Scenario", *columns.values()], rows)


def paired_table(name, summary, baselines):
    part = summary[summary.metric == PRIMARY].set_index(["baseline", "scenario"])
    rows = []
    for baseline, title in baselines.items():
        rows.append([f"\\multicolumn{{6}}{{l}}{{\\textit{{versus {title}}}}}"])
        for scenario, label in SCENARIOS.items():
            r = part.loc[(baseline, scenario)]
            verdict = {"better": "better", "worse": "worse",
                       "no clear difference": "---"}[r.verdict]
            rows.append([
                "\\quad " + label, signed(r.mean_difference),
                f"$[{r.ci_low:+.2f},\\,{r.ci_high:+.2f}]$", signed(r.percent, 1),
                p_text(r.p_holm), verdict,
            ])
    lines = ["\\begin{longtable}{lrcrrl}"]
    head = ("Scenario & Difference (s) & 95\\% interval & \\% & $p$ (Holm) & Verdict "
            "\\\\\n\\midrule")
    caption = ("Waiting per vehicle: proposed controller minus each baseline in the second "
               "experiment, paired over 20 seeds. Negative values favour the proposed "
               "controller.")
    lines += [f"\\caption{{{caption}}}\\label{{tab:paired-full}}\\\\", "\\toprule", head,
              "\\endfirsthead", "\\toprule", head, "\\endhead", "\\bottomrule", "\\endfoot"]
    for row in rows:
        lines.append(" & ".join(row) + " \\\\")
    lines.append("\\end{longtable}")
    (OUT / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def result_tables() -> None:
    first = pd.read_csv(M9 / "means.csv")
    second = pd.read_csv(M9B / "means.csv")
    summary = pd.read_csv(M9B / "summary.csv")
    waiting_table("wait_m9", first, FIRST, PRIMARY)
    waiting_table("wait_m9b", second, SECOND, PRIMARY)
    for metric, digits, higher in (
        ("worst_approach_delay_s", 1, False), ("avg_queue_veh", 1, False),
        ("stops_per_vehicle", 2, False), ("throughput_veh", 0, True),
        ("avg_delay_s", 1, False), ("avg_insertion_delay_s", 1, False),
    ):
        waiting_table(f"{metric}_m9b", second, SECOND, metric, digits, False, higher)
    paired_table("paired_m9b", summary, {
        "adaptive": "the original adaptive controller (CS)",
        "queue_proportional_own_green": "queue-proportional (OG)",
        "queue_proportional": "queue-proportional (CS)",
        "fixed_calibrated": "the calibrated fixed signal",
        "fixed_equal": "the equal-split fixed signal",
        "actuated": "the actuated signal",
    })

    tally = []
    names = {
        "adaptive": "Original adaptive (CS)", "queue_proportional_own_green": "Queue-prop.\\ (OG)",
        "queue_proportional": "Queue-prop.\\ (CS)", "fixed_calibrated": "Fixed calibrated",
        "fixed_equal": "Fixed equal", "actuated": "Actuated",
    }
    primary = summary[summary.metric == PRIMARY]
    for baseline, title in names.items():
        v = primary[primary.baseline == baseline].verdict.value_counts()
        tally.append([title, str(v.get("better", 0)), str(v.get("worse", 0)),
                      str(v.get("no clear difference", 0))])
    table("tally_m9b", "lccc", ["Baseline", "Better", "Worse", "Not clear"], tally)

    ablation = pd.read_csv(M9B / "ablation" / "means.csv").set_index("scenario")
    effects = pd.read_csv(M9B / "ablation" / "summary.csv").set_index(["comparison", "scenario"])
    rows = []
    for scenario, label in SCENARIOS.items():
        row = [label] + [f"${ablation.loc[scenario, c]:.1f}$" for c in (
            "adaptive", "own_green_old_settings",
            "cycle_start_new_settings", "adaptive_own_green")]
        for comparison in ("measurement, at old settings", "measurement, at new settings"):
            r = effects.loc[(comparison, scenario)]
            star = "" if r.p_holm < 0.05 else "^{\\dagger}"
            row.append(f"${r.mean_difference:+.1f}{star}$")
        rows.append(row)
    table("ablation", "lrrrrrr", [
        "Scenario", "CS, old", "OG, old", "CS, new", "OG, new", "$\\Delta$ old", "$\\Delta$ new",
    ], rows)

    cycles = pd.read_csv(M9B / "cycles.csv")
    measured = cycles[(cycles.start_s >= 600)
                      & cycles.controller.isin(["adaptive", "adaptive_own_green"])]
    g = measured.groupby(["scenario", "controller"])[
        ["queue_ns", "queue_ew", "green_ns", "green_ew"]].mean()
    rows = []
    for scenario, label in SCENARIOS.items():
        a, b = g.loc[(scenario, "adaptive")], g.loc[(scenario, "adaptive_own_green")]
        rows.append([label, f"{a.queue_ns:.1f} / {a.queue_ew:.1f}",
                     f"{b.queue_ns:.1f} / {b.queue_ew:.1f}",
                     f"{a.green_ns:.1f} / {a.green_ew:.1f}",
                     f"{b.green_ns:.1f} / {b.green_ew:.1f}"])
    table("queues", "lcccc",
          ["Scenario", "Queue, CS", "Queue, OG", "Green, CS", "Green, OG"], rows)


def _stacked(top: str, bottom: str) -> str:
    """A two-line column heading, for narrow columns."""
    return f"\\shortstack{{{top}\\\\{bottom}}}"


def solver_tables() -> None:
    t1 = pd.read_csv(M9 / "solvers" / "t1_summary.csv")
    names = {**SOLVERS, "sgd (100 it.)": "SGD, 100 it.", "sgd (500 it.)": "SGD, 500 it."}
    objective = {"J": "$J$", "J_ns": "$J_{\\mathrm{ns}}$", "expected J": "$\\mathbb{E}J$"}
    rows = [[
        objective[r.problem], names[r.solver], f"{r.converged}/{r.problems}",
        f"{r.iterations_median:g}", f"{r.iterations_max:g}", f"{r.runtime_ms_median:.2f}",
        f"{r.integer_plan_optimal:g}/{r.problems}",
    ] for r in t1.itertuples()]
    table("t1", "llrrrrr", [
        "Obj.", "Method", "Converged", "Med.\\ it.", "Max it.", "Med.\\ ms", "Optimal plan",
    ], rows)

    t2 = pd.read_csv(M9 / "solvers" / "t2_summary.csv").set_index(["solver", "rho"])
    rows = []
    for solver, label in SOLVERS.items():
        if solver not in t2.index.get_level_values(0):
            continue
        row = [label]
        for rho in (1, 10, 100):
            r = t2.loc[(solver, rho)]
            failed = int(r.problems - r.converged)
            note = f" ({failed} failed)" if failed else ""
            row.append(f"{r.iterations_median:g}{note}")
        rows.append(row)
    violation = t2.groupby(level="rho")["violation_s_median"].first()
    rows.append(["\\midrule Median violation $r$ (s)"]
                + [f"{violation.loc[rho]:.2f}" for rho in (1, 10, 100)])
    table("t2", "lrrr", ["Method", "$\\rho=1$", "$\\rho=10$", "$\\rho=100$"], rows)

    t3 = pd.read_csv(M9 / "solvers" / "t3_summary.csv")
    rows = []
    for solver, label in SOLVERS.items():
        part = t3[t3.solver == solver]
        if part.empty:
            continue
        row = [label]
        for problem, n, condition in (
            ("quadratic", 10, 10), ("quadratic", 10, 100),
            ("rosenbrock", 2, None), ("rosenbrock", 5, None),
        ):
            m = part[(part.problem == problem) & (part.n == n)]
            if condition is not None:
                m = m[m.condition == condition]
            row.append("---" if m.empty else f"{m.iterations_median.iloc[0]:g}")
        rows.append(row)
    table("t3", "lrrrr", [
        "Method", _stacked("Quad.", "$\\kappa=10$"), _stacked("Quad.", "$\\kappa=100$"),
        _stacked("Rosen.", "$n=2$"), _stacked("Rosen.", "$n=5$"),
    ], rows)


TEXT_SCALE = 1.3
_original_save = plots._save


def _readable_save(figure, path):
    """Enlarge all text so that it stays legible at page width."""
    if figure.get_supxlabel().startswith("Adaptive"):
        figure.supxlabel("Difference in waiting per vehicle (s)", fontsize=9)
    for text in figure.findobj(Text):
        text.set_fontsize(text.get_fontsize() * TEXT_SCALE)
    return _original_save(figure, path)


plots._save = _readable_save


def save(figure, name: str) -> None:
    figure.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    plt.close(figure)


def figures() -> None:
    labels9 = {
        "fixed_equal": "Fixed equal", "fixed_calibrated": "Fixed calibrated",
        "queue_proportional": "Queue-proportional", "adaptive": "Adaptive",
    }
    labels9b = {
        "fixed_equal": "Fixed equal", "fixed_calibrated": "Fixed calibrated",
        "queue_proportional": "Queue-prop. (CS)",
        "queue_proportional_own_green": "Queue-prop. (OG)", "actuated": "Actuated",
        "adaptive": "Adaptive (CS)", "adaptive_own_green": "Adaptive (OG)",
    }
    for folder, tag, labels, proposed in (
        (M9, "m9", labels9, "adaptive"), (M9B, "m9b", labels9b, "adaptive_own_green"),
    ):
        means = pd.read_csv(folder / "means.csv")
        summary = pd.read_csv(folder / "summary.csv")
        plots.controller_means(means, PRIMARY, OUT / f"means_{tag}.pdf", labels, proposed)
        plots.paired_differences(summary, PRIMARY, OUT / f"paired_{tag}.pdf", labels, proposed)
    plots.sensitivity(
        pd.read_csv(M9B / "tuning" / "adaptive_own_green" / "settings.csv"),
        OUT / "sensitivity.pdf", "beta", "window_s", "Adaptive (OG)",
        {"beta": 0.1, "window_s": 180.0},
    )
    plots.convergence(pd.read_csv(M9 / "solvers" / "t1_curves.csv"), OUT / "convergence.pdf")
    plots.conditioning(pd.read_csv(M9 / "solvers" / "t2_summary.csv"), OUT / "conditioning.pdf")

    # One run before and after the correction, on the same traffic.
    cycles = pd.read_csv(M9B / "cycles.csv")
    plots._style()
    figure, axes = plt.subplots(2, 2, figsize=(10, 5), sharex=True, sharey="row",
                                layout="constrained")
    plt.rcParams["font.size"] = 11
    for column, (controller, title) in enumerate((
        ("adaptive", "Cycle-start measurement"), ("adaptive_own_green", "Own-green measurement"),
    )):
        part = cycles[(cycles.scenario == "high") & (cycles.controller == controller)
                      & (cycles.seed == 201) & cycles.valid]
        for row, (prefix, ylabel) in enumerate((("queue", "Queue used (veh)"),
                                                ("green", "Effective green (s)"))):
            axis = axes[row, column]
            for phase, label, colour, style in (
                ("ns", "North–South", plots.SERIES[0], "-"),
                ("ew", "East–West", plots.SERIES[1], "--"),
            ):
                axis.plot(part.start_s, part[f"{prefix}_{phase}"], color=colour,
                          linestyle=style, linewidth=1.5, label=label)
            axis.axvspan(0, 600, color="#f0f0ee", zorder=0)
            if column == 0:
                axis.set_ylabel(ylabel)
        axes[0, column].set_title(title)
        axes[1, column].set_xlabel("Simulation time (s)")
    axes[0, 0].legend(frameon=False, ncols=2)
    save(figure, "timeseries")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    result_tables()
    solver_tables()
    figures()
    print(f"{len(list(OUT.glob('*.tex')))} tables and {len(list(OUT.glob('*.pdf')))} "
          f"figures in {OUT}")


if __name__ == "__main__":
    main()
