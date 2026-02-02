"""Smoke tests to verify pytest fixtures work correctly."""


def test_dbsession_works(dbsession):
    """Smoke test: dbsession fixture works."""
    assert dbsession is not None


def test_testapp_works(testapp):
    """Smoke test: testapp fixture works."""
    # /login is open permission, should return 200
    response = testapp.get('/login')
    assert response.status_code == 200


def test_authenticated_testapp_works(authenticated_testapp):
    """Smoke test: can access authenticated routes."""
    # Home page requires authentication
    response = authenticated_testapp.get('/')
    assert response.status_code == 200
