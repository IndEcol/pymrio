"""Tests for the downloader, with the network calls replaced by local data."""

import hashlib
import io
import os
import re
import urllib.parse
import zipfile

import pytest
import requests

import pymrio.tools.iodownloader as iodownloader


class _FakeResponse:
    def __init__(self, content=b"", json=None):
        self.content = content
        self.status_code = 200
        self._json = json

    def json(self):
        return self._json

    def close(self):
        pass

    def iter_content(self, chunk_size):
        for start in range(0, len(self.content), chunk_size):
            yield self.content[start : start + chunk_size]


def _fake_oecd_v2023(url, subfolder="", **kwargs):
    """Return a zip shaped like an OECD v2023 bundle, with one csv per year."""
    bundle = next(yy for yy, uu in iodownloader.OECD_CONFIG["datafiles"]["v2023"].items() if uu == url)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for year in range(int(bundle[:4]), int(bundle[-4:]) + 1):
            zf.writestr(f"{subfolder}{year}_SML.csv", "data")
    return _FakeResponse(buffer.getvalue())


def test_download_oecd_v2023_repeated(tmp_path, monkeypatch):
    """A second download must neither rename files nor download again (#156)."""
    calls = []

    def fake_ssl_fix(url, **kwargs):
        calls.append(url)
        return _fake_oecd_v2023(url, **kwargs)

    monkeypatch.setattr(iodownloader, "ssl_fix", fake_ssl_fix)

    iodownloader.download_oecd(tmp_path, years="1995-2000")
    expected = {f"ICIO2023_{year}.csv" for year in range(1995, 2001)} | {"download_log.json"}
    assert set(os.listdir(tmp_path)) == expected
    assert len(calls) == 1

    iodownloader.download_oecd(tmp_path, years=[1995, 2001])
    expected |= {f"ICIO2023_{year}.csv" for year in range(2001, 2006)}
    assert set(os.listdir(tmp_path)) == expected
    assert len(calls) == 2

    iodownloader.download_oecd(tmp_path, years="1995-2000", overwrite_existing=True)
    assert set(os.listdir(tmp_path)) == expected
    assert len(calls) == 3


def test_download_oecd_v2023_subfolder(tmp_path, monkeypatch):
    """A zip holding a folder gets the folder renamed, with its files inside."""
    monkeypatch.setattr(iodownloader, "ssl_fix", lambda url, **kw: _fake_oecd_v2023(url, subfolder="data/"))

    iodownloader.download_oecd(tmp_path, years="1995-2000")
    assert set(os.listdir(tmp_path)) == {"ICIO2023_data", "download_log.json"}
    assert len(os.listdir(tmp_path / "ICIO2023_data")) == 6


def _zenodo_record(recid, version, files):
    """Return a Zenodo API record of an EXIOBASE 3 release with md5 checksums."""
    return {
        "id": recid,
        "doi": f"10.5281/zenodo.{recid}",
        "conceptrecid": iodownloader.EXIOBASE3_CONFIG["concept_recid"],
        "metadata": {"version": version},
        "files": [
            {"key": key, "checksum": "md5:" + hashlib.md5(content).hexdigest()} for key, content in files.items()
        ],
    }


class _FakeZenodo:
    """Answer Zenodo API and file requests for two EXIOBASE 3 releases."""

    def __init__(self):
        self.files = {
            "2": {"IOT_2022_ixi.zip": b"new ixi", "IOT_2022_pxp.zip": b"new pxp", "Changelog.txt": b"log"},
            "1": {"IOT_2021_ixi.zip": b"old ixi", "IOT_2022_ixi.zip": b"old 2022 ixi"},
        }
        self.records = {
            "2": _zenodo_record(2, "3.11.2", self.files["2"]),
            "1": _zenodo_record(1, "3.9.6", self.files["1"]),
        }
        self.downloads = []

    def get(self, url, params=None, **kwargs):
        api = iodownloader.EXIOBASE3_CONFIG["api_url"]
        concept = iodownloader.EXIOBASE3_CONFIG["concept_recid"]
        if url == f"{api}/{concept}":
            return _FakeResponse(json=self.records["2"])
        if url.startswith(f"{api}/"):
            recid = url.rsplit("/", 1)[1]
            if recid in self.records:
                return _FakeResponse(json=self.records[recid])
            return _FakeResponse(json={**self.records["2"], "conceptrecid": "999"})
        if url == api:
            # One release per page to exercise pagination.
            return _FakeResponse(json={"hits": {"hits": [self.records["2"]]}, "links": {"next": f"{api}?page=2"}})
        if url == f"{api}?page=2":
            return _FakeResponse(json={"hits": {"hits": [self.records["1"]]}, "links": {}})
        recid, filename = re.fullmatch(r"https://zenodo.org/records/(\d+)/files/(.+)\?download=1", url).groups()
        self.downloads.append((recid, filename))
        return _FakeResponse(self.files[recid][filename])


