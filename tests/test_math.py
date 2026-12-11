"""test cases for all mathematical functions."""

import os
import pickle
import sys

import numpy as np
import numpy.testing as npt
import pandas as pd
import pandas.testing as pdt
import pytest

import pymrio

TESTPATH = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(TESTPATH, ".."))


# the function which should be tested here
from pymrio.tools.iomath import calc_A  # noqa
from pymrio.tools.iomath import calc_accounts  # noqa
from pymrio.tools.iomath import calc_B  # noqa
from pymrio.tools.iomath import calc_e  # noqa
from pymrio.tools.iomath import calc_F  # noqa
from pymrio.tools.iomath import calc_F_Y  # noqa
from pymrio.tools.iomath import calc_G  # noqa
from pymrio.tools.iomath import calc_gross_trade  # noqa
from pymrio.tools.iomath import calc_L  # noqa
from pymrio.tools.iomath import calc_M  # noqa
from pymrio.tools.iomath import calc_M_down  # noqa
from pymrio.tools.iomath import calc_S  # noqa
from pymrio.tools.iomath import calc_S_Y  # noqa
from pymrio.tools.iomath import calc_x  # noqa
from pymrio.tools.iomath import calc_x_diag  # noqa
from pymrio.tools.iomath import calc_x_from_L  # noqa
from pymrio.tools.iomath import calc_Z  # noqa
from pymrio.tools.ioutil import diagonalize_columns_to_sectors  # noqa
from pymrio.tools.ioutil import set_dom_block  # noqa


# test data
@pytest.fixture()
def td_IO_Data_Miller():
    """Test data from Miller et al.

    This data is from the chapter 2 of
    Input-output analysis: foundations and extensions -- Miller, Ronald E
    and Blair, Peter D -- 2009 (ISBN: 9780521517133)
    """

    class IO_Data_Miller:
        # Table 2.3 of the Book
        Z_arr = np.array([[150, 500], [200, 100]]).astype("float")
        Z_df = pd.DataFrame(
            data=Z_arr,
            index=["sec1", "sec2"],
            columns=["sec1", "sec2"],
        )

        # Table 2.4 of the Book
        A_arr = np.array([[0.15, 0.25], [0.20, 0.05]]).astype("float")
        A_df = pd.DataFrame(
            data=A_arr,
            index=["sec1", "sec2"],
            columns=["sec1", "sec2"],
        )

        # Table 2.3 of the Book
        fd_arr = np.array([[350], [1700]]).astype("float")
        fd_df = pd.DataFrame(
            data=fd_arr,
            index=["sec1", "sec2"],
            columns=["fi"],
        )

        # Table 2.3 of the Book
        x_arr = np.array([[1000], [2000]]).astype("float")
        x_df = pd.DataFrame(
            data=x_arr,
            index=["sec1", "sec2"],
            columns=["indout"],
        )

        # At the example following Table 2.3, additional
        # decimals where calculated
        L_arr = np.array([[1.25412541, 0.330033], [0.2640264, 1.12211221]]).astype("float")
        L_df = pd.DataFrame(
            data=L_arr,
            index=["sec1", "sec2"],
            columns=["sec1", "sec2"],
        )

        # Example epsilon from chapter 2, it uses the new x
        xnew_arr = np.array([[1247.5], [1841.6]]).astype("float")
        xnew_df = pd.DataFrame(
            data=xnew_arr,
            index=["sec1", "sec2"],
            columns=["indout"],
        )

        labcoeff_arr = np.array(
            [
                [0.3, 0.25],
            ]
        )
        labcoeff_df = pd.DataFrame(
            data=labcoeff_arr,
            index=["total labor"],
            columns=["sec1", "sec2"],
        )

        labtot_arr = np.array(
            [
                [374.25, 460.4],
            ]
        )  # .25 because of rounding
        labtot_df = pd.DataFrame(
            data=labtot_arr,
            index=["total labor"],
            columns=["sec1", "sec2"],
        )

    return IO_Data_Miller


