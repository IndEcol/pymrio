"""Utility functions for automatic downloading of public MRIO databases."""

import contextlib
import getpass
import hashlib
import io
import itertools
import os
import re
import shutil
import warnings
import zipfile

import requests

from pymrio.core.constants import EORA_DEPRECATION_MESSAGE, GLORIA_URLS
from pymrio.tools.iometadata import MRIOMetaData
from pymrio.tools.ioutil import filename_from_url, ssl_fix

WIOD2013_CONFIG = {
    # WIOD 2013 release on DataverseNL (CC BY 4.0, no login required)
    "doi": "doi:10.34894/XDTAUZ",
    "dataverse_api": "https://dataverse.nl/api",
    "wiot_archive": "WIOTS_in_EXCEL.zip",
    "sea_file": "Socio_Economic_Accounts_July14.xlsx",
    "env_archive": "Environmental_Accounts.zip",
    # name of the SEA file expected by parse_wiod
    "sea_storage_name": "WIOD_SEA_July14.xlsx",
    "satellites": ["SEA", "AIR", "CO2", "EM", "EU", "lan", "mat", "wat"],
}

WIOD2016_CONFIG = {
    # WIOD 2016 release on DataverseNL (CC BY 4.0, no login required)
    "doi": "doi:10.34894/PJ2M1C",
    "dataverse_api": "https://dataverse.nl/api",
    "wiot_archive": "WIOTS_in_EXCEL.zip",
    "sea_file": "Socio_Economic_Accounts.xlsx",
}

EORA26_CONFIG = {
    "url_db_view": "http://worldmrio.com/simplified/",
    "url_db_content": "http://worldmrio.com/",
}

EXIOBASE3_CONFIG = {
    # The Zenodo concept record groups all EXIOBASE 3 releases.
    "api_url": "https://zenodo.org/api/records",
    "concept_doi": "10.5281/zenodo.3583070",
    "concept_recid": "3583070",
}


OECD_CONFIG = {
    "url_db_view": "https://www.oecd.org/sti/ind/inter-country-input-output-tables.htm",  # NOQA
    "url_db_content": "https://www.oecd.org/sti/ind/",
    "mrio_regex": r"ICIO\d\d\d\d_\d\d\d\d\.zip",
    "datafiles": {
        "v2016": {
            "1995": "https://www.oecd.org/sti/ind/ICIO2016_1995.zip",
            "1996": "https://www.oecd.org/sti/ind/ICIO2016_1996.zip",
            "1997": "https://www.oecd.org/sti/ind/ICIO2016_1997.zip",
            "1998": "https://www.oecd.org/sti/ind/ICIO2016_1998.zip",
            "1999": "https://www.oecd.org/sti/ind/ICIO2016_1999.zip",
            "2000": "https://www.oecd.org/sti/ind/ICIO2016_2000.zip",
            "2001": "https://www.oecd.org/sti/ind/ICIO2016_2001.zip",
            "2002": "https://www.oecd.org/sti/ind/ICIO2016_2002.zip",
            "2003": "https://www.oecd.org/sti/ind/ICIO2016_2003.zip",
            "2004": "https://www.oecd.org/sti/ind/ICIO2016_2004.zip",
            "2005": "https://www.oecd.org/sti/ind/ICIO2016_2005.zip",
            "2006": "https://www.oecd.org/sti/ind/ICIO2016_2006.zip",
            "2007": "https://www.oecd.org/sti/ind/ICIO2016_2007.zip",
            "2008": "https://www.oecd.org/sti/ind/ICIO2016_2008.zip",
            "2009": "https://www.oecd.org/sti/ind/ICIO2016_2009.zip",
            "2010": "https://www.oecd.org/sti/ind/ICIO2016_2010.zip",
            "2011": "https://www.oecd.org/sti/ind/ICIO2016_2011.zip",
        },
        "v2018": {
            "2005": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=1f134869-1820-49ce-b8b8-3973ec8db607",  # NOQA
            "2006": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=da62c835-f4fa-4450-bf19-1dd60f88a385",  # NOQA
            "2007": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=c4d4c21d-00db-48d8-9f9a-f722fcdca494",  # NOQA
            "2008": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=1fd2fc03-c140-46f4-818e-9a66b671ff70",  # NOQA
            "2009": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=4cc79090-d1ee-48b6-a252-e75312d32a1c",  # NOQA
            "2010": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=16d04830-3c27-47a5-bc03-e429d27f585e",  # NOQA
            "2011": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=dc48c8c0-f200-487a-aecb-0c2c17fe3ddf",  # NOQA
            "2012": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=cfd03495-8a90-4449-8097-a30f06853cab",  # NOQA
            "2013": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=8c8ac674-1b6c-4c8e-94d1-158f06285659",  # NOQA
            "2014": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=0190bd9d-31d0-4171-bd1c-82d96b88e469",  # NOQA
            "2015": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=9f579ef3-4685-45e4-a0ba-d1acbd9755a6",  # NOQA
        },
        "v2021": {
            "1995-1999": "https://stats.oecd.org/wbos/fileview2.aspx?IDFile=91d8e84b-7406-46b9-af5f-ec096242755c",
            "2000-2004": "https://stats.oecd.org/wbos/fileview2.aspx?IDFile=8adf89dd-18b4-40fe-bc7f-c822052eb961",
            "2005-2009": "https://stats.oecd.org/wbos/fileview2.aspx?IDFile=fe218690-0a3b-44aa-a82c-b3e3da6d24db",
            "2010-2014": "https://stats.oecd.org/wbos/fileview2.aspx?IDFile=2c2f499f-5703-4034-9457-2f7518e8f2fc",
            "2015-2018": "https://stats.oecd.org/wbos/fileview2.aspx?IDFile=59a3d7f2-3f23-40d5-95ca-48da84c0f861",
        },
        "v2023": {
            "1995-2000": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=d26ad811-5b58-4f0c-a4e3-06a1469e475c",
            "2001-2005": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=7cb93dae-e491-4cfd-ac67-889eb7016a4a",
            "2006-2010": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=ea165bfb-3a85-4e0a-afee-6ba8e6c16052",
            "2011-2015": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=1f791bc6-befb-45c5-8b34-668d08a1702a",
            "2016-2020": "http://stats.oecd.org/wbos/fileview2.aspx?IDFile=d1ab2315-298c-4e93-9a81-c6f2273139fe",
        },
    },
}

