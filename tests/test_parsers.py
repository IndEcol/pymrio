"""Tests the parsing of different MRIOs."""

import os
import re
import shutil
import sys
import warnings
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import pandas.testing as pdt
import pytest

try:
    testpath = os.path.dirname(os.path.abspath(__file__))
except NameError:
    testpath = os.getcwd()  # easy run in interpreter
    if "tests" not in testpath:
        testpath = os.path.join(testpath, "tests")


sys.path.append(os.path.join(testpath, ".."))

import pymrio  # noqa
from pymrio.core.constants import PYMRIO_PATH  # noqa


@pytest.fixture()
def fix_testmrio_calc():
    """Single point to load the test mrio."""

    class TestMRIO:
        testmrio = pymrio.load_test().calc_all()

    return TestMRIO


def test_parse_exio1(fix_testmrio_calc):
    """Test the parsing of EXIO1 data using the fix_testmrio_calc fixture."""
    exio1_mockpath = os.path.join(testpath, "mock_mrios", "exio1_mock")

    test_mrio = fix_testmrio_calc.testmrio

    exio1 = pymrio.parse_exiobase1(exio1_mockpath)

    exio1.calc_all()

    assert test_mrio.emissions.S.iloc[1, 1] == pytest.approx(exio1.emissions.S.iloc[1, 1])

    assert test_mrio.emissions.D_cba.iloc[0, 5] == pytest.approx(exio1.emissions.D_cba.iloc[0, 5])

    assert exio1.get_regions()[0] == "reg1"

    with pytest.raises(pymrio.ParserError):
        _ = pymrio.parse_exiobase1("foo")


def test_parse_exio2(fix_testmrio_calc):
    """Test parsing EXIOBSASE2."""
    exio2_mockpath = os.path.join(
        testpath,
        "mock_mrios",
        "exio2_mock",
        "mrIOT_PxP_ita_coefficient_version2.2.2.zip",
    )

    test_mrio = fix_testmrio_calc.testmrio

    exio2 = pymrio.parse_exiobase2(exio2_mockpath, popvector=None)
    exio2.calc_all()

    assert test_mrio.emissions.S.iloc[1, 1] == pytest.approx(exio2.emissions.S.iloc[1, 1])

    assert test_mrio.emissions.D_cba.iloc[0, 5] == pytest.approx(exio2.emissions.D_cba.iloc[0, 5])

    pdt.assert_series_equal(
        exio2.impact.D_cba.loc["total emissions"],
        test_mrio.emissions.D_cba.sum(axis=0),
        check_names=False,
    )

    assert exio2.get_regions()[0] == "reg1"

    with pytest.raises(pymrio.ParserError):
        _ = pymrio.parse_exiobase2("foo")

    with pytest.raises(pymrio.ParserError):
        _ = pymrio.parse_exiobase2("foo.zip")


EXIO2_MOCK_ZIP = os.path.join(
    testpath,
    "mock_mrios",
    "exio2_mock",
    "mrIOT_PxP_ita_coefficient_version2.2.2.zip",
)
EXIO2_MOCK_CHARACT = "characterisation_mock_version2.2.2.xlsx"


def _extract_exio2_mock_charact(target_dir):
    """Extract the characterisation file of the EXIOBASE 2 mock to target_dir."""
    with zipfile.ZipFile(EXIO2_MOCK_ZIP, "r") as zz:
        return Path(zz.extract(EXIO2_MOCK_CHARACT, path=target_dir))


def test_parse_exio2_charact_missing_file_raises(tmp_path):
    """A charact path pointing to a nonexistent file must not be ignored."""
    with pytest.raises(FileNotFoundError):
        pymrio.parse_exiobase2(EXIO2_MOCK_ZIP, charact=str(tmp_path / "no_charact.xlsx"), popvector=None)