@pytest.fixture()
def td_small_MRIO():
    """Small MRIO with three sectors and two regions.

    The testdata here just consists of pandas DataFrames, the functionality
    with numpy arrays gets tested with td_IO_Data_Miller.
    """

    class IO_Data:
        _sectors = ["sector1", "sector2", "sector3"]
        _regions = ["reg1", "reg2"]
        _Z_multiindex = pd.MultiIndex.from_product([_regions, _sectors], names=["region", "sector"])

        Z = pd.DataFrame(
            data=[
                [10, 5, 1, 6, 5, 7],
                [0, 2, 0, 0, 5, 3],
                [10, 3, 20, 4, 2, 0],
                [5, 0, 0, 1, 10, 9],
                [0, 10, 1, 0, 20, 1],
                [5, 0, 0, 1, 10, 10],
            ],
            index=_Z_multiindex,
            columns=_Z_multiindex,
            dtype=("float64"),
        )

        _categories = ["final demand"]
        _Y_multiindex = pd.MultiIndex.from_product([_regions, _categories], names=["region", "category"])
        Y = pd.DataFrame(
            data=[[14, 3], [2.5, 2.5], [13, 6], [5, 20], [10, 10], [3, 10]],
            index=_Z_multiindex,
            columns=_Y_multiindex,
            dtype=("float64"),
        )

        F = pd.DataFrame(
            data=[[20, 1, 42, 4, 20, 5], [5, 4, 11, 8, 2, 10]],
            index=["ext_type_1", "ext_type_2"],
            columns=_Z_multiindex,
            dtype=("float64"),
        )

        F_Y = pd.DataFrame(
            data=[[50, 10], [100, 20]],
            index=["ext_type_1", "ext_type_2"],
            columns=_Y_multiindex,
            dtype=("float64"),
        )

        S_Y = pd.DataFrame(
            data=[
                [1.0526315789473684, 0.1941747572815534],
                [2.1052631578947367, 0.3883495145631068],
            ],
            index=["ext_type_1", "ext_type_2"],
            columns=_Y_multiindex,
            dtype=("float64"),
        )

        A = pd.DataFrame(
            data=[
                [
                    0.19607843137254902,
                    0.3333333333333333,
                    0.017241379310344827,
                    0.12,
                    0.09615384615384616,
                    0.1794871794871795,
                ],  # noqa
                [
                    0.0,
                    0.13333333333333333,
                    0.0,
                    0.0,
                    0.09615384615384616,
                    0.07692307692307693,
                ],  # noqa
                [
                    0.19607843137254902,
                    0.2,
                    0.3448275862068966,
                    0.08,
                    0.038461538461538464,
                    0.0,
                ],  # noqa
                [
                    0.09803921568627451,
                    0.0,
                    0.0,
                    0.02,
                    0.19230769230769232,
                    0.23076923076923075,
                ],  # noqa
                [
                    0.0,
                    0.6666666666666666,
                    0.017241379310344827,
                    0.0,
                    0.38461538461538464,
                    0.02564102564102564,
                ],  # noqa
                [
                    0.09803921568627451,
                    0.0,
                    0.0,
                    0.02,
                    0.19230769230769232,
                    0.2564102564102564,
                ],  # noqa
            ],
            index=_Z_multiindex,
            columns=_Z_multiindex,
        )

        B = pd.DataFrame(
            data=[
                [
                    0.19607843,
                    0.09803922,
                    0.01960784,
                    0.11764706,
                    0.09803922,
                    0.1372549,
                ],  # noqa
                [0.0, 0.13333333, 0.0, 0.0, 0.33333333, 0.2],  # noqa
                [
                    0.17241379,
                    0.05172414,
                    0.34482759,
                    0.06896552,
                    0.03448276,
                    0.0,
                ],  # noqa
                [0.1, 0.0, 0.0, 0.02, 0.2, 0.18],  # noqa
                [0.0, 0.19230769, 0.01923077, 0.0, 0.38461538, 0.01923077],  # noqa
                [0.12820513, 0.0, 0.0, 0.02564103, 0.25641026, 0.25641026],
            ],
            index=_Z_multiindex,
            columns=_Z_multiindex,
        )

        L = pd.DataFrame(
            data=[
                [
                    1.3387146304736708,
                    0.9689762471208287,
                    0.05036622549592462,
                    0.17820960407435948,
                    0.5752019383714646,
                    0.4985179148178926,
                ],  # noqa
                [
                    0.02200779585580331,
                    1.3716472861392823,
                    0.0076800357678581885,
                    0.006557415453762468,
                    0.2698335633228079,
                    0.15854643902810828,
                ],  # noqa
                [
                    0.43290422861412026,
                    0.8627066565439678,
                    1.5492942759220427,
                    0.18491657196329184,
                    0.44027825642348534,
                    0.26630955082840885,
                ],  # noqa
                [
                    0.18799498787612925,
                    0.5244084722329316,
                    0.020254008037620782,
                    1.0542007368783255,
                    0.5816573175534603,
                    0.44685014763069275,
                ],  # noqa
                [
                    0.04400982046095892,
                    1.5325472495862535,
                    0.05259311578831879,
                    0.014602513642445088,
                    1.9545285794951548,
                    0.2410917825607805,
                ],  # noqa
                [
                    0.19294222439918532,
                    0.5382086951864299,
                    0.020787008249137116,
                    0.05562707205933412,
                    0.596964089068025,
                    1.4849251515157111,
                ],  # noqa
            ],
            index=_Z_multiindex,
            columns=_Z_multiindex,
        )

        G = pd.DataFrame(
            data=[
                [
                    1.33871463,
                    0.28499301,
                    0.05727924,
                    0.1747153,
                    0.58648041,
                    0.38121958,
                ],  # noqa
                [
                    0.07482651,
                    1.37164729,
                    0.02969614,
                    0.02185805,
                    0.93542302,
                    0.41222074,
                ],  # noqa
                [
                    0.38065717,
                    0.22311379,
                    1.54929428,
                    0.15941084,
                    0.39473223,
                    0.17907022,
                ],  # noqa
                [
                    0.19175489,
                    0.15732254,
                    0.02349465,
                    1.05420074,
                    0.60492361,
                    0.34854312,
                ],  # noqa
                [
                    0.04316348,
                    0.44208094,
                    0.05866155,
                    0.01404088,
                    1.95452858,
                    0.18081884,
                ],  # noqa
                [
                    0.25230906,
                    0.20700334,
                    0.03091401,
                    0.07131676,
                    0.79595212,
                    1.48492515,
                ],
            ],
            index=_Z_multiindex,
            columns=_Z_multiindex,
        )

        x = pd.DataFrame(
            data=[
                [51],
                [15],
                [58],
                [50],
                [52],
                [39],
            ],
            columns=["indout"],
            index=_Z_multiindex,
            dtype=("float64"),
        )
        S = pd.DataFrame(
            data=[
                [
                    0.39215686274509803,
                    0.06666666666666667,
                    0.7241379310344828,
                    0.08,
                    0.38461538461538464,
                    0.1282051282051282,
                ],  # noqa
                [
                    0.09803921568627451,
                    0.26666666666666666,
                    0.1896551724137931,
                    0.16,
                    0.038461538461538464,
                    0.2564102564102564,
                ],  # noqa
            ],
            index=["ext_type_1", "ext_type_2"],
            columns=_Z_multiindex,
        )

        M = pd.DataFrame(
            data=[
                [
                    0.896638324101429,
                    1.7965474933011258,
                    1.1666796580507097,
                    0.3013124703668342,
                    1.4371886818255364,
                    0.7177624711634629,
                ],  # noqa
                [
                    0.3004620527704837,
                    0.9052387706892087,
                    0.311411003349379,
                    0.23778766312079253,
                    0.5331560745059157,
                    0.6031791628984159,
                ],  # noqa
            ],
            index=["ext_type_1", "ext_type_2"],
            columns=_Z_multiindex,
        )

        M_down = pd.DataFrame(
            data=[
                [
                    0.48172779,
                    0.48999986,
                    0.74944707,
                    0.38438353,
                    0.48030952,
                    0.50914162,
                ],  # noqa
                [
                    0.26832875,
                    0.25724662,
                    0.28759602,
                    0.18651650,
                    0.21856841,
                    0.25216408,
                ],  # noqa
            ],
            index=["ext_type_1", "ext_type_2"],
            columns=_Z_multiindex,
        )

        D_cba = pd.DataFrame(
            data=[
                [
                    14.059498889254174,
                    18.863255551508175,
                    17.32012296814962,
                    8.71616437964097,
                    18.863255551508175,
                    14.17770265993889,
                ],  # noqa
                [
                    5.395407054390734,
                    7.594657671782178,
                    5.857880532237175,
                    5.657139420727301,
                    7.594657671782178,
                    7.900257649080434,
                ],  # noqa
            ],
            index=["ext_type_1", "ext_type_2"],
            columns=_Z_multiindex,
        )

        D_pba = pd.DataFrame(
            data=[
                [20.000000000000004, 1.0, 42.00000000000001, 4.0, 20.0, 5.0],  # noqa
                [5.000000000000001, 4.0, 11.0, 8.0, 1.9999999999999998, 10.0],  # noqa
            ],
            index=["ext_type_1", "ext_type_2"],
            columns=_Z_multiindex,
        )

        D_imp = pd.DataFrame(
            data=[
                [
                    1.2792573306446737,
                    10.499069649181388,
                    1.2752266807875912,
                    6.604374747509535,
                    8.364185902326788,
                    10.842115601865368,
                ],  # noqa
                [
                    2.054905005956757,
                    3.9151998960771452,
                    1.522271392125981,
                    1.743464577633809,
                    3.6794577757050337,
                    3.221508682410955,
                ],  # noqa
            ],
            index=["ext_type_1", "ext_type_2"],
            columns=_Z_multiindex,
        )

        D_exp = pd.DataFrame(
            data=[
                [
                    8.251832343364468,
                    0.5304113433404783,
                    17.02843256499675,
                    1.3307504334524414,
                    9.797226856351275,
                    1.9255763708099365,
                ],  # noqa
                [
                    2.062958085841117,
                    2.1216453733619134,
                    4.459827576546767,
                    2.6615008669048827,
                    0.9797226856351275,
                    3.851152741619873,
                ],  # noqa
            ],
            index=["ext_type_1", "ext_type_2"],
            columns=_Z_multiindex,
        )

    return IO_Data