GLORIA_CONFIG = {"datafiles": GLORIA_URLS}

HEADERS = {
    # Standard headers for downloading files, just python requests gets blocked quite often
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/131.0"
}


@contextlib.contextmanager
def _temporary_download(storage_file):
    """Provide a temporary file name which replaces storage_file on success.

    On errors (e.g. interrupted downloads or checksum mismatches) the temporary
    file is removed and storage_file is not changed. An incomplete file would be
    skipped as already existing file when retrying the download.
    """
    tmp_file = os.fspath(storage_file) + ".part"
    try:
        yield tmp_file
        os.replace(tmp_file, storage_file)
    finally:
        if os.path.exists(tmp_file):
            os.remove(tmp_file)


def _download_urls(
    url_list,
    storage_folder,
    overwrite_existing,
    downlog_handler,
    access_cookie=None,
    headers=HEADERS,
    params=None,
    md5_checksums=None,
):
    """Save url from url_list to storage_folder.

    Parameters
    ----------
    url_list: list of str
        Valid url to download

    storage_folder: str, valid path
        Location to store the download, folder will be created if
        not existing. If the file is already present in the folder,
        the download depends on the setting in 'overwrite_existing'.

    overwrite_existing: boolean, optional
        If False, skip download of file already existing in
        the storage folder (default). Set to True to replace
        files.

    downlog_handler: instance of MRIOMetaData
        Instance of MRIOMetaData to store the download log

    access_cookie: cookie, optional
        Cookie to be passed to the requests.post function fetching the data

    headers: dict, optional
        Header to be passed to the requests.get function fetching the data
        Be default a Firefox, set in the HEADER variable

    params: dict, optional
        Query parameters passed to the requests.get function fetching the
        data, e.g. login credentials. They are not part of the urls in
        url_list and thus never written to the download log or to
        error messages.

    md5_checksums: dict, optional
        Expected MD5 checksums by file name. A downloaded file with another
        checksum is discarded and raises an OSError.

    Returns
    -------
    The downlog_handler is passed back

    """
    for url in url_list:
        filename = filename_from_url(url)
        if downlog_handler.name == "Eora":
            filename = filename.split(".zip")[0] + ".zip"
        if not overwrite_existing and filename in os.listdir(storage_folder):
            downlog_handler._add_fileio(f"Skip download existing file {filename}")
            continue
        storage_file = os.path.join(storage_folder, filename)

        # Using requests here - tried with aiohttp but was actually slower
        # Also don’t use shutil.copyfileobj - corrupts zips from Eora
        # req = requests.post(url, stream=True, cookies=access_cookie)
        try:
            req = requests.get(url, params=params, stream=True, cookies=access_cookie, headers=headers)
        except requests.exceptions.RequestException as err:
            if not params:
                raise
            # The error message contains the full url including the query
            # parameters (e.g. credentials) - only report the url without them.
            raise type(err)(f"{type(err).__name__} for {url}") from None
        if req.status_code != 200:
            raise requests.exceptions.HTTPError(f"HTTP Error {req.status_code} for {url}")
        with _temporary_download(storage_file) as tmp_file:
            with open(tmp_file, "wb") as lf:
                for chunk in req.iter_content(1024 * 5):
                    lf.write(chunk)
            checksum = (md5_checksums or {}).get(filename)
            if checksum and _md5(tmp_file) != checksum:
                downlog_handler._add_fileio(f"Checksum mismatch for downloaded file {filename}")
                downlog_handler.save()
                raise OSError(f"Checksum mismatch for downloaded file {filename}, please retry the download")

        downlog_handler._add_fileio(f"Downloaded {url} to {filename}")
        downlog_handler.save()

    return downlog_handler


