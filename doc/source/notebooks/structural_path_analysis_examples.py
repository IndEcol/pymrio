# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.15.0
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Structural path analysis: visual explanation and result presentation

# %% [markdown]
# This notebook complements the [structural path analysis reference](../structural_path_analysis.rst).
# The first part illustrates the mathematics on a three-industry toy economy, small
# enough to check every number by hand. The second part applies the analysis to
# EXIOBASE 3 and shows common ways of presenting the results.
#
# All figures use pandas and matplotlib directly on the returned DataFrames;
# pymrio does not provide a separate plotting API for structural paths.

# %%
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import pymrio

# %% [markdown]
# ## Part 1: the mathematics on a toy economy

# %% [markdown]
# The economy has three industries. Food production uses farm products and power,
# farming uses power, and power production uses some of its own output.
# Columns of `A` are the purchasing industries, rows the suppliers. `S` holds the
# direct CO2 intensity per unit output, and households buy 100 units of food.

# %%
industries = ["farm", "power", "food"]
A = pd.DataFrame(
    [
        [0.0, 0.0, 0.3],
        [0.1, 0.05, 0.2],
        [0.0, 0.0, 0.0],
    ],
    index=industries,
    columns=industries,
)
S = pd.Series([2.0, 5.0, 0.5], index=industries, name="CO2")
y = pd.Series([0.0, 0.0, 100.0], index=industries, name="households")
A

# %% [markdown]
# The footprint $s(I-A)^{-1}y$ expands into production layers
# $sy + sAy + sA^2y + \dots$. Each layer is the sum of individual paths.
# A path $(i_0, i_1, \dots, i_k)$ starts at the industry delivering to final demand
# and steps upstream; its contribution is
# $y_{i_0} \, a_{i_1 i_0} \cdots a_{i_k i_{k-1}} \, s_{i_k}$.

# %%
toy = pymrio.calc_spa(A, S, y, max_depth=2, top_n=None)
toy.paths

# %% [markdown]
# Summing the paths at each depth reproduces the exact layers $sA^ky$, which
# `calc_spa` reports independently in `tiers`:

# %%
check = pd.DataFrame(
    {
        "sum of paths": toy.paths.groupby("depth").contribution.sum(),
        "s A^k y": [S @ np.linalg.matrix_power(A.to_numpy(), k) @ y for k in range(3)],
        "tiers": toy.tiers.iloc[:, 0],
    }
)
check

# %% [markdown]
# The tree below draws every path up to depth 2. Edges carry the input coefficient
# $a$, and each node shows the contribution of the path ending there: the demand
# at the root multiplied by all coefficients along the way and by the direct
# intensity of the last industry. The power sector appears twice in a row
# because it supplies itself.


# %%
def draw_path_tree(result, A, retained=None, ax=None):
    """Draw all paths of a one-consumer SPA result as a tree.

    Paths missing from `retained` (a set of path tuples) are greyed out.
    """
    contribution = dict(zip(result.paths.path, result.paths.contribution))
    paths = sorted(contribution, key=lambda p: (len(p), p))
    position, next_leaf = {}, [0]

    def place(path):
        children = [p for p in paths if len(p) == len(path) + 1 and p[:-1] == path]
        for child in children:
            place(child)
        if children:
            x = np.mean([position[c][0] for c in children])
        else:
            x, next_leaf[0] = next_leaf[0], next_leaf[0] + 1
        position[path] = (x, -len(path))

    for root in (p for p in paths if len(p) == 1):
        place(root)

    ax = ax or plt.gca()
    scale = max(abs(v) for v in contribution.values())
    for path, (x, level) in position.items():
        kept = retained is None or path in retained
        if len(path) > 1:
            parent_x, parent_level = position[path[:-1]]
            ax.plot([parent_x, x], [parent_level, level], color="0.6", zorder=0)
            ax.text(
                (parent_x + x) / 2,
                (parent_level + level) / 2,
                f"a={A.loc[path[-1], path[-2]]:g}",
                ha="center",
                fontsize=8,
                color="tab:blue",
                bbox={"fc": "white", "ec": "none", "pad": 0.5},
            )
        color = plt.cm.Oranges(0.15 + 0.7 * abs(contribution[path]) / scale) if kept else "0.9"
        ax.scatter(x, level, s=1500, color=color, edgecolor="0.3", zorder=2)
        ax.text(x, level, f"{path[-1]}\n{contribution[path]:.3g}", ha="center", va="center", fontsize=8)
    for depth, value in result.tiers.iloc[:, 0].items():
        formula = "s·y" if depth == 0 else f"s·A{'' if depth == 1 else f'^{depth}'}·y"
        ax.text(-0.8, -depth - 1, f"depth {depth}\n{formula} = {value:.3g}", ha="right", va="center", fontsize=9)
    ax.set_xlim(-2.2, next_leaf[0] - 0.4)
    ax.set_ylim(-len(result.tiers) - 0.6, -0.4)
    ax.axis("off")
    return ax


