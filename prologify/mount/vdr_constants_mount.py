# mount/vdr_constants_mount.py
# ClassMount exposing Q335 transcendental constants as VDR values.

from prologify.mount.class_mount import ClassMount
from prologify.core.types import PathNotFound

class VdrConstantMount(ClassMount):
    """Data mount exposing Q335 transcendental constants.
    Each constant is a VDR object accessed by name."""

    def __init__(self):
        self._constants = None
        self._names = None
        ClassMount.__init__(self, "vdr_constants", self._get, None, self._list)

    def _ensure_loaded(self):
        if self._constants is not None:
            return True
        try:
            from vdr.math.transcendental import (
                PI, PI_SQ, PI_CU, PI_QU,
                E, LN2, LN2_SQ, LN2_QU, LN3, LN5, LN10,
                SQRT2, SQRT3, SQRT5, SQRT7,
                ZETA2, ZETA3, ZETA5,
                CATALAN, PHI,
                E_PI,
            )
            self._constants = {
                "pi": PI,
                "pi_sq": PI_SQ,
                "pi_cu": PI_CU,
                "pi_qu": PI_QU,
                "e": E,
                "e_pi": E_PI,
                "ln2": LN2,
                "ln2_sq": LN2_SQ,
                "ln2_qu": LN2_QU,
                "ln3": LN3,
                "ln5": LN5,
                "ln10": LN10,
                "sqrt2": SQRT2,
                "sqrt3": SQRT3,
                "sqrt5": SQRT5,
                "sqrt7": SQRT7,
                "zeta2": ZETA2,
                "zeta3": ZETA3,
                "zeta5": ZETA5,
                "catalan": CATALAN,
                "phi": PHI,
            }
            self._names = sorted(self._constants.keys())
            return True
        except ImportError:
            self._constants = {}
            self._names = []
            return False

    def _get(self, segments):
        self._ensure_loaded()
        if len(segments) == 0:
            return PathNotFound("vdr_constants", 0, "vdr_constants", "")
        if len(segments) == 1:
            name = segments[0]
            if name in self._constants:
                return self._constants[name]
            return PathNotFound(
                "vdr_constants." + name, 0, "vdr_constants", name
            )
        return PathNotFound(
            "vdr_constants." + ".".join(segments), 1, "vdr_constants." + segments[0], segments[1]
        )

    def _list(self, segments):
        self._ensure_loaded()
        if len(segments) == 0:
            return self._names
        return []
    