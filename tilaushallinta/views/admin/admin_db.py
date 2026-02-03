#
# This source code is licensed under the terms of the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License.
# To view a copy of this license, visit http://creativecommons.org/licenses/by-nc-sa/4.0/.
# Copyright Esa Varemo 2014-2016
#

from pyramid.view import view_config
from pyramid.response import Response

from sqlalchemy import select as sa_select, func, Table
from sqlalchemy.exc import NoSuchTableError

from tilaushallinta.models import Base, DBSession


@view_config(route_name='admin_db', renderer='tilaushallinta.templates:admin/admin_db_database.pt')
def view_admin_db(request):
    models = []
    for table_name in Base.metadata.tables.keys():
        table_obj = Table(table_name, Base.metadata, autoload_with=DBSession.get_bind())
        count = DBSession.execute(sa_select(func.count()).select_from(table_obj)).scalar()
        models.append({'name': table_name, 'count': count})
    return {'models': models}


@view_config(route_name='admin_db_model', renderer='tilaushallinta.templates:admin/admin_db_model.pt')
def view_admin_db_model(request):
    try:
        model = request.matchdict['name']

        table = Table(model, Base.metadata, autoload_with=DBSession.get_bind())
        select = table.select()

        rows = DBSession.execute(select).fetchall()

        return {'model': model, 'rows': rows}
    except NoSuchTableError:
        return Response("Virheellinen kysely")


@view_config(route_name='admin_db_row', renderer='tilaushallinta.templates:admin/admin_db_row.pt')
def view_admin_db_row(request):
    try:
        model = request.matchdict['name']
        id = request.matchdict['id']

        table = Table(model, Base.metadata, autoload_with=DBSession.get_bind())
        select = table.select().where(table.c.id == int(id))

        rows = DBSession.execute(select).fetchall()

        return {'model': model, 'rows': rows}
    except NoSuchTableError:
        return Response("Virheellinen kysely")
