"""ArcticFox - A LangGraph-based AI Agent."""
import warnings
import sys

# Suppress Pydantic v1 deprecation warning on Python 3.14+
if sys.version_info >= (3, 14):
    warnings.filterwarnings("ignore", message="Core Pydantic V1 functionality.*")

__version__ = "0.1.0"
