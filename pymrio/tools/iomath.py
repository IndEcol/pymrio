"""Mathematical functions for input output calculations.

All methods here should follow the functional programming paradigm

Note:
----
To avoid namespace pollution everything here starts with calc_

"""

import typing
import warnings
from collections import namedtuple

import numpy as np
import pandas as pd

import pymrio.tools.ioutil as ioutil


def _align_axis(data, labels, axis=0):
    """Align a labeled operand, rejecting missing, extra, or ambiguous labels."""
    current = data.axes[axis]
    if not current.is_unique or not labels.is_unique:
        raise ValueError("Labels must be unique for labeled matrix calculations")
    if current.equals(labels):
        return data
    positions = current.get_indexer(labels)
    if len(current) != len(labels) or (positions < 0).any():
        unexpected = np.ones(len(current), dtype=bool)
        unexpected[positions[positions >= 0]] = False
        raise ValueError(
            f"Labels do not match: missing {list(labels[positions < 0])}, unexpected {list(current[unexpected])}"
        )
    return data.reindex(labels, axis=axis)


def _align_vector(vector, labels=None):
    """Convert an output vector to NumPy after aligning its labels when available."""
    if isinstance(vector, (pd.DataFrame, pd.Series)):
        if isinstance(vector, pd.DataFrame) and vector.shape[1] != 1:
            raise ValueError("An output vector DataFrame must have exactly one column")
        if labels is not None:
            vector = _align_axis(vector, labels)
        return vector.to_numpy()
    return vector


def calc_x(Z, Y):
    """Calculate the industry output x from the Z and Y matrix.

    industry output (x) = flows (sum_columns(Z)) + final demand (sum_columns(Y))

    Parameters
    ----------
    Z : pandas.DataFrame or numpy.array
        Symmetric input output table (flows)
    Y : pandas.DataFrame or numpy.array
        final demand with categories (1.order) for each country (2.order)

    Returns
    -------
    pandas.DataFrame or numpy.array
        Industry output x as column vector
        The type is determined by the type of Z. If DataFrame index as Z

    """
    if isinstance(Z, pd.DataFrame) and isinstance(Y, pd.DataFrame):
        Y = _align_axis(Y, Z.index)
    x = np.reshape(np.sum(np.hstack((Z, Y)), 1), (-1, 1))
    if type(Z) is pd.DataFrame:
        x = pd.DataFrame(x, index=Z.index, columns=["indout"])
    if type(x) is pd.Series:
        x = pd.DataFrame(x)
    if type(x) is pd.DataFrame:
        x.columns = ["indout"]
    return x


def calc_x_from_L(L, y):
    """Calculate the industry output x from L and a y vector.

    x = Ly

    The industry output x is computed from a demand vector y

    Parameters
    ----------
    L : pandas.DataFrame or numpy.array
        Symmetric input output Leontief table
    y : pandas.DataFrame or numpy.array
        a column vector of the total final demand

    Returns
    -------
    pandas.DataFrame or numpy.array
        Industry output x as column vector
        The type is determined by the type of L. If DataFrame index as L

    """
    x = L.dot(y)
    if type(x) is pd.Series:
        x = pd.DataFrame(x)
    if type(x) is pd.DataFrame:
        x.columns = ["indout"]
    return x


def calc_Z(A, x):
    """Calculate the Z matrix (flows) from A and x.

    A = Z / x[None, :]  =>  Z = A * x[None, :]

    By definition, the coefficient matrix A is basically the normalized flows
    So Z is just derived from A by un-normalizing using the industrial output x

    Parameters
    ----------
    A : pandas.DataFrame or numpy.array
        Symmetric input output table (coefficients)
    x : pandas.DataFrame or numpy.array
        Industry output column vector

    Returns
    -------
    pandas.DataFrame or numpy.array
        Symmetric input output table (flows) Z
        The type is determined by the type of A.
        If DataFrame index/columns as A

    """
    x = _align_vector(x, A.columns if isinstance(A, pd.DataFrame) else None)
    x = x.reshape((1, -1))  # use numpy broadcasting - much faster
    # (but has to ensure that x is a row vector)
    # old mathematical form:
    # return A.dot(np.diagflat(x))
    if type(A) is pd.DataFrame:
        return pd.DataFrame(A.to_numpy() * x, index=A.index, columns=A.columns)
    return A * x