def test_calc_x_df(td_IO_Data_Miller):
    """Test the calc_x_df function using the td_IO_Data_Miller fixture."""
    pdt.assert_frame_equal(td_IO_Data_Miller.x_df, calc_x(td_IO_Data_Miller.Z_df, td_IO_Data_Miller.fd_df))


def test_calc_x_arr(td_IO_Data_Miller):
    """Test the calculation of x array using the provided td_IO_Data_Miller fixture."""
    npt.assert_array_equal(
        td_IO_Data_Miller.x_arr,
        calc_x(td_IO_Data_Miller.Z_arr, td_IO_Data_Miller.fd_arr),
    )


def test_calc_Z_df(td_IO_Data_Miller):
    """Test that calc_Z returns the correct DataFrame for Miller IO data."""
    pdt.assert_frame_equal(td_IO_Data_Miller.Z_df, calc_Z(td_IO_Data_Miller.A_df, td_IO_Data_Miller.x_df))


def test_calc_Z_arr(td_IO_Data_Miller):
    """Test that calc_Z returns the correct array for Miller IO data."""
    npt.assert_array_equal(
        td_IO_Data_Miller.Z_arr,
        calc_Z(td_IO_Data_Miller.A_arr, td_IO_Data_Miller.x_arr),
    )


def test_calc_A_df(td_IO_Data_Miller):
    """Test that calc_A returns the correct DataFrame for Miller IO data."""
    pdt.assert_frame_equal(td_IO_Data_Miller.A_df, calc_A(td_IO_Data_Miller.Z_df, td_IO_Data_Miller.x_df))


