#!/usr/bin/env python3
"""
=============================================================================
Lesson 3: Reading Data from TileDB Arrays
=============================================================================

Your pipeline reads TileDB arrays extensively:
  - add_mat.py reads gene_annotation to map gene names → indices
  - enrich_metadata.py reads cell_metadata into a full DataFrame
  - Various scripts open arrays to check dimensions

Key operations:
  tiledb.open(uri, "r")     — open for reading
  arr[:]                     — read everything (dense)
  arr.df[:]                  — read everything as a DataFrame
  arr[0:100, 0:50]           — slice a subregion
  arr.query(attrs=["name"])  — read only specific attributes

Run this script to practice all read patterns.
=============================================================================
"""
import os
import shutil
import tempfile
import numpy as np
import pandas as pd
import tiledb

TUTORIAL_DIR = tempfile.mkdtemp(prefix="tiledb_lesson3_")


def setup_dense_array(uri):
    """Create a sample dense metadata array."""
    df = pd.DataFrame({
        "cell_label": ["T_cell", "B_cell", "Monocyte", "NK_cell", "Neutrophil",
                        "Dendritic", "Macrophage", "Plasma", "Basophil", "Eosinophil"],
        "num_cells": [150, 230, 80, 45, 190, 60, 110, 35, 12, 28],
        "study_id": ["DS001"] * 5 + ["DS002"] * 5,
        "species": ["Homo_sapiens"] * 10,
    })
    tiledb.from_pandas(uri, df)
    return df


def setup_sparse_array(uri):
    """Create a sample sparse expression matrix."""
    dom = tiledb.Domain(
        tiledb.Dim(name="cell", domain=(0, 9), tile=5, dtype=np.uint32),
        tiledb.Dim(name="gene", domain=(0, 4), tile=5, dtype=np.uint32),
    )
    schema = tiledb.ArraySchema(
        domain=dom,
        attrs=[tiledb.Attr(name="expr", dtype=np.float32)],
        sparse=True,
    )
    tiledb.Array.create(uri, schema)

    with tiledb.open(uri, "w") as arr:
        np.random.seed(42)
        cells = np.array([0, 0, 1, 2, 3, 3, 5, 7, 8, 9], dtype=np.uint32)
        genes = np.array([1, 3, 2, 0, 1, 4, 3, 2, 0, 4], dtype=np.uint32)
        values = np.random.rand(10).astype(np.float32) * 5
        arr[cells, genes] = {"expr": values}


def main():
    print("=" * 60)
    print("LESSON 3: Reading Data from TileDB Arrays")
    print("=" * 60)

    dense_uri = os.path.join(TUTORIAL_DIR, "cell_metadata")
    sparse_uri = os.path.join(TUTORIAL_DIR, "expression")

    setup_dense_array(dense_uri)
    setup_sparse_array(sparse_uri)

    # -----------------------------------------------------------------
    # 1. tiledb.open() — the context manager pattern
    # -----------------------------------------------------------------
    print("\n--- 1. Opening arrays with tiledb.open() ---")
    print()
    print("Always use tiledb.open() as a context manager (with statement).")
    print("This ensures the array is properly closed after use.")
    print()
    print('  with tiledb.open(uri, "r") as arr:')
    print('      data = arr[:]')
    print()

    # -----------------------------------------------------------------
    # 2. Reading a dense array (metadata)
    # -----------------------------------------------------------------
    print("--- 2. Reading a dense array ---")

    with tiledb.open(dense_uri, "r") as arr:
        # Read everything as a DataFrame
        df = arr.df[:]
        print("arr.df[:] — read all rows as DataFrame:")
        print(df)
        print()

        # Read a slice
        df_slice = arr.df[2:5]
        print("arr.df[2:5] — read rows 2-4:")
        print(df_slice)
        print()

        # Read only specific attributes
        df_cols = arr.query(attrs=["cell_label", "num_cells"]).df[:]
        print('arr.query(attrs=["cell_label","num_cells"]).df[:] — select columns:')
        print(df_cols)

    print("\nYour pipeline does this in enrich_metadata.py:")
    print('  with tiledb.open(tiledb_path, "r") as arr:')
    print("      existing_df = arr.df[:]")

    # -----------------------------------------------------------------
    # 3. Reading a sparse array (expression matrix)
    # -----------------------------------------------------------------
    print("\n\n--- 3. Reading a sparse array ---")

    with tiledb.open(sparse_uri, "r") as arr:
        # Read all non-zero entries
        df = arr.df[:]
        print("arr.df[:] — all non-zero entries:")
        print(df)
        print()

        # Slice: only cells 0-3
        df_slice = arr.df[0:3, :]
        print("arr.df[0:3, :] — non-zero entries for cells 0-3:")
        print(df_slice)

    # -----------------------------------------------------------------
    # 4. Dictionary-style reads (raw, no DataFrame)
    # -----------------------------------------------------------------
    print("\n\n--- 4. Raw dictionary reads ---")

    with tiledb.open(sparse_uri, "r") as arr:
        data = arr[:]
        print("arr[:] returns a dict (not a DataFrame):")
        for key, val in data.items():
            print(f"  '{key}': {val}")

    print("\nYour pipeline uses this in add_mat.py:")
    print('  gene_tdb = tiledb.open(gene_annotation_path, "r")')
    print('  gene_names = gene_tdb[:]["cellarr_gene_index"]')

    # -----------------------------------------------------------------
    # 5. Checking array shape / size
    # -----------------------------------------------------------------
    print("\n\n--- 5. Useful array properties ---")

    with tiledb.open(sparse_uri, "r") as arr:
        print(f"  arr.schema.sparse = {arr.schema.sparse}")
        print(f"  arr.schema.domain.ndim = {arr.schema.domain.ndim}")
        print(f"  arr.nonempty_domain() = {arr.nonempty_domain()}")

    with tiledb.open(dense_uri, "r") as arr:
        print(f"\n  Dense array shape info:")
        print(f"  arr.schema.sparse = {arr.schema.sparse}")
        dim = arr.schema.domain.dim(0)
        print(f"  First dim domain = {dim.domain}")

    # -----------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print('1. tiledb.open(uri, "r") — open for reading (always use "with")')
    print("2. arr.df[:] — read as DataFrame (dense or sparse)")
    print("3. arr.df[start:end] — slice rows")
    print("4. arr.query(attrs=[...]) — select specific columns/attributes")
    print("5. arr[:] — raw dict of numpy arrays")
    print("6. arr.nonempty_domain() — check the data bounds")
    print()
    print("NEXT: Lesson 4 — Writing data (sparse concurrent writes)")

    shutil.rmtree(TUTORIAL_DIR)


if __name__ == "__main__":
    main()