def download_oecd(storage_folder, version="v2023", years=None, overwrite_existing=False):
    """Download the OECD ICIO tables.

    Parameters
    ----------
    storage_folder: str, valid path
        Location to store the download, folder will be created if
        not existing. If the file is already present in the folder,
        the download of the specific file will be skipped.

    version: string or int, optional
        Two versions of the ICIO OECD tables are currently availabe:
        Version >v2016<: based on >SNA93< / >ISIC Rev.3<
        Version >v2018<: based on >SNA08< / >ISIC Rev.4< (default)
        Pass any of the identifiers between >< to specifiy the
        version to be downloaded.

    years: list of int (4 digit) or str, optional
        If years is given only downloads the specific years or corresponding bundles in v2021.
        v2021 is only available in 5-years bundles 1995-1999, 2000-2004,..., 2015-2018, specific
        bundles can be specified as str "1995-1999" otherwise the corresponding bundles for
        the required years would be downloaded

    overwrite_existing: boolean, optional
        If False, skip download of file already existing in
        the storage folder (default). Set to True to replace
        files.

    Returns
    -------
    Meta data of the downloaded MRIOs

    """
    # Implementation Notes:
    # For OECD the generic download routines can not be used
    # b/c the 2018 version is coded as aspx fileview property
    # in the html source - instead a hardcoded dict is used
    # to select the url for download

    os.makedirs(storage_folder, exist_ok=True)

    if type(version) is int:
        version = "v" + str(version)

    if version not in ("v2016", "v2018", "v2021", "v2023"):
        raise ValueError("Version not understood")

    if type(years) is int or type(years) is str:
        years = [years]

    if version == "v2021":
        bundle_years = ["1995-1999", "2000-2004", "2005-2009", "2010-2014", "2015-2018"]
    elif version == "v2023":
        bundle_years = ["1995-2000", "2001-2005", "2006-2010", "2011-2015", "2016-2020"]

    if not years:
        if version == "v2018":
            years = range(2005, 2016)
        elif version == "v2021" or version == "v2023":
            years = bundle_years.copy()
        else:
            years = range(1995, 2012)

    years = [str(yy) for yy in years]

    if version == "v2021" or version == "v2023":
        for index, year in enumerate(years):
            if year not in bundle_years:
                for yr in bundle_years:
                    if int(yr[:4]) <= int(year) <= int(yr[-4:]):
                        years[index] = yr

    downlog = MRIOMetaData._make_download_log(
        location=storage_folder,
        description="OECD-ICIO download",
        name="OECD-ICIO",
        system="IxI",
        version=version,
    )

    for yy in years:
        if yy not in OECD_CONFIG["datafiles"][version].keys():
            raise ValueError(f"Datafile for {yy} not specified or available.")

        filename = "ICIO" + version.lstrip("v") + "_" + yy + ".zip"

        if not overwrite_existing:
            if version == "v2021":
                filenames = [f"ICIO{version.lstrip('v')}_{str(yr)}.csv" for yr in range(int(yy[:4]), int(yy[-4:]) + 1)]
                if set(filenames).issubset(os.listdir(storage_folder)):
                    continue
            if version == "v2023":
                filename = "ICIO-" + yy + "-extended.zip"
                filenames = [f"ICIO2023_{yr}.csv" for yr in range(int(yy[:4]), int(yy[-4:]) + 1)]
                if set(filenames).issubset(os.listdir(storage_folder)):
                    continue

            elif filename in os.listdir(storage_folder):
                continue

        req = ssl_fix(OECD_CONFIG["datafiles"][version][yy], stream=True)
        storage_file = os.path.join(storage_folder, filename)

        with _temporary_download(storage_file) as tmp_file, open(tmp_file, "wb") as lf:
            for chunk in req.iter_content(1024 * 5):
                lf.write(chunk)

        if version == "v2021" or version == "v2023":
            with zipfile.ZipFile(storage_file, "r") as zip_ref:
                zip_ref.extractall(storage_folder)
                # top-level names only: renaming a folder moves the files inside it
                extracted = {name.split("/")[0] for name in zip_ref.namelist()}
            os.remove(storage_file)
            if version == "v2023":
                # Only rename what this zip contained; other files in the folder
                # are earlier downloads or the download log.
                for file in extracted:
                    os.replace(
                        os.path.join(storage_folder, file),
                        os.path.join(
                            storage_folder,
                            "ICIO2023_" + file.replace("_SML", ""),
                        ),
                    )

        downlog._add_fileio("Downloaded {} to {}".format(OECD_CONFIG["datafiles"][version][yy], filename))

    downlog.save()

    return downlog


class _HttpRangeReader(io.RawIOBase):
    """Read-only file object for a remote file, based on HTTP range requests.

    Combined with zipfile, this allows to extract single members of large
    remote zip archives without downloading the full archive.
    """

    def __init__(self, url, headers=HEADERS):
        # Resolve redirects once (Dataverse redirects to a pre-signed url of
        # the object store) and get the size of the file.
        req = requests.get(url, headers={**headers, "Range": "bytes=0-0"}, stream=True)
        req.close()
        if req.status_code != 206:
            raise requests.exceptions.HTTPError(f"HTTP Error {req.status_code} for range request to {url}")
        self.url = req.url
        # The resolved url contains a temporary signature: errors report the original url.
        self._source_url = url
        self.size = int(req.headers["Content-Range"].rsplit("/", 1)[1])
        self._headers = headers
        self._pos = 0

    def readable(self):
        """Return True, the file can be read."""
        return True

    def seekable(self):
        """Return True, the file supports random access."""
        return True

    def tell(self):
        """Return the current position."""
        return self._pos

    def seek(self, offset, whence=io.SEEK_SET):
        """Change the current position."""
        if whence == io.SEEK_SET:
            self._pos = offset
        elif whence == io.SEEK_CUR:
            self._pos += offset
        elif whence == io.SEEK_END:
            self._pos = self.size + offset
        else:
            raise ValueError(f"Invalid whence {whence}")
        return self._pos

    def readinto(self, buffer):
        """Read up to len(buffer) bytes at the current position into buffer."""
        if self._pos >= self.size or len(buffer) == 0:
            return 0
        last = min(self._pos + len(buffer), self.size) - 1
        req = requests.get(self.url, headers={**self._headers, "Range": f"bytes={self._pos}-{last}"})
        if req.status_code != 206:
            raise requests.exceptions.HTTPError(f"HTTP Error {req.status_code} for range request to {self._source_url}")
        data = req.content
        buffer[: len(data)] = data
        self._pos += len(data)
        return len(data)


