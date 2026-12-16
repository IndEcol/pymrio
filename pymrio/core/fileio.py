"""Methods to load previously save mrios."""

import collections
import configparser
import contextlib
import json
import logging
import os
import posixpath
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd

from pymrio.core.constants import (
    DEFAULT_FILE_NAMES,
    GENERIC_NAMES,
    PYMRIO_PATH,
    STORAGE_FORMAT,
)
from pymrio.core.mriosystem import Extension, IOSystem
from pymrio.tools.iometadata import MRIOMetaData
from pymrio.tools.ioutil import fs_url, get_file_para, get_fs, is_zip, open_zip


# Exceptions
class ReadError(Exception):
    """Base class for errors occuring while reading MRIO data."""

    pass


def _get_file_format(file_name):
    """Get the format of a stored file."""
    # TODO: move to pathlib
    given_extension = Path(file_name).suffix.lstrip(".")
    for format_key, format_extension in STORAGE_FORMAT.items():
        if given_extension.lower() in format_extension:
            table_format = format_key
            break
    else:
        raise ValueError("Unkown format of stored files")
    return table_format


def _read_table(file_handle, file_format, index_col, header):
    """Read a stored DataFrame from an open binary file handle."""
    if file_format == "txt":
        return pd.read_csv(file_handle, index_col=index_col, header=header, sep="\t")
    if file_format == "pickle":
        return pd.read_pickle(file_handle)
    if file_format == "parquet":
        return pd.read_parquet(file_handle)
    raise ValueError("Unknown file format")