fig, ax = plt.subplots(figsize=(8, 4))
draw_path_tree(toy, A, ax=ax)
ax.set_title(f"All paths to depth 2 for 100 units of food (total footprint {toy.totals.total.iloc[0]:.4g})")

# %% [markdown]
# The depth-limited paths sum to 230; the remaining 1.1 is produced in deeper
# layers and reported as `depth_residual`. A `cutoff` drops individual paths
# below a threshold. With `cutoff=10`, the path food ← power ← power (5) is no
# longer reported, and its contribution moves to `omitted`:

# %%
pruned = pymrio.calc_spa(A, S, y, max_depth=2, cutoff=10, top_n=None)
fig, ax = plt.subplots(figsize=(8, 4))
draw_path_tree(toy, A, retained=set(pruned.paths.path), ax=ax)
ax.set_title("Paths below cutoff=10 (grey) are not reported")
pruned.totals.T

# %% [markdown]
# The search does not simply discard industries with a small direct impact: farm
# and power could hide large upstream emissions. A branch is skipped only when an
# upper bound for all of its descendants within `max_depth` is below the cutoff
# (see the reference page for the bound).

# %% [markdown]
# ## Part 2: presenting results with EXIOBASE 3

# %% [markdown]
# We use EXIOBASE 3 in the industry by industry classification for the year
# 2022. The download function gets the requested release from Zenodo and skips
# files which are already present. Pinning the version keeps the analysis
# reproducible when new releases appear. Adjust the folder to your system.

# %%
exio_folder = Path("~/Downloads/exiobase3").expanduser()
pymrio.download_exiobase3(exio_folder / "3.11.2", years=2022, system="ixi", version="3.11.2")
exio = pymrio.parse_exiobase3(exio_folder / "3.11.2" / "IOT_2022_ixi.zip")
exio.calc_all()

# %% [markdown]
# We analyse fossil CO2 from combustion embodied in the consumption of German
# households. Industry names in EXIOBASE are long, so we use a small helper
# to shorten them in figure labels.

# %%
indicator = "CO2 - combustion - air"
households = exio.Y.loc[:, [("DE", "Final consumption expenditure by households")]]


def short(industry, width=42):
    """Abbreviate a (region, sector) label for figures."""
    region, sector = industry
    return f"{region}: {sector if len(sector) <= width else sector[: width - 1] + '…'}"


def path_label(path):
    """Join a path from the final producer towards upstream suppliers."""
    return " ← ".join(short(industry) for industry in path)


# %% [markdown]
# ### Production layers

# %% [markdown]
# `tiers` contains the exact layer totals independent of the path search. To look
# deep into the supply chain without enumerating paths, set a very high cutoff;
# the search then stops at the first node while the tiers remain exact.

# %%
layers = exio.calc_spa("air_emissions", indicator, Y=households, max_depth=20, cutoff=1e15)
tiers = layers.tiers.iloc[:, 0] / 1e9
total = layers.totals.total.iloc[0] / 1e9

fig, ax = plt.subplots(figsize=(8, 3.5))
ax.bar(tiers.index, tiers, color="tab:orange", label="layer $sA^ky$")
ax.set_xlabel("depth $k$ (intermediate transactions)")
ax.set_ylabel("Mt CO2")
share = ax.twinx()
share.plot(tiers.index, tiers.cumsum() / total * 100, marker=".", color="tab:blue", label="cumulative share")
share.set_ylabel("cumulative share of footprint (%)")
share.set_ylim(0, 105)
fig.legend(loc="center right", bbox_to_anchor=(0.88, 0.5), frameon=False)
ax.set_title(f"CO2 footprint of German households: {total:.0f} Mt by production layer")

