"""
Pytest fixtures for tilaushallinta test suite.

Provides:
- Session-scoped database engine (SQLite in-memory)
- Function-scoped database session with transaction rollback
- TestApp fixture for HTTP-based testing
- Data fixtures for users, tilaajat, and kohteet
"""

import os
import datetime
import tempfile
from unittest import mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy_continuum import versioning_manager
from webtest import TestApp

# Import models - must import all models BEFORE configure_mappers() is called
# The tilaushallinta.models module handles this and calls configure_mappers()
from tilaushallinta.models import (
    Base,
    DBSession,
    User,
    Tilaaja,
    Kohde,
)


# ---------------------------------------------------------------------------
# Database Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def engine():
    """
    Create SQLite in-memory database engine.

    Using SQLite for fast test execution with transaction rollback isolation.
    Session-scoped so the engine is reused across all tests.
    """
    engine = create_engine("sqlite:///:memory:", echo=False)
    return engine


@pytest.fixture(scope="session")
def tables(engine):
    """
    Create all database tables once for the test session.

    Models are already registered via the tilaushallinta.models import,
    which calls configure_mappers() to ensure SQLAlchemy-Continuum
    tables are included.

    We need to create tables from both:
    - Base.metadata (application models)
    - versioning_manager.metadata (Continuum transaction/version tables)
    """
    # Create application tables
    Base.metadata.create_all(engine)
    # Create SQLAlchemy-Continuum versioning tables (transaction, version tables)
    versioning_manager.metadata.create_all(engine)
    yield
    versioning_manager.metadata.drop_all(engine)
    Base.metadata.drop_all(engine)


@pytest.fixture
def dbsession(engine, tables):
    """
    Provide a transactional database session that rolls back after each test.

    Each test runs in its own transaction that is rolled back after completion,
    ensuring test isolation and preventing data leakage between tests.
    """
    connection = engine.connect()
    transaction = connection.begin()

    # Configure the global DBSession to use our test connection
    DBSession.configure(bind=connection)
    # Also bind the versioning_manager's metadata for Continuum
    versioning_manager.metadata.bind = connection

    yield DBSession

    # Cleanup: remove session and rollback transaction
    DBSession.remove()
    transaction.rollback()
    connection.close()


# ---------------------------------------------------------------------------
# Application Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def testapp(engine, tables, tmp_path):
    """
    Create a WebTest TestApp for functional HTTP testing.

    The app is configured to use the same SQLite database engine as tests.
    Note: This fixture does NOT share the same transaction as dbsession,
    so changes made via dbsession need to be committed to be visible here,
    or you should use testapp directly without mixing with dbsession.
    """
    from tilaushallinta import main

    # Create a temporary auth_token file
    auth_token_file = tmp_path / "auth_token"
    auth_token_file.write_text("test-auth-secret-key-for-testing")

    # Mock db_env.substitute to return a dummy URL (we'll override the engine)
    def mock_substitute(url):
        return "sqlite:///:memory:"

    # Change to tmp_path so auth_token file is found
    original_cwd = os.getcwd()

    try:
        os.chdir(tmp_path)

        with mock.patch('tilaushallinta.db_env.substitute', mock_substitute):
            settings = {
                'sqlalchemy.url': 'sqlite:///:memory:',
            }
            app = main({}, **settings)

        # Override DBSession to use the test engine after app creation
        DBSession.configure(bind=engine)
        versioning_manager.metadata.bind = engine

    finally:
        os.chdir(original_cwd)

    return TestApp(app)


@pytest.fixture
def authenticated_testapp(testapp, dbsession, tmp_path):
    """
    TestApp that is logged in as a test user.

    Creates a user directly in the database and then logs in via POST.
    This fixture manages its own user creation to ensure the user
    exists in the database before authentication.
    """
    # Create a test user for authentication
    user = User(
        date=datetime.datetime.now(),
        name="Auth Test User",
        email="authtest@example.com",
        admin=True,
        vuosihuoltosopimukset=False
    )
    user.set_password("testpassword123")
    dbsession.add(user)
    dbsession.flush()

    # Login via POST request
    # The login view expects: 'login' (truthy), 'email', 'password'
    response = testapp.post('/login', {
        'login': '1',
        'email': user.email,
        'password': 'testpassword123'
    })

    return testapp


# ---------------------------------------------------------------------------
# Data Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def test_user(dbsession):
    """
    Create a test user with admin privileges.

    Returns a User with:
    - email: test@example.com
    - password: testpassword123
    - admin: True
    """
    user = User(
        date=datetime.datetime.now(),
        name="Test User",
        email="test@example.com",
        admin=True,
        vuosihuoltosopimukset=False
    )
    user.set_password("testpassword123")
    dbsession.add(user)
    dbsession.flush()
    return user


@pytest.fixture
def test_tilaaja(dbsession):
    """
    Create a test customer (tilaaja).

    Returns a Tilaaja with basic test data.
    """
    tilaaja = Tilaaja(
        date=datetime.datetime.now(),
        nimi="Test Tilaaja",
        yritys="Test Yritys Oy",
        ytunnus="1234567-8",
        osoite="Testikatu 1",
        postinumero="00100",
        postitoimipaikka="Helsinki",
        puhelin="0401234567",
        email="tilaaja@test.fi"
    )
    dbsession.add(tilaaja)
    dbsession.flush()
    return tilaaja


@pytest.fixture
def test_kohde(dbsession):
    """
    Create a test location (kohde).

    Returns a Kohde with basic test data.
    """
    kohde = Kohde(
        date=datetime.datetime.now(),
        nimi="Test Kohde",
        yritys="Test Kohde Oy",
        ytunnus="8765432-1",
        osoite="Kohdekatu 2",
        postinumero="00200",
        postitoimipaikka="Espoo",
        puhelin="0507654321",
        email="kohde@test.fi"
    )
    dbsession.add(kohde)
    dbsession.flush()
    return kohde