@pytest.fixture
def zenodo(monkeypatch):
    """Replace network access of the downloader by a fake Zenodo."""
    fake = _FakeZenodo()
    monkeypatch.setattr(iodownloader.requests, "get", fake.get)
    return fake


def test_download_exiobase3_latest_by_default(tmp_path, zenodo):
    """Without doi or version the latest release is downloaded and verified."""
    log = iodownloader.download_exiobase3(tmp_path, years=2022)
    assert sorted(zenodo.downloads) == [("2", "IOT_2022_ixi.zip"), ("2", "IOT_2022_pxp.zip")]
    assert (tmp_path / "IOT_2022_ixi.zip").read_bytes() == b"new ixi"
    assert log._content["version"] == "3.11.2 (10.5281/zenodo.2)"


@pytest.mark.parametrize(
    "selection",
    [
        {"version": "3.9.6"},
        {"version": "v3.9.6"},
        {"doi": "10.5281/zenodo.1"},
        {"doi": "https://doi.org/10.5281/zenodo.1"},
    ],
)
def test_download_exiobase3_selects_older_release(tmp_path, zenodo, selection):
    """A version number or release DOI selects that release; years default to all."""
    iodownloader.download_exiobase3(tmp_path, system="ixi", **selection)
    assert sorted(zenodo.downloads) == [("1", "IOT_2021_ixi.zip"), ("1", "IOT_2022_ixi.zip")]


@pytest.mark.parametrize(
    "selection,message",
    [
        ({"version": "3.99"}, "3.11.2, 3.9.6"),
        ({"doi": "10.1000/other"}, "not a Zenodo DOI"),
        ({"doi": "10.5281/zenodo.42"}, "not an EXIOBASE 3 release"),
        ({"doi": "10.5281/zenodo.1", "version": "3.9.6"}, "either doi or version"),
    ],
)
def test_download_exiobase3_invalid_release(tmp_path, zenodo, selection, message):
    """Unknown or ambiguous releases fail before any download."""
    with pytest.raises(ValueError, match=message):
        iodownloader.download_exiobase3(tmp_path, **selection)
    assert zenodo.downloads == []


def test_download_exiobase3_missing_file_warns(tmp_path, zenodo):
    """Files absent from a release are reported instead of silently skipped."""
    with pytest.warns(UserWarning, match="IOT_2021_pxp.zip"):
        iodownloader.download_exiobase3(tmp_path, years=2021, version="3.9.6")
    assert zenodo.downloads == [("1", "IOT_2021_ixi.zip")]


def test_download_exiobase3_checksums(tmp_path, zenodo):
    """Existing files are checked against the release, corrupt downloads fail."""
    (tmp_path / "IOT_2022_ixi.zip").write_bytes(b"new ixi")
    iodownloader.download_exiobase3(tmp_path, years=2022, system="ixi")
    assert zenodo.downloads == []

    with pytest.warns(UserWarning, match="differs from release 3.9.6"):
        iodownloader.download_exiobase3(tmp_path, years=2022, system="ixi", version="3.9.6")
    assert zenodo.downloads == []

    iodownloader.download_exiobase3(tmp_path, years=2022, system="ixi", version="3.9.6", overwrite_existing=True)
    assert (tmp_path / "IOT_2022_ixi.zip").read_bytes() == b"old 2022 ixi"

    zenodo.files["2"]["IOT_2022_ixi.zip"] = b"corrupt"
    with pytest.raises(OSError, match="Checksum mismatch"):
        iodownloader.download_exiobase3(tmp_path, years=2022, system="ixi", overwrite_existing=True)
    # the existing file is kept
    assert (tmp_path / "IOT_2022_ixi.zip").read_bytes() == b"old 2022 ixi"