def calc_A(Z, x):
    """Calculate the A matrix (coefficients) from Z and x.

    A is a normalized version of the industrial flows Z

    Parameters
    ----------
    Z : pandas.DataFrame or numpy.array
        Symmetric input output table (flows)
    x : pandas.DataFrame or numpy.array
        Industry output column vector

    Returns
    -------
    pandas.DataFrame or numpy.array
        Symmetric input output table (coefficients) A
        The type is determined by the type of Z.
        If DataFrame index/columns as Z

    """
    x = _align_vector(x, Z.columns if isinstance(Z, pd.DataFrame) else None)
    if (type(x) is not np.ndarray) and (x == 0):
        recix = 0
    else:
        with warnings.catch_warnings():
            # catch the divide by zero warning
            # we deal wit that by setting to 0 afterwards
            warnings.simplefilter("ignore")
            recix = 1 / x
        recix[recix == np.inf] = 0
        recix = recix.reshape((1, -1))
    # use numpy broadcasting - factor ten faster
    # Mathematical form - slow
    # return Z.dot(np.diagflat(recix))
    if type(Z) is pd.DataFrame:
        return pd.DataFrame(Z.to_numpy() * recix, index=Z.index, columns=Z.columns)
    return Z * recix


def calc_B(Z, x):
    """Calculate the B matrix (coefficients) from Z and x.

    B is a normalized version of the industrial flows of the
    transpose of Z, which quantifies the input to downstream
    sectors.

    Parameters
    ----------
    Z : pandas.DataFrame or numpy.array
        Symmetric input output table (flows)
    x : pandas.DataFrame or numpy.array
        Industry output column vector

    Returns
    -------
    pandas.DataFrame or numpy.array
        Symmetric input output table (coefficients) As
        The type is determined by the type of Z.
        If DataFrame index/columns as Z

    """
    x = _align_vector(x, Z.index if isinstance(Z, pd.DataFrame) else None)
    if (type(x) is not np.ndarray) and (x == 0):
        recix = 0
    else:
        with warnings.catch_warnings():
            # catch the divide by zero warning
            # we deal wit that by setting to 0 afterwards
            warnings.simplefilter("ignore")
            recix = 1 / x
        recix[recix == np.inf] = 0
        recix = recix.reshape((1, -1))
    # use numpy broadcasting - factor ten faster
    # Mathematical form - slow
    # return np.diagflat(recix).dot(Z)
    if type(Z) is pd.DataFrame:
        return pd.DataFrame(
            np.transpose(np.transpose(Z.values) * recix),
            index=Z.index,
            columns=Z.columns,
        )
    return np.transpose(np.transpose(Z) * recix)


def calc_L(A):
    """Calculate the Leontief L from A.

    L = inverse matrix of (I - A)

    Where I is an identity matrix of same shape as A

    Comes from:
        x = Ax + y  =>  (I-A)x = y
    Where:
        A: coefficient input () - output () table
        x: output vector
        y: final demand vector

    Hence, L allows to derive a required output vector x for a given demand y

    Parameters
    ----------
    A : pandas.DataFrame or numpy.array
        Symmetric input output table (coefficients)

    Returns
    -------
    pandas.DataFrame or numpy.array
        Leontief input output table L
        The type is determined by the type of A.
        If DataFrame index/columns as A

    """
    I = np.eye(A.shape[0])  # noqa
    if type(A) is pd.DataFrame:
        columns = A.columns
        A = _align_axis(A, A.index, axis=1)
        return pd.DataFrame(np.linalg.inv(I - A), index=A.index, columns=A.columns).reindex(columns=columns)
    return np.linalg.inv(I - A)


