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


class JdEmbeddingType(StrEnum):
    """Loai noi dung duoc embedding tu job description."""

    FULL = 'full'
    ROLE = 'role'
    DESCRIPTION = 'description'
    REQUIREMENTS = 'requirements'
    SKILLS = 'skills'
    BENEFITS = 'benefits'
