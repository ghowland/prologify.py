#!/bin/bash
set -e

#pip install --break-system-packages "hatchling<1.22" build
rm -rf dist/
python -m build
hatch publish --user __token__ --no-prompt --auth $PYKEY