def test_calc_A_arr(td_IO_Data_Miller):
    """Test that calc_A returns the expected array for given Z_arr and x_arr."""
    npt.assert_array_equal(
        td_IO_Data_Miller.A_arr,
        calc_A(td_IO_Data_Miller.Z_arr, td_IO_Data_Miller.x_arr),
    )


def test_calc_L_df(td_IO_Data_Miller):
    """Test that calc_L returns the expected DataFrame for given A_df."""
    pdt.assert_frame_equal(td_IO_Data_Miller.L_df, calc_L(td_IO_Data_Miller.A_df))


def test_calc_L_arr(td_IO_Data_Miller):
    """Test that calc_L returns the expected array for given A_arr."""
    npt.assert_allclose(td_IO_Data_Miller.L_arr, calc_L(td_IO_Data_Miller.A_arr), rtol=1e-5)


def test_calc_x_from_L_df(td_IO_Data_Miller):
    """Test that calc_x_from_L returns the expected DataFrame."""
    pdt.assert_frame_equal(
        td_IO_Data_Miller.x_df,
        calc_x_from_L(td_IO_Data_Miller.L_df, td_IO_Data_Miller.fd_df),
    )


def test_calc_x_from_L_arr(td_IO_Data_Miller):
    """Test that calc_x_from_L returns the expected array for given L_arr and fd_arr."""
    npt.assert_allclose(
        td_IO_Data_Miller.x_arr,
        calc_x_from_L(td_IO_Data_Miller.L_arr, td_IO_Data_Miller.fd_arr),
        rtol=1e-5,
    )


def test_calc_F_arr(td_IO_Data_Miller):
    """Test the calculation of F array using td_IO_Data_Miller input."""
    npt.assert_allclose(
        td_IO_Data_Miller.labtot_arr,
        calc_F(td_IO_Data_Miller.labcoeff_arr, td_IO_Data_Miller.xnew_arr),
        rtol=1e-5,
    )


def test_calc_F_df(td_IO_Data_Miller):
    """Test that calc_F returns the expected DataFrame for Miller IO data."""
    pdt.assert_frame_equal(
        td_IO_Data_Miller.labtot_df,
        calc_F(td_IO_Data_Miller.labcoeff_df, td_IO_Data_Miller.xnew_df),
    )


def test_calc_S_arr(td_IO_Data_Miller):
    """Test that calc_S returns the expected array for Miller IO data."""
    npt.assert_allclose(
        td_IO_Data_Miller.labcoeff_arr,
        calc_S(td_IO_Data_Miller.labtot_arr, td_IO_Data_Miller.xnew_arr),
        rtol=1e-5,
    )


def test_calc_S_df(td_IO_Data_Miller):
    """Test that calc_S returns the expected DataFrame for Miller IO data."""
    pdt.assert_frame_equal(
        td_IO_Data_Miller.labcoeff_df,
        calc_S(td_IO_Data_Miller.labtot_df, td_IO_Data_Miller.xnew_df),
    )


def test_calc_x_MRIO(td_small_MRIO):
    """Test that calc_x returns the expected DataFrame for small MRIO data."""
    pdt.assert_frame_equal(td_small_MRIO.x, calc_x(td_small_MRIO.Z, td_small_MRIO.Y))


def test_calc_A_MRIO(td_small_MRIO):
    """Test calculation of A matrix in MRIO using different x input formats."""
    pdt.assert_frame_equal(td_small_MRIO.A, calc_A(td_small_MRIO.Z, td_small_MRIO.x))
    # we also test the different methods to provide x:
    x_values = td_small_MRIO.x.to_numpy()
    x_Tvalues = td_small_MRIO.x.T.to_numpy()
    x_series = pd.Series(td_small_MRIO.x.iloc[:, 0])
    pdt.assert_frame_equal(td_small_MRIO.A, calc_A(td_small_MRIO.Z, x_series))
    pdt.assert_frame_equal(td_small_MRIO.A, calc_A(td_small_MRIO.Z, x_values))
    pdt.assert_frame_equal(td_small_MRIO.A, calc_A(td_small_MRIO.Z, x_Tvalues))


