"""Domain constants for the CV module.

Business rules and fixed values that belong to the domain:
- File upload constraints
- Allowed file types
"""

# ── File upload constraints ────────────────────────────────────────────────────

# Maximum allowed CV file size (business rule: 10 MB)
MAX_CV_FILE_SIZE_MB: int = 10
MAX_CV_FILE_SIZE_BYTES: int = MAX_CV_FILE_SIZE_MB * 1024 * 1024

# Allowed file extensions for CV uploads
ALLOWED_EMAIL_CV_EXTENSIONS: frozenset[str] = frozenset({'.pdf', '.docx'})
ALLOWED_CV_EXTENSIONS: frozenset[str] = ALLOWED_EMAIL_CV_EXTENSIONS | frozenset(
    {'.png', '.jpg', '.jpeg', '.webp'}
)

# Allowed MIME types (mirrors ALLOWED_CV_EXTENSIONS for HTTP content-type checks)
ALLOWED_CV_MIME_TYPES: frozenset[str] = frozenset(
    {
        'application/pdf',
        'image/png',
        'image/jpeg',
        'image/webp',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    }
)

# S3 object key prefix for manual uploads (Gmail sync uses S3__PREFIX, default cv/email).
MANUAL_CV_S3_PREFIX: str = 'cv/manual'
