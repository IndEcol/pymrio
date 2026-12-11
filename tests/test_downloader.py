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
