#!/usr/bin/env python3
"""
=============================================================================
Lesson 9: Your Pipeline Walkthrough — Putting It All Together
=============================================================================

Now that you understand all the TileDB concepts, let's trace exactly how
your Nextflow pipeline uses them end-to-end.

This lesson does NOT run any TileDB code. Instead, it walks through each
pipeline step, showing the exact TileDB calls and explaining what they do.

PIPELINE TileDB STAGES:
    1. CREATE_MATRIX_SCHEMAS  → defines the array structure
    2. CREATE_GENE_SPACE      → populates gene_annotation array
    3. CREATE_CELL_METADATA   → creates cell_metadata dense array
    4. CREATE_SAMPLE_METADATA → creates sample_metadata dense array
    5. POPULATE_MATRICES      → 48,108 concurrent writes (fragments!)
    6. OPTIMIZE_ARRAYS        → consolidation + vacuum
    7. ENRICH_METADATA        → reads & rewrites cell_metadata
=============================================================================
"""


def main():
    print("=" * 72)
    print("LESSON 9: Your Pipeline Walkthrough")
    print("=" * 72)

    # -----------------------------------------------------------------
    # Stage 1: CREATE_MATRIX_SCHEMAS
    # -----------------------------------------------------------------
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  Stage 1: CREATE_MATRIX_SCHEMAS                                    ║
╚══════════════════════════════════════════════════════════════════════╝

  What:  Creates empty TileDB arrays with the right structure.

  Script: scripts/create_matrix_schemas.py

  TileDB calls:
    tiledb.ArraySchema(...)     — define dimensions + attributes
    tiledb.Array.create(uri, schema)  — create the directory on disk

  Arrays created (all sparse 2D):
    ┌──────────────────────────┬─────────────────────────────────────┐
    │ Array                    │ Description                         │
    ├──────────────────────────┼─────────────────────────────────────┤
    │ pseudo_bulk_counts       │ Raw expression counts               │
    │ non_zero_cells           │ Number of non-zero cells per gene   │
    │ pseudo_bulk_log_normed   │ Log-normalized expression values    │
    └──────────────────────────┴─────────────────────────────────────┘

  Lesson connection: Lesson 1 (arrays), Lesson 2 (manual schema creation)

  After this step: 3 empty array directories exist on disk.
""")

    # -----------------------------------------------------------------
    # Stage 2: CREATE_GENE_SPACE
    # -----------------------------------------------------------------
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  Stage 2: CREATE_GENE_SPACE                                        ║
╚══════════════════════════════════════════════════════════════════════╝

  What:  Populates the gene_annotation array — a lookup table mapping
         gene names to integer indices.

  Script: scripts/create_gene_space.py

  TileDB calls:
    tiledb.from_pandas(uri, gene_dataframe)

  This creates a dense 1D array where:
    Dimension: row index (0 to num_genes-1)
    Attribute: cellarr_gene_index (gene name strings)

  Why it matters: POPULATE_MATRICES reads this array to convert
  gene names in H5AD files to column indices in the sparse matrices.

  Lesson connection: Lesson 2 (tiledb.from_pandas), Lesson 3 (reading)
""")

    # -----------------------------------------------------------------
    # Stage 3-4: CREATE_CELL_METADATA / CREATE_SAMPLE_METADATA
    # -----------------------------------------------------------------
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  Stage 3-4: CREATE_CELL_METADATA / CREATE_SAMPLE_METADATA          ║
╚══════════════════════════════════════════════════════════════════════╝

  What:  Creates metadata arrays (dense 1D) for cells and samples.

  TileDB calls:
    tiledb.from_pandas(uri, metadata_dataframe)

  These are simple DataFrame → TileDB conversions:
    cell_metadata:    one row per pseudobulk cell type
    sample_metadata:  one row per sample (study/species)

  Lesson connection: Lesson 2 (from_pandas)
