# Services module for legal document processor

from .pdf_processor import PDFProcessor, PDFProcessorError

__all__ = ['PDFProcessor', 'PDFProcessorError']