@pytest.mark.parametrize("as_type", [str, Path])
def test_parse_exio2_charact_external_file_matches_zip(tmp_path, as_type):
    """An external characterisation file gives the same impacts as the one in the zip."""
    charact_file = _extract_exio2_mock_charact(tmp_path)

    exio2_zip = pymrio.parse_exiobase2(EXIO2_MOCK_ZIP, charact=True, popvector=None)
    exio2_ext = pymrio.parse_exiobase2(EXIO2_MOCK_ZIP, charact=as_type(charact_file), popvector=None)

    pdt.assert_frame_equal(exio2_ext.impact.S, exio2_zip.impact.S)
    pdt.assert_frame_equal(exio2_ext.impact.F_Y, exio2_zip.impact.F_Y)
    pdt.assert_frame_equal(exio2_ext.impact.unit, exio2_zip.impact.unit)


def test_parse_exio2_impact_units():
    """The impact extension of EXIOBASE 2 carries a unit for each impact."""
    exio2 = pymrio.parse_exiobase2(EXIO2_MOCK_ZIP, charact=True, popvector=None)

    assert exio2.impact.unit is not None
    pdt.assert_index_equal(exio2.impact.unit.index, exio2.impact.S.index)
    assert not exio2.impact.unit.isna().any().any()


def test_parse_exio2_charact_external_file_is_used(tmp_path):
    """Changes in an external characterisation file show up in the impacts."""
    charact_file = _extract_exio2_mock_charact(tmp_path)
    wb = openpyxl.load_workbook(charact_file)
    # Q_factorinputs: row 3 holds the 'Value Added' factor, column C the data
    assert wb["Q_factorinputs"]["C3"].value == 1
    wb["Q_factorinputs"]["C3"] = 2
    wb.save(charact_file)

    exio2_zip = pymrio.parse_exiobase2(EXIO2_MOCK_ZIP, charact=True, popvector=None)
    exio2_ext = pymrio.parse_exiobase2(EXIO2_MOCK_ZIP, charact=charact_file, popvector=None)

    pdt.assert_series_equal(
        exio2_ext.impact.S.loc["Value Added"],
        2 * exio2_zip.impact.S.loc["Value Added"],
    )
    pdt.assert_frame_equal(
        exio2_ext.impact.S.drop(index="Value Added"),
        exio2_zip.impact.S.drop(index="Value Added"),
    )


@pytest.mark.parametrize("model", ["exio2_pxp", "exio2_ixi"])
def test_exiobase2_population_label(model):
    """Both bundled EXIOBASE 2 classifications label their population row correctly."""
    population = pd.read_csv(PYMRIO_PATH[model] / "misc" / "population.txt", sep="\t", index_col=0)
    assert population.index.tolist() == ["Population"]


def test_parse_exio3(fix_testmrio_calc):
    """Test parsing EXIOBASE3."""
    exio3_mockpath = os.path.join(testpath, "mock_mrios", "exio3_mock")

    test_mrio = fix_testmrio_calc.testmrio

    exio3 = pymrio.parse_exiobase3(exio3_mockpath)
    exio3.calc_all()

    assert np.allclose(exio3.A, test_mrio.A)
    assert np.allclose(exio3.satellite.D_cba, test_mrio.emissions.D_cba)

    # Test the renaming of the regions - depends on the correct pseudo
    # naming in the mock mrio
    assert list(exio3.get_regions()) == ["AU", "BR", "FI", "FR", "KR", "WF"]


@pytest.mark.parametrize("archived", [False, True])
@pytest.mark.parametrize("format_name", ["legacy", "modern", "both", "missing"])
def test_parse_exiobase3_final_demand_extensions(tmp_path, archived, format_name):
    """Normalize legacy final-demand accounts without overwriting modern accounts."""
    io = pymrio.load_all(os.path.join(testpath, "mock_mrios", "exio3_mock"))
    io.rename_regions({"AUS": "AU", "BRA": "BR", "FIN": "FI", "FRA": "FR", "KOR": "KR", "WWF": "WF"})
    io.impacts = io.satellite.copy()
    io.impacts.name = "impacts"
    expected = {}
    for name in ("satellite", "impacts"):
        extension = getattr(io, name)
        if format_name in ("modern", "both"):
            extension.F_Y = extension.F_hh * 2
        if format_name in ("modern", "missing"):
            del extension.F_hh
        expected[name] = extension.F_Y if format_name != "legacy" else extension.F_hh

    path = tmp_path / "exio3"
    io.save_all(path)
    if archived:
        archive = tmp_path / "exio3.zip"
        pymrio.archive(source=path, archive=archive)
        path = archive

    parsed = pymrio.parse_exiobase3(path)
    for name, final_demand in expected.items():
        extension = getattr(parsed, name)
        assert not hasattr(extension, "F_hh")
        if final_demand is None:
            assert extension.F_Y is None
        else:
            pdt.assert_frame_equal(extension.F_Y, final_demand, check_dtype=False)


