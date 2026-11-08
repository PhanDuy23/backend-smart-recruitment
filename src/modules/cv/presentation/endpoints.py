"""CV module endpoint path definitions.

Single source of truth for all route prefixes and paths.
Import from here in routers and tests to avoid hardcoded strings.
"""

# ── CV router ──────────────────────────────────────────────────────────────────
CV_PREFIX: str = '/cvs'
CV_UPLOAD: str = '/upload'
CV_FILTER: str = '/filter'
CV_NOTE: str = '/{id_}/note'

# ── Candidate router (profile PATCH) ───────────────────────────────────────────
CANDIDATE_PREFIX: str = '/candidates'