def test_calc_B_MRIO(td_small_MRIO):
    """Test calculation of B matrix in MRIO using different x input formats."""
    pdt.assert_frame_equal(td_small_MRIO.B, calc_B(td_small_MRIO.Z, td_small_MRIO.x))
    # we also test the different methods to provide x:
    x_values = td_small_MRIO.x.to_numpy()
    x_Tvalues = td_small_MRIO.x.T.to_numpy()
    x_series = pd.Series(td_small_MRIO.x.iloc[:, 0])
    pdt.assert_frame_equal(td_small_MRIO.B, calc_B(td_small_MRIO.Z, x_series))
    pdt.assert_frame_equal(td_small_MRIO.B, calc_B(td_small_MRIO.Z, x_values))
    pdt.assert_frame_equal(td_small_MRIO.B, calc_B(td_small_MRIO.Z, x_Tvalues))


def test_calc_Z_MRIO(td_small_MRIO):
    """Test calculation of Z matrix in MRIO using different x input formats."""
    pdt.assert_frame_equal(td_small_MRIO.Z, calc_Z(td_small_MRIO.A, td_small_MRIO.x))
    # we also test the different methods to provide x:

    x_values = td_small_MRIO.x.to_numpy()
    x_Tvalues = td_small_MRIO.x.T.to_numpy()
    x_series = pd.Series(td_small_MRIO.x.iloc[:, 0])
    pdt.assert_frame_equal(td_small_MRIO.Z, calc_Z(td_small_MRIO.A, x_series))
    pdt.assert_frame_equal(td_small_MRIO.Z, calc_Z(td_small_MRIO.A, x_values))
    pdt.assert_frame_equal(td_small_MRIO.Z, calc_Z(td_small_MRIO.A, x_Tvalues))


def test_calc_L_MRIO(td_small_MRIO):
    """Test calculation of L matrix in MRIO model."""
    pdt.assert_frame_equal(td_small_MRIO.L, calc_L(td_small_MRIO.A))


def test_calc_G_MRIO(td_small_MRIO):
    """Test calculation of G matrix in MRIO model."""
    pdt.assert_frame_equal(td_small_MRIO.G, calc_G(td_small_MRIO.B))


def test_calc_S_MRIO(td_small_MRIO):
    """Test calculation of S matrix in MRIO model."""
    pdt.assert_frame_equal(td_small_MRIO.S, calc_S(td_small_MRIO.F, td_small_MRIO.x))


def test_calc_S_Y_MRIO(td_small_MRIO):
    """Test calculation of S_Y matrix in MRIO model."""
    pdt.assert_frame_equal(td_small_MRIO.S_Y, calc_S_Y(td_small_MRIO.F_Y, td_small_MRIO.Y.sum(axis=0)))


def test_calc_F_Y_MRIO(td_small_MRIO):
    """Test calculation of F_Y matrix in MRIO model."""
    S_Y = calc_S_Y(td_small_MRIO.F_Y, td_small_MRIO.Y.sum(axis=0))
    pdt.assert_frame_equal(td_small_MRIO.F_Y, calc_F_Y(S_Y, td_small_MRIO.Y.sum(axis=0)))


def test_calc_M_MRIO(td_small_MRIO):
    """Test calculation of M matrix in MRIO model."""
    pdt.assert_frame_equal(td_small_MRIO.M, calc_M(td_small_MRIO.S, td_small_MRIO.L))


@pytest.mark.parametrize("labeled", [False, True])
@pytest.mark.parametrize("vector", [False, True])
def test_calc_e_total_impacts(labeled, vector):
    """Calculate known impact totals for matrix and vector demand with both input types."""
    multipliers = np.array([[2, 3], [5, 7]])
    demand = np.array([[10, 20], [30, 40]])
    expected = np.array([[110, 160], [260, 380]])
    if vector:
        demand = np.array([30, 70])
        expected = np.array([270, 640])
    if labeled:
        stressors = ["emissions", "water"]
        industries = ["food", "mining"]
        multipliers = pd.DataFrame(multipliers, index=stressors, columns=industries)
        if vector:
            demand = pd.Series(demand, index=industries)
            expected = pd.Series(expected, index=stressors)
        else:
            categories = ["households", "government"]
            demand = pd.DataFrame(demand, index=industries, columns=categories)
            expected = pd.DataFrame(expected, index=stressors, columns=categories)

    actual = calc_e(multipliers, demand)
    if isinstance(expected, pd.DataFrame):
        pdt.assert_frame_equal(actual, expected)
    elif isinstance(expected, pd.Series):
        pdt.assert_series_equal(actual, expected)
    else:
        npt.assert_array_equal(actual, expected)