def calc_G(B, L=None, x=None):
    """Calculate the Ghosh inverse matrix G.

    Either from B (high computation effort) or from Leontief
    matrix L and x (low computation effort).

    G = inverse matrix of (I - B) = hat(x)^{-1} * L * hat(x)

    where I is an identity matrix of same shape as B, and hat(x) is the diagonal
    matrix with values of x on the diagonal.

    Parameters
    ----------
    B : pandas.DataFrame or numpy.array
        Symmetric input output table (coefficients)
    L : pandas.DataFrame or numpy.array, optional
        Leontief inverse, used together with x instead of inverting I - B.
    x : pandas.DataFrame, pandas.Series or numpy.array, optional
        Industry output vector, required when L is given.

    Returns
    -------
    pandas.DataFrame or numpy.array
        Ghosh input output table G
        The type is determined by the type of B.
        If DataFrame index/columns as B

    """
    # if L has already been calculated, then G can be derived from it
    # with low computational cost.
    if L is not None and x is not None:
        x_rows = np.asarray(_align_vector(x, L.index if isinstance(L, pd.DataFrame) else None)).reshape((-1, 1))
        x_columns = np.asarray(_align_vector(x, L.columns if isinstance(L, pd.DataFrame) else None)).reshape((1, -1))
        with np.errstate(divide="ignore"):
            recix = 1 / x_rows
        recix[recix == np.inf] = 0
        if type(L) is pd.DataFrame:
            return pd.DataFrame(
                recix * L.to_numpy() * x_columns,
                index=L.index,
                columns=L.columns,
            )
        return recix * L * x_columns
    # calculation of the inverse of I-As has a high computational cost.
    I = np.eye(B.shape[0])  # noqa
    if type(B) is pd.DataFrame:
        return calc_L(B)
    return np.linalg.inv(I - B)  # G = inverse matrix of (I - B)


def calc_S(F, x):
    """Calculate extensions/factor inputs coefficients.

    Parameters
    ----------
    F : pandas.DataFrame or numpy.array
        Total direct impacts
    x : pandas.DataFrame or numpy.array
        Industry output column vector

    Returns
    -------
    pandas.DataFrame or numpy.array
        Direct impact coefficients S
        The type is determined by the type of F.
        If DataFrame index/columns as F

    """
    return calc_A(F, x)


def calc_S_Y(F_Y, y):
    """Calculate extensions/factor inputs coefficients for the final demand.

    Notes
    -----
    F_Y will be restricted to the item available in y for the calculation. This
    allows to use a subset of Y (just some regions for example) to be used for
    the calculations. Only works when using pandas DataFrames/Series.


    Parameters
    ----------
    F_Y : pandas.DataFrame or numpy.array
         Final demand impacts
    y : pandas.DataFrame or numpy.array
        Final demand column vector (e.g. mrio.Y.sum())

    Returns
    -------
    pandas.DataFrame or numpy.array
        Direct impact coefficients of final demand S_Y
        The type is determined by the type of F.
        If DataFrame index/columns as F

    """
    if isinstance(F_Y, pd.DataFrame) and isinstance(y, (pd.Series, pd.DataFrame)):
        F_Y_calc = F_Y.loc[:, y.index]
    else:
        F_Y_calc = F_Y
    return calc_A(F_Y_calc, y)


def calc_F(S, x):
    """Calculate total direct impacts from the impact coefficients.

    Parameters
    ----------
    S : pandas.DataFrame or numpy.array
        Direct impact coefficients S
    x : pandas.DataFrame or numpy.array
        Industry output column vector

    Returns
    -------
    pandas.DataFrame or numpy.array
        Total direct impacts F
        The type is determined by the type of S.
        If DataFrame index/columns as S

    """
    return calc_Z(S, x)


def calc_F_Y(S_Y, y):
    """Calc total direct impacts from the impact coefficients of final demand.

    Notes
    -----
    S_Y will be restricted to the item available in y for the calculation. This
    allows to use a subset of Y (just some regions for example) to be used for
    the calculations. Only works when using pandas DataFrames/Series.

    Parameters
    ----------
    S_Y : pandas.DataFrame or numpy.array
        Direct impact coefficients of final demand
    y : pandas.DataFrame or numpy.array
        Final demand column vector (e.g. mrio.Y.sum())

    Returns
    -------
    pandas.DataFrame or numpy.array
        Total direct impacts of final demand F_Y
        The type is determined by the type of S_Y.
        If DataFrame index/columns as S_Y

    """
    if isinstance(S_Y, pd.DataFrame) and isinstance(y, (pd.Series, pd.DataFrame)):
        S_Y_calc = S_Y.loc[:, y.index]
    else:
        S_Y_calc = S_Y

    return calc_Z(S_Y_calc, y)


