# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:light
#     text_representation:
#       extension: .py
#       format_name: light
#       format_version: '1.5'
#       jupytext_version: 1.15.0
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# # Automatic downloading of MRIO databases

# Pymrio includes functions to automatically download some of the publicly available global EE MRIO databases.
# This is currently implemented for [EXIOBASE 3](https://doi.org/10.5281/zenodo.3583070), [OECD](https://www.oecd.org/sti/ind/inter-country-input-output-tables.htm) and [WIOD](https://www.rug.nl/ggdc/valuechain/wiod/).

# The functions described here download the raw data files. Thus, they can also be used for post processing by other tools.

# ## EXIOBASE 3 download

# EXIOBASE 3 is licensed under the [Creative Commons Attribution ShareAlike 4.0 International-license](https://creativecommons.org/licenses/by-sa/4.0/legalcode). Thus you can use EXIOBASE 3 for analyses as well as remix, tweak, and build uponit, even commercially, as long as you give credit to the EXIOBASE compilers and share your results/new databases under the same licence. The suggested citation for EXIOBASE 3 is [Stadler et al 2018](https://doi.org/10.1111/jiec.12715). You can find more information, links to documentation as well as concordance matrices on the [EXIOBASE 3 Zenodo repository](https://doi.org/10.5281/zenodo.3583070). The download function of pymrio also downloads the files from this repository.

# To download, start with:

import pymrio

# and define a folder for storing the data:

exio3_folder = "/tmp/mrios/autodownload/EXIO3"

# With that we can start the download with (this might take a moment):

exio_downloadlog = pymrio.download_exiobase3(
    storage_folder=exio3_folder, system="pxp", years=[2011, 2012]
)

# The command above will download the latest EXIOBASE 3 tables in the product
# by product classification (system='pxp') for the years 2011 and 2012. Both
# parameters (system and years) are optional and when omitted the function will
# download all available files.

# The function returns a log of the download data (which is stored in ```download_log.json``` in the download folder).
# You can inspect the download log by:

# + jupyter={"outputs_hidden": false}
print(exio_downloadlog)
# -

# By default, download_exiobase3 fetches the latest version of EXIOBASE 3
# available at the [EXIOBASE 3 Zenodo repository](https://doi.org/10.5281/zenodo.3583070).
# Currently, this is version 3.11.3 ([doi:10.5281/zenodo.24117839](https://doi.org/10.5281/zenodo.24117839)),
# which covers the years 1995 - 2024.
# The download log records which release was downloaded (version number and DOI).
# To download one of the previous versions, pass the version number:

prev_version_storage = "/tmp/mrios/autodownload/EXIO3_7"
exio_downlog_37 = pymrio.download_exiobase3(
    storage_folder=prev_version_storage,
    system="ixi",
    years=2004,
    version="3.7",
)

print(exio_downlog_37)

# Alternatively, specify the Zenodo DOI of the release with the doi parameter
# (here again for version 3.7):

exio_downlog_37 = pymrio.download_exiobase3(
    storage_folder=prev_version_storage,
    system="ixi",
    years=2004,
    doi="10.5281/zenodo.3583071",
)

# The release DOIs are listed in the "Versions" box of the
# [EXIOBASE 3 Zenodo repository](https://doi.org/10.5281/zenodo.3583070).
# An unknown version number raises an error which lists all available versions.
#
# We recommend to specify the version (or DOI) even when using the latest
# version of EXIOBASE (e.g. ```version="3.11.3"```). In that way the used version is documented in the code
# and can be reproduced when a newer EXIOBASE version becomes available.
#
# The downloaded files are verified against the checksums published on
# Zenodo. Files already present in the storage folder are not downloaded
# again; if they do not match the requested release (for example, because they
# belong to another EXIOBASE version) a warning is shown. Use
# ```overwrite_existing=True``` to replace them, or store each version in its
# own folder.

# ## WIOD download


# WIOD is licensed under the [Creative Commons Attribution 4.0 International-license](http://creativecommons.org/licenses/by/4.0/). Thus you can remix, tweak, and build upon WIOD, even commercially, as long as you give credit to WIOD. Please cite [Timmer et al. 2015](http://doi.wiley.com/10.1111/roie.12178) when you use the database. You can find more information on the [WIOD webpage](https://www.rug.nl/ggdc/valuechain/wiod/).

# The download function ```download_wiod2013``` processes the [2013 release of WIOD](https://doi.org/10.34894/XDTAUZ) (1995 - 2011), which is published on DataverseNL.
# The world input-output tables are distributed in one large archive (about 530 MB); the download function only fetches the tables of the requested years (about 31 MB per year) from this archive.
# The environmental accounts cover the years 1995 - 2009. The 2016 release is covered [below](#WIOD-2016-release).

# To download, start with:

import pymrio

# Define a folder for storing the data

wiod_folder = "/tmp/mrios/autodownload/WIOD2013"

# And start the download with (this will take a couple of minutes, as all years are downloaded):

wiod_meta = pymrio.download_wiod2013(storage_folder=wiod_folder)

# The function returns the download log for the release (which is stored in ```download_log.json``` in the download folder).
# You can inspect the download log by:

print(wiod_meta)

# The WIOD database provide data for several years and satellite accounts.
# In the default case, all of them are downloaded. You can, however, specify
# years and satellite accounts.

