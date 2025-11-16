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
    # Add more as needed
}