@pytest.mark.parametrize("loader", [pymrio.load_all, pymrio.load, pymrio.parse_exiobase3])
def test_invalid_zip_archive_raises_clear_error(tmp_path, loader):
    """A file named .zip that is not a zip archive gives a clear error (#130)."""
    fake_zip = tmp_path / "IOT_2022_pxp.zip"
    fake_zip.write_text("version https://git-lfs.github.com/spec/v1\n")

    with pytest.raises(pymrio.ReadError, match="is not a valid zip archive"):
        loader(fake_zip)


def test_non_zip_file_raises_clear_error(tmp_path):
    """A file which is neither a zip archive nor a folder gives a clear error."""
    not_a_system = tmp_path / "IOT_2022_pxp.txt"
    not_a_system.write_text("not a pymrio system")

    with pytest.raises(pymrio.ReadError, match="neither a zip archive nor a folder"):
        pymrio.load_all(not_a_system)


def test_parse_exiobase3_supply_use_archive_not_supported(tmp_path):
    """EXIOBASE supply-use archives without file parameters are rejected (#130)."""
    sut_zip = tmp_path / "MRSUT_2022.zip"
    with zipfile.ZipFile(sut_zip, mode="w") as zz:
        zz.writestr("supply.csv", "a,b\n1,2\n")
        zz.writestr("use.csv", "a,b\n1,2\n")

    with pytest.raises(pymrio.ParserError, match=r"IOT_<year>_<pxp\|ixi>.*supply-use tables"):
        pymrio.parse_exiobase3(sut_zip)


def test_parse_exiobase3_folder_without_file_parameters(tmp_path):
    """Folders without pymrio file parameters are rejected with a ParserError."""
    (tmp_path / "supply.csv").write_text("a,b\n1,2\n")

    with pytest.raises(pymrio.ParserError, match="supply-use tables"):
        pymrio.parse_exiobase3(tmp_path)


def test_parse_exio_ext():
    """Test parsing EXIOBASE extensions."""
    ext_mockpath = os.path.join(testpath, "mock_mrios", "exio_ext_mock")

    col5 = os.path.join(ext_mockpath, "ext_5col.txt")
    col3 = os.path.join(ext_mockpath, "ext_3col.txt")
    col2 = os.path.join(ext_mockpath, "ext_2col.txt")
    col1 = os.path.join(ext_mockpath, "ext_1col.txt")

    ext5 = pymrio.parse_exio12_ext(col5, index_col=5, name="col5", sep="\t", drop_compartment=True)
    ext3 = pymrio.parse_exio12_ext(col3, index_col=3, name="col3", sep="\t", drop_compartment=True)
    ext2 = pymrio.parse_exio12_ext(col2, index_col=2, name="col2", sep="\t", drop_compartment=True)
    ext1 = pymrio.parse_exio12_ext(col1, index_col=1, name="col1", sep="\t", drop_compartment=True)
    ext5_wcmp = pymrio.parse_exio12_ext(col5, index_col=5, name="col5", sep="\t", drop_compartment=False)
    ext3_wcmp = pymrio.parse_exio12_ext(col3, index_col=3, name="col3", sep="\t", drop_compartment=False)
    ext2_wcmp = pymrio.parse_exio12_ext(col2, index_col=2, name="col2", sep="\t", drop_compartment=False)
    ext1_wcmp = pymrio.parse_exio12_ext(col1, index_col=1, name="col1", sep="\t", drop_compartment=False)

    assert np.allclose(ext5.F, ext3.F)
    assert np.allclose(ext3.F, ext2.F)
    assert np.allclose(ext2.F, ext1.F)
    assert np.allclose(ext1.F, ext5_wcmp.F)

    # pdt.assert_frame_equal(ext1.F, ext5_wcmp.F.droplevel("compartment"))

    assert ext5.F.iloc[1, 1] == 102
    assert ext5.F.iloc[-1, -1] == 148

    assert ext2.name == "col2"

    assert ext1.unit is None
    assert ext1_wcmp.unit is None
    assert ext5_wcmp.unit.iloc[0, 0] == "kg"
    assert ext3.unit.iloc[1, 0] == "kg"

    assert ext5.F.index.name == "stressor"
    assert list(ext5_wcmp.F.index.names) == ["stressor", "compartment"]
    assert list(ext3_wcmp.F.index.names) == ["stressor", "compartment"]
    assert ext2_wcmp.F.index.name == "stressor"


