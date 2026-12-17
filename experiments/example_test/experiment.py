from vdr import VDR

class ExampleTest:
    def run(self, ctx):
        a = ctx["mass_a"]
        b = ctx["mass_b"]
        delta = b - a
        ratio = b / a
        return {
            "delta": delta,
            "ratio": {
                "value": ratio,
                "notes": "b/a mass ratio",
            },
        }

    def report(self, results):
        lines = []
        lines.append("  delta = %s" % results["delta"].bracket())
        lines.append("  ratio = %s" % results["ratio"].bracket())
        return lines
