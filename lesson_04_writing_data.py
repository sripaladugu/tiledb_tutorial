#!/usr/bin/env python3
"""
=============================================================================
Lesson 4: Writing Data to TileDB (Sparse & Concurrent Writes)
=============================================================================

This is one of the most important lessons for understanding your pipeline.

Your POPULATE_MATRICES step has 48,108 tasks, each writing to the SAME
TileDB arrays simultaneously. TileDB makes this safe through its
fragment-based write model.

Key concepts:
  - Each write creates a new "fragment" (a timestamped subdirectory)
  - Fragments never overwrite each other
  - Multiple processes can write simultaneously without locks
  - Reads automatically merge all fragments

This is the killer feature that makes TileDB work for your pipeline.

Run this script to see concurrent writes in action.
=============================================================================
"""
import os
import shutil
import tempfile
import numpy as np
import tiledb

TUTORIAL_DIR = tempfile.mkdtemp(prefix="tiledb_lesson4_")


def main():
    print("=" * 60)
    print("LESSON 4: Writing Data — Sparse & Concurrent Writes")
    print("=" * 60)

    # Create a sparse array
    uri = os.path.join(TUTORIAL_DIR, "expression_matrix")
    dom = tiledb.Domain(
        tiledb.Dim(name="cell", domain=(0, 99999), tile=1000, dtype=np.uint32),
        tiledb.Dim(name="gene", domain=(0, 9999), tile=1000, dtype=np.uint32),
    )
    schema = tiledb.ArraySchema(
        domain=dom,
        attrs=[tiledb.Attr(name="counts", dtype=np.float32)],
        sparse=True,
    )
    tiledb.Array.create(uri, schema)

    # -----------------------------------------------------------------
    # 1. Basic write to a sparse array
    # -----------------------------------------------------------------
    print("\n--- 1. Basic sparse write ---")

    with tiledb.open(uri, "w") as arr:
        cells = np.array([0, 0, 0, 1, 1], dtype=np.uint32)
        genes = np.array([5, 10, 20, 5, 15], dtype=np.uint32)
        values = np.array([1.1, 2.2, 3.3, 4.4, 5.5], dtype=np.float32)
        arr[cells, genes] = {"counts": values}

    print("Wrote 5 entries (simulating one POPULATE_MATRICES task)")
    print("  cell 0: genes [5, 10, 20]")
    print("  cell 1: genes [5, 15]")

    # Check fragments
    frags = tiledb.array_fragments(uri)
    print(f"\nFragment count after write 1: {len(frags)}")

    # -----------------------------------------------------------------
    # 2. Multiple writes → multiple fragments
    # -----------------------------------------------------------------
    print("\n\n--- 2. Multiple writes create multiple fragments ---")
    print("This is what happens when your 48,108 tasks all write.\n")

    for batch in range(5):
        with tiledb.open(uri, "w") as arr:
            base_cell = (batch + 1) * 100
            cells = np.array([base_cell, base_cell, base_cell + 1], dtype=np.uint32)
            genes = np.array([0, 1, 2], dtype=np.uint32)
            values = np.random.rand(3).astype(np.float32)
            arr[cells, genes] = {"counts": values}

    frags = tiledb.array_fragments(uri)
    print(f"Fragment count after 6 total writes: {len(frags)}")
    print()
    print("Each write created a new fragment:")
    for i, frag in enumerate(frags):
        print(f"  Fragment {i}: {os.path.basename(frag.uri)}")

    # -----------------------------------------------------------------
    # 3. Reads merge all fragments automatically
    # -----------------------------------------------------------------
    print("\n\n--- 3. Reads merge all fragments ---")

    with tiledb.open(uri, "r") as arr:
        data = arr.df[:]
        print(f"Reading the array sees ALL data from ALL fragments:")
        print(f"  Total non-zero entries: {len(data)}")
        print(data.head(10))

    print("\nYou don't need to care about fragments when reading.")
    print("TileDB merges them transparently.")

    # -----------------------------------------------------------------
    # 4. How add_mat.py writes (your pipeline)
    # -----------------------------------------------------------------
    print("\n\n--- 4. How your pipeline writes (add_mat.py pattern) ---")
    print()
    print("Each POPULATE_MATRICES task does essentially this:")
    print()
    print('  with tiledb.open(matrix_uri, "w") as arr:')
    print("      arr[cell_indices, gene_indices] = {")
    print('          "counts": expression_values')
    print("      }")
    print()
    print("With 48,108 tasks, this creates ~48,108 fragments.")
    print("All writes are safe because fragments never conflict.")

    # -----------------------------------------------------------------
    # 5. The tradeoff: too many fragments slow reads
    # -----------------------------------------------------------------
    print("\n\n--- 5. The fragment tradeoff ---")
    print()
    print("BENEFIT: Unlimited concurrent writes without coordination")
    print("COST:    Reading must open and merge ALL fragments")
    print()
    print("With 48,108 fragments, even a simple read can be slow because")
    print("TileDB must open 48,108 separate subdirectories.")
    print()
    print("This is exactly why your pipeline has the OPTIMIZE_ARRAYS step")
    print("(consolidation + vacuum) — to merge fragments and speed up reads.")
    print()
    print("More on this in Lessons 5, 6, and 7.")

    # -----------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print('1. tiledb.open(uri, "w") → arr[dims] = {"attr": values}')
    print("2. Each write creates a new FRAGMENT (timestamped subdirectory)")
    print("3. Multiple processes can write simultaneously — no locks needed")
    print("4. Reads automatically merge all fragments")
    print("5. Too many fragments → slow reads (solved by consolidation)")
    print()
    print("NEXT: Lesson 5 — Fragments deep dive")

    shutil.rmtree(TUTORIAL_DIR)


if __name__ == "__main__":
    main()
