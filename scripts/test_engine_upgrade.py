import os
import sys
import json
import math

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import ezdxf
from ezdxf import colors

print("ezdxf version:", ezdxf.__version__)