# %% [markdown]
# Direct production for final demand (depth 0) accounts for 29% of the footprint
# and the first upstream layer for another 26%. The remaining 45% sits two or
# more layers upstream, and layers beyond depth 5 still add about 6%. The
# `depth_residual` of a search quantifies this tail.

# %% [markdown]
# ### Ranked paths

# %%
result = exio.calc_spa("air_emissions", indicator, Y=households, max_depth=5, top_n=20, max_nodes=50_000_000)
result.totals.T


# %%
def plot_ranked(result, ax=None, max_depth=4):
    """Plot ranked paths as horizontal bars, coloured by depth."""
    ax = ax or plt.gca()
    paths = result.paths.iloc[::-1]
    color = {depth: plt.cm.viridis(depth / max_depth) for depth in range(max_depth + 1)}
    ax.barh([path_label(p) for p in paths.path], paths.share_of_total * 100, color=paths.depth.map(color))
    depths = sorted(paths.depth.unique())
    handles = [plt.Rectangle((0, 0), 1, 1, color=color[depth]) for depth in depths]
    ax.legend(handles, [f"depth {depth}" for depth in depths], frameon=False, loc="lower right")
    ax.set_xlabel("share of footprint (%)")
    ax.tick_params(axis="y", labelsize=8)
    ax.set_title(f"Top {len(paths)} supply-chain paths cover {result.totals.coverage.iloc[0]:.0%} of the footprint")
    return ax


fig, ax = plt.subplots(figsize=(9, 7))
plot_ranked(result, ax=ax)

# %% [markdown]
# The ranking is dominated by direct purchases from emission-intensive industries,
# such as electricity, fuels, and transport. The upstream paths mostly lead to
# coal power, purchased via retail, hotels, real estate, and electricity
# distribution, which also links to Czech coal and Dutch gas power. Even a
# depth-5 search returns no deeper path among
# the top 20: individual long chains are small, although together the deeper
# layers are large. The remaining 80% is spread over a very large number of
# small chains.

# %% [markdown]
# ### Coverage versus number of paths

# %% [markdown]
# Ranked paths are sorted by absolute contribution, so a cumulative sum shows how
# many paths are needed to explain a given share of the footprint. Instead of
# a large `top_n`, a cutoff bounds the search here.

# %%
many = exio.calc_spa(
    "air_emissions", indicator, Y=households, max_depth=4, cutoff=2e7, top_n=None, max_nodes=50_000_000
)
coverage = many.paths.contribution.cumsum() / many.totals.total.iloc[0] * 100

fig, ax = plt.subplots(figsize=(7, 3.5))
ax.plot(np.arange(1, len(coverage) + 1), coverage)
ax.set_xscale("log")
ax.set_xlabel("number of paths (ranked)")
ax.set_ylabel("cumulative share of footprint (%)")
ax.set_title(f"{len(many.paths):,} paths above 20 kt CO2 within depth {many.max_depth}")
ax.grid(alpha=0.3)
many.totals.T

# %% [markdown]
# The curve is close to linear on the logarithmic axis: every tenfold increase in
# the number of paths adds roughly 15 percentage points. Structural paths are
# therefore best used to identify hotspots, while `tiers` and `totals` describe
# the footprint as a whole.

# %% [markdown]
# ### Path tree

# %% [markdown]
# An icicle chart displays the retained paths as a tree. Each row is a production
# layer; the width of a block is the contribution of that path plus all retained
# paths continuing upstream from it. Gaps below a block are the industry's own
# direct emissions.


