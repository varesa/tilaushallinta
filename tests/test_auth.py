"""
Authentication flow tests for tilaushallinta.

Tests login and logout functionality through HTTP views using testapp.
All tests exercise actual /login and /logout HTTP routes.
"""

import datetime

import pytest

from tilaushallinta.models import User


class TestLoginSuccess:
    """Tests for successful login scenarios."""

    def test_valid_login_redirects_to_home(self, testapp, dbsession):
        """Login with valid credentials redirects to home page."""
        # Create a user
        user = User(
            date=datetime.datetime.now(),
            name="Login Test User",
            email="logintest@example.com",
            admin=True,
            vuosihuoltosopimukset=False
        )
        user.set_password("correctpassword")
        dbsession.add(user)
        dbsession.flush()

        # Attempt login
        response = testapp.post('/login', {
            'login': '1',
            'email': 'logintest@example.com',
            'password': 'correctpassword'
        })

        # Should redirect (302) to home page
        assert response.status_code == 302
        assert response.location == 'http://localhost/'


class TestLoginFailure:
    """Tests for login failure scenarios."""

    def test_wrong_password_shows_error(self, testapp, dbsession):
        """Login with wrong password shows Finnish error message."""
        # Create a user
        user = User(
            date=datetime.datetime.now(),
            name="Wrong Password User",
            email="wrongpass@example.com",
            admin=True,
            vuosihuoltosopimukset=False
        )
        user.set_password("correctpassword")
        dbsession.add(user)
        dbsession.flush()

        # Attempt login with wrong password
        response = testapp.post('/login', {
            'login': '1',
            'email': 'wrongpass@example.com',
            'password': 'wrongpassword'
        })

        # Should return login page (200) with error message
        assert response.status_code == 200
        assert "Virheellinen" in response.text

    def test_nonexistent_user_shows_error(self, testapp, dbsession):
        """Login with nonexistent user shows Finnish error message."""
        # Attempt login with email that doesn't exist
        response = testapp.post('/login', {
            'login': '1',
            'email': 'nobody@example.com',
            'password': 'anypassword'
        })

        # Should return login page (200) with error message
        assert response.status_code == 200
        assert "Virheellinen" in response.text

    def test_missing_email_shows_error(self, testapp, dbsession):
        """Login with missing email shows Finnish error message."""
        response = testapp.post('/login', {
            'login': '1',
            'email': '',
            'password': 'somepassword'
        })

        # Should return login page (200) with missing email error
        assert response.status_code == 200
        assert "Anna" in response.text

    def test_missing_password_shows_error(self, testapp, dbsession):
        """Login with missing password shows Finnish error message."""
        # Create a user
        user = User(
            date=datetime.datetime.now(),
            name="Missing Pass User",
            email="missingpass@example.com",
            admin=True,
            vuosihuoltosopimukset=False
        )
        user.set_password("correctpassword")
        dbsession.add(user)
        dbsession.flush()

        response = testapp.post('/login', {
            'login': '1',
            'email': 'missingpass@example.com',
            'password': ''
        })

        # Should return login page (200) with missing password error
        assert response.status_code == 200
        assert "Anna salasana" in response.text


class TestLogout:
    """Tests for logout functionality."""

    def test_logout_redirects_to_home(self, authenticated_testapp):
        """Logout redirects to home page."""
        response = authenticated_testapp.get('/logout')

        # Should redirect (302) to home page
        assert response.status_code == 302
        assert response.location == 'http://localhost/'

    def test_logout_clears_authentication(self, authenticated_testapp):
        """After logout, accessing protected routes requires login again."""
        # First logout
        authenticated_testapp.get('/logout')

        # Try to access a protected route - should redirect to login
        # The home page / requires authentication
        response = authenticated_testapp.get('/', expect_errors=True)

        # Should either redirect to login or show login page (403 renders login template)
        # Based on view config: @forbidden_view_config renders login.pt
        assert response.status_code in (302, 403, 200)
        if response.status_code == 200:
            # If 200, should show login page content
            assert 'login' in response.text.lower() or 'kirjautu' in response.text.lower()