# Read remote zip archives in chunks of this size (bytes)
_RANGE_BUFFER_SIZE = 8 * 1024 * 1024


def _remote_zip_namelist(url):
    """Return the member names of a remote zip archive."""
    with (
        io.BufferedReader(_HttpRangeReader(url), buffer_size=_RANGE_BUFFER_SIZE) as remote,
        zipfile.ZipFile(remote) as zf,
    ):
        return zf.namelist()


def _download_remote_zip_member(url, member, storage_file):
    """Extract member of the remote zip archive at url to storage_file.

    zipfile checks the CRC-32 checksum of the member. The member is written
    to a temporary file first, so no incomplete file is left on errors.
    """
    with (
        _temporary_download(storage_file) as tmp_file,
        io.BufferedReader(_HttpRangeReader(url), buffer_size=_RANGE_BUFFER_SIZE) as remote,
        zipfile.ZipFile(remote) as zf,
        zf.open(member) as source,
        open(tmp_file, "wb") as target,
    ):
        shutil.copyfileobj(source, target, 1024 * 1024)


def _sha1(filename):
    """Calculate the SHA-1 checksum of a file."""
    sha1 = hashlib.sha1()
    with open(filename, "rb") as ff:
        for chunk in iter(lambda: ff.read(1024 * 1024), b""):
            sha1.update(chunk)
    return sha1.hexdigest()


def _dataverse_dataset(api_url, doi):
    """Return the version and the files (by file name) of the latest published Dataverse dataset."""
    url = f"{api_url}/datasets/:persistentId/versions/:latest-published"
    req = requests.get(url, params={"persistentId": doi}, headers=HEADERS)
    if req.status_code != 200:
        raise requests.exceptions.HTTPError(f"HTTP Error {req.status_code} for {url}")
    data = req.json()["data"]
    version = f"{data['versionNumber']}.{data['versionMinorNumber']}"
    files = {ff["dataFile"]["filename"]: ff["dataFile"] for ff in data["files"]}
    return version, files


