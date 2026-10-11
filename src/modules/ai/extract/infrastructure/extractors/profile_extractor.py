from modules.ai.extract.domain.cv_profile import (
    Certificate,
    CVProfile,
    CVSkill,
    Education,
    Project,
    Skill,
    WorkExperience,
)
from modules.ai.extract.domain.interfaces import ProfileExtractorABC
from modules.ai.extract.infrastructure.extractors.basic_sections import (
    extract_basic_sections,
    extract_full_name,
)
from modules.ai.extract.infrastructure.extractors.email_extractor import extract_email
from modules.ai.extract.infrastructure.extractors.phone_extractor import extract_phone
from modules.ai.extract.infrastructure.extractors.skill_extractor import extract_skills


class RuleBasedProfileExtractor(ProfileExtractorABC):
    def extract(self, text: str) -> CVProfile:
        profile = CVProfile(
            skills=[CVSkill(skill=Skill(name=name)) for name in extract_skills(text)],
        )
        profile.candidate.email = extract_email(text)
        profile.candidate.phone_number = extract_phone(text)
        profile.candidate.full_name = extract_full_name(text)
        sections = extract_basic_sections(text)
        profile.projects = [Project(description=value) for value in sections['project']]
        profile.educations = [
            Education(description=value) for value in sections['educations']
        ]
        profile.certificates = [
            Certificate(description=value) for value in sections['certificate']
        ]
        profile.work_experiences = [
            WorkExperience(description=value) for value in sections['work_experiences']
        ]
        return profile