@pytest.mark.filterwarnings("ignore:Extension data")
def test_parse_wiod():
    """Test parsing WIOD."""
    wiod_mockpath = os.path.join(testpath, "mock_mrios", "wiod_mock")
    ww_path = pymrio.parse_wiod(path=wiod_mockpath, year=2009)
    ww_file = pymrio.parse_wiod(path=os.path.join(wiod_mockpath, "wiot09_row_sep12.xlsx"))

    ww_path.calc_all()
    ww_file.calc_all()

    pdt.assert_frame_equal(ww_path.Z, ww_file.Z)
    pdt.assert_frame_equal(ww_path.lan.D_cba, ww_file.lan.D_cba)
    pdt.assert_frame_equal(ww_path.SEA.D_pba, ww_file.SEA.D_pba)
    pdt.assert_frame_equal(ww_path.AIR.D_imp, ww_file.AIR.D_imp)

    assert ww_file.AIR.F_Y.loc["NOX", ("LUX", "c37")] == 999
    assert ww_file.SEA.F.loc["EMP", ("RoW", "19")] == 0


def test_parse_wiod_uppercase_file_names(tmp_path):
    """WIOD files named as on DataverseNL (uppercase WIOT, SEA name) are found (GH #83)."""
    wiod_mockpath = Path(testpath) / "mock_mrios" / "wiod_mock"
    shutil.copytree(wiod_mockpath, tmp_path, dirs_exist_ok=True)
    (tmp_path / "wiot09_row_sep12.xlsx").rename(tmp_path / "WIOT09_ROW_Sep12.XLSX")
    # name of the SEA file on DataverseNL
    (tmp_path / "WIOD_SEA_July14.xlsx").rename(tmp_path / "Socio_Economic_Accounts_July14.xlsx")

    ww_upper = pymrio.parse_wiod(path=tmp_path, year=2009)
    ww_mock = pymrio.parse_wiod(path=wiod_mockpath, year=2009)

    pdt.assert_frame_equal(ww_upper.Z, ww_mock.Z)
    pdt.assert_frame_equal(ww_upper.AIR.F, ww_mock.AIR.F)
    pdt.assert_frame_equal(ww_upper.SEA.F, ww_mock.SEA.F)


WIOD2016_MOCK = Path(testpath) / "mock_mrios" / "wiod2016_mock"