def test_calc_e_aligns_producing_industry_labels():
    """Demand rows match multiplier columns by label rather than their input order."""
    multipliers = pd.DataFrame([[2, 3], [5, 7]], index=["emissions", "water"], columns=["food", "mining"])
    demand = pd.DataFrame([[10, 20], [30, 40]], index=["food", "mining"], columns=["households", "government"])
    expected = pd.DataFrame([[110, 160], [260, 380]], index=multipliers.index, columns=demand.columns)
    pdt.assert_frame_equal(calc_e(multipliers, demand.iloc[::-1]), expected)


def test_calc_e_rejects_unmatched_producing_industry_labels():
    """Unmatched classifications must fail even when the input dimensions agree."""
    multipliers = pd.DataFrame([[2, 3]], columns=["food", "mining"])
    demand = pd.DataFrame([[10], [30]], index=["food", "transport"])
    with pytest.raises(ValueError, match="not aligned"):
        calc_e(multipliers, demand)


def test_calc_M_down_MRIO(td_small_MRIO):
    """Test calculation of M_down (Gosh-based) matrix in MRIO model."""
    pdt.assert_frame_equal(td_small_MRIO.M_down, calc_M_down(td_small_MRIO.S, td_small_MRIO.G))


def test_calc_gross_trade_MRIO(td_small_MRIO):
    """Test the calculation of gross trade using the MRIO data."""
    gt = calc_gross_trade(td_small_MRIO.Z, td_small_MRIO.Y)

    reg1sec2trade = (
        td_small_MRIO.Z.loc[("reg1", "sector2"), "reg2"].sum() + td_small_MRIO.Y.loc[("reg1", "sector2"), "reg2"].sum()
    )

    total_exports_reg1 = td_small_MRIO.Z.loc["reg1", "reg2"].sum(axis=1) + td_small_MRIO.Y.loc["reg1", "reg2"].sum(
        axis=1
    )

    assert gt.bilat_flows.loc[("reg1", "sector2"), "reg2"] == reg1sec2trade
    pdt.assert_series_equal(
        gt.totals.loc["reg1", "exports"],
        total_exports_reg1,
        check_names=False,
    )


def test_calc_accounts_MRIO(td_small_MRIO):
    """Testing calculating all accounts."""
    nD_cba, nD_pba, nD_imp, nD_exp = calc_accounts(
        td_small_MRIO.S,
        td_small_MRIO.L,
        td_small_MRIO.Y.T.groupby(level="region", sort=False).sum().T,
    )
    # test all

    pdt.assert_frame_equal(
        td_small_MRIO.D_cba,
        nD_cba,
    )
    pdt.assert_frame_equal(
        td_small_MRIO.D_pba,
        nD_pba,
    )
    pdt.assert_frame_equal(
        td_small_MRIO.D_imp,
        nD_imp,
    )
    pdt.assert_frame_equal(
        td_small_MRIO.D_exp,
        nD_exp,
    )
    # test if fp = terr + imp - exp on the total level
    # that tests if imp == exp and fp == terr
    pdt.assert_series_equal(
        nD_cba.sum(axis=1),
        nD_pba.sum(axis=1) + nD_imp.sum(axis=1) - nD_exp.sum(axis=1),
    )


def test_calc_accounts_matches_dense_product():
    """calc_accounts gives the same accounts as L @ diagonalized Y, with uneven Y columns."""
    rng = np.random.default_rng(1)
    idx = pd.MultiIndex.from_product([["r1", "r2", "r3"], ["s1", "s2", "s3", "s4"]], names=["region", "sector"])
    L = pd.DataFrame(rng.random((12, 12)), index=idx, columns=idx)
    S = pd.DataFrame(rng.random((5, 12)), columns=idx)
    # an extra final demand "region" outside the core, as in the OECD tables
    Y = pd.DataFrame(rng.random((12, 4)), index=idx, columns=pd.Index(["r1", "r2", "r3", "disc"], name="region"))

    D_cba, D_pba, D_imp, D_exp = calc_accounts(S, L, Y)

    x_diag = L @ diagonalize_columns_to_sectors(Y)
    pdt.assert_frame_equal(D_cba, pd.DataFrame(S @ x_diag), check_exact=False, rtol=1e-12)
    x_trade = x_diag.copy()
    for reg in ["r1", "r2", "r3"]:
        x_trade.loc[reg, reg] = 0
    pdt.assert_frame_equal(D_imp, pd.DataFrame(S @ x_trade), check_exact=False, rtol=1e-12)
    npt.assert_allclose(D_pba.to_numpy(), S.to_numpy() * x_diag.to_numpy().sum(1), rtol=1e-12)
    npt.assert_allclose(D_exp.to_numpy(), S.to_numpy() * x_trade.to_numpy().sum(1), rtol=1e-12)


