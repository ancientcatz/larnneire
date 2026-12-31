"""Use the production conversion path for a two-block synthetic GPU test."""
from pathlib import Path
import sys

from mobile_assets import check_blocks

Path(sys.argv[1]).write_bytes(check_blocks())
