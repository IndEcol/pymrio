#########
Changelog
#########

**********
Unreleased
**********

Bugfixes
========

* Fix ``aggregate`` assigning the final demand (``Y``, ``F_Y``) to the wrong
  regions when its regions are in another order than in ``Z``. This affected
  all OECD ICIO tables: ``parse_oecd`` sorts the regions of ``Z`` but keeps the
  file order for the final demand. All tables are now aligned by their labels
  before the aggregation.

Security
========

* Require Docutils 0.23.1 or newer to fix TeX injection in its LaTeX writer
  (CVE-2026-144963, #188). Documentation builds now use Python 3.13 or newer
  with a compatible Sphinx release.

*******************
v0.8.0 - 20261215
*******************

New Features
============

* Add structural path analysis with ``calc_spa`` and ``IOSystem.calc_spa``.
  ``SPAResult`` exposes ranked production paths, exact tier totals, and
  per-consumer footprint and residual accounting. Signed inputs, bounded
  traversal, and safe finite-depth pruning are supported. Add test-MRIO
  examples, mathematical background, and independent numerical tests.
* Add ``download_wiod2016`` and ``parse_wiod2016`` for the 2016 release of
  WIOD (2000 - 2014, 43 countries and the rest of the world, 56 sectors) on
  DataverseNL (doi:10.34894/PJ2M1C). The release has no environmental
  extensions; the parser includes the value added and other factor inputs
  and the employment data of the socio-economic accounts. Only the requested
  years are extracted from the archive of all tables (#68).
* ``calc_accounts`` returns a named tuple, so the accounts can be accessed by
  name (``result.D_cba``); unpacking the result still works (#80).
* The year of the MRIO is stored in the metadata (``meta.year``) by
  ``IOSystem(year=...)``, ``parse_oecd``, ``parse_wiod``, ``parse_gloria`` and
  ``parse_exiobase3`` (from the ``IOT_<year>_<system>`` name). ``IOSystem``
  also keeps the ``price`` argument (#18).

EXIOBASE
========

* Support the current release EXIOBASE 3.11.3 (doi:10.5281/zenodo.24117839,
  1995 - 2024). It is downloaded by default by ``download_exiobase3`` and
  parsed by ``parse_exiobase3``; the EXIOBASE documentation refers to this
  release.
* Fix ``download_exiobase3``, which found no files because Zenodo blocks
  scraping of its record pages. Releases and files are now obtained from the
  Zenodo REST API.
* ``download_exiobase3`` accepts a ``version`` (e.g. ``"3.9.6"``) as an
  alternative to ``doi`` for downloading a specific release. Downloads are
  verified against the published checksums, and missing files or existing
  files from another release raise a warning.
* ``parse_exiobase3`` raises a ``ParserError`` for archives without pymrio
  file parameters, such as the EXIOBASE supply-use tables (#130).
* Fix ``parse_exiobase2`` ignoring a characterisation file passed as
  ``charact``, and storing the impact units under a misspelled key
  (``impact.unit`` was always empty).

Bugfixes
========

* Fix ``download_wiod2013``, which failed because www.wiod.org is offline.
  The WIOD 2013 release is now downloaded from DataverseNL
  (doi:10.34894/XDTAUZ). Only the requested years are extracted from the
  WIOT archive (HTTP range requests, so the 527 MB archive is not downloaded
  in full), and downloads are verified against the published checksums. The
  socio-economic accounts are saved as ``WIOD_SEA_July14.xlsx`` (#83).
* ``parse_wiod`` finds WIOD tables with uppercase file names, as in the WIOD
  2013 archive on Dataverse, and accepts the original file name
  ``Socio_Economic_Accounts_July14.xlsx`` of the socio-economic accounts
  (#83).
* ``parse_oecd`` removes the statistical discrepancy column (``DISC``) of the
  2016 OECD ICIO release from the final demand and the factor inputs, and
  records the removed amounts in the meta data. It was stored as final demand
  of a pseudo-region ``ALL``, which made ``aggregate`` fail. The total output
  calculated from Z and Y now excludes the discrepancy.
* Interrupted or corrupted downloads no longer leave incomplete files in the
  storage folder, which were skipped as already existing files when retrying
  the download.
* Fix the Eora26 downloader writing the account e-mail and password to
  ``download_log.json`` and to error messages (#31).
* Fix ``download_eora26`` ignoring the ``prices`` parameter: purchaser price
  tables (``prices="pp"`` or ``["bp", "pp"]``) are now downloaded, and
  unknown price systems raise a ``ValueError`` (#185).
* Fix the import and export accounts and ``calc_gross_trade`` when final
  demand covers only some regions: ``set_dom_block`` added NaN columns for
  the missing regions.
* Fix ``Extension.calc_system`` never recalculating ``M`` from the
  footprints ``D_cba`` when ``L`` is not available: ``M`` silently stayed
  ``None``.
* Fix ``convert`` renaming entries whose name contains another mapped name
  (e.g. "Natural gas liquids" became "Fossil liquids" when "Natural gas" was
  mapped to "Fossil"). Document that map entries are regular expressions, so
  literal names with characters such as parentheses must be escaped with
  ``re.escape`` (#171).
* Fix ``convert`` also renaming index levels whose name only contains the
  bridged name (e.g. ``stressor_compartment`` for ``stressor``), which
  failed with "The name ... occurs multiple times".
* Loading a file which is not a valid zip archive (e.g. an incomplete
  download) now raises a clear ``ReadError`` instead of a
  ``FileNotFoundError`` about ``file_parameters.json`` (#130).
* Close the input files of the WIOD and EXIOBASE 2 parsers, and replace
  deprecated pandas and docutils calls.

Deprecated
==========

* Deprecate ``download_gloria``, which is disabled since 0.7.0 because the
  GLORIA download interface has changed. It now emits a ``FutureWarning``
  before raising ``NotImplementedError`` and will be removed in a future
  release. Download GLORIA manually from
  https://ielab.info/labs/ielab-gloria; ``parse_gloria`` is not affected
  (#187).
* Deprecate the Eora support: ``download_eora26`` and ``parse_eora26`` now
  emit a ``FutureWarning`` and will be removed in a future release. Eora is
  not an open database (Eora26 requires registration and the new Eora system a
  paid subscription), so pymrio will not maintain Eora support or add support
  for the new Eora system. We welcome contributions from anyone with access to
  Eora who would like to maintain or extend it (#186). The Eora26 tutorial
  notebook has been removed.

Compatibility and behaviour changes
===================================

* Drop support for Python 3.9 (end of life); pymrio now requires Python 3.10
  or newer. Tests run on Python 3.10 to 3.15, and on the upcoming 3.16
  release as a non-blocking check.
* Replace the ``xlrd`` dependency by ``python-calamine``: all Excel files are
  read with the calamine engine, which becomes the default in pandas 4 and
  also reads the legacy ``.xls`` files of the WIOD environmental accounts.
  pymrio now requires pandas >= 2.2.
* The ``satellite_urls`` parameter of ``download_wiod2013`` is replaced by
  ``satellites``, which selects the extensions by name (e.g.
  ``["EU", "CO2"]``) (#83).

Performance
===========

* Speed up the import account calculation (``D_imp``) and calculate the
  industry output per final demand once for all extensions; adds
  ``calc_x_diag`` (#183, #184) - Special thanks to @simonvanlierde

*******************
v0.7.0 - 20261019
*******************

Compatibility and behaviour changes
===================================

* Tests and updated until Python 3.15
* Labeled mathematical inputs are aligned by their pandas labels, including
  reordered regions and sectors. Missing, extra, or duplicate labels now raise
  errors instead of silently producing incorrectly ordered results (#107).
* Eora26 monetary tables and value added are labeled ``000 USD``, matching the
  source data. Numerical values are unchanged (#175).
* Require ``openpyxl >= 3.1.5`` for compatibility with recent pandas versions
  (#144, #177). The updated dependency takes effect when this release is
  published; the requirements of previously published releases are unchanged.
* Disable the GLORIA downloader because its upstream download interface has
  changed. Download GLORIA manually from https://ielab.info/labs/ielab-gloria.

Bugfixes
========

* Correct label alignment in coefficient, inverse, account, and multiplier
  calculations, including systems with reordered sectors (#107).
* Correct the fast Ghosh inverse calculation when output is a column vector
  (#137).
* Normalize EXIOBASE final-demand satellite accounts from ``F_hh`` to ``F_Y``
  without replacing existing ``F_Y`` data, for both folder and ZIP inputs (#91).
* Correct the population label in bundled EXIOBASE concordance data (#9).
* Accept a single ``pathlib.Path`` in ``extract_from_mrioseries``.
* Explain characterization failures caused by missing or misnamed index levels
  (#167, #176).
* Restore characterization support for pandas 2.1 without relying on
  version-specific options or deprecated boolean downcasting behaviour.
* Avoid renaming files during repeated OECD ICIO v2023 downloads (#156).
* Preserve extension index names during concatenation (#129).

Performance
===========

* Reduce memory use and speed up ``calc_accounts`` and ``set_dom_block`` (#180) - Special thanks to @simonvanlierde 

Documentation and tests
=======================

* Make the full test-MRIO tutorial executable and add a final-demand scenario
  using ``reset_all_to_coefficients`` (#77).
* Document ``calc_e`` matrix and vector results, with executable examples and
  regression tests (#8).
* Add matrix dimensions, account suffix explanations, and a USEEIO terminology
  comparison (#87).
* Correct the Ghosh formula and the explanation of traded-account calculations
  (#75, #137).
* Document pickle and Parquet storage and their trade-offs (#110).
* Repair the CI badge and improve headless plotting, dependency compatibility,
  and documentation-build checks (#120, #179).

******************
v0.6.3 - 20251219
******************

New Features
============

* function for extracting data from a time series of mrios (extract_from_mrioseries).

Bugfixes
========

* Various smaller bugfixes
* Argument include_core in load and load_all works as expected

Miscellaneous
=============

* Improved docstring on the download_exiobase3 function (include all dois)

******************
v0.6.2 - 20250701
******************

New Features
============

* characterization function accepts list of column names for characterized_name_column

Miscellaneous
=============

* change to using uv for development environment

    - removed conda environment.yml file
    - setup pyproject.toml with uv dependencies

* using ruff for formating, removed black and isort
* using poe as task runner, remove ./format_and_test.sh


******************
v0.6.1 - 20250626
******************

New Features
============

* `convert` functions (ioutil.convert, Extension.convert, pymrio.extension_convert) have a new argument
  `reindex` which specifies a order of the converted dataframe/extension. It is a wrapper around pandas reindex,
  but also allows to passing of a bridge column name to sort after the order given in the bridge table.
* we have a logo
* characterization method accepts multiple columns for characterized_name_column. Thus is can be used for characterizing into a multiindex.

Fixes
======

* spelling mistakes in docs
* package data for including classification was missing

******************
v0.6.0 - 20250616
******************


Breaking Changes
================

* The `characterize` function of the extension object has been reimplemented. 
  The updated method generalises the previous approach for region- and sector-specific characterisations. 
  It is closely integrated with the general `characterize` function, enabling characterisation across 
  different extensions (refer to the section under New Features).

* The `get_extensions` function has a revised signature, introducing two new parameters: `names` and `instance_names`.

    - `names`: Enables filtering of extensions by name (either the `.name` attribute or instance names). 
      It also allows passing the extension itself and can be used to harmonise the names within an extension list.
    - `instance_names`: When set to `False`, retrieves the "set names" of the extensions.

    Existing keyword arguments should continue to function with the new signature.

* The behaviour of `remove_extension` has been modified. Previously, all extensions were removed if no name was provided. 
  Now, all extensions are retained when no name is specified, and a `TypeError` is raised. 
  To remove all extensions, use `mrio.remove_extension(mrio.get_extensions())`.

* The `concate_extension` function has been renamed to `extension_concate` for consistency with `extension_convert` and `_characterize`.

* The `concate_extension` argument `name` has been renamed to `new_extension_name`.

New Features
============

* A new top-level `characterize` function has been introduced.

* Extension concatenation functionality is now available as a method of an `mrio` object.

* Added functionality to download and parse the 2023 release of OECD IO tables (contributed by @jaimeoliver1, #132).

* Optional Ghosh implementation for downstream analysis has been added (contributed by @Beckebanze, #136, #146).

    - Equivalent of matrix `A` for Ghosh (referred to as `B` in pymrio).
    - The Ghosh inverse (commonly referred to as `G` in literature).
    - Downstream scope 3 multiplier, `M_{down}`, such that the sum of `M + M_{down}` represents the full scope multiplier. 
      Here, `M` is the existing multiplier in pymrio, covering scopes 1, 2, and 3 upstream.
    - A brief addition to the pymrio background documentation introducing the Ghosh model.
    - Tests verifying the functionality of the added features.

    To utilise this feature, pass `include_ghosh=True` to the `calc_all` or `calc_system` calls.

* Some convenience functions have been added to the MRIO object.
    - sectors ... shortand for `mrio.get_sectors()`
    - regions ... shorthand for `mrio.get_regions()`
    - Y_categories ... shorthand for `mrio.get_Y_categories()`
    - rows ... shorthand for `mrio.extension.get_rows()`
    - extensions ... shorthand for `mrio.get_extensions(instance_names=False)`
    - extensions_instance_names ... shorthand for `mrio.get_extensions(instance_names=True)`
    - DataFrame ... shorthand for `mrio.get_dataframe()`

* New "full" tutorial at https://pymrio.readthedocs.io/en/latest/notebooks/full_tutorial.html

Deprecated
==========

* `extension.get_row_data()`: This method is deprecated and will be removed in a future version. Use `extension.extract()` as an alternative.

Miscellaneous
=============

* Documentation has been updated and restructured.

* Multiple warnings related to deprecation in pandas have been resolved.

* Adopted OECD ICIO MRIO column rename to `out` (contributed by @spjuhel, #160).

* Fixed warnings regarding regex characters (contributed by @pcorpet, #155).

* Adopted the Github CI workflows to the newest versions, including (test)PyPI uploads

***************************
v0.5.4 - 20240412
***************************

New features
============

* added functionality to download and parse 2023 release of OECD IO tables (by @jaimeoliver1, #132)

* Added draft ghosh implementation for downstream analysis (by @Beckebanze , #136)

    - equivalent of A for Ghosh (A* in literature, called As in pymrio)
    - the Ghosh inverse (often referred to G in literature). 
    - downstream scope 3 multiplier, M_{down}, such the sum of the M+M_{down} is the full scope multiplier, with M the existing multiplier in pymrio that covers scope 1,2&3 upstream.
    - a short addition to the pymrio background page that introduces the Ghosh model
    - tests that test the functionality of the added functions

***************************
v0.5.3 - 20231023
***************************

Bugfixes
========

* Fix downloader for new Zenodo API (by @hazimhussein)
* Fix coverage report (by @konstantinstadler)

***************************
v0.5.2 - 20230815
***************************

New features
============

* OECD bundle download (by @hazimhussein) - see https://pymrio.readthedocs.io/en/latest/notebooks/autodownload.html#OECD-download
* Fix EORA26 parsing (by @hazimhussein)

Development
===========

* Switched to Micromamba in the CI 
* Fixed readthedocs settings


***************************
v0.5.1 - 20230615
***************************

* small bugfix with version numbering

***************************
v0.5.0 - 20230615
***************************

Development
===========

* Move the repository to the public IndEcol organization on GitHub: https://github.com/IndEcol/pymrio

Breaking changes
================

* dropped support for Python 3.7 and added 3.10 and 3.11
* License changed to LESSER GNU GENERAL PUBLIC LICENSE v3 (LGPLv3)
* added pyarrow as requirment

New features
============

* Autodownloader for GLORIA MRIO (by @hazimhussein)
* Parsing GLORIA (by @francis-barre, #139)
* Support of parquet format for load and save function 


Bugfixes
============

* Fix Eora downloader (by @hazimhussein)

***************************
v0.4.8 - 20221116
***************************

* Added inbuild classification for 
  - Test MRIO
  - EXIOBASE 2 
  - EXIOBASE 3

* Method for renaming sectors/regions based on the built in classification
* Method for aggregating duplicated indexes

Bugfixes
========

* F_Y was removed in reset_full - fixed
* updated deprecated pandas methods - fix #93

***************************
v0.4.7 - 20220428
***************************

* Fixed OECD downloader and parser (by @jaimeoliver1)

***************************
v0.4.6 - 20211118
***************************

* Fixed indexing bug in calc_accounts for non-full Y 
* Added Stadler 2021 reference
* change github actions testing to development -> production for multiple os

Breaking changes
================

* dropped support for Python 3.6

***************************
v0.4.5 (March 03, 2021) 
***************************

Bugfixes
========

* Index sorting consistent for all characterized impacts 


***************************
v0.4.4 (February 26, 2021) 
***************************

Bugfixes
========

* Characterization for cases when some stressors are missing from the characterization matrix
* Spelling mistakes
* Fixed installation description in readme and documentation

***************************
v0.4.3 (February 24, 2021) 
***************************

New features
============

* Added automatic downloader for EXIOBASE 3 files
* Method for characterizing stressors (pymrio.Extension.characterize)

Bugfixes
========

* Fixed: xlrd and numpy requirments for later pandas versions

Development
===========

* Switched from travis to github actions for testing and converage reports

***************************
v0.4.2 (November 19, 2020)
***************************


Bugfixes
========

* Fixed: OECD parsing bug caused by pandas update
* Fixed: Missing inclusion of auxiliary data for exiobase 2
* Fixed: Making python version explicit and update package requirements
* Fixed: hard-coded OS specific path

Development
===========

* switched to black code style
* updated travis.yml for testing different python versions
* added github workflows for automated releases
* switched to git trunk based development


***************************
v0.4.1 (October 08, 2019)
***************************

Bugfixes
========

* Fixed: Parsing EXIOBASE 3 from zip on Windows system
* Fixed: Doc spelling

New features
============

* The tutorial notebooks of the documentation are now also used for integration 
  tests. See CONTIBUTING.rst for more infos.

***************************
v0.4.0 (August 12, 2019)
***************************

New features
============

* New parser and automatic downloader for the OECD-ICIO tables (2016 and 2018 
  release)
* Improved test coverage to over 90 %
* Equality comparison for MRIO System and Extension


Bugfixes
========

* Fixed some typos

Backward incompatible changes
==============================

* Minimum python version changed to 3.7
* The FY and SY matrixes has been renamed to F_Y and S_Y. Previously stored 
  data, however, can still be read (FY/SY files are automatically parsed as F_Y 
  and S_Y)

***************************
v0.3.8 (November 06, 2018)
***************************

Hotfix for two EXIOBASE 3 issues

* FY in the raw files is named F_hh. F_hh now get automatically renamed to FY.
* In the ixi tables of EXIOBASE 3 some tables had ISO3 country names. The parser now renames these names to the standard ISO2. 

*************************
v0.3.7 (October 10, 2018)
*************************

New features
============

* pymrio.parse_exiobase3, accepting the compressed archive files and extraced data (solves #26)
* pymrio.archive for archiving MRIO databases into zipfiles (solves #26)
* pymrio.load and pymrio.load_all can read data directly from a zipfile (solves #26)

Bugfixes
========

* Calculate FY and SY when final demand impacts are available (fixes issue #28) 
* Ensures that mrio.x is a pandas DataFrame (fixes issue #24)
* Some warning if a reset method would remove data beyond recovery by calc_all (see issue #23 discussion)

  
Removed functionality
=====================

* Removed the Eora26 autodownloader b/c worldmrio.com needs a registration now (short time fix for #34)
  
Misc
====

* pymrio now depends on python > 3.6
* Stressed the issue driven development in CONTRIBUTING.rst


***********************
v0.3.6 (March 12, 2018)
***********************

Function get_index now has a switch to return dict
for direct input into pandas groupby function.

Included function to set index across dataframes.

Docs includes examples how to use pymrio with pandas groupby.

Improved test coverage.


**********************
v0.3.5 (Jan 17, 2018)
**********************

Added xlrd to requirements

**********************
v0.3.4 (Jan 12, 2018)
**********************

API breaking changes  
=====================

- Footprints and territorial accounts were renamed to "consumption based accounts" and "production based accounts": D_fp was renamed to D_cba and D_terr to D_pba 

**********************
v0.3.3 (Jan 11, 2018)
**********************

Note: This includes all changes from 0.3 to 0.3.3

- downloaders for EORA26 and WIOD
- codebase fully pep8 compliant
- restructured and extended the documentation
  
- License changed to GNU GENERAL PUBLIC LICENSE v3
  
Dependencies
============

- pandas minimal version changed to 0.22
- Optional (for aggregation): country converter coco >= 0.6.3

API breaking changes  
=====================

- The format for saving MRIOs changed from csv + ini to csv + json. Use the method '_load_all_ini_based_io' to read a previously saved MRIO and than save it again to convert to the new save format.
- method set_sectors(), set_regions() and set_Y_categories() renamed to rename_sectors() etc.
- connected the aggregation function to the country_converter coco
- removed previously deprecated method 'per_source'. Use 'diag_stressor' instead.


**********************
v0.2.2 (May 27, 2016)
**********************

Dependencies
============

- pytest. For the unit tests.

Misc
====

- Fixed filename error for the test system.
- Various small bug fixes.
- Preliminary EXIOBASE 3 parser.
- Preliminary World Input-Output Database (WIOD) parser.

**********************
v0.2.1 (Nov 17, 2014)
**********************

Dependencies
============

- pandas version > 0.15. This required some change in the xls reading within
  the parser.
- pytest. For the unit tests.

Misc
====

- Unit testing for all mathematical functions and a first system wide check.
- Fixed some mistakes in the tutorials and readme

**********************
v0.2.0 (Sept 11, 2014)
**********************

API changes
===========

- IOSystem.reset() replaced by IOSystem.reset_all_to_flows()
- IOSystem.reset_to_flows() and IOSystem.reset_to_coefficients() added
- Version number attribute added
- Parser for EXIOBASE like extensions (pymrio.parse_exio_ext) added.
- plot_accounts now works also for for specific products (with parameter "sector")

Misc
====

- Several bugfixes
- Mainmodule split into several packages and submodules
- Added 3rd tutorial
- Added CHANGELOG

**********************
v0.1.0 (June 20, 2014)
**********************

Initial version
