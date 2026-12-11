#############
API Reference
#############

API references for all modules

.. currentmodule:: pymrio


*********************
Data input and output
*********************

Test system
===========

.. autosummary::
    :toctree: api_doc/

    load_test


Download MRIO databases
===========================

Download publicly EE MRIO databases from the web.
This is currently implemented for EXIOBASE_ 3, WIOD_ and OECD_ICIO_
(EXIOBASE_ versions 1 and 2 require registration before downloading).


.. _EXIOBASE: http://www.exiobase.eu/
.. _WIOD: https://www.rug.nl/ggdc/valuechain/wiod/
.. _OECD_ICIO: https://www.oecd.org/sti/ind/inter-country-input-output-tables.htm

.. autosummary::
    :toctree: api_doc/

    download_exiobase3
    download_wiod2013
    download_wiod2016
    download_oecd

Raw data
========

.. autosummary::
    :toctree: api_doc/

    parse_exiobase1
    parse_exiobase2
    parse_exiobase3
    generic_exiobase12_parser
    parse_wiod
    parse_wiod2016
    parse_eora26
    parse_oecd


Save data
=========

MRIO tables can be saved as text (``table_format="txt"``, the default),
Python pickle (``table_format="pkl"`` or ``"pickle"``), or Parquet
(``table_format="parquet"``). All formats use the same folder structure:
core tables in the root, extensions in subfolders, and JSON metadata describing
the files. :func:`load_all` detects the format automatically.

Pickle and Parquet preserve the stored numerical precision without converting
values to text. Parquet uses PyArrow, which is included in pymrio's dependencies.
Only load pickle files from trusted sources, since unpickling can execute code.

For example, save and reload the bundled test system in Parquet format:

.. code-block:: python

   import pymrio

   io = pymrio.load_test().calc_all()
   io.save_all("test_mrio_parquet", table_format="parquet")
   io_reloaded = pymrio.load_all("test_mrio_parquet")

The :doc:`loading, saving and exporting tutorial <notebooks/load_save_export>`
includes examples for both binary formats.

.. autosummary::
   :toctree: api_doc/

   IOSystem.save
   IOSystem.save_all

Already saved MRIO databases can be archived with

.. autosummary::
   :toctree: api_doc/

   archive


Load processed data
===================

This functions load IOSystems or individual extensions which
have been saved with pymrio before.

.. autosummary::
   :toctree: api_doc/

   load
   load_all


Accessing
=========

pymrio stores all tables as pandas DataFrames. This data can be accessed with
the usual pandas methods. On top of that, the following functions return (in
fact yield) several tables at once:

.. autosummary::
   :toctree: api_doc/

   IOSystem.get_DataFrame
   IOSystem.get_extensions

For the extensions, it is also possible to receive all data (F, S, M, D_cba, ...)
for one specified row.

.. autosummary::
   :toctree: api_doc/

   Extension.get_row_data

********************
Exploring and Search
********************

Structure
==========

The following functions provide informations about the structure of
the IO System and the extensions. The methods work on the IOSystem as well as
directly on the Extensions.


.. autosummary::
   :toctree: api_doc/

   IOSystem.get_regions
   IOSystem.get_sectors
   IOSystem.get_Y_categories
   IOSystem.get_index
   IOSystem.set_index
   IOSystem.get_gross_trade
   Extension.get_rows


Finding accounts
================

.. autosummary::
   :toctree: api_doc/

   IOSystem.find
   IOSystem.contains
   IOSystem.match
   IOSystem.fullmatch
   Extension.contains
   Extension.match
   Extension.fullmatch
   IOSystem.extension_contains
   IOSystem.extension_fullmatch
   IOSystem.extension_match
   index_contains


************
Calculations
************

Top level methods
===================

The top level level function calc_all checks the IO System and its extensions
for missing parts and calculate these. This function calls the specific
calculation method for the core system and for the extensions.

.. autosummary::
   :toctree: api_doc/

   IOSystem.calc_all
   IOSystem.calc_system
   Extension.calc_system

Low level matrix calculations
=============================

The top level functions work by calling the following low level functions.
These can also be used independently from the IO System for pandas DataFrames and
numpy array.

.. autosummary::
   :toctree: api_doc/

   calc_x
   calc_x_from_L
   calc_Z
   calc_A
   calc_B
   calc_L
   calc_G
   calc_S
   calc_S_Y
   calc_F
   calc_F_Y
   calc_M
   calc_M_down
   calc_e
   calc_x_diag
   calc_accounts
   calc_gross_trade


*********************************
Metadata and history recording
*********************************


Each pymrio core system object contains a field 'meta' which stores meta data as well as changes to the MRIO system. This data is stored as json file in the root of a saved MRIO data and accessible through the attribute '.meta'.

.. autosummary::
   :toctree: api_doc/

   MRIOMetaData
   MRIOMetaData.note
   MRIOMetaData.history
   MRIOMetaData.modification_history
   MRIOMetaData.note_history
   MRIOMetaData.file_io_history
   MRIOMetaData.save

*******************************************
Modifiying the IO System and its Extensions
*******************************************

Aggregation
===========

The IO System method 'aggregate' accepts concordance matrices and/or
aggregation vectors. The latter can be generated automatically for various
aggregation levels for the test system and EXIOBASE 2.

.. autosummary::
   :toctree: api_doc/

   IOSystem.aggregate
   build_agg_vec

Characterizing stressors
===============================

.. autosummary::
   :toctree: api_doc/

   Extension.characterize 

Analysing the source of impacts
===============================

Structural path analysis extracts production paths for one indicator and
selected final demand. See :doc:`structural_path_analysis` for a runnable
test-MRIO example, mathematical conventions, and footprint accounting.

.. autosummary::
   :toctree: api_doc/

   Extension.diag_stressor
   IOSystem.calc_spa
   calc_spa
   SPAResult

Changing extensions
===================

.. autosummary::
   :toctree: api_doc/

   IOSystem.remove_extension
   extension_concate
   extension_characterize
   extension_convert
   parse_exio12_ext

Adjusting and Renaming
=======================

.. autosummary::
   :toctree: api_doc/

   IOSystem.rename_regions
   IOSystem.rename_sectors
   IOSystem.rename_Y_categories

Getting predefined Classifications of MRIOs
=============================================

.. autosummary::
   :toctree: api_doc/

   get_classification
   ClassificationData

******
Report
******

The following method works on the IO System (generating reports for every
extension available) or at individual extensions.

.. autosummary::
   :toctree: api_doc/

   IOSystem.report_accounts

*************
Visualization
*************

.. autosummary::
   :toctree: api_doc/

   Extension.plot_account

*******
Utility
*******

Routines developed for pymrio which can also be used independently.

.. autosummary::
   :toctree: api_doc/

   index_match
   index_contains
   index_fullmatch
   build_agg_matrix
   build_agg_vec


*************
Miscellaneous
*************

.. autosummary::
   :toctree: api_doc/

   IOSystem.reset_to_flows
   IOSystem.reset_to_coefficients
   IOSystem.copy