# %%
def icicle(result, label_threshold, n_regions=6, ax=None):
    """Draw retained paths of one consumer as an icicle chart.

    The regions with the largest emissions get their own colour, others are grey.
    """
    contribution = dict(zip(result.paths.path, result.paths.contribution))
    nodes = {path[:k] for path in contribution for k in range(1, len(path) + 1)}
    width = {node: sum(v for p, v in contribution.items() if p[: len(node)] == node) for node in nodes}
    by_region = pd.Series({node[-1][0]: 0.0 for node in nodes})
    for path, value in contribution.items():
        by_region[path[-1][0]] += abs(value)
    main = by_region.nlargest(n_regions).index
    color = {region: plt.cm.tab10(i) if region in main else "0.75" for i, region in enumerate(by_region.index)}
    color.update({region: plt.cm.tab10(i) for i, region in enumerate(main)})
    ax = ax or plt.gca()

    def draw(prefix, start):
        depth = len(prefix)
        children = sorted((n for n in nodes if len(n) == depth + 1 and n[:depth] == prefix), key=lambda n: -width[n])
        for child in children:
            ax.barh(-depth, width[child], left=start, height=0.9, color=color[child[-1][0]], edgecolor="white")
            if width[child] > label_threshold:
                region, sector = child[-1]
                text = textwrap.shorten(sector, 44, placeholder="…")
                ax.text(
                    start + width[child] / 2,
                    -depth,
                    f"{region}\n" + textwrap.fill(text, 14),
                    ha="center",
                    va="center",
                    fontsize=7,
                )
            draw(child, start)
            start += width[child]

    draw((), 0)
    handles = [plt.Rectangle((0, 0), 1, 1, color=color[region]) for region in main]
    ax.legend(
        handles + [plt.Rectangle((0, 0), 1, 1, color="0.75")],
        [*main, "other"],
        frameon=False,
        loc="upper left",
        bbox_to_anchor=(1, 1),
        title="region of emission",
    )
    levels = result.paths.depth.max() + 1
    ax.set_yticks(-np.arange(levels), [f"depth {d}" for d in range(levels)])
    return ax


tree = exio.calc_spa(
    "air_emissions", indicator, Y=households, max_depth=3, cutoff=2e8, top_n=None, max_nodes=50_000_000
)
fig, ax = plt.subplots(figsize=(12, 5))
icicle(tree, label_threshold=8.5e9, ax=ax)
ax.xaxis.set_major_formatter(lambda value, _: f"{value / 1e9:.0f}")
ax.set_xlabel("Mt CO2 (block width: path and its retained upstream paths)")
ax.set_title(f"{len(tree.paths)} paths above 0.2 Mt CO2 ({tree.totals.coverage.iloc[0]:.0%} of the footprint)")

# %% [markdown]
# ### Exporting

# %% [markdown]
# The results are plain DataFrames. For spreadsheet tools, convert the path
# tuples to text before saving:

# %%
export = result.paths.copy()
export["path"] = export.path.map(lambda p: " <- ".join(f"{r}/{s}" for r, s in p))
export.head()
# export.to_csv("spa_paths.csv", index=False)


# %% [markdown]
# ## Part 3: deep supply chains of Belgian health care

# %% [markdown]
# Health services emit little particulate matter themselves. Their PM2.5
# footprint arises in the supply chains of medical products, materials, energy,
# and transport, often several tiers upstream and abroad. This makes it a good
# example of why the depth of a structural path analysis matters, and of how to
# check which results are robust.
#
# EXIOBASE reports PM2.5 from combustion, from several industrial processes, and
# from waste in separate rows. Intensities are linear in emissions, so the rows
# can be summed into one indicator and analysed with the standalone
# `pymrio.calc_spa` function.

# %%
air = exio.air_emissions
pm25_rows = [row for row in air.S.index if row.startswith("PM2.5")]
assert air.unit.loc[pm25_rows, "unit"].nunique() == 1  # all in kg
pm25 = air.S.loc[pm25_rows].sum().rename("PM2.5")
co2 = air.S.loc[indicator]

# %% [markdown]
# The demand bundle is the purchase of Belgian health services by Belgian final
# consumers: households, government, and non-profit institutions. All other
# industry rows are zero, but their supply chains remain part of the system.

# %%
health = ("BE", "Health and social work (85)")


def health_demand(io):
    """Belgian final demand for Belgian health services, as one bundle."""
    demand = pd.Series(0.0, index=io.Y.index, name="BE health care")
    demand[health] = io.Y.loc[health, "BE"].sum()
    return demand


health_y = health_demand(exio)
print(f"Final demand: {health_y.sum() / 1e3:.1f} bn EUR")

# %% [markdown]
# ### How deep do the impacts reach?

