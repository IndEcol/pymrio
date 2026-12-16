# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.8
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Loading, saving and exporting data

# %% [markdown]
# Pymrio includes several functions for data reading and storing. This section presents the methods to use for saving and loading data already in a pymrio compatible format. For parsing raw MRIO data see the different tutorials for [working with available MRIO databases](../handling.rst).

# %% [markdown]
# Here, we use the included small test MRIO system to highlight the different function. The same functions are available for any MRIO loaded into pymrio. Expect, however, significantly decreased performance due to the size of real MRIO system.
#
# import os

# %%
import pymrio
import os

io = pymrio.load_test().calc_all()

# %% [markdown]
# ## Basic save and read

# %% [markdown]
# To save the full system, use:

# %%
save_folder_full = "/tmp/testmrio/full"
io.save_all(path=save_folder_full)

# %% [markdown]
# To read again from that folder do:

# %%
io_read = pymrio.load_all(path=save_folder_full)

# %% [markdown]
# The fileio activities are stored in the included meta data history field:

# %%
io_read.meta

# %% [markdown]
# ## Storage format

# %% [markdown]
# By default, pymrio stores tables as tab-separated text files. The economic core is in the root folder and each extension is in a subfolder. Each folder includes metadata and a `file_parameters.json` file describing its tables. Pickle and Parquet use the same folder structure.

# %%

os.listdir(save_folder_full)

# %% [markdown]
# ### Pickle
#
# Use `table_format="pkl"` (or its alias `"pickle"`) to store tables in Python's binary pickle format:

# %%
save_folder_bin = "/tmp/testmrio/binary"
io.save_all(path=save_folder_bin, table_format="pkl")
os.listdir(save_folder_bin)

# %% [markdown]
# Loading works with the same function as for text files; the format is detected automatically:

# %%
io_read_bin = pymrio.load_all(save_folder_bin)

# %% [markdown]
# Only load pickle files from trusted sources, since unpickling can execute code.

# %% [markdown]
# ### Parquet
#
# Use `table_format="parquet"` for a binary tabular format with compression. Parquet uses PyArrow, which is included in pymrio's dependencies:

# %%
save_folder_parquet = "/tmp/testmrio/parquet"
io.save_all(path=save_folder_parquet, table_format="parquet")
os.listdir(save_folder_parquet)

# %%
io_read_parquet = pymrio.load_all(save_folder_parquet)

# %% [markdown]
# Both binary formats preserve the stored numerical precision without formatting values as text. They can also reduce storage space for large MRIO systems. Use `save_all` to include every extension, or `save` to store only the core or an individual extension. Already saved folders can be archived in the same way regardless of their table format.

# %% [markdown]
# ## Saving and loading data in the cloud

# %% [markdown]
# Instead of a local folder, you can pass a URL to `save_all` and `load_all`. Pymrio uses `fsspec` to select the storage backend from the URL. Install the corresponding extra (see [Installation](../installation.rst)) and configure access to your bucket or container first.
#
# Before running the following cells, replace the example paths and account names with your own and configure your credentials. If you are using local files only, skip to the next section on archiving.
#
# For example, to save the test system including all extensions to Amazon S3 and read it back, use:

# %% tags=["skip-execution"]
path = "s3://my-bucket/test_mrio"
io.save_all(path)
io_read = pymrio.load_all(path)

# %% [markdown]
# For private buckets and containers, you need permission to read or write the data. We recommend using the provider's default credentials so you do not have to store keys in your code or notebook. You can also pass settings to each backend with `storage_options`.
#
# You can also use `save` and `pymrio.load` for the core system or a single extension. To read an existing zip archive, pass its URL, e.g. `pymrio.load_all("s3://my-bucket/test_mrio.zip")`.

# %% [markdown]
# ### S3 credentials and S3-compatible storage
#
# For S3, we recommend using the standard AWS credentials file:
#
# - Linux and macOS: `~/.aws/credentials`
# - Windows: `%USERPROFILE%\.aws\credentials`
#
# For example, if you store your credentials under `[brage]`, select that profile with `storage_options={"profile": "brage"}`. See the [s3fs documentation](https://s3fs.readthedocs.io/en/latest/#credentials) for details.
#
# Alternatively, you can pass credentials directly in `storage_options`. The following example reads the keys from environment variables to keep them out of the notebook:

# %% tags=["skip-execution"]
import os

