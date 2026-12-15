"""Export the reviewed, period-bound retrieval corpus for inspection."""
from pathlib import Path
import json
from tax.policies import REGISTRY
from tax.rules import chunks

if __name__ == "__main__":
    output = Path("tax_rules") / "reviewed.jsonl"
    output.write_text("".join(json.dumps(row, sort_keys=True) + "\n"
                              for policy in REGISTRY.values() for row in chunks(policy)), encoding="utf8")