def download_wiod2013(
    storage_folder,
    years=None,
    satellites=None,
    overwrite_existing=False,
):
    """Download the 2013 release of WIOD from DataverseNL.

    The WIOD 2013 release (1995 - 2011, 40 countries and RoW, 35 sectors)
    is published by the Groningen Growth and Development Centre on
    DataverseNL (https://doi.org/10.34894/XDTAUZ) under the Creative
    Commons Attribution 4.0 license. Please cite Timmer et al. (2015) when
    using the data.

    The world input-output tables are distributed in one large archive (about
    530 MB). This function only downloads the tables of the requested years
    (about 31 MB per year) from this archive. The environmental accounts
    (available for 1995 - 2009) are extracted from their archive, and the
    socio-economic accounts are stored as 'WIOD_SEA_July14.xlsx'. The
    downloaded files can be parsed with pymrio.parse_wiod.

    Note
    ----
    The more recent 2016 release of WIOD (without environmental extensions)
    can be downloaded with pymrio.download_wiod2016.

    Parameters
    ----------
    storage_folder: str, valid path
        Location to store the download, folder will be created if
        not existing. If the file is already present in the folder,
        the download of the specific file will be skipped.

    years: list of int or str, optional
        If years is given only downloads the specific years (default: all
        years). This only applies to the IO tables because extensions are
        stored by country and not per year. The years can be given in 2 or
        4 digits. Pass an empty list to only download satellite accounts.

    satellites: list of str, optional
        Satellite accounts to download (default: all). Available are the
        socio-economic accounts 'SEA' and the environmental accounts 'AIR',
        'CO2', 'EM', 'EU', 'lan', 'mat' and 'wat'
        (see WIOD2013_CONFIG['satellites']). Pass an empty list to only
        download the IO tables.

    overwrite_existing: boolean, optional
        If False, skip download of file already existing in
        the storage folder (default). Set to True to replace
        files.

    Returns
    -------
    Meta data of the downloaded MRIOs

    """
    os.makedirs(storage_folder, exist_ok=True)
    config = WIOD2013_CONFIG

    available_satellites = {sat.lower(): sat for sat in config["satellites"]}
    satellites = config["satellites"] if satellites is None else satellites
    if type(satellites) is str:
        satellites = [satellites]
    unknown = [sat for sat in satellites if sat.lower() not in available_satellites]
    if unknown:
        raise ValueError(f"Unknown WIOD satellite accounts {unknown}, available are {config['satellites']}")
    satellites = [available_satellites[sat.lower()] for sat in satellites]

    if type(years) is int or type(years) is str:
        years = [years]

    version, files = _dataverse_dataset(config["dataverse_api"], config["doi"])
    release = f"WIOD 2013 release ({config['doi']}, version {version})"

    def access_url(filename):
        if filename not in files:
            raise FileNotFoundError(f"{filename} not found in the {release}")
        return f"{config['dataverse_api']}/access/datafile/{files[filename]['id']}"

    downlog = MRIOMetaData._make_download_log(
        location=storage_folder,
        description="Download log of WIOD 2013",
        name="WIOD",
        system="IxI",
        version=release,
    )

    def get_member(url, archive, member):
        filename = os.path.basename(member)
        storage_file = os.path.join(storage_folder, filename)
        if not overwrite_existing and os.path.exists(storage_file):
            downlog._add_fileio(f"Skip download existing file {filename}")
            return
        _download_remote_zip_member(url, member, storage_file)
        downlog._add_fileio(f"Downloaded {member} from {archive} of the {release} to {filename}")
        downlog.save()

    # IO tables, one file per year in the archive (e.g. WIOT09_ROW_Sep12.xlsx)
    wiot_url = access_url(config["wiot_archive"])
    wiot_pattern = re.compile(r"WIOT(\d\d)_ROW_\w+\.xlsx", re.IGNORECASE)
    wiot_members = {}
    for member in _remote_zip_namelist(wiot_url):
        match = wiot_pattern.fullmatch(os.path.basename(member))
        if match:
            wiot_members[match.group(1)] = member
    years = sorted(wiot_members) if years is None else [str(yy).zfill(2)[-2:] for yy in years]
    for year in years:
        if year not in wiot_members:
            message = f"No WIOD table for the year {year} in the {release}"
            downlog._add_fileio(message)
            warnings.warn(message, stacklevel=2)
            continue
        get_member(wiot_url, config["wiot_archive"], wiot_members[year])

    # socio-economic accounts, stored with the name expected by parse_wiod
    if "SEA" in satellites:
        sea_file = os.path.join(storage_folder, config["sea_storage_name"])
        if not overwrite_existing and os.path.exists(sea_file):
            downlog._add_fileio(f"Skip download existing file {config['sea_storage_name']}")
        else:
            _download_dataverse_file(access_url(config["sea_file"]), files[config["sea_file"]], sea_file)
            downlog._add_fileio(f"Downloaded {config['sea_file']} of the {release} to {config['sea_storage_name']}")
            downlog.save()

    # environmental accounts, one zip archive per account in the archive
    env_accounts = [sat for sat in satellites if sat != "SEA"]
    if env_accounts:
        env_url = access_url(config["env_archive"])
        env_members = {os.path.basename(member).lower(): member for member in _remote_zip_namelist(env_url)}
        for account in env_accounts:
            member = env_members.get(f"{account.lower()}_may12.zip")
            if member is None:
                raise FileNotFoundError(f"{account} accounts not found in {config['env_archive']} of the {release}")
            get_member(env_url, config["env_archive"], member)

    downlog.save()
    return downlog


def download_wiod2016(storage_folder, years=None, sea=True, overwrite_existing=False):
    """Download the 2016 release of WIOD from DataverseNL.

    The WIOD 2016 release (2000 - 2014, 43 countries and the rest of the
    world, 56 sectors) is published by the Groningen Growth and Development
    Centre on DataverseNL (https://doi.org/10.34894/PJ2M1C) under the
    Creative Commons Attribution 4.0 license. Please cite Timmer et al. (2015)
    when using the data. The release does not include environmental
    extensions.

    The world input-output tables are distributed in one large archive (about
    920 MB). This function only downloads the tables of the requested years
    (about 61 MB per year, xlsb format) from this archive. The
    socio-economic accounts are stored as 'Socio_Economic_Accounts.xlsx'. The
    downloaded files can be parsed with pymrio.parse_wiod2016.

    Parameters
    ----------
    storage_folder: str, valid path
        Location to store the download, folder will be created if
        not existing. If the file is already present in the folder,
        the download of the specific file will be skipped.

    years: list of int or str, optional
        If years is given only downloads the specific years (default: all
        years). The years can be given in 2 or 4 digits. Pass an empty list
        to only download the socio-economic accounts.

    sea: boolean, optional
        If True (default), download the socio-economic accounts.

    overwrite_existing: boolean, optional
        If False, skip download of file already existing in
        the storage folder (default). Set to True to replace
        files.

    Returns
    -------
    Meta data of the downloaded MRIOs

    """
    os.makedirs(storage_folder, exist_ok=True)
    config = WIOD2016_CONFIG

    if type(years) is int or type(years) is str:
        years = [years]

    version, files = _dataverse_dataset(config["dataverse_api"], config["doi"])
    release = f"WIOD 2016 release ({config['doi']}, version {version})"

    def access_url(filename):
        if filename not in files:
            raise FileNotFoundError(f"{filename} not found in the {release}")
        return f"{config['dataverse_api']}/access/datafile/{files[filename]['id']}"

    downlog = MRIOMetaData._make_download_log(
        location=storage_folder,
        description="Download log of WIOD 2016",
        name="WIOD",
        system="IxI",
        version=release,
    )

    # IO tables, one file per year in the archive (e.g. WIOT2014_Nov16_ROW.xlsb)
    wiot_url = access_url(config["wiot_archive"])
    wiot_pattern = re.compile(r"WIOT(\d{4})_\w+\.xlsb", re.IGNORECASE)
    wiot_members = {}
    for member in _remote_zip_namelist(wiot_url):
        match = wiot_pattern.fullmatch(os.path.basename(member))
        if match:
            wiot_members[match.group(1)] = member
    if years is None:
        years = sorted(wiot_members)
    else:
        years = [str(yy) if len(str(yy)) == 4 else "20" + str(yy).zfill(2)[-2:] for yy in years]
    for year in years:
        if year not in wiot_members:
            message = f"No WIOD table for the year {year} in the {release}"
            downlog._add_fileio(message)
            warnings.warn(message, stacklevel=2)
            continue
        filename = os.path.basename(wiot_members[year])
        storage_file = os.path.join(storage_folder, filename)
        if not overwrite_existing and os.path.exists(storage_file):
            downlog._add_fileio(f"Skip download existing file {filename}")
            continue
        _download_remote_zip_member(wiot_url, wiot_members[year], storage_file)
        downlog._add_fileio(f"Downloaded {wiot_members[year]} from {config['wiot_archive']} of the {release}")
        downlog.save()

    if sea:
        sea_file = os.path.join(storage_folder, config["sea_file"])
        if not overwrite_existing and os.path.exists(sea_file):
            downlog._add_fileio(f"Skip download existing file {config['sea_file']}")
        else:
            _download_dataverse_file(access_url(config["sea_file"]), files[config["sea_file"]], sea_file)
            downlog._add_fileio(f"Downloaded {config['sea_file']} of the {release}")
            downlog.save()

    downlog.save()
    return downlog


