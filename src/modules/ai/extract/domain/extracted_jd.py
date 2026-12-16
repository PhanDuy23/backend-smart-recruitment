"""ExtractedJdData — output contract của JD auto-fill extraction (LLM).

Xem docs/jd-v2/auto-fill-extraction.md.
Backend map ExtractedJdData → JdResponse; không extract scoring_weights
và các trường HR bổ sung sau (benefits, contact_info).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

JdLevel = Literal['Intern', 'Fresher', 'Junior', 'Middle', 'Senior', 'Lead']
SkillProficiency = Literal['basic', 'working', 'strong']

# Vocabulary dùng chung JD ↔ CV (khớp prompt CV) để matching kỹ thuật.
TechnicalFocus = Literal[
    'API Design',
    'Database Optimization',
    'High Concurrency',
    'Microservices',
    'Distributed Systems',
    'Message Queue',
    'Event Driven Architecture',
    'Real Time Processing',
    'Data Pipeline',
    'ETL Pipeline',
    'Data Engineering',
    'Data Analysis',
    'Data Visualization',
    'ML Modeling',
    'Computer Vision',
    'Natural Language Processing',
    'Cloud Infrastructure',
    'DevOps',
    'CI/CD',
    'Infrastructure as Code',
    'Security',
    'Frontend',
    'Frontend Performance',
    'Mobile',
    'AR/VR',
    'Game Development',
    'Embedded Systems',
    'Blockchain',
    'Websocket',
    'System Design',
    'Testing',
    'Background Jobs',
]

# Cùng scale proficiency ngôn ngữ với CV (gemini_schema.LanguageSchema).
LanguageMinLevel = Literal[
    'beginner', 'elementary', 'intermediate', 'advanced', 'fluent', 'native'
]
EmploymentType = Literal[
    'FULL_TIME', 'PART_TIME', 'INTERNSHIP', 'CONTRACT', 'FREELANCE'
]
WorkMode = Literal['ONSITE', 'HYBRID', 'REMOTE']
RequiredDegree = Literal['none', 'college', 'bachelor', 'master', 'phd']
LanguageRequirementType = Literal[
    'required', 'preferred_communication', 'preferred_reading', 'none'
]


class ExtractedWorkplace(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    employment_type: EmploymentType | None = None
    work_mode: WorkMode | None = None
    work_location: str | None = Field(default=None, max_length=2000)


class ExtractedExperienceRange(BaseModel):
    min_experience_months: int | None = Field(default=None, ge=0)
    max_experience_months: int | None = Field(default=None, ge=0)


class ExtractedMustHaveSkill(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    canonical: str | None = Field(default=None, max_length=100)
    min_proficiency: SkillProficiency | None = None


class ExtractedSkillOrGroup(BaseModel):
    """Nhóm kỹ năng thay thế (OR): đạt khi khớp min_match nhánh."""

    model_config = ConfigDict(str_strip_whitespace=True)

    group_name: str = Field(min_length=1, max_length=100)
    min_match: int = Field(default=1, ge=1, le=10)
    options: list[list[str]] = Field(min_length=1, max_length=20)


class ExtractedNiceToHaveSkill(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    canonical: str | None = Field(default=None, max_length=100)


class ExtractedSkills(BaseModel):
    must_have_skills: list[ExtractedMustHaveSkill] = Field(
        default_factory=list, max_length=100
    )
    nice_to_have_skills: list[ExtractedNiceToHaveSkill] = Field(
        default_factory=list, max_length=100
    )
    skill_or_groups: list[ExtractedSkillOrGroup] = Field(
        default_factory=list, max_length=20
    )


class ExtractedEducation(BaseModel):
    required_degree: RequiredDegree = 'none'
    preferred_majors: list[str] = Field(default_factory=list, max_length=20)
    is_strict: bool = False


class ExtractedLanguage(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    language: str = Field(min_length=1, max_length=100)
    requirement_type: LanguageRequirementType = 'none'
    min_level: LanguageMinLevel | None = None


class ExtractedCertifications(BaseModel):
    required: list[str] = Field(default_factory=list, max_length=20)
    preferred: list[str] = Field(default_factory=list, max_length=20)


class ExtractedJdData(BaseModel):
    """Kết quả trích xuất JD từ description thô."""

    model_config = ConfigDict(str_strip_whitespace=True)

    role: str = Field(min_length=1, max_length=255)
    level: JdLevel | None = None
    workplace: ExtractedWorkplace = Field(default_factory=ExtractedWorkplace)
    experience_range: ExtractedExperienceRange = Field(
        default_factory=ExtractedExperienceRange
    )
    skills_config: ExtractedSkills = Field(default_factory=ExtractedSkills)
    domains: list[str] = Field(default_factory=list, max_length=20)
    technical_focus: list[TechnicalFocus] = Field(
        default_factory=list, max_length=30
    )
    education: ExtractedEducation = Field(default_factory=ExtractedEducation)
    languages: list[ExtractedLanguage] = Field(default_factory=list, max_length=10)
    certifications: ExtractedCertifications = Field(
        default_factory=ExtractedCertifications
    )
