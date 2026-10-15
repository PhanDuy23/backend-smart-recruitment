from enum import StrEnum


class EmbeddingType(StrEnum):
    """Loai noi dung duoc embedding tu CV."""

    PROFILE = 'profile'
    SUMMARY = 'summary'
    SKILLS = 'skills'
    EXPERIENCE = 'experience'
    EDUCATION = 'education'
    PROJECT = 'project'
    CERTIFICATE = 'certificate'