def calc_M(S, L):
    """Calculate multipliers of the extensions.

    Parameters
    ----------
    L : pandas.DataFrame or numpy.array
        Leontief input output table L
    S : pandas.DataFrame or numpy.array
        Direct impact coefficients

    Returns
    -------
    pandas.DataFrame or numpy.array
        Multipliers M
        The type is determined by the type of S.
        If DataFrame index/columns as S

    """
    return S.dot(L)


def calc_M_down(S, G):
    """Calculate downstream multipliers of the extensions.

    M_down = S * ( G^T - I )

    Where I is an identity matrix of same shape as G

    Parameters
    ----------
    G : pandas.DataFrame or numpy.array
        Ghosh input output table G
    S : pandas.DataFrame or numpy.array
        Direct impact coefficients

    Returns
    -------
    pandas.DataFrame or numpy.array
        Downstream multipliers M
        The type is determined by the type of S.
        If DataFrame index/columns as S

    """
    if isinstance(G, pd.DataFrame):
        G = _align_axis(G, G.index, axis=1)
    return S.dot(np.transpose(G) - np.eye(G.shape[0]))


def calc_e(M, Y):
    """Calculate total impacts for a final-demand matrix or vector.

    Computes e = M Y, applying total requirement multipliers to final demand.

    Parameters
    ----------
    M : pandas.DataFrame or numpy.ndarray
        Total requirement multipliers, with stressors or impact categories in
        rows and producing industries (region-sector pairs) in columns.
    Y : pandas.DataFrame, pandas.Series or numpy.ndarray
        Final demand with producing industries in rows. A matrix has one column
        per final-demand category or consuming region; a vector represents one
        demand scenario or the sum across final-demand columns.

    Returns
    -------
    pandas.DataFrame, pandas.Series or numpy.ndarray
        Total impacts, with one row per stressor or impact category. A matrix Y
        gives one result column per demand column; a vector Y gives a vector
        of impacts. For pandas operands, the result retains M's row labels and
        Y's column labels, when present.

    Notes
    -----
    Pandas operands align the producing-industry labels before multiplication;
    their label sets must match. NumPy operands are matched by position.
    Use calc_accounts to additionally disaggregate consumption by demanded
    sector and calculate production, import and export accounts.

    Examples
    --------
    >>> import numpy as np
    >>> M = np.array([[2.0, 3.0], [5.0, 7.0]])
    >>> Y = np.array([[10.0, 20.0], [30.0, 40.0]])
    >>> calc_e(M, Y)
    array([[110., 160.],
           [260., 380.]])
    >>> calc_e(M, Y.sum(axis=1))
    array([270., 640.])

    """
    return M.dot(Y)


def recalc_M(S, D_cba, Y):
    """Calculate Multipliers based on footprints.

    Parameters
    ----------
    D_cba : pandas.DataFrame or numpy array
        Footprint per sector and country
    Y : pandas.DataFrame or numpy array
        Final demand: aggregated across categories or just one category, one
        column per country. This will be diagonalized per country block.
        The diagonolized form must be invertable for this method to work.

    Returns
    -------
    pandas.DataFrame or numpy.array
        Multipliers M
        The type is determined by the type of D_cba.
        If DataFrame index/columns as D_cba
    """
    Y_diag = ioutil.diagonalize_columns_to_sectors(Y)
    Y_inv = np.linalg.inv(Y_diag)
    if isinstance(D_cba, pd.DataFrame):
        Y_inv = pd.DataFrame(Y_inv, index=Y_diag.columns, columns=Y_diag.index)
    M = D_cba.dot(Y_inv)
    if type(D_cba) is pd.DataFrame:
        M = _align_axis(M, D_cba.columns, axis=1)

    return M