def test_download_exiobase3_retry_after_corrupt_download(tmp_path, zenodo):
    """A corrupt download leaves no file behind, so the retry downloads it again."""
    content = zenodo.files["2"]["IOT_2022_ixi.zip"]
    zenodo.files["2"]["IOT_2022_ixi.zip"] = b"corrupt"
    with pytest.raises(OSError, match="Checksum mismatch"):
        iodownloader.download_exiobase3(tmp_path, years=2022, system="ixi")
    assert os.listdir(tmp_path) == ["download_log.json"]

    zenodo.files["2"]["IOT_2022_ixi.zip"] = content
    iodownloader.download_exiobase3(tmp_path, years=2022, system="ixi")
    assert (tmp_path / "IOT_2022_ixi.zip").read_bytes() == content


def test_interrupted_download_leaves_no_file(tmp_path, monkeypatch):
    """A connection lost during the download does not leave an incomplete file."""

    class _Interrupted(_FakeResponse):
        def iter_content(self, chunk_size):
            yield b"first chunk"
            raise requests.exceptions.ConnectionError("connection lost")

    monkeypatch.setattr(iodownloader.requests, "get", lambda url, **kwargs: _Interrupted())
    with pytest.raises(requests.exceptions.ConnectionError):
        iodownloader.download_oecd(tmp_path, version="v2021", years=[2010])
    assert {ff.name for ff in tmp_path.iterdir()} <= {"download_log.json"}


def test_download_gloria_deprecated(tmp_path):
    """download_gloria warns that it is deprecated and points to the manual download (#187)."""
    with (
        pytest.warns(FutureWarning, match="download_gloria is deprecated") as record,
        pytest.raises(NotImplementedError, match="ielab-gloria"),
    ):
        iodownloader.download_gloria(tmp_path)

    assert record[0].filename == __file__
    assert not list(tmp_path.iterdir())


_EORA_EMAIL = "eora.user@example.org"
_EORA_PASSWORD = "s3cret-Pa55word"
_ignore_eora_deprecation = pytest.mark.filterwarnings("ignore:download_eora26 is deprecated:FutureWarning")


class _FakeEora:
    """Answer Eora login and file requests, optionally failing file downloads."""

    def __init__(self, status_code=200):
        self.status_code = status_code
        self.requests = []

    def post(self, url, data=None, **kwargs):
        response = _FakeResponse()
        response.text = "login ok"
        return response

    def get(self, url, params=None, **kwargs):
        full_url = requests.Request("GET", url, params=params).prepare().url
        parsed = urllib.parse.urlsplit(full_url)
        self.requests.append((parsed.path.rsplit("/", 1)[1], urllib.parse.parse_qs(parsed.query)))
        response = _FakeResponse(b"eora data")
        response.status_code = self.status_code
        return response


@pytest.fixture
def eora(monkeypatch):
    """Replace network access of the Eora26 downloader by a fake server."""
    fake = _FakeEora()
    monkeypatch.setattr(iodownloader.requests, "get", fake.get)
    monkeypatch.setattr(iodownloader.requests, "post", fake.post)
    return fake


@_ignore_eora_deprecation
def test_download_eora26_credentials_not_logged(tmp_path, eora):
    """Eora credentials reach the server but never the download log (#31)."""
    iodownloader.download_eora26(tmp_path, email=_EORA_EMAIL, password=_EORA_PASSWORD, years=2016)

    assert set(os.listdir(tmp_path)) == {"Eora26_2016_bp.zip", "indices.zip", "download_log.json"}
    assert (tmp_path / "Eora26_2016_bp.zip").read_bytes() == b"eora data"
    assert eora.requests == [
        ("Eora26_2016_bp.zip", {"email": [_EORA_EMAIL], "pass": [_EORA_PASSWORD]}),
        ("indices.zip", {}),
    ]

    log = (tmp_path / "download_log.json").read_text()
    assert "Eora26_2016_bp.zip" in log
    assert _EORA_PASSWORD not in log
    assert _EORA_EMAIL not in log