def load_all(path, include_core=True, subfolders=None, path_in_arc=None, subset=None, storage_options=None):
    """Load a full IO system with all extension from path.

    Parameters
    ----------
    path : pathlib.Path or string
        Path or path with para file name for the data to load.
        This must either point to the directory containing the uncompressed
        data or the location of a compressed zip file with the data. In the
        later case and if there are several mrio's in the zip file the
        parameter 'path_in_arc' need to be specifiec to further indicate the
        location of the data in the compressed file.
        This can also be an fsspec URL, e.g. 's3://bucket/mrio',
        'gs://bucket/mrio', 'az://container/mrio' or 's3://bucket/mrio.zip'
        (see 'storage_options').

    include_core : boolean, optional
        If False the load method does not include A, L and Z matrix. This
        significantly reduces the required memory if the purpose is only
        to analyse the results calculated beforehand.

    subfolders: list of pathlib.Path or string, optional
        By default (subfolders=None), all subfolders in path containing a json
        parameter file (as defined in DEFAULT_FILE_NAMES['filepara']:
        file_parameters.json) are parsed. If only a subset should be used, pass a list
        of names of subfolders. These can either be strings specifying direct
        subfolders of path, or absolute/relative path if the extensions are
        stored at a different location. Both modes can be mixed. If the data
        is read from a zip archive the path must be given as described below in
        'path_in_arc', relative to the root defined in the paramter
        'path_in_arc'. Extensions in a different zip archive must be read
        separately by calling the function 'load' for this extension.

    path_in_arc: string, optional
        Path to the data in the zip file (where the fileparameters file is
        located). path_in_arc must be given without leading dot and slash;
        thus to point to the data in the root of the compressed file pass '',
        for data in e.g. the folder 'emissions' pass 'emissions/'.  Only used
        if parameter 'path' points to an compressed zip file.
        Can be None (default) if there is only one mrio database in the
        zip archive (thus only one file_parameter file as the systemtype entry
        'IOSystem'.

    subset: string or list of strings, optional
        Which accounts to load, e.g. 'D_cba', 'Z', etc
        If None (default), load all accounts

    storage_options: dict, optional
        Passed to the fsspec filesystem when 'path' is a URL.
        See :func:`load` for cloud storage examples.

    """

    def clean(varStr):
        """Get valid python name from folder."""
        return re.sub(r"\W|^(?=\d)", "_", str(varStr))

    if isinstance(subfolders, (str, Path)):
        subfolders = [subfolders]

    fs, fs_path = get_fs(path, storage_options)
    is_archive = is_zip(fs, fs_path)

    if is_archive:
        with open_zip(fs, fs_path) as zz:
            zipcontent = zz.namelist()
            if not path_in_arc:
                fpfiles = [
                    f
                    for f in zipcontent
                    if os.path.basename(f) == DEFAULT_FILE_NAMES["filepara"]
                    and json.loads(zz.read(f).decode("utf-8"))["systemtype"] == "IOSystem"
                ]
        if path_in_arc:
            path_in_arc = str(path_in_arc)
            if path_in_arc not in zipcontent:
                # Not using os.path.join here b/c this adds the wrong
                # separator when reading the zip in windows
                if path_in_arc != "":
                    path_in_arc = (path_in_arc + "/" + DEFAULT_FILE_NAMES["filepara"]).replace("//", "/")
                else:
                    path_in_arc = DEFAULT_FILE_NAMES["filepara"]

                if path_in_arc not in zipcontent:
                    raise ReadError(
                        "File parameter file {} not found in {}. "
                        "Tip: specify fileparameter filename "
                        'through "path_in_arc" if different '
                        "from default.".format(DEFAULT_FILE_NAMES["filepara"], path)
                    )

        else:
            if len(fpfiles) == 0:
                raise ReadError(
                    "File parameter file {} not found in {}. "
                    "Tip: specify fileparameter filename "
                    'through "path_in_arc" if different '
                    "from default.".format(DEFAULT_FILE_NAMES["filepara"], path)
                )
            if len(fpfiles) > 1:
                raise ReadError(f'Mulitple mrio archives found in {path}. Specify one by the parameter "path_in_arc"')
            path_in_arc = os.path.dirname(fpfiles[0])

        logging.debug(f"Expect file parameter-file at {path_in_arc} in {path}")

    io = load(
        path,
        include_core=include_core,
        path_in_arc=path_in_arc,
        subset=subset,
        storage_options=storage_options,
    )

    if is_archive:
        root_in_zip = os.path.dirname(path_in_arc)
        if subfolders is None:
            subfolders = {
                Path(os.path.relpath(os.path.dirname(p), root_in_zip)).as_posix()
                for p in zipcontent
                if p.startswith(root_in_zip) and os.path.dirname(p) != root_in_zip
            }

        for subfolder_name in subfolders:
            if subfolder_name not in zipcontent + list({os.path.dirname(p) for p in zipcontent}):
                # Not using os.path.join here b/c this adds the wrong
                # separator when reading the zip in windows
                subfolder_full = root_in_zip + "/" + subfolder_name
                subfolder_full = subfolder_full.replace("//", "/")
            else:
                subfolder_full = subfolder_name
            subfolder_name = os.path.basename(os.path.normpath(subfolder_name))

            if subfolder_name not in zipcontent:
                subfolder_full_meta = subfolder_full + "/" + DEFAULT_FILE_NAMES["filepara"]
            else:
                subfolder_full_meta = subfolder_full

            if subfolder_full_meta in zipcontent:
                ext = load(
                    path,
                    include_core=include_core,
                    path_in_arc=subfolder_full_meta,
                    subset=subset,
                    storage_options=storage_options,
                )
                setattr(io, clean(subfolder_name), ext)
                io.meta._add_fileio(f"Added satellite account from {subfolder_full}")
            else:
                continue

    else:
        if subfolders is None:
            subfolders = [
                fs_url(fs, entry["name"]) for entry in fs.ls(fs_path, detail=True) if entry["type"] == "directory"
            ]

        for subfolder_name in subfolders:
            subfolder_name = str(subfolder_name)
            # Names relative to path take precedence over paths/URLs given as is
            subfolder_rel = posixpath.join(fs_path, subfolder_name)
            if fs.exists(subfolder_rel):
                subfolder_full = fs_url(fs, subfolder_rel)
            else:
                subfolder_full = subfolder_name

            sub_fs, sub_path = get_fs(subfolder_full, storage_options)
            subfolder_name = posixpath.basename(sub_path.rstrip("/"))

            if not sub_fs.isfile(sub_path):
                subfolder_full_meta = posixpath.join(sub_path, DEFAULT_FILE_NAMES["filepara"])
            else:
                subfolder_full_meta = sub_path

            if sub_fs.exists(subfolder_full_meta):
                ext = load(
                    subfolder_full,
                    include_core=include_core,
                    subset=subset,
                    storage_options=storage_options,
                )
                setattr(io, clean(subfolder_name), ext)
                io.meta._add_fileio(f"Added satellite account from {subfolder_full}")
            else:
                continue

    return io


