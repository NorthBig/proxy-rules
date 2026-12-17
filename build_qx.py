"""Generate native Quantumult X lists from the public classical YAML files."""
from pathlib import Path
import re

TYPES = {"DOMAIN": "HOST", "DOMAIN-SUFFIX": "HOST-SUFFIX",
         "DOMAIN-KEYWORD": "HOST-KEYWORD", "IP-CIDR": "IP-CIDR"}
OUT = Path("QuantumultX")
OUT.mkdir(exist_ok=True)
for name in ("Subscription", "Autodesk", "OpenAI", "Anthropic", "Grok"):
    rules = []
    for line in Path(name + ".yaml").read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line == "payload:":
            continue
        match = re.fullmatch(r"-\s+([A-Z-]+),([^,\s]+)(?:,no-resolve)?", line)
        if not match:
            raise ValueError(f"Unsupported rule in {name}: {line}")
        kind, target = match.groups()
        # The importing configuration sets force-policy for each list.
        rules.append(f"{TYPES[kind]},{target},{name}")
    if not rules:
        raise ValueError(f"Empty rule list: {name}")
    (OUT / (name + ".list")).write_text("\n".join(rules) + "\n")
    print(name, len(rules))