@_ignore_eora_deprecation
@pytest.mark.parametrize(
    ("prices", "expected"),
    [
        ("bp", ["Eora26_2016_bp.zip"]),
        ("pp", ["Eora26_2016_pp.zip"]),
        (["pp"], ["Eora26_2016_pp.zip"]),
        (["bp", "pp"], ["Eora26_2016_bp.zip", "Eora26_2016_pp.zip"]),
    ],
)
def test_download_eora26_prices(tmp_path, eora, prices, expected):
    """The requested price systems are downloaded (#185)."""
    iodownloader.download_eora26(tmp_path, email=_EORA_EMAIL, password=_EORA_PASSWORD, years=2016, prices=prices)

    assert [name for name, _ in eora.requests] == [*expected, "indices.zip"]
    assert set(os.listdir(tmp_path)) == {*expected, "indices.zip", "download_log.json"}


@_ignore_eora_deprecation
@pytest.mark.parametrize("prices", ["xx", ["bp", "purchaser"], []])
def test_download_eora26_invalid_prices(tmp_path, eora, prices):
    """Unknown price systems raise before anything is requested."""
    with pytest.raises(ValueError, match="prices must be"):
        iodownloader.download_eora26(tmp_path, email=_EORA_EMAIL, password=_EORA_PASSWORD, years=2016, prices=prices)

    assert eora.requests == []


def test_download_eora26_deprecated(tmp_path, eora):
    """download_eora26 warns that Eora support is deprecated (#186)."""
    with (
        pytest.warns(FutureWarning, match=r"download_eora26 is deprecated.*issues/186") as record,
        pytest.raises(ValueError, match="prices must be"),
    ):
        iodownloader.download_eora26(tmp_path, email=_EORA_EMAIL, password=_EORA_PASSWORD, prices="xx")

    assert record[0].filename == __file__
    assert eora.requests == []


@_ignore_eora_deprecation
def test_download_eora26_credentials_not_in_http_error(tmp_path, eora):
    """A failed Eora download reports the url without the credentials (#31)."""
    eora.status_code = 403
    with pytest.raises(requests.exceptions.HTTPError, match="Eora26_2016_bp.zip") as error:
        iodownloader.download_eora26(tmp_path, email=_EORA_EMAIL, password=_EORA_PASSWORD, years=2016)

    assert _EORA_PASSWORD not in str(error.value)
    assert _EORA_EMAIL not in str(error.value)


@_ignore_eora_deprecation
def test_download_eora26_credentials_not_in_connection_error(tmp_path, eora, monkeypatch):
    """A connection error reports the url without the credentials (#31)."""

    def failing_get(url, params=None, **kwargs):
        full_url = requests.Request("GET", url, params=params).prepare().url
        raise requests.exceptions.ConnectionError(f"Max retries exceeded with url: {full_url}")

    monkeypatch.setattr(iodownloader.requests, "get", failing_get)
    with pytest.raises(requests.exceptions.ConnectionError, match="Eora26_2016_bp.zip") as error:
        iodownloader.download_eora26(tmp_path, email=_EORA_EMAIL, password=_EORA_PASSWORD, years=2016)

    assert _EORA_PASSWORD not in str(error.value)
    assert "%40" not in str(error.value)


_DATAVERSE_STORE = "https://objectstore.example.org/"


