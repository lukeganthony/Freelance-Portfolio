"""Run real commands in a temporary copy and draw their output as images (needs Pillow).

These are rendered from captured output, not photos of a terminal window.
"""
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent


def run(folder, *args):
    result = subprocess.run([sys.executable, *args], cwd=folder, capture_output=True, text=True)
    output = (result.stdout + result.stderr).replace(str(folder), ".")
    return f"$ python {' '.join(args)}\n{output}(exit code {result.returncode})\n"


def draw(name, text):
    try:
        font = ImageFont.truetype("DejaVuSansMono.ttf", 17)
    except OSError:
        font = ImageFont.load_default(17)
    lines = [part for line in text.splitlines() for part in (textwrap.wrap(line, 108, subsequent_indent="    ") or [""])]
    width = int(max(font.getlength(line) for line in lines)) + 48
    image = Image.new("RGB", (width, 24 * len(lines) + 48), "#17202E")
    pen = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        colour = "#8FD3FF" if line.startswith("$") else "#FF9C9C" if "FAIL" in line else "#E6EBF2"
        pen.text((24, 24 + 24 * i), line, font=font, fill=colour)
    image.save(ROOT / "screenshots" / name)


def tree(folder):
    lines = [f"{folder.name}/"]
    for path in sorted(folder.rglob("*"), key=lambda p: p.relative_to(folder).parts):
        depth = len(path.relative_to(folder).parts)
        lines.append("    " * depth + path.name + ("/" if path.is_dir() else ""))
    return "\n".join(lines) + "\n"


def main():
    (ROOT / "screenshots").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        shutil.copy(ROOT / "organise_files.py", work)
        shutil.copytree(ROOT / "sample_files", work / "sample_files")
        draw("1_dry_run.png", run(work, "organise_files.py", "sample_files", "organised", "--dry-run"))
        draw("2_real_run.png", run(work, "organise_files.py", "sample_files", "organised"))
        draw("3_before_and_after.png", "BEFORE (still there after the run)\n" + tree(work / "sample_files")
             + "\nAFTER (new copies)\n" + tree(work / "organised"))
        (work / "blocked").mkdir()
        (work / "blocked/Images").write_text("A file sitting where a folder needs to go")
        draw("4_error_handling.png", "An ordinary file called 'Images' blocks the Images folder:\n\n"
             + run(work, "organise_files.py", "sample_files", "blocked") + "\n"
             + run(work, "organise_files.py", "no_such_folder", "organised"))
    shutil.rmtree(ROOT / "tests/__pycache__", ignore_errors=True)
    tests = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                           cwd=ROOT, capture_output=True, text=True)
    output = "$ python -m unittest discover -s tests -v\n" + tests.stderr
    (ROOT / "tests/test_results.txt").write_text(
        f"Python {sys.version.split()[0]} on {sys.platform}\n\n{output}", encoding="utf-8")
    short = "\n".join(line.split(" (test_")[0] + (" ... " + line.rsplit(" ... ", 1)[1] if " ... " in line else "")
                      for line in output.splitlines())
    draw("5_tests.png", short)
    print("Screenshots and tests/test_results.txt written. Test exit code:", tests.returncode)


if __name__ == "__main__":
    main()