def test_parse_wiod2016():
    """Parse the WIOD 2016 release tables and socio-economic accounts (GH #68)."""
    with pytest.warns(pymrio.ParserWarning, match=r"SEA data missing for CHN \(EMPE, H_EMPE\)"):
        ww_path = pymrio.parse_wiod2016(WIOD2016_MOCK, year=14)
    with pytest.warns(pymrio.ParserWarning, match="SEA data missing"):
        ww_file = pymrio.parse_wiod2016(WIOD2016_MOCK / "WIOT2014_Nov16_ROW.xlsx")
    pdt.assert_frame_equal(ww_path.Z, ww_file.Z)
    pdt.assert_frame_equal(ww_path.SEA.F, ww_file.SEA.F)

    assert ww_path.meta.name == "WIOD"
    assert ww_path.meta.version == "2016"
    assert ww_path.meta.year == 2014
    assert list(ww_path.get_regions()) == ["CHN", "DEU", "USA", "ROW"]
    assert list(ww_path.get_sectors()) == ["A01", "C10-C12", "D35", "U"]
    assert list(ww_path.get_Y_categories()) == ["CONS_h", "CONS_np", "CONS_g", "GFCF", "INVEN"]
    assert list(ww_path.factor_inputs.F.index) == ["TXSP", "EXP_adj", "PURR", "PURNR", "VA", "IntTTM"]
    assert (ww_path.unit.unit == "millions of US$").all()
    assert list(ww_path.SEA.unit.unit) == ["thousand persons", "thousand persons", "mill hours"]

    raw = pd.read_excel(WIOD2016_MOCK / "WIOT2014_Nov16_ROW.xlsx", header=None, engine="calamine")
    ww_path.calc_all()
    np.testing.assert_allclose(ww_path.x.indout.to_numpy(), raw.iloc[6:22, -1].astype(float))
    assert ww_path.factor_inputs.D_cba.sum(axis=1).sum() == pytest.approx(ww_path.Y.to_numpy().sum())

    sea = pd.read_excel(WIOD2016_MOCK / "Socio_Economic_Accounts.xlsx", sheet_name="DATA", engine="calamine")
    sea_emp = sea[(sea.variable == "EMP") & (sea.country == "DEU")].set_index("code")[2014]
    pdt.assert_series_equal(ww_path.SEA.F.loc["EMP", "DEU"], sea_emp, check_names=False)
    assert (ww_path.SEA.F.loc[["EMPE", "H_EMPE"], "CHN"] == 0).all().all()
    assert (ww_path.SEA.F.loc[:, "ROW"] == 0).all().all()
    assert ww_path.SEA.D_cba.loc["EMP"].sum() == pytest.approx(ww_path.SEA.F.loc["EMP"].sum())


@pytest.mark.filterwarnings("ignore:SEA data missing")
def test_parse_wiod2016_names():
    """Sectors and final demand categories can be labelled by codes, column numbers or names."""
    ww_isic = pymrio.parse_wiod2016(WIOD2016_MOCK, year=2014)
    ww_names = pymrio.parse_wiod2016(WIOD2016_MOCK, year=2014, names=("full", "c"))
    ww_codes = pymrio.parse_wiod2016(WIOD2016_MOCK, year=2014, names="C_CODES")

    assert ww_names.get_sectors()[2] == "Electricity, gas, steam and air conditioning supply"
    assert list(ww_names.get_Y_categories()) == ["c5", "c6", "c7", "c8", "c9"]
    assert list(ww_codes.get_sectors()) == ["c1", "c2", "c3", "c4"]
    np.testing.assert_array_equal(ww_names.Z.to_numpy(), ww_isic.Z.to_numpy())
    np.testing.assert_array_equal(ww_names.SEA.F.to_numpy(), ww_isic.SEA.F.to_numpy())
    assert ww_names.SEA.F.columns.equals(ww_names.Z.columns)

    with pytest.raises(ValueError, match="Unknown names"):
        pymrio.parse_wiod2016(WIOD2016_MOCK, year=2014, names="nace")