def _download_dataverse_file(url, datafile, storage_file):
    """Download a Dataverse file and verify its checksum.

    The file is written to a temporary file first, so no incomplete or
    corrupted file is left on errors.
    """
    req = requests.get(url, stream=True, headers=HEADERS)
    if req.status_code != 200:
        raise requests.exceptions.HTTPError(f"HTTP Error {req.status_code} for {url}")
    with _temporary_download(storage_file) as tmp_file:
        with open(tmp_file, "wb") as target:
            for chunk in req.iter_content(1024 * 1024):
                target.write(chunk)
        checksum = datafile.get("checksum", {})
        if checksum.get("type") == "SHA-1" and _sha1(tmp_file) != checksum["value"]:
            raise OSError(f"Checksum mismatch for downloaded file {datafile['filename']}, please retry the download")


def download_eora26(storage_folder, email, password, years=None, prices="bp", overwrite_existing=False):
    """Download eora26 mrios (registration required).

    .. deprecated:: 0.8.0
        Eora support is deprecated and will be removed in a future release.
        Eora is not an open database, see
        https://github.com/IndEcol/pymrio/issues/186.

    To use this function you have to have an Eora account,
    New account registration can be done through https://worldmrio.com/login.jsp

    Parameters
    ----------
    storage_folder: str, valid path
        Location to store the download, folder will be created if
        not existing. If the file is already present in the folder,
        the download of the specific file will be skipped.
    email: str,
        Eora account email
    password: str,
        Eora account password
    years: list of int or str, optional
        If years is given only downloads the specific years. This
        only applies to the IO tables because extensions are stored
        by country and not per year.
        The years can be given in 2 or 4 digits.
    prices: str or list of str, optional
        Price system of the tables: 'bp' for basic prices (default),
        'pp' for purchaser prices, or ['bp', 'pp'] for both.
    overwrite_existing: boolean, optional
        If False, skip download of file already existing in
        the storage folder (default). Set to True to replace
        files.
    """
    warnings.warn(EORA_DEPRECATION_MESSAGE.format(func="download_eora26"), FutureWarning, stacklevel=2)

    if type(prices) is str:
        prices = [prices]
    prices = list(prices)
    unknown_prices = [price for price in prices if price not in ("bp", "pp")]
    if unknown_prices or not prices:
        raise ValueError(f"prices must be 'bp', 'pp' or a list of these, got {unknown_prices or prices}")

    try:
        os.makedirs(storage_folder)
    except FileExistsError:
        pass

    false_cred = True

    while false_cred:
        r = requests.post(
            "https://worldmrio.com/Register2?submit=login",
            data={
                "email": email,
                "pass": password,
                "targetURL": "null",
                "submit": "login",
            },
        )

        if "no account found" in r.text:
            print(
                """Eora account with this email was not found\n
            Please try again or register a new user at the following website:\n
            https://worldmrio.com/login.jsp"""
            )

            email = input("Enter your Eora account email: ")
            password = getpass.getpass(prompt="Enter your Eora account password: ")

        elif "Sorry, wrong password provided" in r.text:
            print(
                """The password for this email account is incorrect\n
            Please try again"""
            )

            password = getpass.getpass(prompt="Enter your Eora account password: ")

        else:
            false_cred = False

    if type(years) is int or type(years) is str:
        years = [years]
    years = years if years else range(1990, 2017)
    years = [str(yy).zfill(4) for yy in years]

    for year in years:
        if not 1990 <= int(year) <= 2016:
            raise ValueError("Open data for Eora26 is only avaliable for the years 1990-2016")

    # Credentials are passed as request parameters instead of being part of
    # the urls, so they do not end up in the download log or error messages.
    restricted_eora_urls = [
        f"https://worldmrio.com/ComputationsM/Phase199/Loop082/simplified/Eora26_{yr}_{price}.zip"
        for yr in years
        for price in prices
    ]

    downlog = MRIOMetaData._make_download_log(
        location=storage_folder,
        description="Download log for Eora",
        name="Eora",
        system="ixi",
        version="v199.82",
    )

    downlog = _download_urls(
        url_list=restricted_eora_urls,
        storage_folder=storage_folder,
        overwrite_existing=overwrite_existing,
        downlog_handler=downlog,
        params={"email": email, "pass": password},
    )

    downlog = _download_urls(
        url_list=["https://worldmrio.com/ComputationsM/Phase199/Loop082/simplified/indices.zip"],
        storage_folder=storage_folder,
        overwrite_existing=overwrite_existing,
        downlog_handler=downlog,
    )

    downlog.save()

    return downlog