def load(path, include_core=True, path_in_arc="", subset=None, storage_options=None):
    """Load a IOSystem or Extension previously saved with pymrio.

    This function can be used to load a IOSystem or Extension specified in a
    parameter file (as defined in DEFAULT_FILE_NAMES['filepara']: file_parameters.json)

    The format of DataFrames (tables) are determined by the file extension.
    Avaialble formats are defined in constant.py - STORAGE_FORMAT.
    If using the save/save_all functionality from the mriosystem it just works.

    Parameters
    ----------
    path : pathlib.Path or string
        Path or path with para file name for the data to load. This must
        either point to the directory containing the uncompressed data or
        the location of a compressed zip file with the data. In the
        later case the parameter 'path_in_arc' need to be specific to
        further indicate the location of the data in the compressed file.
        This can also be an fsspec URL, e.g. 's3://bucket/mrio',
        'gs://bucket/mrio', 'az://container/mrio' or 's3://bucket/mrio.zip'
        (see 'storage_options').

    include_core : boolean, optional
        If False the load method does not include A, L and Z matrix. This
        significantly reduces the required memory if the purpose is only
        to analyse the results calculated beforehand.

    path_in_arc: string, optional
        Path to the data in the zip file (where the fileparameters file is
        located). path_in_arc must be given without leading dot and slash;
        thus to point to the data in the root of the compressed file pass '',
        for data in e.g. the folder 'emissions' pass 'emissions/'.  Only used
        if parameter 'path' points to an compressed zip file.

    subset: string or list of strings, optional
        Which accounts to load, e.g. 'D_cba', 'Z', etc
        If None (default), load all accounts

    storage_options: dict, optional
        Passed to the fsspec filesystem when 'path' is a URL. Cloud storage
        requires the matching optional dependency: ``pymrio[s3]`` (s3fs),
        ``pymrio[gcs]`` (gcsfs) or ``pymrio[azure]`` (adlfs). Examples::

            # S3-compatible service (e.g. Dell ECS)
            storage_options = {
                "key": "...",
                "secret": "...",
                "endpoint_url": "https://ecs.example.com:9021",
                "config_kwargs": {"s3": {"addressing_style": "path"}},
            }

            # Google Cloud Storage
            storage_options = {"project": "my-project", "token": "/path/to/key.json"}

            # Azure Blob Storage / Data Lake Gen2
            storage_options = {"account_name": "myaccount", "account_key": "..."}

        If not given, each backend falls back to its standard credential
        discovery (AWS config and environment variables, Google application
        default credentials, Azure DefaultAzureCredential).


    Returns
    -------
        IOSystem or Extension class depending on systemtype in the json file
        None in case of errors

    """
    fs, fs_path = get_fs(path, storage_options)

    if type(subset) is str:
        subset = [subset]

    if not fs.exists(fs_path):
        raise ReadError("Given path does not exist")

    is_archive = is_zip(fs, fs_path)
    if not is_archive and fs.isfile(fs_path):
        if Path(fs_path).suffix.lower() == ".zip":
            raise ReadError(f"{path} is not a valid zip archive (corrupted or incomplete download?)")
        raise ReadError(f"{path} is a file but neither a zip archive nor a folder with a pymrio system")

    file_para = get_file_para(path=path, path_in_arc=path_in_arc, storage_options=storage_options)

    if file_para.content["systemtype"] == GENERIC_NAMES["iosys"]:
        if is_archive:
            # Not using os.path.join here b/c this adds the wrong
            # separator when reading the zip in windows
            if file_para.folder != "":
                metadata_folder = (file_para.folder + "/" + DEFAULT_FILE_NAMES["metadata"]).replace("//", "/")
            else:
                metadata_folder = DEFAULT_FILE_NAMES["metadata"]

            ret_system = IOSystem(
                meta=MRIOMetaData(location=path, path_in_arc=metadata_folder, storage_options=storage_options)
            )
            ret_system.meta._add_fileio(f"Loaded IO system from {path} - {path_in_arc}")
        else:
            metadata_file = fs_url(fs, posixpath.join(file_para.folder, DEFAULT_FILE_NAMES["metadata"]))
            ret_system = IOSystem(meta=MRIOMetaData(location=metadata_file, storage_options=storage_options))
            ret_system.meta._add_fileio(f"Loaded IO system from {path}")

    elif file_para.content["systemtype"] == GENERIC_NAMES["ext"]:
        ret_system = Extension(file_para.content["name"])

    else:
        raise ReadError("Type of system no defined in the file parameters")
        return None

    with open_zip(fs, fs_path) if is_archive else contextlib.nullcontext() as zf:
        for key in file_para.content["files"]:
            if not include_core and key in ["A", "L", "Z"]:
                continue

            if (subset is not None) and key not in subset:
                continue

            file_name = file_para.content["files"][key]["name"]
            nr_index_col = file_para.content["files"][key]["nr_index_col"]
            nr_header = file_para.content["files"][key]["nr_header"]
            _index_col = list(range(int(nr_index_col)))
            _header = list(range(int(nr_header)))
            _index_col = 0 if _index_col == [0] else _index_col
            _header = 0 if _header == [0] else _header

            if key == "FY":  # Legacy code to read data saved with version < 0.4
                key = "F_Y"

            if is_archive:
                # Not using os.path.join here b/c this adds the wrong
                # separator when reading the zip in windows
                if file_para.folder != "":
                    full_file_name = file_para.folder + "/" + file_name
                    full_file_name = full_file_name.replace("//", "/")
                else:
                    full_file_name = file_name
                logging.info(f"Load data from {full_file_name}")
                file_handle = zf.open(full_file_name)
            else:
                full_file_name = posixpath.join(file_para.folder, file_name)
                logging.info(f"Load data from {fs_url(fs, full_file_name)}")
                file_handle = fs.open(full_file_name, "rb")

            with file_handle as fh:
                setattr(
                    ret_system,
                    key,
                    _read_table(fh, _get_file_format(full_file_name), _index_col, _header),
                )
    return ret_system


