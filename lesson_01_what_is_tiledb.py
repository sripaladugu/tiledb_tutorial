#!/usr/bin/env python3
"""
=============================================================================
Lesson 1: What is TileDB?
=============================================================================

TileDB is an array storage engine. Think of it as a database optimized for
storing multi-dimensional array data (matrices, tables, tensors) on disk.

KEY CONCEPTS:
    1. An "array" in TileDB is a directory on your filesystem
    2. Arrays can be DENSE (every cell has a value) or SPARSE (most cells empty)
    3. You access arrays by their path (called a URI)
    4. Each array has DIMENSIONS (the axes) and ATTRIBUTES (the stored values)

WHY NOT JUST USE H5AD OR PARQUET?
    - TileDB supports concurrent writes from many processes (your pipeline's
      48,108 POPULATE_MATRICES tasks all write to the same array simultaneously)
    - Built-in versioning through "fragments" (more on this in Lesson 5)
    - Efficient slicing along any dimension

YOUR PIPELINE USES:
    - Sparse 2D arrays for matrices (rows=cells, cols=genes, values=expression)
    - Dense 1D arrays for metadata (one row per cell/gene/sample)

Run this script to see TileDB basics in action.
=============================================================================
"""
import os
import shutil
import tempfile
import numpy as np
import tiledb

TUTORIAL_DIR = tempfile.mkdtemp(prefix="tiledb_lesson1_")


def main():
    print("=" * 60)
    print("LESSON 1: What is TileDB?")
    print("=" * 60)

    # -----------------------------------------------------------------
    # 1. A TileDB array is just a directory on disk
    # -----------------------------------------------------------------
    array_uri = os.path.join(TUTORIAL_DIR, "my_first_array")

    print("\n--- Creating a simple dense 1D array ---")
    print(f"URI (path): {array_uri}")

    # Define the schema: one dimension (rows 0-9), one attribute (values)
    dim = tiledb.Dim(name="row", domain=(0, 9), tile=5, dtype=np.int32)
    schema = tiledb.ArraySchema(
        domain=tiledb.Domain(dim),
        attrs=[tiledb.Attr(name="value", dtype=np.float32)],
        sparse=False,  # dense array
    )
    tiledb.Array.create(array_uri, schema)

    # Look at what was created on disk
    print(f"\nOn disk, this is a directory:")
    for item in sorted(os.listdir(array_uri)):
        print(f"  {item}/")

    # -----------------------------------------------------------------
    # 2. Dense vs Sparse
    # -----------------------------------------------------------------
    print("\n--- Dense vs Sparse ---")
    print("Dense array:  Every position has a value (like a numpy array)")
    print("Sparse array: Only non-zero positions stored (like scipy.sparse)")
    print()
    print("Your pipeline uses:")
    print("  SPARSE: pseudo_bulk_log_normed, non_zero_cells, pseudo_bulk_counts")
    print("          (most genes have zero expression in most cell types)")
    print("  DENSE:  cell_metadata, gene_annotation, sample_metadata")
    print("          (every row has values for every column)")

    # -----------------------------------------------------------------
    # 3. Dimensions and Attributes
    # -----------------------------------------------------------------
    print("\n--- Dimensions and Attributes ---")
    print("Dimensions = the axes you index by (like row/column indices)")
    print("Attributes = the values stored at each position")
    print()

    # Example: a 2D sparse array (like your expression matrices)
    sparse_uri = os.path.join(TUTORIAL_DIR, "sparse_example")
    d1 = tiledb.Dim(name="cell", domain=(0, 99999), tile=1000, dtype=np.uint32)
    d2 = tiledb.Dim(name="gene", domain=(0, 59999), tile=1000, dtype=np.uint32)
    sparse_schema = tiledb.ArraySchema(
        domain=tiledb.Domain(d1, d2),
        attrs=[tiledb.Attr(name="expression", dtype=np.float32)],
        sparse=True,
    )
    tiledb.Array.create(sparse_uri, sparse_schema)

    print("Created a sparse 2D array:")
    print(f"  Dimensions: cell (0-99999) x gene (0-59999)")
    print(f"  Attribute:  expression (float32)")
    print(f"  This is similar to your pseudo_bulk_log_normed array")

    # -----------------------------------------------------------------
    # 4. Quick peek at schema
    # -----------------------------------------------------------------
    print("\n--- Inspecting an array's schema ---")
    with tiledb.open(sparse_uri, "r") as arr:
        print(f"  Array type: {'sparse' if arr.schema.sparse else 'dense'}")
        print(f"  Num dimensions: {arr.schema.domain.ndim}")
        for i in range(arr.schema.domain.ndim):
            d = arr.schema.domain.dim(i)
            print(f"    dim[{i}]: name={d.name}, domain={d.domain}, tile={d.tile}")
        print(f"  Num attributes: {arr.schema.nattr}")
        for i in range(arr.schema.nattr):
            a = arr.schema.attr(i)
            print(f"    attr[{i}]: name={a.name}, dtype={a.dtype}")

    # -----------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print("1. A TileDB array = a directory on disk (identified by URI/path)")
    print("2. Dense arrays store every value; sparse arrays store only non-empty")
    print("3. Dimensions are axes you query by; attributes are the stored values")
    print("4. Use tiledb.open(uri, 'r') to inspect any array")
    print()
    print("NEXT: Lesson 2 — Creating arrays (tiledb.from_pandas and manual)")

    # Cleanup
    shutil.rmtree(TUTORIAL_DIR)


if __name__ == "__main__":
    main()