# %% [markdown]
# The exact tier totals show how far upstream the footprint arises. We compare
# the PM2.5 and CO2 footprints of Belgian health care with the CO2 footprint
# of German households from Part 2.

# %%
cases = {
    "DE households, CO2": layers,
    "BE health care, CO2": pymrio.calc_spa(exio.A, co2, health_y, max_depth=20, cutoff=1e30),
    "BE health care, PM2.5": pymrio.calc_spa(exio.A, pm25, health_y, max_depth=20, cutoff=1e30),
}
cumulative = pd.DataFrame(
    {name: case.tiers.iloc[:, 0].cumsum() / case.totals.total.iloc[0] * 100 for name, case in cases.items()}
)

fig, ax = plt.subplots(figsize=(7, 3.5))
cumulative.loc[:10].plot(ax=ax, marker=".")
ax.set_xlabel("depth $k$ (intermediate transactions)")
ax.set_ylabel("cumulative share of footprint (%)")
ax.set_ylim(0, 100)
ax.grid(alpha=0.3)
ax.legend(frameon=False)
ax.set_title("Share of the footprint within a given depth")
cumulative.loc[:6].round(1)

# %% [markdown]
# Only 2% of the PM2.5 footprint of Belgian health care is emitted by the health
# sector itself, and the direct suppliers add less than a fifth. More than half
# arises three or more tiers upstream, and a search limited to depth 4 misses a
# fifth of the footprint. For the CO2 of the same demand the profile is less
# extreme, and the household CO2 footprint is much more concentrated in the
# first two tiers. The required search depth thus depends on both the demand
# and the indicator; the tier profile is a cheap way to choose it.

# %% [markdown]
# ### Hotspot paths

# %%
pm_paths = pymrio.calc_spa(exio.A, pm25, health_y, max_depth=6, top_n=15, max_nodes=50_000_000)
pm_paths.totals.T

# %%
fig, ax = plt.subplots(figsize=(9, 6.5))
plot_ranked(pm_paths, ax=ax)

# %% [markdown]
# The largest single paths are purchases from manufacturing in India and the
# rest of the world (WF, mainly Africa): furniture and other manufactured goods
# (NACE 36), and rubber and plastic products. Chemicals, plastics, fertiliser,
# and electricity follow, partly via a further supplier. Together, however, the
# 15 largest paths explain only 16% of the footprint.

# %% [markdown]
# ### Exact attribution versus paths

# %% [markdown]
# Where emissions occur can be calculated exactly, without enumerating paths:
# the emissions in each industry are its intensity multiplied by its output
# required for the demand, $s \circ (Ly)$. Comparing this with the emissions
# located at the end of retained paths shows what a path list can and cannot
# show. Here we retain all paths of at least 100 kg up to depth 6.

# %%
occurs = pm25 * (exio.L @ health_y)
found = pymrio.calc_spa(exio.A, pm25, health_y, max_depth=6, cutoff=100, top_n=None, max_nodes=100_000_000)
in_paths = found.paths.groupby(found.paths.path.map(lambda p: p[-1][1])).contribution.sum()

by_sector = pd.DataFrame(
    {
        "exact": occurs.groupby(level="sector").sum(),
        "in retained paths": in_paths,
    }
).fillna(0)
by_sector = by_sector.nlargest(10, "exact") / occurs.sum() * 100

fig, ax = plt.subplots(figsize=(9, 4.5))
by_sector.iloc[::-1].plot.barh(ax=ax, color=["0.7", "tab:blue"], width=0.8)
ax.set_xlabel("share of PM2.5 footprint (%)")
ax.tick_params(axis="y", labelsize=8)
ax.legend(frameon=False, loc="lower right")
ax.set_title(
    f"Where PM2.5 is emitted: exact vs {len(found.paths):,} paths ≥ 100 kg ({found.totals.coverage.iloc[0]:.0%})"
)

# %% [markdown]
# Sea and coastal shipping is the largest single source in the exact
# attribution (20%), yet not among the top 15 paths, and even 1,569 paths
# capture only about a third of it: almost every traded product is shipped, so
# these emissions are spread over a huge number of small, deep paths. The same
# holds for steel, coke, and coal power. Manufacturing of furniture and plastics,
# in contrast, is concentrated in a few large paths. A path ranking identifies concentrated hotspots; for the overall
# structure, use exact aggregates such as tiers and the attribution by
# emitting industry or region.