def archive(
    source,
    archive,
    path_in_arc=None,
    remove_source=False,
    compression=zipfile.ZIP_DEFLATED,
    compresslevel=-1,
):
    """Archive a MRIO database as zip file.

    This function is a wrapper around zipfile.write,
    to ease the writing of an archive and removing the source data.

    Note
    ----
    In contrast to zipfile.write, this function raises an
    error if the data (path + filename) are identical in the zip archive.
    Background: the zip standard allows that files with the same name and path
    are stored side by side in a zip file. This becomes an issue when unpacking
    this files as they overwrite each other upon extraction.

    Parameters
    ----------
    source: str or pathlib.Path or list of these
        Location of the mrio data (folder).
        If not all data should be archived, pass a list of
        all files which should be included in the archive (absolute path)

    archive: str or pathlib.Path
        Full path with filename for the archive.

    path_in_arc: string, optional
        Path within the archive zip file where data should be stored.
        'path_in_arc' must be given without leading dot and slash.
        Thus to point to the data in the root of the compressed file pass '',
        for data in e.g. the folder 'mrio_v1' pass 'mrio_v1/'.
        If None (default) data will be stored in the root of the archive.

    remove_source: boolean, optional
        If True, deletes the source file from the disk (all files
        specified in 'source' or the specified directory, depending if a
        list of files or directory was passed). If False, leaves the
        original files on disk. Also removes all empty directories
        in source including source.

    compression: ZIP compression method, optional
        This is passed to zipfile.write. By default it is set to ZIP_DEFLATED.
        NB: This is different from the zipfile default (ZIP_STORED) which would
        not give any compression. See
        https://docs.python.org/3/library/zipfile.html#zipfile-objects for
        further information. Depending on the value given here additional
        modules might be necessary (e.g. zlib for ZIP_DEFLATED). Futher
        information on this can also be found in the zipfile python docs.

    compresslevel: int, optional
        This is passed to zipfile.write and specifies the compression level.
        Acceptable values depend on the method specified at the parameter
        'compression'.  By default, it is set to -1 which gives a compromise
        between speed and size for the ZIP_DEFLATED compression (this is
        internally interpreted as 6 as described here:
        https://docs.python.org/3/library/zlib.html#zlib.compressobj )
        NB: This is only used if python version >= 3.7

    Raises
    ------
    FileExistsError: In case a file to be archived already present in the
    archive.

    """
    archive = Path(archive)

    if type(source) is not list:
        source_root = str(source)
        source_files = [f for f in Path(source).glob("**/*") if f.is_file()]
    else:
        source_root = os.path.commonpath([str(f) for f in source])
        source_files = [Path(f) for f in source]

    path_in_arc = "" if not path_in_arc else path_in_arc

    # Not using os.path.join here b/c this adds the wrong
    # separator when reading the zip in windows
    arc_file_names = {
        str(f): (path_in_arc + "/" + str(f.relative_to(source_root))).replace("//", "/") for f in source_files
    }

    if archive.exists():
        with zipfile.ZipFile(file=str(archive), mode="r") as zf:
            already_present = zf.namelist()
        duplicates = {ff: zf for ff, zf in arc_file_names.items() if zf in already_present}

        if duplicates:
            raise FileExistsError(
                'These files already exists in {arc} for path_in_arc "{pa}":\n  {filelist}'.format(
                    pa=path_in_arc,
                    arc=archive,
                    filelist="\n  ".join(duplicates.values()),
                )
            )

    if sys.version_info.major == 3 and sys.version_info.minor >= 7:
        zip_open_para = {
            "file": str(archive),
            "mode": "a",
            "compression": compression,
            "compresslevel": compresslevel,
        }
    else:
        zip_open_para = {"file": str(archive), "mode": "a", "compression": compression}

    with zipfile.ZipFile(**zip_open_para) as zz:
        for fullpath, zippath in arc_file_names.items():
            zz.write(str(fullpath), str(zippath))

    if remove_source:
        for f in source_files:
            os.remove(str(f))

        for root, dirs, _files in os.walk(source_root, topdown=False):
            for name in dirs:
                dir_path = os.path.join(root, name)
                if not os.listdir(dir_path):
                    os.rmdir(os.path.join(root, name))
        try:
            os.rmdir(source_root)
        except OSError:
            pass


