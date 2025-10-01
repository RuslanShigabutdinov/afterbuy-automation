import os
from pathlib import Path
import shutil

def split_images_into_dirs(base_dir="./img", batch_size=1000):
    base_path = Path(base_dir)
    if not base_path.exists() or not base_path.is_dir():
        raise NotADirectoryError(f"{base_dir} does not exist or is not a directory")

    # Get all image files
    files = [f for f in base_path.iterdir() if f.is_file()]

    # Sort by creation time (oldest first)
    files.sort(key=lambda f: f.stat().st_ctime)

    # Move files in batches
    for idx, file in enumerate(files, start=1):
        batch_num = (idx - 1) // batch_size + 1
        batch_dir = base_path / str(batch_num)
        batch_dir.mkdir(parents=True, exist_ok=True)

        new_path = batch_dir / file.name
        print(f"Moving {file} → {new_path}")
        shutil.move(str(file), str(new_path))

    print(f"✅ Done. Moved {len(files)} files into {((len(files)-1)//batch_size)+1} directories.")

if __name__ == "__main__":
    split_images_into_dirs("./img", batch_size=1000)