def test_calc_accounts_named_tuple():
    """calc_accounts returns a named tuple which still unpacks like a tuple (GH #80)."""
    rng = np.random.default_rng(2)
    idx = pd.MultiIndex.from_product([["r1", "r2"], ["s1", "s2"]], names=["region", "sector"])
    L = pd.DataFrame(rng.random((4, 4)), index=idx, columns=idx)
    S = pd.DataFrame(rng.random((2, 4)), columns=idx)
    Y = pd.DataFrame(rng.random((4, 2)), index=idx, columns=pd.Index(["r1", "r2"], name="region"))

    accounts = calc_accounts(S, L, Y)
    D_cba, D_pba, D_imp, D_exp = accounts

    assert accounts._fields == ("D_cba", "D_pba", "D_imp", "D_exp")
    pdt.assert_frame_equal(accounts.D_cba, D_cba)
    pdt.assert_frame_equal(accounts.D_pba, D_pba)
    pdt.assert_frame_equal(accounts.D_imp, D_imp)
    pdt.assert_frame_equal(accounts.D_exp, D_exp)
    pdt.assert_frame_equal(accounts[0], accounts.D_cba)

    # results can be passed between processes
    unpickled = pickle.loads(pickle.dumps(accounts))
    pdt.assert_frame_equal(unpickled.D_imp, accounts.D_imp)
    gross_trade = calc_gross_trade(L, Y)
    pdt.assert_frame_equal(pickle.loads(pickle.dumps(gross_trade)).totals, gross_trade.totals)


@pytest.mark.parametrize("share", [3e-2, 1e-3, 1.5e-4, 1e-8, 1e-14, 0.0])
@pytest.mark.parametrize("mixed_sign", [False, True])
def test_calc_accounts_tiny_trade_share(share, mixed_sign):
    """Traded accounts stay accurate when one region barely trades, down to not at all."""
    rng = np.random.default_rng(11)
    regions = ["r1", "r2", "r3", "r4"]
    idx = pd.MultiIndex.from_product([regions, ["s1", "s2", "s3", "s4", "s5"]], names=["region", "sector"])
    own = np.asarray(idx.get_level_values("region") == "r2")
    L = np.eye(20) + rng.random((20, 20)) * 0.2
    L[np.ix_(~own, own)] *= share
    L[np.ix_(own, ~own)] *= share
    Y = rng.random((20, 4)) + 0.1
    Y[~own, 1] *= share
    Y[np.ix_(own, [0, 2, 3])] *= share
    S = rng.standard_normal((4, 20)) if mixed_sign else rng.random((4, 20)) + 0.1
    L = pd.DataFrame(L, index=idx, columns=idx)
    S = pd.DataFrame(S, columns=idx)
    Y = pd.DataFrame(Y, index=idx, columns=pd.Index(regions, name="region"))

    _, _, D_imp, D_exp = calc_accounts(S, L, Y)

    x_trade = L @ diagonalize_columns_to_sectors(Y)
    for reg in regions:
        x_trade.loc[reg, reg] = 0
    # error relative to the magnitude of the traded terms, so exact zeros must stay exact
    scale = np.abs(S.to_numpy()) @ np.abs(x_trade.to_numpy())
    assert (np.abs(D_imp.to_numpy() - (S @ x_trade).to_numpy()) <= 1e-13 * scale).all()
    x_exp = x_trade.to_numpy().sum(1)
    assert (np.abs(D_exp.to_numpy() - S.to_numpy() * x_exp) <= 1e-13 * np.abs(S.to_numpy() * x_exp)).all()


def test_calc_accounts_nan_in_domestic_block():
    """A NaN in a domestic block of L stays out of the traded accounts, as set_dom_block drops it."""
    rng = np.random.default_rng(3)
    idx = pd.MultiIndex.from_product([["r1", "r2"], ["s1", "s2"]], names=["region", "sector"])
    L = pd.DataFrame(np.eye(4) + rng.random((4, 4)) * 0.2, index=idx, columns=idx)
    L.iloc[0, 1] = np.nan
    S = pd.DataFrame(rng.random((3, 4)), columns=idx)
    Y = pd.DataFrame(rng.random((4, 2)), index=idx, columns=pd.Index(["r1", "r2"], name="region"))

    _, _, D_imp, D_exp = calc_accounts(S, L, Y)

    # the per-sector product, as L @ diagonalize_columns_to_sectors(Y) would spread the NaN through 0 * NaN
    x_trade = calc_x_diag(L, Y)
    for reg in ["r1", "r2"]:
        x_trade.loc[reg, reg] = 0
    pdt.assert_frame_equal(D_imp, pd.DataFrame(S @ x_trade), check_exact=False, rtol=1e-12)
    pdt.assert_frame_equal(D_exp, calc_F(S, x_trade.sum(axis=1)), check_exact=False, rtol=1e-12)


@pytest.mark.parametrize("dtype", ["float64", "mixed"])
def test_set_dom_block_region_missing_from_columns(dtype):
    """Row regions without columns are left as they are and add no columns, on both paths."""
    idx = pd.MultiIndex.from_product([["r1", "r2", "r3"], ["s1", "s2"]], names=["region", "sector"])
    cols = pd.MultiIndex.from_product([["r2", "r3"], ["c1", "c2"]], names=["region", "category"])
    df = pd.DataFrame(np.arange(24, dtype=float).reshape(6, 4) + 1, index=idx, columns=cols)
    if dtype == "mixed":
        df = df.astype({("r3", "c2"): "int64"})  # takes the pandas path
    expected = df.copy()
    expected.iloc[2:4, 0:2] = 0
    expected.iloc[4:6, 2:4] = 0

    res = set_dom_block(df)

    pdt.assert_index_equal(res.columns, df.columns)
    pdt.assert_frame_equal(res, expected)


