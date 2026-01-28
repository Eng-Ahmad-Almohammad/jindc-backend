"""Constants used in the application."""

FRIENDLY_FILE_TYPE_MIME_MAP = {
    "JPEG": "image/jpeg",
    "JPG": "image/jpeg",
    "PNG": "image/png",
    "PDF": "application/pdf",
    # WARNING: SVG files can contain JavaScript and pose XSS security risks
    # Consider sanitizing SVG uploads or serving them with strict CSP headers
    "SVG": "image/svg+xml",
    # Document formats
    "CSV": "text/csv",
    "XLSX": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "XLS": "application/vnd.ms-excel",
    "DOC": "application/msword",
    "DOCX": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "PPT": "application/vnd.ms-powerpoint",
    "PPTX": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    # Add more as needed
}
