"""Base común: wrapper falso y carpeta de configuración temporales."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from fixtures import make_wrapper  # noqa: E402
from sikarugir_manager import core  # noqa: E402

IDLE = core.WineState()
BUSY = core.WineState(own_pids=[123])


class WrapperCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.config = self.base / "config"
        self.wrapper = core.Wrapper(make_wrapper(self.base))

    def reg(self):
        return self.wrapper.user_reg.read_bytes().decode("latin-1")
