"""Render explicit environment placeholders in the checked-in Kubernetes templates."""
import os
import re
import sys

print(re.sub(r"\$\{([A-Z_][A-Z_0-9]*)\}", lambda match: os.environ[match[1]], sys.stdin.read()), end="")
