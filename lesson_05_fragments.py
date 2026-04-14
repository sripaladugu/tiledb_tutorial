#!/usr/bin/env python3
"""
=============================================================================
Lesson 5: Fragments — TileDB's Core Concept
=============================================================================

Fragments are the single most important concept for understanding your
pipeline's OPTIMIZE_ARRAYS step (and why it OOM'd).

WHAT IS A FRAGMENT?
    Every time you write to a TileDB array, TileDB creates a new
    timestamped directory inside the array folder. This is a fragment.

    array_uri/
        __schema/
        __fragment_1679000001_1679000001_abc123/
        __fragment_1679000002_1679000002_def456/
        __fragment_1679000003_1679000003_ghi789/
        ...

WHY FRAGMENTS MATTER:
    - 48,108 POPULATE_MATRICES writes → ~48,108 fragments
    - Reading must open all fragments → slow with many fragments
    - tiledb.array_fragments(uri) tells you how many you have
    - Consolidation merges fragments; vacuum removes old ones

Run this to explore fragments hands-on.
=============================================================================
"""
import os
import shutil
import tempfile
import numpy as np
import tiledb
import time

TUTORIAL_DIR = tempfile.mkdtemp(prefix="tiledb_lesson5_")


def main():
    print("=" * 60)
    print("LESSON 5: Fragments — TileDB's Core Concept")
    print("=" * 60)

    # Setup
    uri = os.path.join(TUTORIAL_DIR, "my_array")
    dom = tiledb.Domain(
        tiledb.Dim(name="row", domain=(0, 9999), tile=100, dtype=np.uint32),
        tiledb.Dim(name="col", domain=(0, 999), tile=100, dtype=np.uint32),
    )
    schema = tiledb.ArraySchema(
        domain=dom,
        attrs=[tiledb.Attr(name="val", dtype=np.float32)],
        sparse=True,
    )
    tiledb.Array.create(uri, schema)

    # -----------------------------------------------------------------
    # 1. Each write creates a fragment
    # -----------------------------------------------------------------
    print("\n--- 1. Each write = one fragment ---")

    for i in range(5):
        with tiledb.open(uri, "w") as arr:
            rows = np.array([i * 10, i * 10 + 1], dtype=np.uint32)
            cols = np.array([0, 1], dtype=np.uint32)
            vals = np.random.rand(2).astype(np.float32)
            arr[rows, cols] = {"val": vals}
        time.sleep(0.01)  # tiny delay so timestamps differ

    frags = tiledb.array_fragments(uri)
    print(f"After 5 writes, fragment count: {len(frags)}")

    # -----------------------------------------------------------------
    # 2. Inspecting fragments with tiledb.array_fragments()
    # -----------------------------------------------------------------
    print("\n--- 2. Inspecting fragments ---")
    print()
    print("tiledb.array_fragments(uri) returns fragment metadata:")

    frags = tiledb.array_fragments(uri)
    for i, frag in enumerate(frags):
        print(f"\n  Fragment {i}:")
        print(f"    URI:       {os.path.basename(frag.uri)}")
        print(f"    Num cells: {frag.cell_num}")
        print(f"    Timestamp: {frag.timestamp_range}")

    # -----------------------------------------------------------------
    # 3. What's on disk?
    # -----------------------------------------------------------------
    print("\n\n--- 3. Fragment directories on disk ---")
    print(f"\nContents of {uri}:")
    for item in sorted(os.listdir(uri)):
        item_path = os.path.join(uri, item)
        if os.path.isdir(item_path):
            size = sum(
                os.path.getsize(os.path.join(dp, f))
                for dp, _, fns in os.walk(item_path)
                for f in fns
            )
            print(f"  {item}/  ({size:,} bytes)")
        else:
            print(f"  {item}")

    # -----------------------------------------------------------------
    # 4. Why many fragments are a problem
    # -----------------------------------------------------------------
    print("\n\n--- 4. The fragment explosion problem ---")
    print()
    print("Your pipeline:")
    print("  48,108 POPULATE_MATRICES tasks × 3 arrays = ~144,324 fragment dirs")
    print()
    print("Problem 1: Each read must discover and open all fragment directories.")
    print("           Opening 48K directories is slow (filesystem overhead).")
    print()
    print("Problem 2: TileDB must load each fragment's metadata into memory")
    print("           to figure out which data lives where.")
    print()
    print("Problem 3: Merging results from 48K fragments during a read")
    print("           uses significant memory and CPU.")
    print()
    print("This is why OPTIMIZE_ARRAYS exists — to merge 48K fragments → 1.")

    # -----------------------------------------------------------------
    # 5. Fragments enable time-travel (bonus)
    # -----------------------------------------------------------------
    print("\n\n--- 5. Bonus: fragments enable time-travel ---")

    frags = tiledb.array_fragments(uri)
    ts_first = frags[0].timestamp_range[0]
    ts_third = frags[2].timestamp_range[1]

    with tiledb.open(uri, "r", timestamp=ts_first) as arr:
        data = arr.df[:]
        print(f"Reading at timestamp {ts_first} (only first fragment):")
        print(f"  Entries visible: {len(data)}")

    with tiledb.open(uri, "r", timestamp=ts_third) as arr:
        data = arr.df[:]
        print(f"Reading at timestamp {ts_third} (first 3 fragments):")
        print(f"  Entries visible: {len(data)}")

    with tiledb.open(uri, "r") as arr:
        data = arr.df[:]
        print(f"Reading at latest (all 5 fragments):")
        print(f"  Entries visible: {len(data)}")

    print("\nEach fragment has a timestamp. You can read the array as it was")
    print("at any point in time. (Your pipeline doesn't use this, but it's")
    print("a nice side effect of the fragment architecture.)")

    # -----------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print("1. Every write creates a new fragment (timestamped directory)")
    print("2. tiledb.array_fragments(uri) — inspect fragments")
    print("3. Many fragments → slow reads, high memory")
    print("4. Your pipeline creates ~48K fragments per array")
    print("5. OPTIMIZE_ARRAYS consolidates fragments to fix this")
    print()
    print("NEXT: Lesson 6 — Consolidation (merging fragments)")

    shutil.rmtree(TUTORIAL_DIR)


if __name__ == "__main__":
    main()