options = {
    "key": os.environ["AWS_ACCESS_KEY_ID"],
    "secret": os.environ["AWS_SECRET_ACCESS_KEY"],
}
io_read = pymrio.load_all("s3://my-bucket/test_mrio", storage_options=options)

# %% [markdown]
# For temporary credentials, add `"token": os.environ["AWS_SESSION_TOKEN"]` to `options`.
#
# ### Using Brage at NTNU
#
# For example, to load the core system from Brage, NTNU's S3-compatible storage service, use the following checksum settings. Replace `my-bucket` with the name of your bucket. This example uses the `brage` profile. If you have not configured the Brage endpoint in your AWS configuration, add `"endpoint_url": "<Brage endpoint URL>"` alongside `"profile"` in `opts`.

# %% tags=["skip-execution"]
import pymrio

opts = {
    "profile": "brage",
    "config_kwargs": {
        "request_checksum_calculation": "when_required",
        "response_checksum_validation": "when_required",
    }
}
io_read = pymrio.load("s3://my-bucket", storage_options=opts)

# %% [markdown]
# ### Google Cloud Storage credentials
#
# For Google Cloud Storage, `gcsfs` looks for Application Default Credentials. To set these up locally, run `gcloud auth application-default login` in a terminal. You can then use `pymrio.load_all("gs://my-bucket/test_mrio")` without passing credentials.
#
# Alternatively, if you have a service account key file, pass its path as `token` (see the [gcsfs documentation](https://gcsfs.readthedocs.io/en/latest/#credentials)):

# %% tags=["skip-execution"]
key_file = "/path/to/service-account.json"  # Linux and macOS
# On Windows, use instead:
# key_file = r"C:\path\to\service-account.json"

options = {
    "project": "my-project",
    "token": key_file,
}
io_read = pymrio.load_all("gs://my-bucket/test_mrio", storage_options=options)

# %% [markdown]
# ### Azure Blob Storage credentials
#
# For Azure Blob Storage, `adlfs` uses `DefaultAzureCredential` if you do not supply credentials. For example, after signing in with `az login` in a terminal, you can specify just the storage account name:

# %% tags=["skip-execution"]
path = "az://my-container/test_mrio"
options = {"account_name": "myaccount"}
io.save_all(path, storage_options=options)
io_read = pymrio.load_all(path, storage_options=options)

# %% [markdown]
# Alternatively, you can read the account key from an environment variable (see the [adlfs documentation](https://github.com/fsspec/adlfs#setting-credentials)):

# %% tags=["skip-execution"]
import os

options = {
    "account_name": "myaccount",
    "account_key": os.environ["AZURE_STORAGE_ACCOUNT_KEY"],
}
io_read = pymrio.load_all("az://my-container/test_mrio", storage_options=options)

# %% [markdown]
# ## Archiving MRIOs databases

# %% [markdown]
# To archive a MRIO system after saving use pymrio.archive:

# %%
mrio_arc = "/tmp/testmrio/archive.zip"

# Remove a potentially existing archive from before
try:
    os.remove(mrio_arc)
except FileNotFoundError:
    pass

pymrio.archive(source=save_folder_full, archive=mrio_arc)

# %% [markdown]
# Data can be read directly from such an archive by:

# %%
tt = pymrio.load_all(mrio_arc)

# %% [markdown]
# Currently data can not be saved directly into a zip archive.
# It is, however, possible to remove the source files after archiving:

# %%
tmp_save = "/tmp/testmrio/tmp"

# Remove a potentially existing archive from before
try:
    os.remove(mrio_arc)
except FileNotFoundError:
    pass

io.save_all(tmp_save)

print("Directories before archiving: {}".format(os.listdir("/tmp/testmrio")))
pymrio.archive(source=tmp_save, archive=mrio_arc, remove_source=True)
print("Directories after archiving: {}".format(os.listdir("/tmp/testmrio")))

# %% [markdown]
# Several MRIO databases can be stored in the same archive:

# %%
# Remove a potentially existing archive from before
try:
    os.remove(mrio_arc)
except FileNotFoundError:
    pass

tmp_save = "/tmp/testmrio/tmp"

io.save_all(tmp_save)
pymrio.archive(
    source=tmp_save, archive=mrio_arc, path_in_arc="version1/", remove_source=True
)
io2 = io.copy()
del io2.emissions
io2.save_all(tmp_save)
pymrio.archive(
    source=tmp_save, archive=mrio_arc, path_in_arc="version2/", remove_source=True
)

