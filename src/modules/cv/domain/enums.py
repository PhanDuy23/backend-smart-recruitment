from enum import StrEnum


class SkillType(StrEnum):
    FRONTEND = 'frontend'
    BACKEND = 'backend'
    DATABASE = 'database'
    DEVOPS = 'devops'
    DATA = 'data'
    MOBILE = 'mobile'
    TESTING = 'testing'
    SOFT = 'soft'
    OTHER = 'other'


class EmploymentType(StrEnum):
    # Giá trị khớp nhãn DB (SQLAlchemy Enum lưu member NAME) và Literal
    # 'FULL_TIME'... của module job_description.
    FULL_TIME = 'FULL_TIME'
    PART_TIME = 'PART_TIME'
    CONTRACT = 'CONTRACT'
    INTERNSHIP = 'INTERNSHIP'
    FREELANCE = 'FREELANCE'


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
    DRAFT = 'DRAFT'
    ACTIVE = 'ACTIVE'
    ARCHIVED = 'ARCHIVED'
    CV_PASSED = 'CV_PASSED'
    CV_FAILED = 'CV_FAILED'
    INTERVIEW_PASSED = 'INTERVIEW_PASSED'
    INTERVIEW_FAILED = 'INTERVIEW_FAILED'
    HIRED = 'HIRED'


class CvProcessingStatus(StrEnum):
    PENDING = 'pending'
    PROCESSING = 'processing'
    COMPLETED = 'completed'
    FAILED = 'failed'
    REVIEW_REQUIRED = 'review_required'
    EMBEDDING_FAILED = 'embedding_failed'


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
