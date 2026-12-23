"""Shared pytest setup for tests/ and side_analyses/tests/."""

import os

# joblib (used by scikit-learn) counts physical cores by calling `wmic`, which recent
# Windows builds no longer ship. It then prints a "found 0 physical cores < 1"
# traceback. Giving it the core count directly skips that probe.
os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 1))
