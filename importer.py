"""Extract text from uploaded PDF documents.

Only PDFs with real selectable text are supported. Scanned image-only PDFs
are detected and reported to the user; OCR is out of scope.
"""

import logging
from typing import BinaryIO

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)

MAX_PDF_BYTES = 10 * 1024 * 1024


class PDFImportError(Exception):
    """Raised when a PDF cannot be read or contains no usable text."""


def extract_text_from_pdf(file: BinaryIO) -> str:
    """Return the combined text of all pages in the given PDF file.

    Raises PDFImportError for invalid, encrypted, oversized or empty PDFs
    and for scanned PDFs where no selectable text could be found.
    """
    data = file.read()
    if not data:
        raise PDFImportError("The uploaded file is empty.")
    if len(data) > MAX_PDF_BYTES:
        size_mb = MAX_PDF_BYTES // (1024 * 1024)
        raise PDFImportError(f"The PDF is larger than {size_mb} MB. Please upload a smaller file.")

    try:
        document = fitz.open(stream=data, filetype="pdf")
    except Exception as error:
        logger.warning("Failed to open PDF: %s", error)
        raise PDFImportError("The file could not be opened as a PDF.") from error

    try:
        if document.needs_pass:
            raise PDFImportError("The PDF is password protected and cannot be read.")

        if document.page_count == 0:
            raise PDFImportError("The PDF contains no pages.")

        page_texts = []
        for page in document:
            page_text = page.get_text().strip()
            if page_text:
                page_texts.append(page_text)
    finally:
        document.close()

    if not page_texts:
        raise PDFImportError(
            "No selectable text was found. This PDF may be a scanned image. "
            "OCR is not supported in this version."
        )

    return "\n\n".join(page_texts)
