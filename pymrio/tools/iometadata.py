"""Meta data for provenance and version tracking in pymrio."""

import datetime
import getpass
import json
import logging
import os
import platform
import posixpath
from collections import OrderedDict
from pathlib import Path

from pymrio.core.constants import DEFAULT_FILE_NAMES
from pymrio.tools.ioutil import fs_url, get_fs, is_zip, open_zip
from pymrio.version import __version__ as pymrio_version


class MRIOMetaData:
    """MRIO Meta Data class."""

    def __init__(
        self,
        location=None,
        description=None,
        name=None,
        system=None,
        version=None,
        path_in_arc="",
        logger_function=logging.info,
        storage_options=None,
    ):
        """Organzise the MRIO meta data.

        The meta data is stored in a json file.

        Note:
        -----
            The parameters 'description', 'name', 'system', and
            'version' should be set during the establishment of the meta data
            file.  If the meta data file already exists and they are given
            again, the corresponding entry will be overwritten if
            replace_existing_meta_content is set to True (with a note in
            the 'History' field.)

        Parameters
        ----------
        location: str, valid path, optional
            Path or file for loading a previously saved metadata file and/or
            saving additional metadata (the method 'save' will use this
            location by default).  This can be the full file path or just the
            storage folder.  In the latter case, the filename defined in
            DEFAULT_FILE_NAMES['metadata'] (currently 'metadata.json') is
            assumed. The metadata can also be read from an archived zip file.
            In this case the data is 'read only' and can not be stored back
            to the same archive directly (writing data as zip archive not
            implemented yet). This means, that a new file has to be specified
            when saving the metadata.

        description: str, optional
            Description of the metadata file purpose and mrio,
            default set to 'Metadata file for pymrio'.
            Will be set the first time the metadata file gets established;
            subsequent changes are recorded in 'history'.

        name: str, optional
            Name of the mrio (e.g. wiod, exiobase)
            Will be set the first time the metadata file gets established;
            subsequent changes are recorded in 'history'.

        system: str, optional
            For example 'industry by industry', 'ixi', ...
            Will be set the first time the metadata file gets established;
            subsequent changes are recorded in 'history'.

        version: str, int, float, optional
            Version number
            Will be set the first time the metadata file gets established;
            subsequent changes are recorded in 'history'.

        path_in_arc: string, optional
            Path to the meta data in a zip file. path_in_arc must be given
            without leading dot or slash; thus to point to the data in the
            root of the compressed file pass '', for data in e.g. the folder
            'emissions' pass 'emissions/'.  Only used if parameter 'location'
            points to a compressed zip file.

        logger_function: func, optional
            Function accepting strings.
            The info string written to the metadata is also
            passed to this function. By default, the funtion
            is set to logging.info. Set to None for no output.

        storage_options: dict, optional
            Passed to the fsspec filesystem when 'location' is a URL
            (e.g. 's3://...'). Also used for subsequent saves.

        """
        self._fs = None
        self._metadata_file = None
        self._path_in_arc = None
        is_archive = False

        if location:
            self._fs, location = get_fs(location, storage_options)
            if self._fs.isfile(location):
                self._metadata_file = location
                is_archive = is_zip(self._fs, location)
                if is_archive:
                    with open_zip(self._fs, location) as zf:
                        if path_in_arc not in zf.namelist():
                            path_in_arc = os.path.join(path_in_arc, DEFAULT_FILE_NAMES["metadata"])

                    self._path_in_arc = str(path_in_arc)

            elif self._fs.isdir(location) or posixpath.splitext(location)[1] == "":
                self._metadata_file = posixpath.join(location, DEFAULT_FILE_NAMES["metadata"])
            else:
                self._metadata_file = location

        self.logger = logger_function if logger_function else lambda x: None

        if self._metadata_file and self._fs and self._fs.isfile(self._metadata_file):
            self._read_content()
            self.logger(f"Read metadata from {fs_url(self._fs, self._metadata_file)}")

            if is_archive:
                self._metadata_file = None
                self._path_in_arc = None

            if description:
                self.change_meta("description", description)
            if name:
                self.change_meta("name", name)
            if system:
                self.change_meta("system", system)
            if version:
                self.change_meta("version", version)

        else:
            if not description:
                description = "Metadata for pymrio"
            self._content = OrderedDict(
                [
                    ("description", description),
                    ("name", name),
                    ("system", system),
                    ("version", version),
                    ("history", []),
                ]
            )
            self.logger("Start recording metadata")

    def __repr__(self):
        """Repr."""
        return self.__str__()

    def __str__(self):
        """Str."""
        nr_hist_lines_show = 10

        hist = "\n".join(self._content["history"][:nr_hist_lines_show])

        if nr_hist_lines_show < len(self._content["history"]):
            hist = hist + "\n ... (more lines in history)"

        return (
            f"Description: {self.description}\n"
            f"MRIO Name: {self.name}\n"
            f"System: {self.system}\n"
            f"Version: {self.version}\n"
            f"File: {fs_url(self._fs, self._metadata_file) if self._metadata_file else None}\n"
            f"History:\n{hist}"
        )

    def _make_download_log(
        location,
        name,
        description=None,
        system=None,
        version=None,
        logger_function=logging.info,
    ):
        """Make a download log file (factory method).

        This makes an instance of the metahander suitable for storing download information.
        During estabishment it also records system information (username, hostname, pymrio version, etc.)
        as defined in _get_system_meta.

        Parameters
        ----------
        location: str, valid path
            Path or filename for the history log file.
            This can be the full file path or just the
            storage folder.  In the latter case, the filename defined in
            DEFAULT_FILE_NAMES['download_log'] (currently 'download_log.json') is
            assumed.

        name: str
            Name of the mrio (e.g. wiod, exiobase)
            Will be set the first time the metadata file gets established;
            subsequent changes are recorded in 'history'.

        description: str, optional
            Description of the metadata file purpose and mrio,
            default set to 'Metadata file for pymrio'.
            Will be set the first time the metadata file gets established;
            subsequent changes are recorded in 'history'.

        system: str, optional
            For example 'industry by industry', 'ixi', ...
            Will be set the first time the metadata file gets established;
            subsequent changes are recorded in 'history'.

        version: str, int, float, optional
            Version number
            Will be set the first time the metadata file gets established;
            subsequent changes are recorded in 'history'.

        logger_function: func, optional
            Function accepting strings.
            The info string written to the metadata is also
            passed to this function. By default, the funtion
            is set to logging.info. Set to None for no output.

        Returns
        -------
        MRIOMetaData object
            setup as a download log

        """
        location = Path(location)

        if location.exists():
            if location.is_file():
                full_location = location
            elif location.is_dir():
                full_location = location / DEFAULT_FILE_NAMES["download_log"]
            else:
                raise ValueError("Location must be a valid file or directory")
        else:
            if location.suffix == "":
                full_location = location / DEFAULT_FILE_NAMES["download_log"]
            else:
                full_location = location

        mmd = MRIOMetaData(
            location=full_location,
            description=description,
            name=name,
            system=system,
            version=version,
            logger_function=logger_function,
        )

        for typ, val in mmd._get_system_meta().items():
            mmd.note(f"{typ}: {val}")

        mmd.note("Download log created")

        return mmd

    def note(self, entry):
        """Add the passed string as note to the history.

        If log is True (default), also log the string by logging.info
        """
        self._add_history(entry_type="NOTE", entry=entry)

    def _add_fileio(self, entry):
        """Add the passed string as FILEIO to the history."""
        self._add_history(entry_type="FILEIO", entry=entry)

    def _add_modify(self, entry):
        """Add the passed string as MODIFICATION to the history."""
        self._add_history(entry_type="MODIFICATION", entry=entry)

    def _add_history(self, entry_type, entry):
        """Add entry as entry_type to the history."""
        meta_string = f"{self._time()} - {entry_type.upper()} -  {entry}"

        self._content["history"].insert(0, meta_string)
        self.logger(meta_string)

    @property
    def metadata(self):
        """Return the current content."""
        return self._content

    @property
    def history(self):
        """Return all recorded history."""
        return self._content["history"]

    @property
    def modification_history(self):
        """Return all modification history entries."""
        return self._get_history_type("MODIFICATION")

    @property
    def note_history(self):
        """Return all note history entries."""
        return self._get_history_type("NOTE")

    @property
    def file_io_history(self):
        """Return all fileio history entries."""
        return self._get_history_type("FILEIO")

    def _get_history_type(self, history_type):
        return [ent for ent in self._content["history"] if history_type.upper() in ent]

    @property
    def description(self):
        """Return description entries."""
        return self._content["description"]

    @property
    def name(self):
        """Return the name entry."""
        return self._content["name"]

    @property
    def system(self):
        """Return the system entry."""
        return self._content["system"]

    @property
    def version(self):
        """Return version."""
        return self._content["version"]

    @property
    def year(self):
        """Return the year of the MRIO data (None if not known)."""
        return self._content.get("year")

    def change_meta(self, para, new_value, log=True):
        """Change the meta data.

        This function does nothing if None is passed as new_value.
        To set a certain value to None pass the str 'None'

        Parameters
        ----------
        para: str
            Meta data entry to change

        new_value: str
            New value

        log: boolean, optional
            If True (default) records the meta data change
            in the history

        """
        if not new_value:
            return
        para = para.lower()
        if para == "history":
            raise ValueError('History can only be extended - use method "note"')
        old_value = self._content.get(para, None)
        if new_value == old_value:
            return
        self._content[para] = new_value
        if old_value and log:
            self._add_history(
                entry_type="METADATA_CHANGE",
                entry=f'Changed parameter "{para}" from "{old_value}" to "{new_value}"',
            )

    def _get_system_meta(self):
        """Return a dictionary with user meta data.

        with username, computername, os, os version, and python version
        """
        try:
            username = getpass.getuser()
        except Exception:
            username = "unknown"

        try:
            hostname = platform.node()
        except Exception:
            hostname = "unknown"

        try:
            os = platform.system()
        except Exception:
            os = "unknown"

        try:
            pyver = platform.python_version()
        except Exception:
            pyver = "unknown"

        return {
            "username": username,
            "hostname": hostname,
            "os": os,
            "pymrio_version": pymrio_version,
            "python_version": pyver,
        }

    def _time(self):
        return f"{datetime.datetime.now():%Y%m%d %H:%M:%S}"

    def _read_content(self):
        """Read metadata from location (and path_in_arc if archive).

        This function is called during the init process and
        should not be used in isolation: it overwrites
        unsafed metadata.
        """
        if self._path_in_arc:
            with open_zip(self._fs, self._metadata_file) as zf:
                self._content = json.loads(
                    zf.read(self._path_in_arc).decode("utf-8"),
                    object_pairs_hook=OrderedDict,
                )
        else:
            with self._fs.open(self._metadata_file, "r", encoding="utf-8") as mdf:
                self._content = json.load(mdf, object_pairs_hook=OrderedDict)

    def save(self, location=None, storage_options=None):
        """Save the current status of the metadata.

        This saves the metadata at the location of the previously loaded
        metadata or at the file/path given in location.

        Specify a location if the metadata should be stored in a different
        location or was never stored before. Subsequent saves will use the
        location set here.

        Parameters
        ----------
        location: str, optional
            Path or file for saving the metadata.
            This can be the full file path or just the storage folder.
            In the latter case, the filename defined in
            DEFAULT_FILE_NAMES['metadata'] (currently 'metadata.json') is
            assumed.

        storage_options: dict, optional
            Passed to the fsspec filesystem when 'location' is a URL
            (e.g. 's3://...'). Only used if 'location' is given.
        """
        if location:
            self._fs, location = get_fs(location, storage_options)
            if posixpath.splitext(location)[1] == "":
                self._metadata_file = posixpath.join(location, DEFAULT_FILE_NAMES["metadata"])
            else:
                self._metadata_file = location

        if self._metadata_file:
            with self._fs.open(self._metadata_file, mode="w", encoding="utf-8") as mdf:
                json.dump(self._content, mdf, indent=4)
        else:
            logging.error("No metadata file given for storing the file")

    def __call__(self, note=None):
        """Call (shortcut) for showing and adding notes.

        If called without parameters, prints a full description
        of the metadata. If 'note' is given, add note and prints
        content.
        """
        if note:
            self.note(entry=note)

        print(self.__str__())