# %%
by_region = occurs.groupby(level="region").sum().nlargest(8) / occurs.sum() * 100
by_region.round(1).rename("share of PM2.5 footprint (%)").to_frame().T

# %% [markdown]
# ### Robustness of the results

# %% [markdown]
# **Search settings.** Path contributions are exact; the search settings only
# determine which paths are found. Increasing the depth from 4 to 6 adds deeper
# paths, but none large enough to enter the top 15. The ranking is therefore
# complete for the chosen cutoff, rather than an artefact of the depth limit.

# %%
shallow = pymrio.calc_spa(exio.A, pm25, health_y, max_depth=4, top_n=15, max_nodes=50_000_000)
identical = shallow.paths.path.tolist() == pm_paths.paths.path.tolist()
print(f"Top 15 identical for max_depth 4 and 6: {identical}")

# %% [markdown]
# **Data.** A footprint is only as good as the underlying tables, and recent
# years in particular are revised between releases. We repeat the analysis with
# the previous EXIOBASE release 3.10.1 for the same year.

# %%
pymrio.download_exiobase3(exio_folder / "3.10.1", years=2022, system="ixi", version="3.10.1")
previous = pymrio.parse_exiobase3(exio_folder / "3.10.1" / "IOT_2022_ixi.zip")
previous.calc_all()

previous_air = previous.air_emissions
previous_pm25 = previous_air.S.loc[[row for row in previous_air.S.index if row.startswith("PM2.5")]].sum()
previous_y = health_demand(previous)
previous_tiers = pymrio.calc_spa(previous.A, previous_pm25, previous_y, max_depth=20, cutoff=1e30)
previous_paths = pymrio.calc_spa(previous.A, previous_pm25, previous_y, max_depth=6, top_n=15, max_nodes=50_000_000)

# %%
releases = {
    "3.11.2": {"demand": health_y, "tiers": cases["BE health care, PM2.5"], "paths": pm_paths},
    "3.10.1": {"demand": previous_y, "tiers": previous_tiers, "paths": previous_paths},
}

fig, ax = plt.subplots(figsize=(7, 3.5))
for release, data in releases.items():
    tiers_release = data["tiers"].tiers.iloc[:11, 0]
    ax.plot(
        tiers_release.index,
        tiers_release.cumsum() / data["tiers"].totals.total.iloc[0] * 100,
        marker=".",
        label=f"EXIOBASE {release}",
    )
ax.set_xlabel("depth $k$ (intermediate transactions)")
ax.set_ylabel("cumulative share of footprint (%)")
ax.set_ylim(0, 100)
ax.grid(alpha=0.3)
ax.legend(frameon=False)
ax.set_title("PM2.5 footprint of Belgian health care by depth")


def summary(data):
    """Key figures of one release."""
    total = data["tiers"].totals.total.iloc[0]
    return {
        "final demand (bn EUR)": data["demand"].sum() / 1e3,
        "PM2.5 footprint (kt)": total / 1e6,
        "share at depth >= 2 (%)": 100 - data["tiers"].tiers.iloc[:2, 0].sum() / total * 100,
        "share at depth >= 4 (%)": 100 - data["tiers"].tiers.iloc[:4, 0].sum() / total * 100,
        "top 15 paths also in 3.11.2": len(set(data["paths"].paths.path) & set(pm_paths.paths.path)),
    }


pd.DataFrame({release: summary(data) for release, data in releases.items()}).round(1)


# %% [markdown]
# The two releases differ considerably for 2022: final demand, total footprint,
# and the emitting sectors were revised. Nevertheless, both show the same
# structure: very little direct emission and most of the footprint two or more
# tiers upstream. The individual hotspot paths, in contrast, differ completely:
# none of the top 15 paths of release 3.10.1 is among those of 3.11.2.
#
# This suggests a pragmatic reading of structural path results: the depth
# profile and the dominance of upstream tiers are robust findings, while single
# paths are hypotheses about hotspots. Before drawing conclusions from them,
# check their stability across releases, years, or databases, and complement
# them with exact aggregates.
