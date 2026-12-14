def test_public_routes_keep_recruitment_and_extraction():
    # Build OpenAPI only: no server lifespan, live DB or external AI requests.
    from main import app

    paths = app.openapi()['paths']
    assert not any('/agent/' in path or '/operations-agent/' in path for path in paths)
    assert '/api/v1/dashboard/hr-manager/analytics' in paths
    assert '/api/v1/dashboard/hr-manager/workload' in paths
    assert '/api/v1/dashboard/hr-manager/kpi-report' in paths
    assert '/api/v1/cvs/files/{file_id}/extract' in paths
    assert '/api/v1/cvs/files/{file_id}/extraction/confirm' in paths
    assert any('/recruitment-sessions' in path for path in paths)
    assert any('/offers' in path for path in paths)
    assert any('/email-cv/' in path for path in paths)
