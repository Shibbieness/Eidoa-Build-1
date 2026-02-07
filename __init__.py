"""
CodexOmega — Eidoa Module
A dedicated Eidoa entity system with Runic Engine, ADHD Cognition, and ZipToPDF.
Can run standalone or integrate with main CodexOmega build.
"""
from .eidoa_core import EidoaCore
from .runic_engine import RunicEngine
from .adhd_cognition import ADHDCognitionEngine
from .zip_to_pdf import convert_zip_to_pdf
from .eidoa_main import EidoaSystem, create_eidoa_app

__version__ = "1.0.0"
__all__ = ["EidoaCore", "RunicEngine", "ADHDCognitionEngine",
           "convert_zip_to_pdf", "EidoaSystem", "create_eidoa_app"]