def download_exiobase1():
    """Download exiobase not implemented (registration required)."""
    raise NotImplementedError(
        "EXIOBASE 1 requires registration prior to download. "
        "Please register at www.exiobase.eu and download the "
        "EXIOBASE MRIO files "
        "pxp_ita_44_regions_coeff_txt or "
        "ixi_fpa_44_regions_coeff_txt "
        "manually (tab Data Download - EXIOBASE 1 (full data set)."
    )
    return


def download_exiobase2():
    """Download exiobase not implemented (registration required)."""
    raise NotImplementedError(
        "EXIOBASE 2 requires registration prior to download. "
        "Please register at www.exiobase.eu and download the "
        "EXIOBASE MRIO files "
        ">MrIOT_IxI_fpa_coefficient_version2.2.2.zip<_"
        "and/or_"
        ">MrIOT_PxP_ita_coefficient_version2.2.2.zip<_"
        "manually (tab Data Download - EXIOBASE 2)."
    )
    return


def _zenodo_json(url, params=None):
    """Return the JSON answer of a Zenodo REST API request."""
    req = requests.get(url, params=params, headers=HEADERS)
    if req.status_code != 200:
        raise requests.exceptions.HTTPError(f"HTTP Error {req.status_code} for {url}")
    return req.json()


def _exiobase3_versions():
    """Return all published EXIOBASE 3 Zenodo records, newest first."""
    records = []
    url = EXIOBASE3_CONFIG["api_url"]
    params = {
        "q": f"conceptrecid:{EXIOBASE3_CONFIG['concept_recid']}",
        "allversions": "true",
        "sort": "newest",
        "size": 25,
    }
    while url:
        answer = _zenodo_json(url, params=params)
        records += answer["hits"]["hits"]
        # The next link already contains the query parameters.
        url, params = answer.get("links", {}).get("next"), None
    return records


def _exiobase3_record(doi=None, version=None):
    """Return the Zenodo record of an EXIOBASE 3 release.

    Without doi and version, this is the latest release.
    """
    if doi is not None and version is not None:
        raise ValueError("Pass either doi or version, not both")
    if version is not None:
        records = _exiobase3_versions()
        version = str(version).strip().lstrip("vV")
        for record in records:
            if record["metadata"].get("version") == version:
                return record
        available = ", ".join(record["metadata"].get("version", "?") for record in records)
        raise ValueError(f"EXIOBASE version {version} not found on Zenodo. Available versions: {available}")

    doi = EXIOBASE3_CONFIG["concept_doi"] if doi is None else doi
    match = re.fullmatch(r"(?:https?://(?:dx\.)?doi\.org/)?10\.5281/zenodo\.(\d+)", doi.strip())
    if not match:
        raise ValueError(f"{doi} is not a Zenodo DOI (expected 10.5281/zenodo.<number>)")
    # The concept record id redirects to the latest release.
    record = _zenodo_json(f"{EXIOBASE3_CONFIG['api_url']}/{match.group(1)}")
    if str(record.get("conceptrecid")) != EXIOBASE3_CONFIG["concept_recid"]:
        raise ValueError(f"{doi} is not an EXIOBASE 3 release")
    return record


def _md5(filename):
    """Calculate the md5 checksum of a file."""
    md5 = hashlib.md5()
    with open(filename, "rb") as ff:
        for chunk in iter(lambda: ff.read(1024 * 1024), b""):
            md5.update(chunk)
    return md5.hexdigest()


