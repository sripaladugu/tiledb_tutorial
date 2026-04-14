# TileDB Tutorial — Learn by Running

A hands-on tutorial covering every TileDB concept used in the pseudobulk annotation pipeline.
Lessons 1-8 are runnable Python scripts that create temporary arrays, demonstrate the concept, and clean up after themselves.

## Prerequisites

Activate the conda environment used by the pipeline:

```bash
source activate /scratch/site/u/paladugs/conda/envs/cellarr_nextflow_3_10
```

## Lessons

| # | File | Topic | Runnable? |
|---|------|-------|-----------|
| 1 | `lesson_01_what_is_tiledb.py` | Arrays, URIs, dense vs sparse, dimensions & attributes | Yes |
| 2 | `lesson_02_creating_arrays.py` | `tiledb.from_pandas()` and manual schema creation | Yes |
| 3 | `lesson_03_reading_data.py` | `tiledb.open()`, slicing, `.df[:]`, `.query()` | Yes |
| 4 | `lesson_04_writing_data.py` | Sparse writes, concurrent writes, fragment creation | Yes |
| 5 | `lesson_05_fragments.py` | Fragment inspection, the fragment explosion problem | Yes |
| 6 | `lesson_06_consolidation.py` | `tiledb.consolidate()`, config parameters, iterative approach | Yes |
| 7 | `lesson_07_vacuum.py` | `tiledb.vacuum()`, disk cleanup, crash safety | Yes |
| 8 | `lesson_08_configuration.py` | `tiledb.Config()`, memory tuning, context errors | Yes |
| 9 | `lesson_09_pipeline_walkthrough.py` | End-to-end trace of TileDB in your pipeline | Print only |

## Running

```bash
cd tiledb_tutorial
python lesson_01_what_is_tiledb.py
python lesson_02_creating_arrays.py
# ... work through sequentially
```

Each lesson takes under a minute and cleans up its temporary files.
