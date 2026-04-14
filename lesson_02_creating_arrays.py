#!/usr/bin/env python3
"""
=============================================================================
Lesson 2: Creating Arrays
=============================================================================

Two ways to create TileDB arrays:

  1. tiledb.from_pandas() — convert a DataFrame in one line
     Used in: enrich_metadata.py (line 207)

  2. Manual schema — define dimensions, attributes, create, then write
     Used in: create_matrix_schemas.py, create_gene_space.py, etc.

Run this script to try both approaches.
=============================================================================
"""
import os
import shutil
import tempfile
import numpy as np
import pandas as pd
import tiledb

TUTORIAL_DIR = tempfile.mkdtemp(prefix="tiledb_lesson2_")


def main():
    print("=" * 60)
    print("LESSON 2: Creating Arrays")
    print("=" * 60)

    # -----------------------------------------------------------------
    # Method 1: tiledb.from_pandas() — the easy way
    # -----------------------------------------------------------------
    print("\n--- Method 1: tiledb.from_pandas() ---")

    df = pd.DataFrame({
        "cell_labels": ["T cell", "B cell", "Monocyte", "NK cell", "Neutrophil"],
        "num_cells": [150, 230, 80, 45, 190],
        "study": ["DS001", "DS001", "DS002", "DS002", "DS003"],
        "sample": ["S1", "S2", "S1", "S2", "S1"],
    })
    print("Source DataFrame:")
    print(df)

    uri_from_pandas = os.path.join(TUTORIAL_DIR, "metadata_from_pandas")
    tiledb.from_pandas(uri_from_pandas, df)
    print(f"\nCreated array at: {uri_from_pandas}")

    # Read it back
    with tiledb.open(uri_from_pandas, "r") as arr:
        result = arr.df[:]
        print("\nRead back:")
        print(result)

    print("\nThis is exactly how enrich_metadata.py recreates cell_metadata:")
    print('  tiledb.from_pandas(tiledb_path, dataframe=final_cell_df_subset)')

    # -----------------------------------------------------------------
    # Method 2: Manual schema — for sparse matrices
    # -----------------------------------------------------------------
    print("\n\n--- Method 2: Manual schema (sparse 2D array) ---")
    print("This is how your expression matrices are created.\n")

    uri_sparse = os.path.join(TUTORIAL_DIR, "expression_matrix")

    # Define dimensions: rows (cells) and columns (genes)
    dom = tiledb.Domain(
        tiledb.Dim(name="cell_index", domain=(0, 999), tile=100, dtype=np.uint32),
        tiledb.Dim(name="gene_index", domain=(0, 499), tile=100, dtype=np.uint32),
    )

    # Define attributes: what value is stored at each (cell, gene) position
    attr = tiledb.Attr(name="expression", dtype=np.float32)

    # Create the schema and array
    schema = tiledb.ArraySchema(domain=dom, attrs=[attr], sparse=True)
    tiledb.Array.create(uri_sparse, schema)

    print("Created sparse array: 1000 cells x 500 genes")
    print(f"  URI: {uri_sparse}")

    # Write some data — sparse means we only write non-zero entries
    with tiledb.open(uri_sparse, "w") as arr:
        cells = np.array([0, 0, 1, 2, 2], dtype=np.uint32)
        genes = np.array([10, 20, 10, 30, 40], dtype=np.uint32)
        values = np.array([1.5, 2.3, 0.8, 3.1, 1.2], dtype=np.float32)
        arr[cells, genes] = {"expression": values}

    print("Wrote 5 non-zero entries:")
    print("  cell[0], gene[10] = 1.5")
    print("  cell[0], gene[20] = 2.3")
    print("  cell[1], gene[10] = 0.8")
    print("  cell[2], gene[30] = 3.1")
    print("  cell[2], gene[40] = 1.2")

    # Read it back
    with tiledb.open(uri_sparse, "r") as arr:
        result = arr.df[:]
        print("\nRead back (only non-zero entries returned):")
        print(result)

    # -----------------------------------------------------------------
    # Key parameters explained
    # -----------------------------------------------------------------
    print("\n--- Key Schema Parameters ---")
    print()
    print("domain=(0, 999)  : The valid range of the dimension")
    print("                   Your pipeline uses (0, very_large_number)")
    print()
    print("tile=100          : Chunk size for storage/retrieval")
    print("                   TileDB reads data in tiles, not individual cells")
    print("                   Larger tiles = fewer I/O ops but more memory")
    print()
    print("dtype=np.uint32   : Data type for dimension coordinates")
    print("                   uint32 supports up to ~4 billion rows")
    print()
    print("sparse=True       : Only non-zero entries are stored")
    print("                   Essential for gene expression (mostly zeros)")

    # -----------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print("1. tiledb.from_pandas(uri, df) — one-liner for DataFrames/metadata")
    print("2. Manual: define Domain + Attrs → ArraySchema → Array.create()")
    print("3. Sparse arrays only store non-zero entries (gene expression)")
    print("4. 'tile' controls the chunk size for I/O performance")
    print()
    print("NEXT: Lesson 3 — Reading data from TileDB arrays")

    shutil.rmtree(TUTORIAL_DIR)


if __name__ == "__main__":
    main()