# %% [markdown]
# When loading from an archive which includes multiple MRIO databases, specify
# one with the parameter 'path_in_arc':

# %%
io1_load = pymrio.load_all(mrio_arc, path_in_arc="version1/")
io2_load = pymrio.load_all(mrio_arc, path_in_arc="version2/")

print(
    f"Extensions of the loaded io1 {sorted(io1_load.get_extensions())} and of io2: {sorted(io2_load.get_extensions())}"
)

# %% [markdown]
# The pymrio.load function can be used directly to only a specific satellite account
# of a MRIO database from a zip archive:

# %%
emissions = pymrio.load(mrio_arc, path_in_arc="version1/emissions")
print(emissions)

# %% [markdown]
# The archive function is a wrapper around python.zipfile module.
# There are, however, some differences to the defaults choosen in the original:
#
# -  In contrast to [zipfile.write](https://docs.python.org/3/library/zipfile.html),
#    pymrio.archive raises an
#    error if the data (path + filename) are identical in the zip archive.
#    Background: the zip standard allows that files with the same name and path
#    are stored side by side in a zip file. This becomes an issue when unpacking
#    this files as they overwrite each other upon extraction.
#
# -  The standard for the parameter 'compression' is set to ZIP_DEFLATED
#    This is different from the zipfile default (ZIP_STORED) which would
#    not give any compression.
#    See the [zipfile docs](https://docs.python.org/3/library/zipfile.html#zipfile-objects)
#    for further information.
#    Depending on the value given for the parameter 'compression'
#    additional modules might be necessary (e.g. zlib for ZIP_DEFLATED).
#    Futher information on this can also be found in the zipfile python docs.

# %% [markdown]
# ## Storing or exporting a specific table or extension

# %% [markdown]
# Each extension of the MRIO system can be stored separetly with:

# %%
save_folder_em = "/tmp/testmrio/emissions"

# %%
io.emissions.save(path=save_folder_em)

# %% [markdown]
# This can then be loaded again as separate satellite account:

# %%
emissions = pymrio.load(save_folder_em)

# %%
emissions

# %%
emissions.D_cba

# %% [markdown]
# As all data in pymrio is stored as [pandas DataFrame](https://pandas.pydata.org/pandas-docs/stable/generated/pandas.DataFrame.html), the full pandas stack for exporting tables is available. For example, to export a table as excel sheet use:

# %%
io.emissions.D_cba.to_excel("/tmp/testmrio/emission_footprints.xlsx")

# %% [markdown]
# For further information see the pandas [documentation on import/export](https://pandas.pydata.org/pandas-docs/stable/io.html).

# %% [markdown]
# ## Partial loading of MRIO data

# %% [markdown]
# Pymrio provides functionality to load only specific parts of a saved MRIO system, which can be useful for memory efficiency or when working with large databases. This is achieved using the `subset` parameter in the `load_all` function.

# %% [markdown]
# ### Loading specific matrices

# %% [markdown]
# You can load only specific matrices from a saved MRIO system:

# %%
# Load only the Z matrix and D_cba data
io_partial = pymrio.load_all(save_folder_full, subset=["Z", "D_cba"])

# %% [markdown]
# This will load only the specified matrices. Other matrices like A, Y, L, etc. will not be loaded:

# %%
print("Available matrices in partial load:")
print(io_partial)
print(io_partial.emissions)

# %% [markdown]
# ### Loading specific extensions

# %% [markdown]
# You can also restrict loading to specific extensions using the `subfolders` parameter:

# %%
# Load only from the emissions extension
io_emis_only = pymrio.load_all(save_folder_full, subfolders="emissions", subset=["Z", "D_cba"])
print(io_emis_only)

# %% [markdown]
# Multiple extensions can be specified as a list:

# %%
# Load from multiple extensions (some may not exist)
io_multi_ext = pymrio.load_all(save_folder_full, subfolders=["emissions", "factor_inputs"], subset=["Z", "D_cba"])
print(io_multi_ext)

# %% [markdown]
# ### Loading extensions without core data

# %% [markdown]
# To load only extension data without the core economic matrices, use `include_core=False`:

# %%
# Load only extension data, no core matrices
io_ext_only = pymrio.load_all(save_folder_full, subfolders="emissions", include_core=False, subset=["D_cba"])

print("Available matrices (extensions only):")
print(io_ext_only)
print("Available extensions:")
print(list(io_ext_only.get_extensions()))
print("Available dataframes: ", list(io_ext_only.emissions.get_DataFrame()))
