#
# This source code is licensed under the terms of the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License.
# To view a copy of this license, visit http://creativecommons.org/licenses/by-nc-sa/4.0/.
# Copyright Esa Varemo 2014-2016
#

import logging

from pyramid.view import view_config, forbidden_view_config
from pyramid.security import remember, forget
from pyramid.httpexceptions import HTTPFound
from sqlalchemy import select

from ..models import DBSession, User

log = logging.getLogger(__name__)

err_no_username = "Anna sähköposti/tunnus\n"
err_no_password = "Anna salasana\n"
err_invalid_login = "Virheellinen sähköposti/salasana\n"


@forbidden_view_config(renderer='tilaushallinta.templates:login.pt')
def forbidden_view(exc, request):
    """Handle 403 Forbidden responses.

    Unauthenticated users are redirected to the login page.
    Authenticated users who lack permission see a 403 warning.
    """
    if not request.is_authenticated:
        # Redirect to login with the original URL as 'next'
        next_url = request.url
        login_url = request.route_url('login', _query={'next': next_url})
        return HTTPFound(location=login_url)
    # Authenticated but not authorized - show 403
    request.response.status = 403
    return {
        'errors': '',
        'warning': 'Oikeutesi eivät riitä tälle sivulle',
    }


@view_config(route_name='login', renderer='tilaushallinta.templates:login.pt', permission='open')
def view_login(request):
    errors = []
    warning = ""
    next_url = request.params.get('next', request.route_url('home'))

    if 'login' in request.POST.keys():
        email = request.POST.get('email', '')
        password = request.POST.get('password', '')

        if not email:
            errors.append(err_no_username)
        if not password:
            errors.append(err_no_password)

        if not errors:
            user = DBSession.scalars(select(User).filter_by(email=email)).first()
            if user and user.verify_password(password):
                headers = remember(request, email)
                return HTTPFound(location=next_url, headers=headers)
            else:
                log.warning(
                    "Failed login attempt: email=%s ip=%s",
                    email,
                    request.client_addr,
                )
                errors.append(err_invalid_login)

    return {'errors': '<br>'.join(errors), 'warning': warning}


@view_config(route_name='logout')
def view_logout(request):
    headers = forget(request)
    return HTTPFound('/', headers=headers)