class _FakeDataverse:
    """Serve a WIOD Dataverse dataset from memory, including range requests."""

    def __init__(self, files, config=iodownloader.WIOD2013_CONFIG):
        self.api = config["dataverse_api"]
        self.doi = config["doi"]
        self.files = dict(files)
        self.ids = {name: 1000 + nr for nr, name in enumerate(self.files)}
        self.checksums = {name: hashlib.sha1(content).hexdigest() for name, content in self.files.items()}
        self.bytes_sent = dict.fromkeys(self.files, 0)
        self.requests = 0

    def get(self, url, params=None, headers=None, stream=False, **kwargs):
        self.requests += 1
        headers = headers or {}
        if url == f"{self.api}/datasets/:persistentId/versions/:latest-published":
            assert params == {"persistentId": self.doi}
            datafiles = [
                {
                    "dataFile": {
                        "id": self.ids[name],
                        "filename": name,
                        "checksum": {"type": "SHA-1", "value": self.checksums[name]},
                    }
                }
                for name in self.files
            ]
            return _FakeResponse(json={"data": {"versionNumber": 2, "versionMinorNumber": 1, "files": datafiles}})

        if url.startswith(f"{self.api}/access/datafile/"):
            file_id = int(url.rsplit("/", 1)[1])
        elif url.startswith(_DATAVERSE_STORE):
            file_id = int(url[len(_DATAVERSE_STORE) :])
        else:
            raise AssertionError(f"Unexpected request to {url}")
        name = next(name for name, nr in self.ids.items() if nr == file_id)
        content = self.files[name]

        response = _FakeResponse(content)
        # access urls redirect to the object store
        response.url = f"{_DATAVERSE_STORE}{file_id}"
        response.headers = {}
        if "Range" in headers:
            first, last = (int(pos) for pos in headers["Range"].removeprefix("bytes=").split("-"))
            response.content = content[first : last + 1]
            response.status_code = 206
            response.headers["Content-Range"] = f"bytes {first}-{first + len(response.content) - 1}/{len(content)}"
        self.bytes_sent[name] += len(response.content)
        return response


def _zip_bytes(members, compression=zipfile.ZIP_DEFLATED):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=compression) as zf:
        for name, content in members.items():
            zf.writestr(name, content)
    return buffer.getvalue()


_WIOT_CONTENT = {year: os.urandom(200_000) for year in ("09", "10")}
_ENV_CONTENT = {name: os.urandom(2_000) for name in ("AIR", "CO2", "EM", "EU", "lan", "mat", "wat")}
_SEA_CONTENT = b"sea data" * 100


@pytest.fixture
def dataverse(monkeypatch):
    """Replace network access of the WIOD downloader by a fake Dataverse."""
    files = {
        "WIOTS_in_EXCEL.zip": _zip_bytes(
            {f"WIOT{year}_ROW_Sep12.xlsx": content for year, content in _WIOT_CONTENT.items()},
            compression=zipfile.ZIP_STORED,
        ),
        "Socio_Economic_Accounts_July14.xlsx": _SEA_CONTENT,
        "Environmental_Accounts.zip": _zip_bytes(
            {f"{name}_may12.zip": content for name, content in _ENV_CONTENT.items()}
        ),
        "Exchange_Rates.xlsx": b"not requested",
    }
    fake = _FakeDataverse(files)
    monkeypatch.setattr(iodownloader.requests, "get", fake.get)
    # small read buffer: members are read with several range requests
    monkeypatch.setattr(iodownloader, "_RANGE_BUFFER_SIZE", 8 * 1024)
    return fake


def test_download_wiod2013(tmp_path, dataverse):
    """Only the requested years and accounts are extracted from the archives (GH #83)."""
    log = iodownloader.download_wiod2013(tmp_path, years=[2009], satellites=["SEA", "air", "lan"])

    assert set(os.listdir(tmp_path)) == {
        "WIOT09_ROW_Sep12.xlsx",
        "WIOD_SEA_July14.xlsx",
        "AIR_may12.zip",
        "lan_may12.zip",
        "download_log.json",
    }
    assert (tmp_path / "WIOT09_ROW_Sep12.xlsx").read_bytes() == _WIOT_CONTENT["09"]
    assert (tmp_path / "WIOD_SEA_July14.xlsx").read_bytes() == _SEA_CONTENT
    assert (tmp_path / "AIR_may12.zip").read_bytes() == _ENV_CONTENT["AIR"]
    assert (tmp_path / "lan_may12.zip").read_bytes() == _ENV_CONTENT["lan"]

    # the table of 2010 was not transferred (only the table of 2009 and the zip directory)
    assert dataverse.bytes_sent["WIOTS_in_EXCEL.zip"] < 0.75 * len(dataverse.files["WIOTS_in_EXCEL.zip"])
    assert dataverse.bytes_sent["Exchange_Rates.xlsx"] == 0

    assert "doi:10.34894/XDTAUZ, version 2.1" in log.version
    assert "WIOT09_ROW_Sep12.xlsx" in (tmp_path / "download_log.json").read_text()


