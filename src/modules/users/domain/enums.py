from enum import StrEnum


class Gender(StrEnum):
    MALE = 'male'
    FEMALE = 'female'


class Role(StrEnum):
    ADMIN = 'admin'
    HR_MANAGER = 'hr_manager'
    HR = 'hr'
    HIRING_MANAGER = 'hiring_manager'
    TECHNICAL_INTERVIEWER = 'technical_interviewer'