def calc_x_diag(L, Y):
    """Calculate the industry output needed for each column of the diagonalized Y.

    Equal to ``L @ diagonalize_columns_to_sectors(Y)``.

    Parameters
    ----------
    L : pandas.DataFrame
        Leontief input output table L
    Y : pandas.DataFrame
        Final demand: aggregated across categories or just one category, one
        column per country. Shape: rows as L, Y with just region names

    Returns
    -------
    pandas.DataFrame
        Rows as L, columns (region, sector) of the consuming region and the
        demanded sector
    """
    if isinstance(Y.columns, pd.MultiIndex):
        raise ValueError("Column index of Y can not be a MultiIndex - aggregate the columns")
    sectors = Y.index.get_level_values("sector").unique()
    nr_sectors = len(sectors)
    if (
        Y.index.equals(L.columns)
        and Y.shape[0] % nr_sectors == 0
        and np.array_equal(Y.index.get_level_values("sector"), np.tile(sectors, Y.shape[0] // nr_sectors))
    ):
        # Same as L @ diagonalize_columns_to_sectors(Y), one sector at a time.
        # Each column of the diagonalized Y is zero outside one sector, so the
        # dense product would do nr_sectors times the work.
        L_by_sector = L.to_numpy().reshape(L.shape[0], -1, nr_sectors)
        Y_by_sector = Y.to_numpy().reshape(-1, nr_sectors, Y.shape[1])
        return pd.DataFrame(
            np.einsum("irs,rsc->ics", L_by_sector, Y_by_sector, optimize=True).reshape(L.shape[0], -1),
            index=L.index,
            columns=pd.MultiIndex.from_product([Y.columns, sectors], names=[*Y.columns.names, "sector"]),
        )
    return L @ ioutil.diagonalize_columns_to_sectors(Y)


def _calc_traded(S, x_diag, D_cba):
    """Return D_imp = S @ x_trade and x_exp, the row sums of x_trade (x_diag without its domestic blocks).

    D_imp is D_cba minus the domestic block products, about 2/nr_regions of the work.
    Entries where that difference falls below TAU of the domestic magnitude (cancellation,
    an exact zero) or is not finite are recomputed from the traded part directly.
    Only for float64; other dtypes take the direct path.
    """
    TAU = 1e-2  # the difference adds a relative error of about eps / TAU
    row_reg = x_diag.index.get_level_values(0)
    col_reg = x_diag.columns.get_level_values(0)
    xd = x_diag.to_numpy()
    cba = D_cba.to_numpy()
    if isinstance(S, pd.DataFrame) and set(S.columns) == set(x_diag.index):
        Sn = (S if S.columns.equals(x_diag.index) else S.reindex(columns=x_diag.index)).to_numpy()
    else:
        Sn = None
    if Sn is None or not row_reg.unique().isin(col_reg).all() or not all(a.dtype == np.float64 for a in (Sn, xd, cba)):
        x_trade = ioutil.set_dom_block(x_diag, value=0)
        return pd.DataFrame(S @ x_trade), x_trade.sum(axis=1)

    D_imp = cba.copy()
    x_exp = np.empty(len(xd), dtype=xd.dtype)
    for reg in row_reg.unique():
        rows = np.asarray(row_reg == reg)
        cols = np.flatnonzero(col_reg == reg)
        x_rows = xd[rows]
        dom = x_rows[:, cols]
        x_rows[:, cols] = 0
        exp = x_rows.sum(axis=1)
        x_exp[rows] = exp if np.isfinite(exp).all() else np.nansum(x_rows, axis=1)  # pandas sums skip NaN
        S_reg = Sn[:, rows]
        D_imp[:, cols] -= S_reg @ dom
        imp = D_imp[:, cols]
        # a non-finite domestic entry must not reach D_imp, where it is set to zero
        bad = (np.abs(imp) < TAU * (np.abs(S_reg) @ np.abs(dom))) | ~np.isfinite(imp)
        if bad.any():
            stressors = np.flatnonzero(bad.any(axis=1))
            redo = cols[bad.any(axis=0)]
            x_redo = xd[:, redo]
            x_redo[rows] = 0
            D_imp[np.ix_(stressors, redo)] = Sn[stressors] @ x_redo
    return (
        pd.DataFrame(D_imp, index=D_cba.index, columns=D_cba.columns),
        pd.Series(x_exp, index=x_diag.index),
    )


# module level named tuples (with matching names) so that results can be pickled
Accounts = namedtuple("Accounts", "D_cba D_pba D_imp D_exp")
GrossTrade = namedtuple("GrossTrade", "bilat_flows totals")


def calc_accounts(S, L, Y, x_diag=None):
    """Calculate sector specific cba and pba based accounts, imp and exp accounts.

    The total industry output x for the calculation
    is recalculated from L and y

    Parameters
    ----------
    L : pandas.DataFrame
        Leontief input output table L
    S : pandas.DataFrame
        Direct impact coefficients
    Y : pandas.DataFrame
        Final demand: aggregated across categories or just one category, one
        column per country. Shape: rows as L, Y with just region names
    x_diag : pandas.DataFrame, optional
        calc_x_diag(L, Y), to reuse it across extensions; L and Y are then not
        used for it. Calculated if None.

    Returns
    -------
    namedtuple
        Accounts(D_cba, D_pba, D_imp, D_exp). The accounts can be accessed
        by name (e.g. ``result.D_cba``) or unpacked like a tuple.

        Format: D_row x L_col (=nr_countries*nr_sectors)

        - D_cba        Footprint per sector and country
        - D_pba       Total factor use per producing sector and country
        - D_imp       Factor use abroad to satisfy final demand in the consuming
                      country, attributed to its demanded sectors
        - D_exp       Factor use per producing sector and country to satisfy
                      final demand in all other countries
    """
    if x_diag is None:
        x_diag = calc_x_diag(L, Y)
    elif not x_diag.index.equals(L.index):
        raise ValueError("x_diag must be calc_x_diag(L, Y): its index differs from L")

    x_tot = x_diag.sum(axis=1)

    D_cba = pd.DataFrame(S @ x_diag)

    # D_pba = S.dot(np.diagflat(x_tot))
    # faster broadcasted calculation:
    # NB: D_pba columns might be different to D_cba columns if Y include "regions"
    # which are not in the core. This happens for example for statistical discrepancy
    # in the OECD tables. It is "theoretically" possible to calculate footprints for
    # these "regions", but not PBA accounts.
    D_pba = calc_F(S, x_tot)

    # the traded accounts use x_diag with the domestic industry output set to zero
    D_imp, x_exp = _calc_traded(S, x_diag, D_cba)

    # D_exp = S.dot(np.diagflat(x_exp))
    # faster broadcasted version:
    D_exp = calc_F(S, x_exp)

    return Accounts(D_cba, D_pba, D_imp, D_exp)


def calc_gross_trade(Z: pd.DataFrame, Y: pd.DataFrame) -> typing.NamedTuple(
    "gross_trade", [("bilat_flows", pd.DataFrame), ("totals", pd.DataFrame)]
):
    """Calculate the gross bilateral trade flows and totals.

    These are the entries of Z and Y with the domestic blocks set to 0.

    Notes
    -----
    This only works for DataFrame representation of Z and Y following the
    standard pymrio structure (regions on Multiindex level 0 or named 'region',
    sectors/categories on Multiindex level 1 or named 'sector').

    Parameters
    ----------
    Z : pandas.DataFrame
        Symmetric input output table (flows)
    Y : pandas.DataFrame
        final demand with regions (multiindex level 1) and categories (level 2)

    Returns
    -------
    namedtuple (with two DataFrames)
        A NamedTuple with two fields:

            - bilat_flows: df with rows: exporting country and sector,
              columns: importing countries
            - totals: df with gross total imports and exports per sector
              and region

    """
    Z_trade_blocks = ioutil.set_dom_block(Z, value=0)
    Y_trade_blocks = ioutil.set_dom_block(Y, value=0)

    level_spec_Z = "region" if "region" in Z.columns.names else 0
    level_spec_Y = "region" if "region" in Y.columns.names else 0
    Z_trade_agg = Z_trade_blocks.T.groupby(level=level_spec_Z, sort=False).agg("sum").T
    Y_trade_agg = Y_trade_blocks.T.groupby(level=level_spec_Y, sort=False).agg("sum").T

    # Y can cover only some of the regions in Z (or extra pseudo-regions):
    # align on all regions, keeping the order of Z, before adding.
    regions = Z_trade_agg.columns.append(Y_trade_agg.columns.difference(Z_trade_agg.columns, sort=False))
    x_bilat = Z_trade_agg.reindex(columns=regions, fill_value=0) + Y_trade_agg.reindex(columns=regions, fill_value=0)

    level_spec_x = "sector" if "sector" in x_bilat.index.names else 1
    gross_imports = pd.DataFrame(
        x_bilat.groupby(level=level_spec_x, sort=False).agg("sum").stack().swaplevel(),
        columns=["imports"],
    )
    gross_exports = pd.DataFrame(x_bilat.sum(axis=1), columns=["exports"])

    # gross_exports first as the swaplevel in gross_imports rearanges sectors!
    gross_totals = gross_exports.join(gross_imports)

    return GrossTrade(x_bilat, gross_totals)