def download_exiobase3(
    storage_folder,
    years=None,
    system=None,
    overwrite_existing=False,
    doi=None,
    version=None,
):
    """Download EXIOBASE 3 files from Zenodo.

    Since version 3.7, EXIOBASE has been published on
    the Zenodo scientific data repository
    (https://doi.org/10.5281/zenodo.3583070).
    By default, this function downloads the latest
    available version. To download a previous release,
    pass either its version number (e.g. '3.11.2') or its
    Zenodo DOI. An unknown version raises an error listing
    all available versions.

    Downloaded files are verified against the checksums
    published on Zenodo.

    Parameters
    ----------
    storage_folder: str, valid path
        Location to store the download, folder will be created if
        not existing. If the file is already present in the folder,
        the download of the specific file will be skipped.

    years: list of int or str, optional
        If years is given only downloads the specific years (be default all years will be downloaded).
        Years must be given in 4 digits.

    system: string or list of strings, optional
        'pxp': download product by product classification
        'ixi': download industry by industry classification
        ['ixi', 'pxp'] or None (default): download both classifications

    overwrite_existing: boolean, optional
        If False, skip download of file already existing in
        the storage folder (default). Set to True to replace
        files. Existing files which do not match the checksum
        of the requested release raise a warning.

    doi: string, optional.
        Zenodo DOI of a specific EXIOBASE 3 release, e.g.
        '10.5281/zenodo.24117839' for version 3.11.3. The concept DOI
        '10.5281/zenodo.3583070' resolves to the latest release.
        Cannot be combined with 'version'.

    version: string, optional.
        EXIOBASE 3 version number, e.g. '3.11.3' or '3.9.6'.
        Cannot be combined with 'doi'.

    Returns
    -------
    Meta data of the downloaded MRIOs

    """
    os.makedirs(storage_folder, exist_ok=True)

    record = _exiobase3_record(doi=doi, version=version)
    release = f"{record['metadata'].get('version')} ({record['doi']})"
    file_pattern = re.compile(r"IOT_(\d{4})_(pxp|ixi)\.zip")
    available_files = {ff["key"]: ff for ff in record["files"] if file_pattern.fullmatch(ff["key"])}

    if type(years) is int or type(years) is str:
        years = [years]
    years = years if years else sorted({file_pattern.fullmatch(key).group(1) for key in available_files})

    system = system if system else ["pxp", "ixi"]
    if type(system) is str:
        system = [system]

    downlog = MRIOMetaData._make_download_log(
        location=storage_folder,
        description="Download log of EXIOBASE3",
        name="EXIO3",
        system=",".join(system),
        version=release,
    )

    requested_files = []
    for year, classification in itertools.product(years, system):
        filename = f"IOT_{year}_{classification}.zip"
        if filename not in available_files:
            message = f"Could not find EXIOBASE 3 source file {filename} in release {release}"
            downlog._add_fileio(message)
            warnings.warn(message, stacklevel=2)
            continue
        requested_files.append(filename)

    md5_checksums = {
        filename: available_files[filename]["checksum"].removeprefix("md5:")
        for filename in requested_files
        if available_files[filename].get("checksum", "").startswith("md5:")
    }
    existing = set() if overwrite_existing else set(os.listdir(storage_folder))
    downlog = _download_urls(
        url_list=[
            f"https://zenodo.org/records/{record['id']}/files/{filename}?download=1" for filename in requested_files
        ],
        storage_folder=storage_folder,
        overwrite_existing=overwrite_existing,
        downlog_handler=downlog,
        md5_checksums=md5_checksums,
    )

    # new files are verified during the download
    for filename, checksum in md5_checksums.items():
        if filename in existing and _md5(os.path.join(storage_folder, filename)) != checksum:
            message = (
                f"Existing file {filename} differs from release {release}; use overwrite_existing=True to replace it"
            )
            downlog._add_fileio(message)
            warnings.warn(message, stacklevel=2)

    downlog.save()
    return downlog


def download_gloria(
    storage_folder,
    urls=GLORIA_CONFIG["datafiles"],
    year=None,
    version=57,
    overwrite_existing=False,
):
    """Download Gloria databases files.

    .. deprecated:: 0.8.0
        ``download_gloria`` will be removed in a future release. It is
        disabled and raises a ``NotImplementedError``, because the upstream
        download interface has changed. Download GLORIA manually from
        https://ielab.info/labs/ielab-gloria.

    Parameters
    ----------
    urls: dict, optional
        Dictionary containing the links of gloria databases
        for different versions, this is already fed to the function,
        imported from urls.json file

    storage_folder: str, option
        The path where to download the file(s), if not specified
        it/they will be downloaded to the current working directory

    year: int, str or list, optional
        The year(s) of the wanted database, if not specified
        the databases of all available years will be downloaded

    version: int or str, option
        The wanted version of Gloria database (default 57)

    overwrite_existing: boolean, optional
        If False, skip download of file already existing in
        the storage folder (default). Set to True to replace
        files.

    Returns
    -------
    No returns
    """
    warnings.warn(
        "download_gloria is deprecated and will be removed in a future pymrio release, "
        "because the GLORIA download interface has changed.",
        FutureWarning,
        stacklevel=2,
    )
    raise NotImplementedError(
        "The GLORIA download is no longer working, "
        "please download the files manually following: https://ielab.info/labs/ielab-gloria"
    )
    if f"0{version}" not in urls.keys():
        raise Exception("Specified version is invalid")

    downlog = MRIOMetaData._make_download_log(
        location=storage_folder,
        description="Download log of Gloria",
        name="GLORIA",
        system="IxI",
        version=version,
    )

    files_to_download = []
    if type(year) is int or type(year) is str:
        year = [year]

    if year:
        for yr in year:
            files_to_download.extend([file for file in urls[f"0{version}"] if str(yr) in filename_from_url(file)])
        files_to_download.extend([file for file in urls[f"0{version}"] if "ReadMe" in filename_from_url(file)])
    else:
        files_to_download = urls[f"0{version}"]

    downlog = _download_urls(
        url_list=files_to_download,
        storage_folder=storage_folder,
        overwrite_existing=overwrite_existing,
        downlog_handler=downlog,
    )

    downlog.save()
    return downlog