def test_calc_all_with_region_subset_in_Y():
    """Y restricted to some regions gives traded accounts on the D_cba columns, without NaNs."""
    io = pymrio.load_test()
    io.Y = io.Y.loc[:, ["reg2", "reg3"]]
    io.calc_all()
    D_cba = io.emissions.D_cba
    D_pba = io.emissions.D_pba
    D_imp = io.emissions.D_imp
    D_exp = io.emissions.D_exp

    pdt.assert_index_equal(D_imp.columns, D_cba.columns)
    assert not D_imp.isna().any().any()
    assert not D_exp.isna().any().any()

    x_trade = calc_x_diag(io.L, io.Y.T.groupby(level="region", sort=False).sum().T)
    for reg in ["reg2", "reg3"]:
        x_trade.loc[reg, reg] = 0
    pdt.assert_frame_equal(D_imp, pd.DataFrame(io.emissions.S @ x_trade), check_exact=False, rtol=1e-12)
    # fp = terr + imp - exp on the total level
    pdt.assert_series_equal(
        D_cba.sum(axis=1),
        D_pba.sum(axis=1) + D_imp.sum(axis=1) - D_exp.sum(axis=1),
        check_exact=False,
        rtol=1e-10,
    )


def test_calc_gross_trade_with_region_subset_in_Y():
    """Y covering only some regions gives the same flows as Y with zero demand elsewhere."""
    io = pymrio.load_test()
    Y_sub = io.Y.loc[:, ["reg2", "reg3"]]
    Y_zero = io.Y.copy()
    Y_zero.loc[:, ~Y_zero.columns.get_level_values("region").isin(["reg2", "reg3"])] = 0

    sub = calc_gross_trade(io.Z, Y_sub)
    full = calc_gross_trade(io.Z, Y_zero)

    assert not sub.bilat_flows.isna().any().any()
    pdt.assert_frame_equal(sub.bilat_flows, full.bilat_flows)
    pdt.assert_frame_equal(sub.totals, full.totals)


def test_calc_gross_trade_imports():
    """Gross imports are the flows from all other regions; world imports equal world exports."""
    io = pymrio.load_test()
    gt = calc_gross_trade(io.Z, io.Y)

    for importer in io.get_regions():
        for sector in io.get_sectors():
            expected = sum(
                io.Z.loc[(exporter, sector), importer].sum() + io.Y.loc[(exporter, sector), importer].sum()
                for exporter in io.get_regions()
                if exporter != importer
            )
            assert gt.totals.loc[(importer, sector), "imports"] == pytest.approx(expected)

    assert gt.totals["imports"].sum() == pytest.approx(gt.totals["exports"].sum())
    pdt.assert_series_equal(gt.totals["exports"], gt.bilat_flows.sum(axis=1), check_names=False)


def test_calc_gross_trade_unnamed_levels():
    """Without index level names, the first levels are used as region and sector."""
    io = pymrio.load_test()
    named = calc_gross_trade(io.Z, io.Y)

    Z = io.Z.copy()
    Y = io.Y.copy()
    Z.index.names = [None, None]
    Z.columns.names = [None, None]
    Y.index.names = [None, None]
    Y.columns.names = [None, None]
    unnamed = calc_gross_trade(Z, Y)

    npt.assert_allclose(unnamed.bilat_flows.to_numpy(), named.bilat_flows.to_numpy())
    npt.assert_allclose(unnamed.totals.to_numpy(), named.totals.to_numpy())
    assert list(unnamed.bilat_flows.columns) == list(named.bilat_flows.columns)


def test_calc_gross_trade_extra_region_in_Y():
    """A final demand region which is not in Z (e.g. a statistical discrepancy) is kept as a trade partner."""
    io = pymrio.load_test()
    disc = pd.DataFrame(
        np.arange(1, len(io.Y.index) + 1, dtype=float),
        index=io.Y.index,
        columns=pd.MultiIndex.from_tuples([("DISC", "DISC")], names=io.Y.columns.names),
    )
    Y = pd.concat([io.Y, disc], axis=1)

    gt = calc_gross_trade(io.Z, Y)
    base = calc_gross_trade(io.Z, io.Y)

    assert list(gt.bilat_flows.columns) == [*io.get_regions(), "DISC"]
    npt.assert_allclose(gt.bilat_flows["DISC"].to_numpy(), disc.iloc[:, 0].to_numpy())
    pdt.assert_frame_equal(gt.bilat_flows[list(io.get_regions())], base.bilat_flows)
    npt.assert_allclose(
        gt.totals["exports"].to_numpy(),
        base.totals["exports"].to_numpy() + disc.iloc[:, 0].to_numpy(),
    )
