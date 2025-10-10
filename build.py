import hashlib
import json
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

SRC_DIR = Path("src")
DIST_DIR = Path("dist")
VERSION_FILE = Path("VERSION")


def sha256sum(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def compile_to_mpy(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["mpy-cross", str(src), "-o", str(dst)], check=True)


def build():
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(exist_ok=True)

    version = VERSION_FILE.read_text().strip() if VERSION_FILE.exists() else datetime.now(UTC).strftime("%Y.%m.%d-%H%M")

    manifest = {"version": version, "files": {}}

    for py_file in SRC_DIR.rglob("*.py"):
        rel_path = py_file.relative_to(SRC_DIR)
        flat_name = str(rel_path).replace("/", "_")

        if rel_path.name in ["boot.py", "main.py"]:
            dest_path = DIST_DIR / rel_path.name
            shutil.copy(py_file, dest_path)
            manifest_file_name = dest_path.name
            manifest_file_path = str(rel_path)
            sha = sha256sum(dest_path)
            size = dest_path.stat().st_size
        else:
            dest_path = DIST_DIR / Path(flat_name).with_suffix(".mpy")
            compile_to_mpy(py_file, dest_path)
            manifest_file_name = dest_path.name
            manifest_file_path = str(rel_path.with_suffix(".mpy"))
            sha = sha256sum(dest_path)
            size = dest_path.stat().st_size

        manifest["files"][manifest_file_name] = {
            "path": manifest_file_path,
            "sha256": sha,
            "size": size,
        }

    manifest_path = DIST_DIR / "manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    libs_txt_path = Path("libs.txt")
    if libs_txt_path.exists():
        shutil.copy(libs_txt_path, DIST_DIR)
        print("libs.txt copied to dist/")

    print(f"Build {version} complete. Files are in dist/")


if __name__ == "__main__":
    build()
