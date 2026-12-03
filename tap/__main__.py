# SPDX-License-Identifier: Unlicense
"""Run the casks' update: python -m tap."""

import sys

from tap.update import main

sys.exit(main())
