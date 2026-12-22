import json
import sys
from pathlib import Path

from subtext_eval import score_fixture

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m subtext_eval fixtures/scoring.json")
    try:
        result = score_fixture(Path(sys.argv[1]).read_bytes())
    except (OSError, ValueError) as error:
        sys.exit(f"subtext-eval: {error}")
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