def _load_all_ini_based_io(path, **kwargs):  # pragma: no cover
    """Convert a previous version to the new json format (DEPREACATED).

    Loads the whole IOSystem with Extensions given in path

    This just calls pymrio.load with recursive = True. Apart from that the
    same parameter can as for .load can be used.

    Parameters
    ----------
    path : string
        path or ini file name for the data to load
    **kwargs : key word arguments, optional
            This will be passed directly to the load method

    Returns
    -------
    IOSystem
    None in case of errors
    """
    return _load_ini_based_io(path, recursive=True, **kwargs)


def _load_ini_based_io(
    path,
    recursive=False,
    ini=None,
    subini=None,
    include_core=True,
    only_coefficients=False,
):  # pragma: no cover
    """Convert a previous version to the new json format (DEPRECATED).

    Loads a IOSystem or Extension from a ini files

    This function can be used to load a IOSystem or Extension specified in a
    ini file. DataFrames (tables) are loaded from text or binary pickle files.
    For the latter, the extension .pkl or .pickle is assumed, in all other case
    the tables are assumed to be in .txt format.

    Parameters
    ----------
    path : string
        path or ini file name for the data to load

    recursive : boolean, optional
        If True, load also the data in the subfolders and add them as
        extensions to the IOSystem (in that case path must point to the root).
        Only first order subfolders are considered (no subfolders in
        subfolders) and if a folder does not contain a ini file it's skipped.
        Use the subini parameter in case of multiple ini files in a subfolder.
        Attribute name of the extension in the IOSystem are based on the
        subfolder name.  Default is False

    ini : string, optional
        If there are several ini files in the root folder, take this one for
        loading the data If None (default) take the ini found in the folder,
        error if several are found

    subini : dict, optional
        If there are multiple ini in the subfolder, use the ini given in the
        dict.  Format: 'subfoldername':'ininame' If a key for a subfolder is
        not found or None (default), the ini found in the folder will be taken,
        error if several are found

    include_core : boolean, optional
        If False the load method does not include A, L and Z matrix. This
        significantly reduces the required memory if the purpose is only
        to analyse the results calculated beforehand.

    Returns
    -------
        IOSystem or Extension class depending on systemtype in the ini file
        None in case of errors

    """
    # check path and given parameter
    ini_file_name = None

    path = os.path.abspath(os.path.normpath(path))

    if os.path.splitext(path)[1] == ".ini":
        (path, ini_file_name) = os.path.split(path)

    if ini:
        ini_file_name = ini

    if not os.path.exists(path):
        raise ReadError("Given path does not exist")
        return None

    if not ini_file_name:
        _inifound = False
        for file in os.listdir(path):
            if os.path.splitext(file)[1] == ".ini":
                if _inifound:
                    raise ReadError("Found multiple ini files in folder - specify one")
                    return None
                ini_file_name = file
                _inifound = True

    # read the ini
    io_ini = configparser.RawConfigParser()
    io_ini.optionxform = lambda option: option

    io_ini.read(os.path.join(path, ini_file_name))

    systemtype = io_ini.get("systemtype", "systemtype", fallback=None)
    name = io_ini.get("meta", "name", fallback=os.path.splitext(ini_file_name)[0])

    if systemtype == "IOSystem":
        ret_system = IOSystem(name=name)
    elif systemtype == "Extension":
        ret_system = Extension(name=name)
    else:
        raise ReadError("System not defined in ini")
        return None

    for key in io_ini["meta"]:
        setattr(ret_system, key, io_ini.get("meta", key, fallback=None))

    for key in io_ini["files"]:
        if "_nr_index_col" in key:
            continue
        if "_nr_header" in key:
            continue

        if not include_core:
            not_to_load = ["A", "L", "Z"]
            if key in not_to_load:
                continue

        if only_coefficients:
            _io = IOSystem()
            if key not in _io.__coefficients__ + ["unit"]:
                continue

        file_name = io_ini.get("files", key)
        nr_index_col = io_ini.get("files", key + "_nr_index_col", fallback=None)
        nr_header = io_ini.get("files", key + "_nr_header", fallback=None)

        if (nr_index_col is None) or (nr_header is None):
            raise ReadError(f"Index or column specification missing for {str(file_name)}")
            return None

        _index_col = list(range(int(nr_index_col)))
        _header = list(range(int(nr_header)))

        if _index_col == [0]:
            _index_col = 0
        if _header == [0]:
            _header = 0
        file = os.path.join(path, file_name)
        logging.info(f"Load data from {file}")

        if os.path.splitext(file)[1] == ".pkl" or os.path.splitext(file)[1] == ".pickle":
            setattr(ret_system, key, pd.read_pickle(file))
        else:
            setattr(
                ret_system,
                key,
                pd.read_csv(file, index_col=_index_col, header=_header, sep="\t"),
            )

    if recursive:
        # look for subfolder in the given path
        subfolder_list = os.walk(path).__next__()[1]

        # loop all subfolder and append extension based on
        # ini file in subfolder
        subini = subini if subini else {}
        for subfolder in subfolder_list:
            subini_file_name = subini.get(subfolder)
            subpath = os.path.abspath(os.path.join(path, subfolder))

            if not subini_file_name:
                _inifound = False
                for file in os.listdir(subpath):
                    if os.path.splitext(file)[1] == ".ini":
                        if _inifound:
                            raise ReadError(f"Found multiple ini files in subfolder {subpath} - specify one")
                            return None
                        subini_file_name = file
                        _inifound = True
            if not _inifound:
                continue

            # read the ini
            subio_ini = configparser.RawConfigParser()
            subio_ini.optionxform = lambda option: option

            subio_ini.read(os.path.join(subpath, subini_file_name))

            systemtype = subio_ini.get("systemtype", "systemtype", fallback=None)
            name = subio_ini.get("meta", "name", fallback=os.path.splitext(subini_file_name)[0])

            if systemtype == "IOSystem":
                raise ReadError(f"IOSystem found in subfolder {subpath} - only extensions expected")
                return None
            if systemtype == "Extension":
                sub_system = Extension(name=name)
            else:
                raise ReadError("System not defined in ini")
                return None

            for key in subio_ini["meta"]:
                setattr(sub_system, key, subio_ini.get("meta", key, fallback=None))

            for key in subio_ini["files"]:
                if "_nr_index_col" in key:
                    continue
                if "_nr_header" in key:
                    continue

                if only_coefficients:
                    _ext = Extension("temp")
                    if key not in _ext.__coefficients__ + ["unit"]:
                        continue

                file_name = subio_ini.get("files", key)
                nr_index_col = subio_ini.get("files", key + "_nr_index_col", fallback=None)
                nr_header = subio_ini.get("files", key + "_nr_header", fallback=None)

                if (nr_index_col is None) or (nr_header is None):
                    raise ReadError(f"Index or column specification missing for {str(file_name)}")
                    return None

                _index_col = list(range(int(nr_index_col)))
                _header = list(range(int(nr_header)))

                if _index_col == [0]:
                    _index_col = 0
                if _header == [0]:
                    _header = 0
                file = os.path.join(subpath, file_name)
                logging.info(f"Load data from {file}")
                if os.path.splitext(file)[1] == ".pkl" or os.path.splitext(file)[1] == ".pickle":
                    setattr(sub_system, key, pd.read_pickle(file))
                else:
                    setattr(
                        sub_system,
                        key,
                        pd.read_csv(file, index_col=_index_col, header=_header, sep="\t"),
                    )

                # get valid python name from folder
                def clean(varStr):
                    return re.sub(r"\W|^(?=\d)", "_", str(varStr))

                setattr(ret_system, clean(subfolder), sub_system)

    return ret_system


