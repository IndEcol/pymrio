"""Create the WIOD 2016 mock files.

The mock follows the layout of the WIOD 2016 release tables
(WIOTyyyy_Nov16_ROW.xlsb) and socio-economic accounts, for 3 countries plus
the rest of the world and 4 sectors. Only the labels follow WIOD, all numbers
are synthetic (random, balanced so that output equals inputs plus value
added).

Run this script from any folder to recreate the files next to it.
"""

from pathlib import Path

import numpy as np
import pandas as pd

REGIONS = ["CHN", "DEU", "USA", "ROW"]
SECTORS = [
    ("A01", "Crop and animal production, hunting and related service activities"),
    ("C10-C12", "Manufacture of food products, beverages and tobacco products"),
    ("D35", "Electricity, gas, steam and air conditioning supply"),
    ("U", "Activities of extraterritorial organizations and bodies"),
]
FD_CATEGORIES = [
    ("CONS_h", "Final consumption expenditure by households"),
    ("CONS_np", "Final consumption expenditure by non-profit organisations serving households (NPISH)"),
    ("CONS_g", "Final consumption expenditure by government"),
    ("GFCF", "Gross fixed capital formation"),
    ("INVEN", "Changes in inventories and valuables"),
]
INPUTS = [
    ("II_fob", "Total intermediate consumption", "r65"),
    ("TXSP", "taxes less subsidies on products", "r66"),
    ("EXP_adj", "Cif/ fob adjustments on exports", "r67"),
    ("PURR", "Direct purchases abroad by residents", "r68"),
    ("PURNR", "Purchases on the domestic territory by non-residents", "r69"),
    ("VA", "Value added at basic prices", "r70"),
    ("IntTTM", "International Transport Margins", "r71"),
    ("GO", "Output at basic prices", "r73"),
]
YEAR = 2014


def make_wiot(rng):
    """Return the WIOD 2016 table as a DataFrame without header/index."""
    nr_sec = len(SECTORS)
    nr_z = len(REGIONS) * nr_sec
    nr_y = len(REGIONS) * len(FD_CATEGORIES)

    Z = rng.uniform(0, 10, (nr_z, nr_z)).round(3)
    Z[:, [nr_sec - 1 + nr_sec * rr for rr in range(len(REGIONS))]] = 0  # sector U without inputs
    Y = rng.uniform(5, 50, (nr_z, nr_y)).round(3)
    Y[:, 1 :: len(FD_CATEGORIES)] = 0  # no NPISH consumption
    x = Z.sum(axis=1) + Y.sum(axis=1)

    inputs_z = np.zeros((len(INPUTS), nr_z))
    inputs_z[0] = Z.sum(axis=0)
    inputs_z[1] = rng.uniform(0, 2, nr_z).round(3)
    inputs_z[6] = rng.uniform(0, 1, nr_z).round(3)
    inputs_z[5] = x - inputs_z[:5].sum(axis=0) - inputs_z[6]
    inputs_z[7] = x
    inputs_y = np.zeros((len(INPUTS), nr_y))
    inputs_y[1] = rng.uniform(0, 3, nr_y).round(3)
    inputs_y[3] = rng.uniform(0, 1, nr_y).round(3)
    inputs_y[7] = Y.sum(axis=0) + inputs_y[:7].sum(axis=0)
    if (inputs_z[5] <= 0).any():
        raise ValueError("Negative value added in the mock")

    nr_cols = 4 + nr_z + nr_y + 1
    table = np.full((6 + nr_z + len(INPUTS), nr_cols), None, dtype=object)
    table[0:4, 0] = [
        "Intercountry Input-Output Table",
        "3 countries, in current prices",
        "(industry-by-industry)",
        "(millions of US$)",
    ]

    col = 4
    for region in REGIONS:
        for nr, (code, name) in enumerate(SECTORS):
            table[2:6, col] = [code, name, region, f"c{nr + 1}"]
            col += 1
    for region in REGIONS:
        for nr, (code, name) in enumerate(FD_CATEGORIES):
            table[2:6, col] = [code, name, region, f"c{nr_sec + nr + 1}"]
            col += 1
    table[2:6, col] = ["GO", "Total output", "TOT", f"c{nr_sec + len(FD_CATEGORIES) + 1}"]

    row = 6
    for region in REGIONS:
        for nr, (code, name) in enumerate(SECTORS):
            table[row, 0:4] = [code, name, region, f"r{nr + 1}"]
            row += 1
    for code, name, r_code in INPUTS:
        table[row, 0:4] = [code, name, "TOT", r_code]
        row += 1

    table[6 : 6 + nr_z, 4 : 4 + nr_z] = Z
    table[6 : 6 + nr_z, 4 + nr_z : 4 + nr_z + nr_y] = Y
    table[6 : 6 + nr_z, -1] = x
    table[6 + nr_z :, 4 : 4 + nr_z] = inputs_z
    table[6 + nr_z :, 4 + nr_z : 4 + nr_z + nr_y] = inputs_y
    table[6 + nr_z :, -1] = np.concatenate([inputs_z, inputs_y], axis=1).sum(axis=1)
    return pd.DataFrame(table)


def make_sea(rng):
    """Return the socio-economic accounts (DATA sheet)."""
    variables = {
        "EMP": (1, 100),
        "EMPE": (1, 80),
        "H_EMPE": (100, 2000),
        "VA": (1000, 5000),  # monetary data, not used by the parser
    }
    rows = []
    for country in REGIONS[:-1]:  # the SEA do not cover the rest of the world
        for variable, (low, high) in variables.items():
            for code, name in SECTORS:
                values = rng.uniform(low, high, 2).round(3)
                if country == "CHN" and variable in ["EMPE", "H_EMPE"]:
                    values[:] = np.nan  # missing in the WIOD 2016 SEA
                rows.append([country, variable, name, code, *values])
    return pd.DataFrame(rows, columns=["country", "variable", "description", "code", YEAR - 1, YEAR])


def main():
    """Write the mock files next to this script."""
    folder = Path(__file__).parent
    rng = np.random.default_rng(2016)
    make_wiot(rng).to_excel(folder / f"WIOT{YEAR}_Nov16_ROW.xlsx", sheet_name=str(YEAR), header=False, index=False)
    with pd.ExcelWriter(folder / "Socio_Economic_Accounts.xlsx") as writer:
        pd.DataFrame([["WIOD Socio Economic Accounts - mock data"]]).to_excel(
            writer, sheet_name="Notes", header=False, index=False
        )
        make_sea(rng).to_excel(writer, sheet_name="DATA", index=False)


if __name__ == "__main__":
    main()