def test_download_wiod2013_all_and_existing(tmp_path, dataverse):
    """By default all years and accounts are downloaded; existing files are kept unless overwritten."""
    iodownloader.download_wiod2013(tmp_path)
    assert {ff.name for ff in tmp_path.iterdir()} == {
        "WIOT09_ROW_Sep12.xlsx",
        "WIOT10_ROW_Sep12.xlsx",
        "WIOD_SEA_July14.xlsx",
        "download_log.json",
        *(f"{name}_may12.zip" for name in _ENV_CONTENT),
    }

    (tmp_path / "WIOT10_ROW_Sep12.xlsx").write_bytes(b"local")
    (tmp_path / "WIOD_SEA_July14.xlsx").write_bytes(b"local")
    iodownloader.download_wiod2013(tmp_path, years="10", satellites="SEA")
    assert (tmp_path / "WIOT10_ROW_Sep12.xlsx").read_bytes() == b"local"
    assert (tmp_path / "WIOD_SEA_July14.xlsx").read_bytes() == b"local"

    iodownloader.download_wiod2013(tmp_path, years="10", satellites="SEA", overwrite_existing=True)
    assert (tmp_path / "WIOT10_ROW_Sep12.xlsx").read_bytes() == _WIOT_CONTENT["10"]
    assert (tmp_path / "WIOD_SEA_July14.xlsx").read_bytes() == _SEA_CONTENT


def test_download_wiod2013_unknown_year_and_satellite(tmp_path, dataverse):
    """Missing years warn, unknown satellite accounts raise before any request."""
    with pytest.raises(ValueError, match="Unknown WIOD satellite accounts"):
        iodownloader.download_wiod2013(tmp_path, satellites=["SEA", "GHG"])
    assert dataverse.requests == 0

    with pytest.warns(UserWarning, match="No WIOD table for the year 98"):
        iodownloader.download_wiod2013(tmp_path, years=[1998, 2010], satellites=[])
    assert {ff.name for ff in tmp_path.iterdir()} == {"WIOT10_ROW_Sep12.xlsx", "download_log.json"}


def test_download_wiod2013_corrupted_files(tmp_path, dataverse):
    """Corrupted downloads raise and leave no file behind."""
    dataverse.files["Socio_Economic_Accounts_July14.xlsx"] = b"corrupted"
    with pytest.raises(OSError, match="Checksum mismatch"):
        iodownloader.download_wiod2013(tmp_path, years=[], satellites=["SEA"])

    archive = dataverse.files["WIOTS_in_EXCEL.zip"]
    start = archive.index(_WIOT_CONTENT["09"])
    dataverse.files["WIOTS_in_EXCEL.zip"] = archive[:start] + b"X" + archive[start + 1 :]
    with pytest.raises(zipfile.BadZipFile):
        iodownloader.download_wiod2013(tmp_path, years=[2009], satellites=[])

    assert {ff.name for ff in tmp_path.iterdir()} <= {"download_log.json"}


_WIOT2016_CONTENT = {year: os.urandom(100_000) for year in ("2013", "2014")}
_SEA2016_CONTENT = b"sea 2016 data" * 100


