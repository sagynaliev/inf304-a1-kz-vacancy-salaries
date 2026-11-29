"""Execute every notebook cell and save outputs only after successful completion."""
import argparse
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel", default="python3")
    args = parser.parse_args()
    path = ROOT / "submission/analysis.ipynb"
    notebook = nbformat.read(path, as_version=4)
    print(f"Starting notebook with kernel {args.kernel}", flush=True)
    def progress(cell, cell_index, **kwargs):
        if cell.cell_type == "code":
            print(f"Executing cell {cell_index + 1}/{len(notebook.cells)}", flush=True)
    NotebookClient(notebook, timeout=900, startup_timeout=60, kernel_name=args.kernel,
                   resources={"metadata": {"path": str(ROOT)}}, allow_errors=False,
                   on_cell_start=progress).execute()
    notebook.metadata.kernelspec = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nbformat.write(notebook, path)
    count = sum(cell.cell_type == "code" for cell in notebook.cells)
    print(f"Executed all {count} code cells without errors and saved analysis.ipynb")


if __name__ == "__main__":
    main()
