#!/usr/bin/env python
# tests/run_all.py
# Run all test suites in order.

import sys
import os

# Add project root to path
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, root)

print("=" * 60)
print("PROLOGIFY.PY — FULL TEST SUITE")
print("=" * 60)

print("\n--- Turn 1: Types, Mounts, Path Resolution, Program Loader ---")
from prologify.tests.test_turn1 import run_all as run_turn1
run_turn1()

print("\n--- Turn 2: Analysis, Column Map, Goal Classification, Ordering ---")
from prologify.tests.test_turn2 import run_all as run_turn2
run_turn2()

print("\n--- Turn 3: Evaluation Engine ---")
from prologify.tests.test_turn3 import run_all as run_turn3
run_turn3()

print("\n--- Turn 4: Saturation, Query API, Flow Pipeline, Helpers ---")
from prologify.tests.test_turn4 import run_all as run_turn4
run_turn4()

print("\n--- Turn 5: Data Mounts, PCTRM Queries, SM Queries ---")
from prologify.tests.test_turn5 import run_all as run_turn5
run_turn5()

print("\n--- Turn 6: CLI, Display, Shell, Integration ---")
from prologify.tests.test_turn6 import run_all as run_turn6
run_turn6()

print("\n--- PLF Tokenizer ---")
from prologify.tests.test_plf_tokenizer import run_all as run_plf_tok
run_plf_tok()

print("\n--- PLF Parser ---")
from prologify.tests.test_plf_parser import run_all as run_plf_parse
run_plf_parse()

print("\n--- PLF Integration ---")
from prologify.tests.test_plf_integration import run_all as run_plf_int
run_plf_int()

print("\n--- Experiment System ---")
from prologify.tests.test_experiments import run_all as run_experiments
run_experiments()

print("\n--- Web Server ---")
from prologify.tests.test_server import run_all as run_server_tests
run_server_tests()

print("\n" + "=" * 60)
print("ALL TEST SUITES COMPLETE")
print("=" * 60)