""")

    # -----------------------------------------------------------------
    # Stage 5: POPULATE_MATRICES — the big one
    # -----------------------------------------------------------------
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  Stage 5: POPULATE_MATRICES  (48,108 concurrent tasks!)            ║
╚══════════════════════════════════════════════════════════════════════╝

  What:  Each task reads one H5AD file and writes expression data to
         the 3 sparse arrays created in Stage 1.

  Script: scripts/add_mat.py

  TileDB calls (per task):

    # READ: look up gene name → index mapping
    gene_tdb = tiledb.open(gene_annotation_uri, "r")
    gene_names = gene_tdb.df[:]["cellarr_gene_index"].tolist()

    # WRITE: insert expression values into each sparse array
    with tiledb.open(pseudo_bulk_counts_uri, "w") as arr:
        arr[cell_indices, gene_indices] = {{"counts": values}}

    with tiledb.open(non_zero_cells_uri, "w") as arr:
        arr[cell_indices, gene_indices] = {{"non_zero": counts}}

    with tiledb.open(pseudo_bulk_log_normed_uri, "w") as arr:
        arr[cell_indices, gene_indices] = {{"log_normed": values}}

  WHAT HAPPENS ON DISK:
    Each of the 48,108 tasks creates 1 fragment in each array.
    Total: ~48,108 fragments per array × 3 arrays = ~144,324 fragments

  CONCURRENCY CONTROL:
    maxForks = 30 in nextflow.config limits simultaneous tasks to 30.
    Without this, 100+ tasks trying to create TileDB contexts
    simultaneously causes "Failed to create context" errors.

  Lesson connection:
    Lesson 3 (reading gene_annotation)
    Lesson 4 (concurrent sparse writes, fragment creation)
    Lesson 8 (context errors from too many concurrent contexts)
""")

    # -----------------------------------------------------------------
    # Stage 6: OPTIMIZE_ARRAYS — consolidation + vacuum
    # -----------------------------------------------------------------
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  Stage 6: OPTIMIZE_ARRAYS  (consolidation + vacuum)                ║
╚══════════════════════════════════════════════════════════════════════╝

  What:  Merges ~48,108 fragments per array → 1 optimized fragment.

  Script (original): scripts/vacuum.py
  Script (iterative): scripts/vacuum_iterative.py

  ┌─────────────────────────────────────────────────────────────────┐
  │  vacuum.py (single-pass approach):                              │
  │                                                                 │
  │    cfg = tiledb.Config()                                        │
  │    cfg["sm.consolidation.steps"] = 100000                       │
  │    cfg["sm.consolidation.step_max_frags"] = 10                  │
  │    cfg["sm.consolidation.buffer_size"] = 15GB                   │
  │    cfg["sm.mem.total_budget"] = 40GB                            │
  │                                                                 │
  │    tiledb.consolidate(uri, config=cfg)   # merge fragments      │
  │    tiledb.vacuum(uri)                    # delete old fragments  │
  │                                                                 │
  │  PROBLEM: with 48K fragments, even loading fragment metadata    │
  │  before consolidation exhausted 256GB RAM → OOM kill.           │
  └─────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────────┐
  │  vacuum_iterative.py (multi-pass approach):                     │
  │                                                                 │
  │    cfg["sm.consolidation.step_max_frags"] = 3   (tiny batches)  │
  │    cfg["sm.consolidation.steps"] = 500                          │
  │    cfg["sm.consolidation.buffer_size"] = 2GB                    │
  │    cfg["sm.mem.total_budget"] = 10GB                            │
  │                                                                 │
  │    for each pass:                                               │
  │        count fragments                                          │
  │        if count <= target: DONE                                 │
  │        tiledb.consolidate(uri, config=cfg)  # small merge       │
  │        tiledb.vacuum(uri)                   # clean up          │
  │        if no reduction: DONE                                    │
  │                                                                 │
  │  WHY: each pass merges only 3 fragments at a time (low memory). │
  │  Repeating over many passes gradually reduces 48K → 1.          │
  └─────────────────────────────────────────────────────────────────┘

  This step runs on 3 arrays:
    pseudo_bulk_counts, non_zero_cells, pseudo_bulk_log_normed

  Lesson connection:
    Lesson 5 (fragments — why 48K is a problem)
    Lesson 6 (consolidation — merging fragments)
    Lesson 7 (vacuum — deleting old fragments)
    Lesson 8 (config tuning — step_max_frags, buffer_size, total_budget)
