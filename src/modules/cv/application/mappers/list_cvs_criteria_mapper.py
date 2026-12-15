from modules.cv.application.queries.list_cvs_criteria import (
    CandidateFilterCriteria,
    CertificateFilterCriteria,
    CvFilterCriteria,
    CvListExpand,
    JdCvMatchAggregate,
    CvListSortCriteria,
    CvListSortField,
    EducationFilterCriteria,
    LanguageFilterCriteria,
    ListCvsCriteria,
    ProjectFilterCriteria,
    SkillFilterItemCriteria,
    SkillsFilterCriteria,
    SortOrder,
    WorkExperienceFilterCriteria,
)
from modules.cv.presentation.dtos.list_cv_filter import ListCvsFilterRequestDTO


def _non_empty_strings(values: list[str]) -> tuple[str, ...]:
    return tuple(s.strip() for s in values if s and s.strip())


def to_list_cvs_criteria(dto: ListCvsFilterRequestDTO) -> ListCvsCriteria:  # noqa: C901, PLR0912
    cv = None
    if dto.cv is not None:
        c = dto.cv
        cv = CvFilterCriteria(
            ids=tuple(c.ids) if c.ids else None,
            title=c.title,
            status=c.status.value if c.status else None,
            statuses=tuple(s.value for s in c.statuses) if c.statuses else None,
            processing_status=c.processing_status.value if c.processing_status else None,
            cv_level_name=c.cv_level_name,
            min_total_months=c.min_total_months,
            max_total_months=c.max_total_months,
            created_from=c.created_from,
            created_to=c.created_to,
            updated_from=c.updated_from,
            updated_to=c.updated_to,
        )

    candidate = None
    if dto.candidate is not None:
        candidate = CandidateFilterCriteria(
            address=dto.candidate.address,
            gender=dto.candidate.gender.value if dto.candidate.gender else None,
        )

    skills = None
    if dto.skills is not None and dto.skills.items:
        skills = SkillsFilterCriteria(
            items=tuple(
                SkillFilterItemCriteria(name=i.name, min_months=i.min_months)
                for i in dto.skills.items
            )
        )

    work_experience = None
    if dto.work_experience is not None:
        companies = _non_empty_strings(dto.work_experience.companies)
        if companies:
            work_experience = WorkExperienceFilterCriteria(companies=companies)

    education = None
    if dto.education is not None:
        institutions = _non_empty_strings(dto.education.institutions)
        if institutions:
            education = EducationFilterCriteria(institutions=institutions)

    project = None
    if dto.project is not None:
        names = _non_empty_strings(dto.project.names)
        if names:
            project = ProjectFilterCriteria(names=names)

    certificate = None
    if dto.certificate is not None:
        names = _non_empty_strings(dto.certificate.names)
        if names:
            certificate = CertificateFilterCriteria(names=names)

    language = None
    if dto.language is not None:
        langs = _non_empty_strings(dto.language.language or dto.language.languages)
        if langs:
            language = LanguageFilterCriteria(languages=langs)

    return ListCvsCriteria(
        page=dto.page,
        page_size=dto.page_size,
        expand=CvListExpand(dto.expand),
        recruitment_session_id=dto.recruitment_session_id,
        jd_cv_match_aggregate=JdCvMatchAggregate(dto.jd_cv_match_aggregate),
        sort=CvListSortCriteria(
            field=CvListSortField(dto.sort.field),
            order=SortOrder(dto.sort.order),
        ),
        search=dto.search,
        cv=cv,
        candidate=candidate,
        skills=skills,
        work_experience=work_experience,
        education=education,
        project=project,
        certificate=certificate,
        language=language,
    )
