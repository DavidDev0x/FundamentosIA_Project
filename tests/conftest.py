import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Garante que a raiz do projeto seja a primeira prioridade no sys.path
while str(ROOT) in sys.path:
    sys.path.remove(str(ROOT))

sys.path.insert(0, str(ROOT))