""")

    # -----------------------------------------------------------------
    # Stage 7: ENRICH_METADATA
    # -----------------------------------------------------------------
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  Stage 7: ENRICH_METADATA                                         ║
╚══════════════════════════════════════════════════════════════════════╝

  What:  Reads the cell_metadata array, enriches it with external
         metadata (labels, annotations), and rewrites it.

  Script: scripts/enrich_metadata.py

  TileDB calls:

    # READ existing metadata into a DataFrame
    with tiledb.open(cell_metadata_uri, "r") as arr:
        existing_df = arr.df[:]

    # ... DataFrame manipulation (merge, filter, add columns) ...

    # DELETE the old array and RECREATE with enriched data
    shutil.rmtree(cell_metadata_uri)
    tiledb.from_pandas(cell_metadata_uri, enriched_dataframe)

  Note: This step does a destructive overwrite — it removes the
  entire old array and creates a fresh one from the merged DataFrame.

  Memory requirement: Loading the full cell_metadata DataFrame into
  memory requires ~120GB (configured via nextflow.config).

  Lesson connection:
    Lesson 2 (tiledb.from_pandas — recreating the array)
    Lesson 3 (reading with arr.df[:])
""")

    # -----------------------------------------------------------------
    # Complete data flow
    # -----------------------------------------------------------------
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  Complete TileDB Data Flow                                         ║
╚══════════════════════════════════════════════════════════════════════╝

  CREATE_MATRIX_SCHEMAS     CREATE_GENE_SPACE    CREATE_CELL_METADATA
        │                        │                       │
        │ (empty arrays)         │ (gene lookup)         │ (metadata)
        ▼                        ▼                       │
  POPULATE_MATRICES ─── reads gene_annotation            │
        │                                                │
        │ (48K fragments per array)                      │
        ▼                                                │
  OPTIMIZE_ARRAYS                                        │
        │                                                │
        │ (1 fragment per array)                         │
        ▼                                                ▼
  Arrays ready for use                           ENRICH_METADATA
                                                        │
                                                        ▼
                                              cell_metadata enriched
""")

    # -----------------------------------------------------------------
    # Quick reference
    # -----------------------------------------------------------------
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║  TileDB API Quick Reference (your pipeline)                        ║
╚══════════════════════════════════════════════════════════════════════╝

  CREATING:
    tiledb.Array.create(uri, schema)     — create from schema
    tiledb.from_pandas(uri, df)          — create from DataFrame

  READING:
    tiledb.open(uri, "r")               — open for reading
    arr.df[:]                            — read as DataFrame
    arr[:]                               — read as dict of arrays

  WRITING:
    tiledb.open(uri, "w")               — open for writing
    arr[rows, cols] = {{"attr": vals}}     — sparse write

  OPTIMIZING:
    tiledb.array_fragments(uri)          — list all fragments
    tiledb.consolidate(uri, config=cfg)  — merge fragments
    tiledb.vacuum(uri)                   — delete old fragments

  CONFIGURING:
    cfg = tiledb.Config()                — create config
    cfg["key"] = value                   — set parameter
    tiledb.Ctx(config=cfg)               — create context
""")

    print("=" * 72)
    print("TUTORIAL COMPLETE!")
    print("=" * 72)
    print()
    print("You now understand every TileDB operation in your pipeline.")
    print("Review any lesson by running:")
    print("  python lesson_01_what_is_tiledb.py")
    print("  python lesson_02_creating_arrays.py")
    print("  ... etc.")
    print()
    print("For TileDB official docs: https://docs.tiledb.com/main/")


if __name__ == "__main__":
    main()
