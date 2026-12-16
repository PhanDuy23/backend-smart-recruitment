from datetime import datetime
from uuid import uuid4

from modules.cv.application.services.extraction_accuracy import (
    compare_extraction_baseline,
)
from modules.cv.presentation.dtos.candidate import CandidateDTO
from modules.cv.presentation.dtos.cv_detail import CvDetailDTO


def _candidate(**kwargs) -> CandidateDTO:
    base = {
        'id': str(uuid4()),
        'full_name': 'Nguyen Van A',
        'email': 'a@example.com',
        'phone_number': None,
        'address': None,
        'date_of_birth': None,
        'gender': None,
        'linked_in_url': None,
        'github_url': None,
        'portfolio_url': None,
        'created_at': datetime.now(),
        'updated_at': datetime.now(),
    }
    base.update(kwargs)
    return CandidateDTO(**base)


def _detail(**kwargs) -> CvDetailDTO:
    sid = uuid4()
    base = {
        'id': str(uuid4()),
        'recruitment_session_id': sid,
        'title': 'Backend Developer',
        'summary': None,
        'total_months_of_experience': 24,
        'processing_status': 'COMPLETED',
        'status': 'ACTIVE',
        'level': 'Junior',
        'candidate': _candidate(),
        'cv_level': None,
        'files': [],
        'work_experiences': [],
        'educations': [],
        'projects': [],
        'certificates': [],
        'skills': [],
        'languages': [],
        'created_at': datetime.now(),
        'updated_at': datetime.now(),
    }
    base.update(kwargs)
    return CvDetailDTO(**base)


def test_identical_baseline_and_current_scores_perfectly() -> None:
    from modules.cv.application.services.extraction_baseline import (
        build_extraction_baseline,
    )

    current = _detail()
    baseline = build_extraction_baseline(current)
    report = compare_extraction_baseline(baseline, current)
    assert report['overall']['field_accuracy'] == 1.0
    assert report['overall']['macro_entity_f1'] == 1.0


def test_field_groups_and_set_metrics_present() -> None:
    from modules.cv.application.services.extraction_baseline import (
        build_extraction_baseline,
    )
    from modules.cv.presentation.dtos.skill import SkillDetailDTO

    current = _detail(
        skills=[
            SkillDetailDTO(
                cv_skill_id='c1',
                skill_id='s1',
                skill_type='TECHNICAL',
                name='Python',
                description=None,
                months_of_experience=None,
            )
        ]
    )
    baseline = build_extraction_baseline(current)
    baseline['skills'] = [
        {'name': 'Java', 'skill_type': 'TECHNICAL', 'months_of_experience': None}
    ]
    report = compare_extraction_baseline(baseline, current)
    skills = report['field_groups']['skills_education_cert_lang']['list_set_metrics'][
        'skills'
    ]
    assert skills['missed_items'] == ['python']
    assert skills['spurious_items'] == ['java']


def test_dashboard_aggregate_per_field() -> None:
    from modules.cv.application.services.extraction_accuracy import (
        build_extraction_accuracy_dashboard,
    )
    from modules.cv.application.services.extraction_baseline import (
        build_extraction_baseline,
    )

    current = _detail()
    baseline = build_extraction_baseline(current)
    r1 = {
        'cv_id': 'a',
        'has_baseline': True,
        **compare_extraction_baseline(baseline, current),
    }
    dash = build_extraction_accuracy_dashboard([r1])
    assert dash['dashboard'] is not None
    email_fields = dash['dashboard']['identity_contact']['fields']
    assert any(f['field_id'] == 'candidate.email' for f in email_fields)


def test_work_experience_field_mismatch_lowers_accuracy() -> None:
    from modules.cv.presentation.dtos.work_experience import WorkExperienceDTO

    work = WorkExperienceDTO(
        id=str(uuid4()),
        company_name='FPT Telecom',
        position='Developer',
        employment_type='FULL_TIME',
        location=None,
        start_date=datetime(2022, 8, 1),
        end_date=None,
        is_current=True,
        description=None,
        responsibilities=None,
        achievements=None,
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    current = _detail(work_experiences=[work])
    baseline = {
        'version': 1,
        'candidate': {'full_name': 'Nguyen Van A', 'email': 'a@example.com'},
        'title': 'Backend Developer',
        'level': 'Junior',
        'total_months_of_experience': 24,
        'work_experiences': [
            {
                'company_name': 'Wrong Co',
                'position': 'Developer',
                'start_date': '2022-08-01',
                'is_current': True,
            }
        ],
        'educations': [],
        'projects': [],
        'certificates': [],
        'skills': [],
        'languages': [],
    }
    report = compare_extraction_baseline(baseline, current)
    assert report['sections']['work_experiences']['matched_count'] == 1
    assert report['overall']['field_accuracy'] < 1.0