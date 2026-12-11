# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.15.0
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Handling the WIOD EE MRIO database

# %% [markdown]
# ## Getting the database

# %% [markdown]
# The WIOD 2013 release is available on DataverseNL (https://doi.org/10.34894/XDTAUZ). You can download these files with the pymrio automatic downloader as described at [WIOD download](autodownload.ipynb#WIOD-download).
#
# The more recent [2016 release](https://doi.org/10.34894/PJ2M1C) does not include environmental extensions and has its own downloader and parser, see [the WIOD 2016 release](#The-WIOD-2016-release) below.

# %% [markdown]
# In the most simple case you get the full WIOD database with:

# %%
import pymrio

# %%
wiod_storage = "/tmp/mrios/WIOD2013"

# %%
wiod_meta = pymrio.download_wiod2013(storage_folder=wiod_storage)

# %% [markdown]
# This download the whole 2013 release of WIOD including all extensions.

# %% [markdown]
# The extension (satellite accounts) are provided as zip files. You can use them directly in pymrio (without extracting them). If you want to have them extracted, create a folder with the name of each extension (without the ending ".zip") and extract the zip file there.

# %% [markdown]
# ## Parsing

# %% [markdown]
# ### Parsing a single year

# %% [markdown]
# A single year of the WIOD database can be parse by:

# %%
wiod2007 = pymrio.parse_wiod(year=2007, path=wiod_storage)

# %% [markdown]
# Which loads the specific year and extension data:

# %%
wiod2007.Z.head()

# %%
wiod2007.AIR.F

# %% [markdown]
# If a WIOD SEA file is present (at the root of path or in a folder named
# 'SEA' - only one file!), the labor data of this file gets included in the
# factor_input extension (calculated for the the three skill levels
# available). The monetary data in this file is not added because it is only
# given in national currency:

# %%
wiod2007.SEA.F

# %% [markdown]
# Provenance tracking and additional meta data is availabe in the field ```meta```:

# %%
print(wiod2007.meta)

# %% [markdown]
# WIOD provides three different sector/final demand categories naming
# schemes. The one to use for pymrio can specified by passing a tuple
# ```names=``` with:
#
# 1) 'isic': ISIC rev 3 Codes - available for interindustry flows and final demand rows.
#
# 2) 'full': Full names - available for final demand rows and final demand columns (categories) and interindustry flows.
#
# 3) 'c_codes' : WIOD specific sector numbers, available for final demand rows and columns (categories) and interindustry flows.
#
# Internally, the parser relies on 1) for the interindustry flows and 3) for the final demand categories. This is the default and will also be used if just 'isic' gets passed ('c_codes' also replace 'isic' if this was passed for final demand categories). To specify different finial consumption category names, pass a tuple with (sectors/interindustry classification, fd categories), eg ('isic', 'full'). Names are case insensitive and passing the first character is sufficient.
#
# For example, for loading wiod with full sector names:
#
#

# %%
wiod2007_full = pymrio.parse_wiod(year=2007, path=wiod_storage, names=("full", "full"))
wiod2007_full.Y.head()

# %% [markdown]
# The wiod parsing routine provides some more options - for a full specification see [the API reference](../api_doc/pymrio.parse_wiod.rst)

# %% [markdown]
# ### Parsing multiple years

# %% [markdown]
# Multiple years can be passed by running the parser in a for loop.

# %% [markdown]
# ## The WIOD 2016 release

# %% [markdown]
# The 2016 release of WIOD covers the years 2000 - 2014 with 43 countries and the rest of the world (ROW) and 56 sectors, but does not include environmental extensions. Download the tables of the years you need and the socio-economic accounts (SEA) with:

# %%
wiod16_storage = "/tmp/mrios/WIOD2016"
wiod16_meta = pymrio.download_wiod2016(storage_folder=wiod16_storage, years=[2014])

# %% [markdown]
# and parse a year with ```parse_wiod2016```:

# %%
wiod2014 = pymrio.parse_wiod2016(path=wiod16_storage, year=2014)

# %% [markdown]
# The rows below the interindustry flows (taxes less subsidies on products, value added, international transport margins, ...) are included in the extension ```factor_inputs```:

# %%
wiod2014.factor_inputs.F

# %% [markdown]
# If the socio-economic accounts are present (in the folder of the table or in a subfolder 'SEA'), the employment data (persons engaged EMP, employees EMPE, and hours worked by employees H_EMPE) is included as extension ```SEA```. The SEA do not cover the rest of the world, and the 2016 release lacks the number of employees and their hours for China. These values are set to 0 (with a warning).

# %%
wiod2014.SEA.F

# %% [markdown]
# By default, sectors and final demand categories are labelled with their codes (e.g. 'A01' and 'CONS_h'). Pass ```names='c_codes'``` for the WIOD column numbers or ```names='full'``` for the full names, or a tuple to set the labels of the sectors and the final demand categories separately:

# %%
wiod2014_full = pymrio.parse_wiod2016(path=wiod16_storage, year=2014, names=("full", "isic"))
wiod2014_full.get_sectors()
