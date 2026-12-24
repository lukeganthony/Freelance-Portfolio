"""Recreate the fictional sample folder. Existing files are left alone."""
import base64
from pathlib import Path

PIXEL = base64.b64decode(  # a real 1x1 PNG image
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhWpBAAAAAElFTkSuQmCC")
FILES = {
    "meeting notes.txt": "Fictional notes: order more teapots for the Example Cafe.\n",
    "budget.csv": "item,amount\nFictional flyers,45.00\n",
    "logo.PNG": PIXEL,
    "script.py": "print('Hello from a sample file')\n",
    "settings.json": '{"shop": "Example Cafe (fictional)"}\n',
    "README": "A file with no extension.\n",
    "mystery.xyz": "An unrecognised file type.\n",
    "song.mp3": "Placeholder text, not real audio.\n",
    "backup.zip": "Placeholder text, not a real archive.\n",
    "january/report.txt": "Fictional January report.\n",
    "february/report.txt": "Fictional February report - different contents.\n",
    "january/photo.png": PIXEL,
    "february/photo.png": PIXEL,
}


def create(folder):
    for name, content in FILES.items():
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


if __name__ == "__main__":
    create(Path(__file__).resolve().parent / "sample_files")
    print("Sample files are ready in sample_files/")
