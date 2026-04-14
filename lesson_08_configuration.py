#!/usr/bin/env python3
"""
=============================================================================
Lesson 8: TileDB Configuration & Memory Tuning
=============================================================================

TileDB's behavior is controlled through tiledb.Config() — a key-value
dictionary that affects memory usage, threading, consolidation, and more.

Your pipeline ran into OOM errors because the default config tried to
consolidate all 48K fragments at once. Understanding config is essential
for tuning TileDB to work within resource limits.

KEY CONFIG AREAS:
    1. Consolidation settings — control fragment merging behavior
    2. Memory budgets       — limit total RAM usage
    3. Context settings     — threading and I/O parameters

Run this to explore the config system.
=============================================================================
"""
import os
import shutil
import tempfile
import numpy as np
import tiledb
import time

TUTORIAL_DIR = tempfile.mkdtemp(prefix="tiledb_lesson8_")


def main():
    print("=" * 60)
    print("LESSON 8: Configuration & Memory Tuning")
    print("=" * 60)

    # -----------------------------------------------------------------
    # 1. tiledb.Config() basics
    # -----------------------------------------------------------------
    print("\n--- 1. tiledb.Config() basics ---")

    cfg = tiledb.Config()

    print("A Config is like a dictionary of settings:")
    print()
    print("  cfg = tiledb.Config()")
    print('  cfg["sm.consolidation.buffer_size"] = 1000000000')
    print()
    print("You pass it to operations like:")
    print("  tiledb.consolidate(uri, config=cfg)")
    print()
    print("Or create a context with custom settings:")
    print("  ctx = tiledb.Ctx(config=cfg)")
    print("  with tiledb.open(uri, 'r', ctx=ctx) as arr: ...")

    # -----------------------------------------------------------------
    # 2. Consolidation config (the most relevant to your pipeline)
    # -----------------------------------------------------------------
    print("\n\n--- 2. Consolidation config parameters ---")
    print()

    params = {
        "sm.consolidation.step_min_frags": {
            "default": "variable",
            "pipeline_uses": "2",
            "meaning": "Minimum fragments to merge in one consolidation step.\n"
                       "                  If fewer fragments exist, no consolidation happens.",
        },
        "sm.consolidation.step_max_frags": {
            "default": "variable",
            "pipeline_uses": "3",
            "meaning": "Maximum fragments to merge per step.\n"
                       "                  LOWER = less memory per step (safer for big arrays).\n"
                       "                  HIGHER = fewer steps needed (faster overall).",
        },
        "sm.consolidation.steps": {
            "default": "variable",
            "pipeline_uses": "500",
            "meaning": "Number of merge steps per consolidate() call.\n"
                       "                  Each step merges step_max_frags fragments.",
        },
        "sm.consolidation.buffer_size": {
            "default": "50MB",
            "pipeline_uses": "2GB",
            "meaning": "Memory buffer for reading fragment data during merge.\n"
                       "                  Larger = faster but more memory.",
        },
    }

    for key, info in params.items():
        print(f"  {key}")
        print(f"    Default:  {info['default']}")
        print(f"    Pipeline: {info['pipeline_uses']}")
        print(f"    Meaning:  {info['meaning']}")
        print()

    # -----------------------------------------------------------------
    # 3. Memory budget config
    # -----------------------------------------------------------------
    print("\n--- 3. Memory budget config ---")
    print()
    print("  sm.mem.total_budget")
    print("    Controls the total memory TileDB is allowed to use.")
    print("    Default: ~10GB")
    print("    Pipeline: 10GB (in vacuum_iterative.py)")
    print()
    print("    This is a SOFT limit — TileDB tries to stay under it")
    print("    but may exceed it for certain operations.")
    print()
    print("    If you hit OOM, try reducing this or step_max_frags first.")

    # -----------------------------------------------------------------
    # 4. Practical demo: config affects consolidation behavior
    # -----------------------------------------------------------------
    print("\n\n--- 4. Demo: config affects behavior ---")

    uri = os.path.join(TUTORIAL_DIR, "config_demo")
    dom = tiledb.Domain(
        tiledb.Dim(name="r", domain=(0, 9999), tile=500, dtype=np.uint32),
        tiledb.Dim(name="c", domain=(0, 999), tile=500, dtype=np.uint32),
    )
    schema = tiledb.ArraySchema(
        domain=dom,
        attrs=[tiledb.Attr(name="v", dtype=np.float32)],
        sparse=True,
    )
    tiledb.Array.create(uri, schema)

    # Create 30 fragments
    for i in range(30):
        with tiledb.open(uri, "w") as arr:
            n = 50
            rows = np.random.randint(0, 9999, n, dtype=np.uint32)
            cols = np.random.randint(0, 999, n, dtype=np.uint32)
            vals = np.random.rand(n).astype(np.float32)
            arr[rows, cols] = {"v": vals}
        time.sleep(0.01)

    print(f"  Created 30 fragments.")

    # Aggressive config (merge many at once)
    uri_agg = os.path.join(TUTORIAL_DIR, "aggressive")
    shutil.copytree(uri, uri_agg)
    cfg_agg = tiledb.Config()
    cfg_agg["sm.consolidation.step_min_frags"] = 2
    cfg_agg["sm.consolidation.step_max_frags"] = 30  # all at once
    cfg_agg["sm.consolidation.steps"] = 1

    tiledb.consolidate(uri_agg, config=cfg_agg)
    tiledb.vacuum(uri_agg)
    print(f"\n  Aggressive (max_frags=30, steps=1):")
    print(f"    Fragments after: {len(tiledb.array_fragments(uri_agg))}")
    print(f"    Fast, but uses a LOT of memory for big arrays.")

    # Conservative config (merge few at a time)
    uri_con = os.path.join(TUTORIAL_DIR, "conservative")
    shutil.copytree(uri, uri_con)
    cfg_con = tiledb.Config()
    cfg_con["sm.consolidation.step_min_frags"] = 2
    cfg_con["sm.consolidation.step_max_frags"] = 3  # very few
    cfg_con["sm.consolidation.steps"] = 5

    tiledb.consolidate(uri_con, config=cfg_con)
    tiledb.vacuum(uri_con)
    after = len(tiledb.array_fragments(uri_con))
    print(f"\n  Conservative (max_frags=3, steps=5):")
    print(f"    Fragments after: {after}")
    print(f"    Low memory, but needs many passes to reach 1 fragment.")

    # -----------------------------------------------------------------
    # 5. Context errors and your pipeline
    # -----------------------------------------------------------------
    print("\n\n--- 5. tiledb.Ctx and context errors ---")
    print()
    print("Every TileDB operation needs a Context (tiledb.Ctx).")
    print("If you don't create one explicitly, TileDB makes a default one.")
    print()
    print("A context allocates system resources (threads, file handles).")
    print("When too many concurrent processes each create a context,")
    print("the OS can run out of resources:")
    print()
    print('  tiledb.TileDBError: Failed to create context')
    print()
    print("This is exactly what happened with your 100+ concurrent")
    print("POPULATE_MATRICES tasks. The fix was maxForks = 30 to limit")
    print("how many tasks run at the same time.")

    # -----------------------------------------------------------------
    # 6. Common config recipes
    # -----------------------------------------------------------------
    print("\n\n--- 6. Common config recipes ---")
    print()
    print("RECIPE 1: Safe consolidation for large arrays (your use case)")
    print("  cfg = tiledb.Config()")
    print('  cfg["sm.consolidation.step_min_frags"] = 2')
    print('  cfg["sm.consolidation.step_max_frags"] = 3')
    print('  cfg["sm.consolidation.steps"] = 500')
    print('  cfg["sm.consolidation.buffer_size"] = 2000000000  # 2GB')
    print('  cfg["sm.mem.total_budget"] = 10000000000           # 10GB')
    print()
    print("RECIPE 2: Fast consolidation (small arrays, lots of memory)")
    print("  cfg = tiledb.Config()")
    print('  cfg["sm.consolidation.step_max_frags"] = 1000')
    print('  cfg["sm.consolidation.steps"] = 1')
    print()
    print("RECIPE 3: Limit thread count (shared environments)")
    print("  cfg = tiledb.Config()")
    print('  cfg["sm.num_reader_threads"] = 4')
    print('  cfg["sm.num_writer_threads"] = 4')

    # -----------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print("1. tiledb.Config() — key-value settings for all TileDB operations")
    print("2. step_max_frags — most important knob for memory vs speed")
    print("3. buffer_size, total_budget — hard memory controls")
    print("4. tiledb.Ctx — allocates system resources; too many = errors")
    print("5. Conservative config + iterative passes = safe for big data")
    print()
    print("NEXT: Lesson 9 — Your pipeline walkthrough (putting it all together)")

    shutil.rmtree(TUTORIAL_DIR)


if __name__ == "__main__":
    main()
