#!/usr/bin/env python3
"""
=============================================================================
Lesson 6: Consolidation — Merging Fragments
=============================================================================

Consolidation reads multiple fragments and merges their data into fewer,
larger fragments. This is the key operation in your OPTIMIZE_ARRAYS step.

    BEFORE:  48,108 tiny fragments (one per POPULATE_MATRICES task)
    AFTER:   1 large fragment (all data merged)

HOW IT WORKS:
    tiledb.consolidate(uri)  picks groups of fragments, reads their data,
    writes a single merged fragment, and marks the old ones as "to delete".

    The old fragments are NOT deleted yet — that's vacuum's job (Lesson 7).

IMPORTANT CONFIG OPTIONS:
    These control how aggressively consolidation merges fragments:

    sm.consolidation.step_min_frags  — min fragments to merge in one step
    sm.consolidation.step_max_frags  — max fragments to merge in one step
    sm.consolidation.steps           — how many merge steps per call
    sm.consolidation.buffer_size     — memory for reading fragment data

Run this to see consolidation in action.
=============================================================================
"""
import os
import shutil
import tempfile
import numpy as np
import tiledb
import time

TUTORIAL_DIR = tempfile.mkdtemp(prefix="tiledb_lesson6_")


def main():
    print("=" * 60)
    print("LESSON 6: Consolidation — Merging Fragments")
    print("=" * 60)

    # Setup: create array with many fragments
    uri = os.path.join(TUTORIAL_DIR, "fragmented_array")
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

    print("\n--- Creating 20 fragments (simulating pipeline writes) ---")
    for i in range(20):
        with tiledb.open(uri, "w") as arr:
            n = 50
            rows = np.random.randint(0, 9999, n, dtype=np.uint32)
            cols = np.random.randint(0, 999, n, dtype=np.uint32)
            vals = np.random.rand(n).astype(np.float32)
            arr[rows, cols] = {"val": vals}
        time.sleep(0.01)

    frag_before = len(tiledb.array_fragments(uri))
    print(f"Fragment count: {frag_before}")

    # -----------------------------------------------------------------
    # 1. Basic consolidation
    # -----------------------------------------------------------------
    print("\n--- 1. Basic tiledb.consolidate() ---")
    print()
    print("tiledb.consolidate(uri) merges fragments with default settings.")
    print("Calling it now...\n")

    tiledb.consolidate(uri)

    frags = tiledb.array_fragments(uri)
    print(f"Fragment count after consolidation: {len(frags)}")
    print()
    print("Wait — why is the count higher?")
    print("Because consolidation creates a NEW merged fragment but does NOT")
    print("delete the old ones. The old fragments are only MARKED for deletion.")
    print("You need vacuum (Lesson 7) to actually remove them.")

    # -----------------------------------------------------------------
    # 2. Consolidation + Vacuum
    # -----------------------------------------------------------------
    print("\n\n--- 2. Consolidate + Vacuum ---")

    tiledb.vacuum(uri)
    frags = tiledb.array_fragments(uri)
    print(f"Fragment count after vacuum: {len(frags)}")
    print("Now the old fragments are gone.")

    # -----------------------------------------------------------------
    # 3. Consolidation with custom config
    # -----------------------------------------------------------------
    print("\n\n--- 3. Consolidation with custom config ---")
    print()
    print("This is what your vacuum.py and vacuum_iterative.py control.\n")

    # Add more fragments
    for i in range(15):
        with tiledb.open(uri, "w") as arr:
            n = 30
            rows = np.random.randint(0, 9999, n, dtype=np.uint32)
            cols = np.random.randint(0, 999, n, dtype=np.uint32)
            vals = np.random.rand(n).astype(np.float32)
            arr[rows, cols] = {"val": vals}
        time.sleep(0.01)

    frags_before = len(tiledb.array_fragments(uri))
    print(f"Fragments before: {frags_before}")

    cfg = tiledb.Config()
    cfg["sm.consolidation.step_min_frags"] = 2     # merge at least 2
    cfg["sm.consolidation.step_max_frags"] = 5     # merge at most 5 at a time
    cfg["sm.consolidation.steps"] = 100            # do up to 100 merge steps
    cfg["sm.consolidation.buffer_size"] = 50000000 # 50MB buffer

    print()
    print("Config used:")
    print("  step_min_frags = 2   (merge at least 2 fragments per step)")
    print("  step_max_frags = 5   (merge at most 5 fragments per step)")
    print("  steps          = 100 (up to 100 merge steps per call)")
    print("  buffer_size    = 50MB")
    print()

    tiledb.consolidate(uri, config=cfg)
    tiledb.vacuum(uri)

    frags_after = len(tiledb.array_fragments(uri))
    print(f"Fragments after consolidate+vacuum: {frags_after}")

    # -----------------------------------------------------------------
    # 4. Why config matters (the OOM connection)
    # -----------------------------------------------------------------
    print("\n\n--- 4. Why config matters — the OOM problem ---")
    print()
    print("When consolidating, TileDB must load fragment data into memory.")
    print()
    print("With your pipeline:")
    print("  48,108 fragments × data per fragment = enormous memory requirement")
    print()
    print("If step_max_frags is too high (or uses the default = all fragments),")
    print("TileDB tries to merge everything at once → OOM kill (exit 137).")
    print()
    print("The solution (vacuum_iterative.py):")
    print("  step_max_frags = 3    → merge only 3 fragments at a time")
    print("  steps           = 500 → do 500 small merges, then vacuum")
    print("  Repeat until fragment count reaches 1")
    print()
    print("It's slower but stays within memory limits.")

    # -----------------------------------------------------------------
    # 5. Simulating iterative consolidation
    # -----------------------------------------------------------------
    print("\n\n--- 5. Iterative consolidation (like vacuum_iterative.py) ---")

    # Create fresh array with many fragments
    uri2 = os.path.join(TUTORIAL_DIR, "iterative_example")
    tiledb.Array.create(uri2, schema)

    for i in range(30):
        with tiledb.open(uri2, "w") as arr:
            n = 20
            rows = np.random.randint(0, 9999, n, dtype=np.uint32)
            cols = np.random.randint(0, 999, n, dtype=np.uint32)
            vals = np.random.rand(n).astype(np.float32)
            arr[rows, cols] = {"val": vals}
        time.sleep(0.01)

    small_cfg = tiledb.Config()
    small_cfg["sm.consolidation.step_min_frags"] = 2
    small_cfg["sm.consolidation.step_max_frags"] = 3  # very conservative
    small_cfg["sm.consolidation.steps"] = 10

    pass_num = 0
    while True:
        pass_num += 1
        frag_count = len(tiledb.array_fragments(uri2))
        if frag_count <= 1:
            print(f"  Pass {pass_num}: Done! {frag_count} fragment(s)")
            break

        tiledb.consolidate(uri2, config=small_cfg)
        tiledb.vacuum(uri2)

        new_count = len(tiledb.array_fragments(uri2))
        print(f"  Pass {pass_num}: {frag_count} → {new_count} fragments")

        if new_count >= frag_count:
            print(f"  No further reduction. Stopping.")
            break

    # -----------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print("1. tiledb.consolidate(uri) — merge fragments into fewer, larger ones")
    print("2. Consolidation creates new fragments; old ones are only MARKED")
    print("3. Config controls batch size: step_min_frags, step_max_frags, steps")
    print("4. Too aggressive = OOM; too conservative = slow")
    print("5. Iterative approach: consolidate small batches → vacuum → repeat")
    print()
    print("NEXT: Lesson 7 — Vacuum (cleaning up)")

    shutil.rmtree(TUTORIAL_DIR)


if __name__ == "__main__":
    main()
