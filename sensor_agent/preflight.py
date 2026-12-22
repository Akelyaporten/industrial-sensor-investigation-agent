"""Print version and input checks without calling Gemini or revealing any findings."""

import json

from .agent import MODEL, ROOT
from .full import prepare_full


if __name__ == "__main__":
    _, directory, metadata = prepare_full(ROOT, MODEL)
    print(json.dumps(metadata, indent=2))
    print("Full batch ready. Output directory:", directory.relative_to(ROOT))