@pytest.fixture
def dataverse2016(monkeypatch):
    """Replace network access of the WIOD 2016 downloader by a fake Dataverse."""
    files = {
        "WIOTS_in_EXCEL.zip": _zip_bytes(
            {f"WIOT{year}_Nov16_ROW.xlsb": content for year, content in _WIOT2016_CONTENT.items()},
            compression=zipfile.ZIP_STORED,
        ),
        "Socio_Economic_Accounts.xlsx": _SEA2016_CONTENT,
        "WIOTS_in_R.zip": b"not requested",
    }
    fake = _FakeDataverse(files, config=iodownloader.WIOD2016_CONFIG)
    monkeypatch.setattr(iodownloader.requests, "get", fake.get)
    monkeypatch.setattr(iodownloader, "_RANGE_BUFFER_SIZE", 8 * 1024)
    return fake


def test_download_wiod2016(tmp_path, dataverse2016):
    """Only the requested years are extracted from the WIOD 2016 archive (GH #68)."""
    log = iodownloader.download_wiod2016(tmp_path, years=[14])

    assert {ff.name for ff in tmp_path.iterdir()} == {
        "WIOT2014_Nov16_ROW.xlsb",
        "Socio_Economic_Accounts.xlsx",
        "download_log.json",
    }
    assert (tmp_path / "WIOT2014_Nov16_ROW.xlsb").read_bytes() == _WIOT2016_CONTENT["2014"]
    assert (tmp_path / "Socio_Economic_Accounts.xlsx").read_bytes() == _SEA2016_CONTENT
    assert dataverse2016.bytes_sent["WIOTS_in_EXCEL.zip"] < 0.75 * len(dataverse2016.files["WIOTS_in_EXCEL.zip"])
    assert dataverse2016.bytes_sent["WIOTS_in_R.zip"] == 0
    assert "doi:10.34894/PJ2M1C, version 2.1" in log.version


def test_download_wiod2016_all_existing_and_missing(tmp_path, dataverse2016):
    """All years by default, existing files are kept, missing years warn."""
    iodownloader.download_wiod2016(tmp_path, sea=False)
    assert {ff.name for ff in tmp_path.iterdir()} == {
        "WIOT2013_Nov16_ROW.xlsb",
        "WIOT2014_Nov16_ROW.xlsb",
        "download_log.json",
    }

    (tmp_path / "WIOT2013_Nov16_ROW.xlsb").write_bytes(b"local")
    with pytest.warns(UserWarning, match="No WIOD table for the year 1999"):
        iodownloader.download_wiod2016(tmp_path, years=[2013, 1999], sea=False)
    assert (tmp_path / "WIOT2013_Nov16_ROW.xlsb").read_bytes() == b"local"

    iodownloader.download_wiod2016(tmp_path, years="2013", overwrite_existing=True)
    assert (tmp_path / "WIOT2013_Nov16_ROW.xlsb").read_bytes() == _WIOT2016_CONTENT["2013"]
    assert (tmp_path / "Socio_Economic_Accounts.xlsx").read_bytes() == _SEA2016_CONTENT

    dataverse2016.files["Socio_Economic_Accounts.xlsx"] = b"corrupted"
    with pytest.raises(OSError, match="Checksum mismatch"):
        iodownloader.download_wiod2016(tmp_path, years=[], overwrite_existing=True)
    assert (tmp_path / "Socio_Economic_Accounts.xlsx").read_bytes() == _SEA2016_CONTENT


def test_http_range_reader_requires_range_support(monkeypatch):
    """Servers without range requests give a clear error."""
    monkeypatch.setattr(iodownloader.requests, "get", lambda url, **kwargs: _FakeResponse(b"full content"))
    with pytest.raises(requests.exceptions.HTTPError, match="range request"):
        iodownloader._HttpRangeReader("https://example.org/archive.zip")


def test_http_range_reader_error_without_signature(monkeypatch, dataverse):
    """Errors do not contain the signed url of the object store."""
    url = f"{dataverse.api}/access/datafile/{dataverse.ids['WIOTS_in_EXCEL.zip']}"
    reader = iodownloader._HttpRangeReader(url)
    reader.url += "?X-Amz-Signature=secret"
    monkeypatch.setattr(iodownloader.requests, "get", lambda url, **kwargs: _FakeResponse(b"expired"))
    with pytest.raises(requests.exceptions.HTTPError, match="range request") as error:
        reader.read(10)
    assert "secret" not in str(error.value)
    assert url in str(error.value)