# You can specify the years as either int or string (2 or 4 digits):

res_years = [97, 2004, "2005"]

# The available satellite accounts for WIOD are the socio-economic accounts (SEA) and the environmental accounts. They are listed in ```WIOD2013_CONFIG```:

# +
from pymrio.tools.iodownloader import WIOD2013_CONFIG

WIOD2013_CONFIG["satellites"]
# -

# To restrict the download, pass a list of satellite accounts (or an empty list to only download the input-output tables):

wiod_meta_res = pymrio.download_wiod2013(
    storage_folder="/tmp/foo_folder/WIOD2013_res",
    years=res_years,
    satellites=["EU", "CO2"],
)

# Subsequent download will only catch files currently not present in the folder, e.g.:

additional_years = [2000, 2001]
wiod_meta_res = pymrio.download_wiod2013(
    storage_folder="/tmp/foo_folder/WIOD2013_res",
    years=res_years + additional_years,
    satellites=["EU", "CO2"],
)

# only downloads the years given in ```additional_years```, appending these downloads to the download log.

print(wiod_meta_res)

# To catch all files, irrespective if present in the storage_folder or not pass ```overwrite_existing=True```

# ### WIOD 2016 release

# The [2016 release of WIOD](https://doi.org/10.34894/PJ2M1C) (2000 - 2014, 43 countries and the rest of the world, 56 sectors) does not include environmental extensions.
# It can be downloaded with ```download_wiod2016```, which fetches the tables of the requested years (about 61 MB per year, in xlsb format) from the archive of all tables (about 920 MB) and the socio-economic accounts (pass ```sea=False``` to skip them):

wiod16_meta = pymrio.download_wiod2016(
    storage_folder="/tmp/mrios/autodownload/WIOD2016",
    years=[2013, 2014],
)

# The downloaded tables can be parsed with ```pymrio.parse_wiod2016```, see [Handling WIOD](working_with_wiod.ipynb#The-WIOD-2016-release).

# ## OECD download

# The OECD Inter-Country Input-Output tables (ICIO) are available on the [OECD webpage.](https://www.oecd.org/sti/ind/inter-country-input-output-tables.htm) There is no specific license given for the these tables, but the webpage state that "Data can be downloaded for free" (per June 2023) and to cite this database "OECD (2021), OECD Inter-Country Input-Output Database, http://oe.cd/icio".
#
# Currently OECD provides three versions 2016, 2018, and 2021, which are available through pymrio
#

# To download the data, we first define the folder for storing the data (these will be created if they do not exist yet):

oecd_folder_v2021 = "/tmp/mrios/autodownload/OECD_2021"
oecd_folder_v2018 = "/tmp/mrios/autodownload/OECD_2018"

# Than we can start the download with

log_2021 = pymrio.download_oecd(storage_folder=oecd_folder_v2021)

# By default, the 2021 release of the OECD - ICIO tables are downloaded.
# To retrieve other versions, simply pass "version='v&lt;version date&gt;'", for example to get the 2018 release, pass "version='v2018'" .
#
# As for WIOD, specific years can be specified by passing a list of years:

log_2018 = pymrio.download_oecd(
    storage_folder=oecd_folder_v2018, version="v2016", years=[2003, 2008]
)

# However, the 2021 release of OECD is only available in 5-year bundles starting from 1995 to 2018
# 1995-1999, 2000-2004, 2005-2009, 2010-2014, 2015-2018
#
# Therefore whenever 2021 release is used, it is recommended to pass years as a list of the wanted bundles in string forms:

log_2021 = pymrio.download_oecd(
    storage_folder=oecd_folder_v2021, years=["1995-1999", "2015-2018"]
)

# Otherwise the corresponding bundles for the entered years would be downloaded, for example if year 2003 is requested, the bundle 2000-2004 would be downloaded

log_2021 = pymrio.download_oecd(storage_folder=oecd_folder_v2021, years=[2003, 2012])

# The bundles 2000-2004 and 2010-2014 would be downloaded
# <br/>
# <br/>
# <br/>
# <br/>

# The function returns a log for the download progress and MRIO info:

print(log_2021)

# ## Eora26 download (deprecated)

# The Eora26 downloader ```pymrio.download_eora26``` and parser ```pymrio.parse_eora26``` are deprecated and will be removed in a future pymrio release.
# Eora is not an open database: access requires registration or a paid subscription.
# Contributions from Eora users who want to maintain Eora support are welcome, see [issue #186](https://github.com/IndEcol/pymrio/issues/186).

# ## EXIOBASE download (previous version 1 and 2)

# Previous EXIOBASE version requires registration prior to download and therefore an automatic download has not been implemented.
# For further information check the download instruction at the [EXIOBASE example notebook.](working_with_exiobase.ipynb#Getting-EXIOBASE)

# ## GLORIA download

# The GLORIA downloader ```pymrio.download_gloria``` is disabled since pymrio 0.7.0, because the upstream download interface has changed. It is deprecated and will be removed in a future pymrio release.
# GLORIA has to be downloaded manually from the [IELab GLORIA page](https://ielab.info/labs/ielab-gloria).
# See the [GLORIA notebook](working_with_gloria.ipynb) for parsing the downloaded files.