def load_test():
    """Return a small test MRIO.

    The test system contains:

        - six regions,
        - seven sectors,
        - seven final demand categories
        - two extensions (emissions and factor_inputs)

    The test system only contains Z, Y, F, F_Y. The rest can be calculated with
    calc_all()

    Notes
    -----
        For development: This function can be used as an example of
        how to parse an IOSystem

    Returns
    -------
    IOSystem

    """
    # row_header:
    #    number of rows containing header on the top of the file (for the
    #    columns)
    # col_header:
    #    number of cols containing header on the beginning of the file (for the
    #    rows)
    # row and columns header contain also the row for the units, this are
    # afterwards safed as a extra dataframe
    #
    # unit_col: column containing the unit for the table
    file_data = collections.namedtuple("file_data", ["file_name", "row_header", "col_header", "unit_col"])

    # file names and header specs of the system
    test_system = {
        "Z": file_data(file_name="trade_flows_Z.txt", row_header=2, col_header=3, unit_col=2),
        "Y": file_data(file_name="finald_demand_Y.txt", row_header=2, col_header=3, unit_col=2),
        "fac": file_data(file_name="factor_input.txt", row_header=2, col_header=2, unit_col=1),
        "emissions": file_data(file_name="emissions.txt", row_header=2, col_header=3, unit_col=2),
        "FDemissions": file_data(file_name="FDemissions.txt", row_header=2, col_header=3, unit_col=2),
    }

    meta_rec = MRIOMetaData(location=PYMRIO_PATH["test_mrio_data"])

    # read the data into a dicts as pandas.DataFrame
    data = {
        key: pd.read_csv(
            os.path.join(PYMRIO_PATH["test_mrio_data"], test_system[key].file_name),
            index_col=list(range(test_system[key].col_header)),
            header=list(range(test_system[key].row_header)),
            sep="\t",
        )
        for key in test_system
    }

    meta_rec._add_fileio("Load test_mrio from {}".format(PYMRIO_PATH["test_mrio_data"]))

    # distribute the data into dics which can be passed to
    # the IOSystem. To do so, some preps are necessary:
    # - name the header data
    # - save unit in own dataframe and drop unit from the tables

    trade = {"Z": data["Z"], "Y": data["Y"]}
    factor_inputs = {"F": data["fac"]}
    emissions = {"F": data["emissions"], "F_Y": data["FDemissions"]}

    trade["Z"].index.names = ["region", "sector", "unit"]
    trade["Z"].columns.names = ["region", "sector"]
    trade["unit"] = pd.DataFrame(trade["Z"].iloc[:, 0].reset_index(level="unit").unit)
    trade["Z"] = trade["Z"].reset_index(level="unit", drop=True)
    trade["Y"].index.names = ["region", "sector", "unit"]
    trade["Y"].columns.names = ["region", "category"]
    trade["Y"] = trade["Y"].reset_index(level="unit", drop=True)
    data["Z"] = trade["Z"]
    data["Y"] = trade["Y"]

    factor_inputs["name"] = "Factor Inputs"
    factor_inputs["F"].index.names = [
        "inputtype",
        "unit",
    ]
    factor_inputs["F"].columns.names = ["region", "sector"]
    factor_inputs["unit"] = pd.DataFrame(factor_inputs["F"].iloc[:, 0].reset_index(level="unit").unit)
    # factor_inputs["F"].reset_index(level="unit", drop=True, inplace=True)
    factor_inputs["F"] = factor_inputs["F"].reset_index(level="unit", drop=True)

    emissions["name"] = "Emissions"
    emissions["F"].index.names = [
        "stressor",
        "compartment",
        "unit",
    ]
    emissions["F"].columns.names = ["region", "sector"]
    emissions["unit"] = pd.DataFrame(emissions["F"].iloc[:, 0].reset_index(level="unit").unit)
    emissions["F"] = emissions["F"].reset_index(level="unit", drop=True)
    emissions["F_Y"].index.names = ["stressor", "compartment", "unit"]
    emissions["F_Y"].columns.names = ["region", "category"]
    emissions["F_Y"] = emissions["F_Y"].reset_index(level="unit", drop=True)

    # the population data - this is optional (None can be passed if no data is
    # available)
    popdata = pd.read_csv(
        PYMRIO_PATH["test_mrio_data"] / "population.txt",
        index_col=0,
        sep="\t",
    ).astype(float)

    return IOSystem(
        Z=data["Z"],
        Y=data["Y"],
        unit=trade["unit"],
        meta=meta_rec,
        factor_inputs=factor_inputs,
        emissions=emissions,
        population=popdata,
    )
