"""CLI entry point for prologify."""

import sys
import os

# Add package root so internal imports work
_pkg_dir = os.path.dirname(os.path.abspath(__file__))
if _pkg_dir not in sys.path:
    sys.path.insert(0, os.path.dirname(_pkg_dir))


def main():
    """Entry point for the prologify console script."""
    # Import here so the path is set
    from prologify.prologify import main as _main
    _main()


if __name__ == "__main__":
    main()

