from enum import IntEnum, StrEnum


class SkillType(IntEnum):
    TECHNICAL = 1
    SOFT = 2


class EmploymentType(StrEnum):
    FULL_TIME = 'full_time'
    PART_TIME = 'part_time'
    CONTRACT = 'contract'
    INTERNSHIP = 'internship'
    FREELANCE = 'freelance'


class Proficiency(StrEnum):
    BEGINNER = 'beginner'
    ELEMENTARY = 'elementary'
    INTERMEDIATE = 'intermediate'
    ADVANCED = 'advanced'
    FLUENT = 'fluent'
    NATIVE = 'native'


class Gender(StrEnum):
    MALE = 'male'
    FEMALE = 'female'
    OTHER = 'other'


class CvStatus(StrEnum):
    DRAFT = 'draft'
    ACTIVE = 'active'
    ARCHIVED = 'archived'
    CV_PASSED = 'cv_passed'
    CV_FAILED = 'cv_failed'
    INTERVIEW_PASSED = 'interview_passed'
    INTERVIEW_FAILED = 'interview_failed'


class CvProcessingStatus(StrEnum):
    PENDING = 'pending'
    PROCESSING = 'processing'
    COMPLETED = 'completed'
    FAILED = 'failed'
    REVIEW_REQUIRED = 'review_required'


class CvFileType(StrEnum):
    PNG = 'png'
    JPG = 'jpg'
    JPEG = 'jpeg'
    WEBP = 'webp'
    PDF = 'pdf'
    DOCX = 'docx'
    DOC = 'doc'
    TXT = 'txt'
    OTHER = 'other'
