# my_calc.py — standalone Python experiment for run-once
# Usage: prologify experiment run-once examples/my_calc.py examples/my_calc_input.json


class GaugeSum:
    """Compute the sum of gauge indices."""

    def compute(self, data):
        n1 = data["n1"]
        n2 = data["n2"]
        n3 = data["n3"]

        total = n1 + n2 + n3

        return {
            "n1": n1,
            "n2": n2,
            "n3": n3,
            "total": total,
            "verified": "PASS" if total == 6 else "FAIL",
        }