def test_parse_wiod2016_sea(tmp_path):
    """The SEA file is optional and can be stored in a subfolder 'SEA'."""
    shutil.copy(WIOD2016_MOCK / "WIOT2014_Nov16_ROW.xlsx", tmp_path)
    with pytest.warns(pymrio.ParserWarning, match="SEA extension raw data file not found"):
        ww_no_sea = pymrio.parse_wiod2016(tmp_path, year=2014)
    assert list(ww_no_sea.get_extensions()) == ["factor_inputs"]

    (tmp_path / "SEA").mkdir()
    shutil.copy(WIOD2016_MOCK / "Socio_Economic_Accounts.xlsx", tmp_path / "SEA")
    with pytest.warns(pymrio.ParserWarning, match="SEA data missing"):
        ww_sea = pymrio.parse_wiod2016(tmp_path, year=2014)
    assert list(ww_sea.get_extensions()) == ["factor_inputs", "SEA"]

    # countries without any data in the SEA are reported as well, except ROW
    sea_file = tmp_path / "SEA" / "Socio_Economic_Accounts.xlsx"
    sea = pd.read_excel(sea_file, sheet_name="DATA", engine="calamine")
    sea[sea.country != "DEU"].to_excel(sea_file, sheet_name="DATA", index=False)
    with pytest.warns(pymrio.ParserWarning, match=r"CHN \(EMPE, H_EMPE\), DEU \(EMP, EMPE, H_EMPE\) - set to 0"):
        pymrio.parse_wiod2016(tmp_path, year=2014)

    (tmp_path / "WIOT2014_Nov16_ROW.xlsx").rename(tmp_path / "WIOT2012_Nov16_ROW.xlsx")
    with pytest.warns(pymrio.ParserWarning, match="does not include data for the year 2012"):
        ww_2012 = pymrio.parse_wiod2016(tmp_path, year=2012)
    assert ww_2012.meta.year == 2012
    assert list(ww_2012.get_extensions()) == ["factor_inputs"]


def test_parse_wiod2016_errors(tmp_path):
    """Missing years/files and tables of other releases raise a ParserError."""
    with pytest.raises(pymrio.ParserError, match="No year specified"):
        pymrio.parse_wiod2016(WIOD2016_MOCK)
    with pytest.raises(pymrio.ParserError, match="Found 0 WIOD 2016 tables for the year 2010"):
        pymrio.parse_wiod2016(WIOD2016_MOCK, year=2010)
    with pytest.raises(pymrio.ParserError, match="not found"):
        pymrio.parse_wiod2016(tmp_path / "WIOT2014_Nov16_ROW.xlsb")
    with pytest.raises(pymrio.ParserError, match="not a WIOD 2016 table"):
        pymrio.parse_wiod2016(Path(testpath) / "mock_mrios" / "wiod_mock" / "wiot09_row_sep12.xlsx")

    raw = pd.read_excel(WIOD2016_MOCK / "WIOT2014_Nov16_ROW.xlsx", header=None, engine="calamine")
    no_totals = raw.replace("TOT", "XXX")
    no_totals.to_excel(tmp_path / "WIOT2014_no_totals.xlsx", header=False, index=False)
    with pytest.raises(pymrio.ParserError, match="Totals not found"):
        pymrio.parse_wiod2016(tmp_path / "WIOT2014_no_totals.xlsx")
    asymmetric = raw.copy()
    asymmetric.iloc[4, 5] = "DEU"
    asymmetric.to_excel(tmp_path / "WIOT2014_asymmetric.xlsx", header=False, index=False)
    with pytest.raises(pymrio.ParserError, match="not symmetric"):
        pymrio.parse_wiod2016(tmp_path / "WIOT2014_asymmetric.xlsx")


def test_oecd_2016_discrepancy_removed():
    """The OECD 2016 discrepancy column is removed, so the system can be aggregated."""
    oecd_file = os.path.join(testpath, "mock_mrios", "oecd_mock", "ICIO2016_2003.csv")
    raw = pd.read_csv(oecd_file, index_col=0)
    oecd = pymrio.parse_oecd(path=oecd_file)

    assert "ALL" not in oecd.Y.columns.get_level_values("region")
    assert "DISC" not in oecd.Y.columns.get_level_values("category")
    assert "DISC" not in oecd.factor_inputs.F_Y.columns.get_level_values("category")
    assert set(oecd.Y.columns.get_level_values("region")) == set(oecd.get_regions())

    removed = [entry for entry in oecd.meta.modification_history if "statistical discrepancy" in entry]
    assert len(removed) == 1
    recorded_fd, recorded_fi = (float(val) for val in re.findall(r"total (\S+) Million USD", removed[0]))
    factor_rows = raw.index.str.fullmatch("TLS|VA") | raw.index.str.contains("VALU|TAX")
    io_rows = ~factor_rows & ~raw.index.isin(["OUT", "OUTPUT"])
    assert recorded_fd == pytest.approx(raw.loc[io_rows, "DISC"].sum())
    assert recorded_fi == pytest.approx(raw.loc[factor_rows, "DISC"].sum())

    oecd.calc_all()
    agg = oecd.copy().aggregate(region_agg="global")
    assert agg.get_regions().tolist() == ["global"]
    assert agg.Y.to_numpy().sum() == pytest.approx(oecd.Y.to_numpy().sum())
    assert agg.factor_inputs.D_cba.to_numpy().sum() == pytest.approx(oecd.factor_inputs.D_cba.to_numpy().sum())


