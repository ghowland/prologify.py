"""
example_anomaly — Verify SM anomaly cancellation per generation.
"""

from vdr import VDR


class AnomalyCancellation:

    def run(self, ctx):
        q_e = ctx["charge_electron"]
        q_u = ctx["charge_up"]
        q_d = ctx["charge_down"]
        n_c = ctx["color_multiplicity"]

        up_contrib = n_c * q_u
        down_contrib = n_c * q_d
        total = q_e + up_contrib + down_contrib

        return {
            "lepton_contribution": q_e,
            "up_quark_contribution": up_contrib,
            "down_quark_contribution": down_contrib,
            "total": {
                "value": total,
                "notes": "Must be exactly zero for anomaly cancellation.",
            },
            "cancellation_verified": {
                "value": VDR(1) if total == VDR(0) else VDR(0),
                "notes": "1 if total is exactly zero, 0 otherwise.",
            },
        }

    def report(self, results):
        lines = []
        lines.append("  Anomaly Cancellation Check")
        lines.append("  Qe       = %s" % results["lepton_contribution"].bracket())
        lines.append("  3*Qu     = %s" % results["up_quark_contribution"].bracket())
        lines.append("  3*Qd     = %s" % results["down_quark_contribution"].bracket())
        lines.append("  Total    = %s" % results["total"].bracket())
        v = results["cancellation_verified"]
        lines.append("  Verified = %s" % ("PASS" if v == VDR(1) else "FAIL"))
        return lines
    