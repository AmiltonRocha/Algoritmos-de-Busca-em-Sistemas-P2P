import os
import sys

# Permite importar app.py, cli.py e o pacote p2p a partir da raiz do projeto.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