@pytest.mark.parametrize("oecd_file", ["ICIO2016_2003.csv", "ICIO2018_2010.CSV"])
def test_oecd_aggregate_final_demand_by_region(oecd_file):
    """Aggregation keeps the final demand and footprints of each region.

    The regions of Z are sorted, those of the final demand are in file order.
    """
    oecd = pymrio.parse_oecd(os.path.join(testpath, "mock_mrios", "oecd_mock", oecd_file))
    assert list(oecd.get_regions()) != list(oecd.Y.columns.get_level_values("region").unique())

    agg = oecd.aggregate(sector_agg="total", inplace=False)
    for full, total in ((oecd.Y, agg.Y), (oecd.factor_inputs.F_Y, agg.factor_inputs.F_Y)):
        pdt.assert_series_equal(total.sum(), full.sum()[total.columns])

    oecd.calc_all()
    agg_post = oecd.aggregate(sector_agg="total", inplace=False)
    pdt.assert_frame_equal(
        agg_post.factor_inputs.D_cba_reg, oecd.factor_inputs.D_cba_reg[agg_post.get_regions()], check_names=False
    )


def test_oecd_2016():
    """Test parsing OECD2016."""
    oecd_mockpath = os.path.join(testpath, "mock_mrios", "oecd_mock")
    oecd_IO_file = os.path.join(oecd_mockpath, "ICIO2016_2003.csv")

    oecd_file = pymrio.parse_oecd(path=oecd_IO_file)
    oecd_year = pymrio.parse_oecd(path=oecd_mockpath, year=2003)

    assert oecd_file == oecd_year

    with pytest.raises(FileNotFoundError):
        _ = pymrio.parse_oecd(oecd_mockpath, year=1077)
    with pytest.raises(pymrio.ParserError):
        _ = pymrio.parse_oecd(oecd_mockpath)

    oecd = oecd_file
    oecd.calc_all()

    # Test standard values
    assert np.allclose(oecd.Z.loc[("AUS", "C01T05AGR"), ("AUS", "C01T05AGR")], 23697.221)
    assert np.allclose(oecd.Z.loc[("NZL", "C23PET"), ("AUS", "C20WOD")], 684.49784)
    assert np.allclose(oecd.Y.loc[("NZL", "C23PET"), ("PER", "DIRP")], 14822221.0)

    # Test aggregation
    assert "CHN" in oecd.get_regions()
    assert "CN1" not in oecd.get_regions()
    assert "CN2" not in oecd.get_regions()

    assert oecd.Z.shape == (32, 32)

    assert np.allclose(oecd.Z.loc[("CHN", "C01T05AGR"), ("AUS", "C15T16FOD")], 6932.1858)
    assert np.allclose(oecd.Z.loc[("CHN", "C01T05AGR"), ("AUS", "C15T16FOD")], 6932.1858)
    assert np.allclose(oecd.Y.loc[("CHN", "C23PET"), ("NZL", "HFCE")], 24074818)
    assert np.allclose(oecd.factor_inputs.F.loc["VA+TAXSUB", ("CHN", "C20WOD")], 569612.84)


