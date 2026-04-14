#!/usr/bin/env python3
"""
=============================================================================
Lesson 7: Vacuum — Cleaning Up Old Fragments
=============================================================================

After consolidation, the old fragments are only MARKED for deletion.
They still exist on disk. Vacuum actually removes them.

    tiledb.consolidate(uri)   →  merges data, marks old fragments
    tiledb.vacuum(uri)        →  deletes the marked fragments from disk

WHY TWO STEPS?
    Safety. If consolidation fails mid-way, the original fragments are
    still intact. You only vacuum after you're sure consolidation succeeded.

    Think of it like:
        consolidate = copy data to a new, better-organized fragment
        vacuum      = shred the old, redundant copies

YOUR PIPELINE:
    vacuum.py calls both:
        tiledb.consolidate(uri, config=cfg)
        tiledb.vacuum(uri)

Run this to see the two-step process clearly.
=============================================================================
"""
import os
import shutil
import tempfile
import numpy as np
import tiledb
import time

TUTORIAL_DIR = tempfile.mkdtemp(prefix="tiledb_lesson7_")


def count_dirs(path):
    """Count subdirectories in an array folder."""
    return len([d for d in os.listdir(path) if os.path.isdir(os.path.join(path, d))])


def disk_usage(path):
    """Total size of a directory in bytes."""
    total = 0
    for dp, _, fns in os.walk(path):
        for f in fns:
            total += os.path.getsize(os.path.join(dp, f))
    return total


def main():
    print("=" * 60)
    print("LESSON 7: Vacuum — Cleaning Up Old Fragments")
    print("=" * 60)

    # Setup
    uri = os.path.join(TUTORIAL_DIR, "my_array")
    dom = tiledb.Domain(
        tiledb.Dim(name="row", domain=(0, 9999), tile=500, dtype=np.uint32),
        tiledb.Dim(name="col", domain=(0, 999), tile=500, dtype=np.uint32),
    )
    schema = tiledb.ArraySchema(
        domain=dom,
        attrs=[tiledb.Attr(name="val", dtype=np.float32)],
        sparse=True,
    )
    tiledb.Array.create(uri, schema)

    # Create many fragments
    print("\n--- Setup: creating 20 fragments ---")
    for i in range(20):
        with tiledb.open(uri, "w") as arr:
            n = 100
            rows = np.random.randint(0, 9999, n, dtype=np.uint32)
            cols = np.random.randint(0, 999, n, dtype=np.uint32)
            vals = np.random.rand(n).astype(np.float32)
            arr[rows, cols] = {"val": vals}
        time.sleep(0.01)

    initial_frags = len(tiledb.array_fragments(uri))
    initial_dirs = count_dirs(uri)
    initial_size = disk_usage(uri)

    print(f"  Fragment count: {initial_frags}")
    print(f"  Dirs on disk:   {initial_dirs}")
    print(f"  Total size:     {initial_size:,} bytes")

    # -----------------------------------------------------------------
    # 1. After consolidation: old fragments still exist
    # -----------------------------------------------------------------
    print("\n\n--- 1. After consolidation (before vacuum) ---")

    tiledb.consolidate(uri)

    post_consol_frags = len(tiledb.array_fragments(uri))
    post_consol_dirs = count_dirs(uri)
    post_consol_size = disk_usage(uri)

    print(f"  Fragment count: {post_consol_frags}")
    print(f"  Dirs on disk:   {post_consol_dirs}")
    print(f"  Total size:     {post_consol_size:,} bytes")
    print()
    print(f"  Notice: fragment count dropped ({initial_frags} → {post_consol_frags})")
    print(f"  But disk dirs actually INCREASED ({initial_dirs} → {post_consol_dirs})")
    print(f"  Because old fragments + new merged fragments both exist.")
    print(f"  Disk size also grew: {initial_size:,} → {post_consol_size:,}")

    # -----------------------------------------------------------------
    # 2. Vacuum removes the old fragments
    # -----------------------------------------------------------------
    print("\n\n--- 2. After vacuum ---")

    tiledb.vacuum(uri)

    post_vacuum_frags = len(tiledb.array_fragments(uri))
    post_vacuum_dirs = count_dirs(uri)
    post_vacuum_size = disk_usage(uri)

    print(f"  Fragment count: {post_vacuum_frags}")
    print(f"  Dirs on disk:   {post_vacuum_dirs}")
    print(f"  Total size:     {post_vacuum_size:,} bytes")
    print()
    print(f"  Dirs cleaned: {post_consol_dirs} → {post_vacuum_dirs}")
    print(f"  Size reclaimed: {post_consol_size - post_vacuum_size:,} bytes")

    # -----------------------------------------------------------------
    # 3. What vacuum deletes
    # -----------------------------------------------------------------
    print("\n\n--- 3. What vacuum actually does ---")
    print()
    print("Vacuum looks for two types of files to clean up:")
    print()
    print("  1. FRAGMENT files  — old data fragments that were consolidated")
    print("     These are the actual data directories that are now redundant.")
    print()
    print("  2. COMMIT files    — metadata files that track fragment status")
    print("     TileDB marks fragments as 'consolidated' in commit files.")
    print("     Vacuum removes both the fragment dirs and these markers.")
    print()
    print("After vacuum, it's as if the old fragments never existed.")

    # -----------------------------------------------------------------
    # 4. The complete optimize pattern
    # -----------------------------------------------------------------
    print("\n\n--- 4. The complete optimization pattern ---")
    print()
    print("This is exactly what OPTIMIZE_ARRAYS does:")
    print()
    print("  # Step 1: Consolidate fragments (merge data)")
    print("  tiledb.consolidate(array_uri, config=cfg)")
    print()
    print("  # Step 2: Remove old fragments from disk")
    print("  tiledb.vacuum(array_uri)")
    print()
    print("Your pipeline runs this on 3 arrays:")
    print("  - pseudo_bulk_counts      (raw counts)")
    print("  - non_zero_cells          (cell counts per gene)")
    print("  - pseudo_bulk_log_normed  (normalized expression)")
    print()
    print("Each array goes from ~48K fragments → 1 fragment.")

    # -----------------------------------------------------------------
    # 5. Why vacuum separately? (safety)
    # -----------------------------------------------------------------
    print("\n\n--- 5. Why two separate operations? ---")
    print()
    print("Scenario: consolidation crashes halfway.")
    print()
    print("  Without vacuum separation:")
    print("    Data might be lost if old fragments were deleted mid-merge.")
    print()
    print("  With vacuum separation:")
    print("    Old fragments are intact. The partial merge fragment is")
    print("    just extra. Re-run consolidation and it picks up where")
    print("    it left off.")
    print()
    print("This is why vacuum_iterative.py alternates:")
    print("    consolidate → vacuum → consolidate → vacuum → ...")
    print("If it crashes, you lose at most one pass of work.")

    # -----------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print("1. tiledb.vacuum(uri) — delete fragments marked by consolidation")
    print("2. Consolidation alone does NOT free disk space")
    print("3. Always consolidate THEN vacuum (never vacuum without consolidation)")
    print("4. Two-step design ensures crash safety")
    print("5. Your pipeline: consolidate + vacuum on 3 sparse arrays")
    print()
    print("NEXT: Lesson 8 — Configuration and tuning")

    shutil.rmtree(TUTORIAL_DIR)


if __name__ == "__main__":
    main()
