"""Gemini sometimes returns the string ``"null"`` instead of JSON null."""

from modules.ai.extract.infrastructure.extractors.gemini_schema import (
    GeminiCVSchemaLenient,
)


def test_string_null_sentinels_on_dates_and_urls():
    data = {
        'title': 'DATA ENGINEER',
        'summary': 'null',
        'total_months_of_experience': 24,
        'level': 'Junior',
        'candidate': {
            'full_name': 'QUAN NGUYEN',
            'email': 'quannguyen0103@gmail.com',
            'date_of_birth': 'null',
            'portfolio_url': 'null',
            'linked_in_url': 'https://LinkedIn',
            'github_url': 'https://Github',
        },
        'skills': [{'name': 'SQL'}],
        'languages': [{'name': 'English', 'proficiency': 'advanced'}],
        'projects': [
            {
                'name': 'Airflow Data Pipeline',
                'start_date': 'null',
                'end_date': 'null',
                'project_url': 'null',
                'github_url': 'null',
            }
        ],
        'educations': [
            {
                'institution': 'UEH University',
                'start_date': '2018-01-01',
                'end_date': '2022-01-01',
            }
        ],
        'work_experiences': [
            {
                'company_name': 'FPT Telecom',
                'is_current': True,
                'start_date': '2022-08-01',
                'end_date': 'null',
            }
        ],
        'certificates': [
            {
                'name': 'TOEIC',
                'issue_date': '2021-01-01',
                'expiration_date': 'null',
                'credential_url': 'null',
            }
        ],
    }
    parsed = GeminiCVSchemaLenient.model_validate(data)
    profile = parsed.to_profile()

    assert profile.candidate.full_name == 'QUAN NGUYEN'
    assert profile.candidate.date_of_birth is None
    assert profile.candidate.portfolio_url is None
    assert parsed.summary is None
    assert profile.projects[0].start_date is None
    assert profile.projects[0].project_url is None
    assert profile.work_experiences[0].end_date is None
    assert profile.certificates[0].expiration_date is None
    assert profile.certificates[0].credential_url is None
    assert profile.educations[0].start_date is not None


def test_skills_used_accepts_up_to_list_max():
    skills = [f'Skill-{index}' for index in range(34)]
    data = {
        'candidate': {'full_name': 'Dev'},
        'skills': [{'name': 'Python'}],
        'languages': [],
        'projects': [{'name': 'Big', 'skills_used': skills}],
        'educations': [],
        'work_experiences': [{'company_name': 'Co', 'skills_used': skills}],
        'certificates': [],
    }
    parsed = GeminiCVSchemaLenient.model_validate(data)
    assert len(parsed.projects[0].skills_used) == 34
    assert len(parsed.work_experiences[0].skills_used) == 34