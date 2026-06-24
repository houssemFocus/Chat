"""
One-time migration script to move existing flat data layout 
into the multi-source directory structure.

Moves:
  data/input/*           -> data/sources/default/input/
  data/lightrag_store/*  -> data/sources/default/lightrag_store/

Run from project root:
  python migrate_to_sources.py
"""
import shutil
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
OLD_INPUT = DATA_DIR / "input"
OLD_LIGHTRAG = DATA_DIR / "lightrag_store"

NEW_INPUT = DATA_DIR / "sources" / "default" / "input"
NEW_LIGHTRAG = DATA_DIR / "sources" / "default" / "lightrag_store"


def migrate():
    NEW_INPUT.mkdir(parents=True, exist_ok=True)
    NEW_LIGHTRAG.mkdir(parents=True, exist_ok=True)

    moved_files = 0
    moved_lightrag = 0

    # --- Migrate input files ---
    if OLD_INPUT.exists() and any(OLD_INPUT.iterdir()):
        for item in OLD_INPUT.iterdir():
            dest = NEW_INPUT / item.name
            if not dest.exists():
                shutil.move(str(item), str(dest))
                moved_files += 1
                print(f"  [FILE] {item.name} -> sources/default/input/")
            else:
                print(f"  [SKIP] {item.name} (already exists in destination)")

    # --- Migrate lightrag_store ---
    if OLD_LIGHTRAG.exists() and any(OLD_LIGHTRAG.iterdir()):
        for item in OLD_LIGHTRAG.iterdir():
            dest = NEW_LIGHTRAG / item.name
            if not dest.exists():
                shutil.move(str(item), str(dest))
                moved_lightrag += 1
                print(f"  [STORE] {item.name} -> sources/default/lightrag_store/")
            else:
                print(f"  [SKIP] {item.name} (already exists in destination)")

    print(f"\n✅ Migration complete: {moved_files} files, {moved_lightrag} lightrag items moved.")

    if moved_files == 0 and moved_lightrag == 0:
        print("Nothing to migrate – data is either already migrated or empty.")


if __name__ == "__main__":
    print("=== Multi-Source Data Migration ===\n")
    migrate()
