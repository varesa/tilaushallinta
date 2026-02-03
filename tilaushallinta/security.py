#
# This source code is licensed under the terms of the
# Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License.
# To view a copy of this license, visit http://creativecommons.org/licenses/by-nc-sa/4.0/.
# Copyright Esa Varemo 2014-2016
#

from pyramid.authentication import AuthTktCookieHelper
from pyramid.authorization import ACLHelper, Authenticated, Everyone
from pyramid.request import RequestLocalCache

from sqlalchemy import select

from .models import DBSession, User


class SecurityPolicy:
    """
    Unified security policy for Pyramid 2.0.
    Combines authentication (via AuthTkt cookie) and authorization (via ACL).
    """

    def __init__(self, secret, hashalg='sha512'):
        self.authtkt = AuthTktCookieHelper(
            secret=secret,
            hashalg=hashalg,
        )
        self.acl = ACLHelper()
        self.identity_cache = RequestLocalCache(self.load_identity)

    def load_identity(self, request):
        """Load user from database based on cookie identity."""
        identity = self.authtkt.identify(request)
        if identity is None:
            return None
        userid = identity['userid']  # This is the email
        user = DBSession.scalars(select(User).filter_by(email=userid)).first()
        return user

    def identity(self, request):
        """Return the current user object or None."""
        return self.identity_cache.get_or_create(request)

    def authenticated_userid(self, request):
        """Return the email of the authenticated user or None."""
        user = self.identity(request)
        if user is not None:
            return user.email
        return None

    def remember(self, request, userid, **kw):
        """Return headers to remember the user."""
        return self.authtkt.remember(request, userid, **kw)

    def forget(self, request, **kw):
        """Return headers to forget the user."""
        return self.authtkt.forget(request, **kw)

    def permits(self, request, context, permission):
        """Check if request has permission on context."""
        principals = self.effective_principals(request)
        return self.acl.permits(context, principals, permission)

    def effective_principals(self, request):
        """Build list of principals for the current user."""
        principals = [Everyone]
        user = self.identity(request)
        if user is not None:
            principals.append(Authenticated)
            # Add group principals
            if user.admin:
                principals.append('group:admin')
            if user.vuosihuoltosopimukset:
                principals.append('group:vuosihuoltosopimukset')
        return principals