def test_oecd_2018():
    """Test parsing OECD2018."""
    oecd_mockpath = os.path.join(testpath, "mock_mrios", "oecd_mock")
    oecd_IO_csv = os.path.join(oecd_mockpath, "ICIO2018_2010.CSV")
    oecd_IO_zip = os.path.join(oecd_mockpath, "ICIO2018_2010.zip")

    oecd_csv = pymrio.parse_oecd(path=oecd_IO_csv)
    oecd_zip = pymrio.parse_oecd(path=oecd_IO_zip)
    oecd_year = pymrio.parse_oecd(path=oecd_mockpath, year=2010)

    assert oecd_csv == oecd_zip == oecd_year

    oecd = oecd_zip

    # Test aggregation
    assert "MEX" in oecd.get_regions()
    assert "MX1" not in oecd.get_regions()

    assert np.allclose(oecd.Z.loc[("BEL", "16"), ("AUS", "05T06")], 150.89421)
    assert np.allclose(oecd.Y.loc[("BRA", "09"), ("COL", "GGFC")], 11211977)
    assert np.allclose(oecd.factor_inputs.F.loc["VALU", ("MEX", "01T03")], 284552.21)
    assert np.allclose(oecd.factor_inputs.F.loc["MEX_TAXSUB", ("BEL", "16")], 1.66161232097811)


def test_parse_eora26(fix_testmrio_calc):
    """Test parsing Eora26."""
    eora_mockpath = os.path.join(testpath, "mock_mrios", "eora26_mock")

    test_mrio = fix_testmrio_calc.testmrio

    with pytest.warns(FutureWarning, match=r"parse_eora26 is deprecated.*issues/186"):
        eora_short = pymrio.parse_eora26(eora_mockpath, year=2010)
    with pytest.warns(FutureWarning, match="parse_eora26 is deprecated"):
        eora_full = pymrio.parse_eora26(eora_mockpath, year=2010, country_names="full")

    for eora in (eora_short, eora_full):
        assert (eora.unit["unit"] == "000 USD").all()
        assert (eora.VA.unit["unit"] == "000 USD").all()

    eora_short.calc_all()

    assert test_mrio.emissions.D_cba.iloc[1, 1] == pytest.approx(eora_short.Q.D_cba.iloc[1, 1])

    assert eora_short.get_regions()[0] == "reg1"
    assert eora_full.get_regions()[0] == "Region 1"

    with pytest.raises(pymrio.ParserError), pytest.warns(FutureWarning, match="parse_eora26 is deprecated"):
        _ = pymrio.parse_eora26(eora_mockpath, year=2010, country_names="bogus")


def test_parse_gloria():
    """Test parsing Gloria."""
    gloria_mockpath = os.path.join(testpath, "mock_mrios", "gloria_mock")

    prices = ["bp", "pp"]
    country_names = ["gloria", "full"]
    constructs = ["A", "B", "C", "D"]

    for country_name in country_names:
        for price in prices:
            for construct in constructs:
                with warnings.catch_warnings():
                    warnings.simplefilter(action="ignore", category=FutureWarning)
                    gloria = pymrio.parse_gloria(
                        gloria_mockpath,
                        price=price,
                        country_names=country_name,
                        construct=construct,
                    )
                    gloria.calc_all()
                    assert gloria.meta.year == 2022


def test_parsers_store_year():
    """The parsed year is stored in the metadata (GH #18)."""
    mock = Path(testpath) / "mock_mrios"
    assert pymrio.parse_oecd(mock / "oecd_mock" / "ICIO2016_2003.csv").meta.year == 2003
    assert pymrio.parse_oecd(mock / "oecd_mock", year=2003).meta.metadata["year"] == 2003
    assert pymrio.parse_wiod(mock / "wiod_mock", year=2009).meta.year == 2009


def test_parse_exio3_year_from_name(tmp_path):
    """parse_exiobase3 takes the year from the IOT_<year>_<system> name (GH #18)."""
    exio3_path = tmp_path / "IOT_2011_pxp"
    shutil.copytree(Path(testpath) / "mock_mrios" / "exio3_mock", exio3_path)
    assert pymrio.parse_exiobase3(exio3_path).meta.year == 2011
    old_name_path = tmp_path / "exiobase3.4_iot_2009_pxp"
    shutil.copytree(Path(testpath) / "mock_mrios" / "exio3_mock", old_name_path)
    assert pymrio.parse_exiobase3(old_name_path).meta.year == 2009
    assert pymrio.parse_exiobase3(Path(testpath) / "mock_mrios" / "exio3_mock").meta.year is None


if __name__ == "__main__":
    test_parse_gloria()
