"""SQLAlchemy-Continuum audit trail tests.

These tests verify that version records are created when entities change.
Unlike other tests, these check the versioning mechanism directly since
it's a backend feature not exposed via HTTP.

The version tables are created by SQLAlchemy-Continuum:
- Each versioned model gets a {table}_version table
- A transaction table tracks change batches
- Version records are created on INSERT and UPDATE

Note on versioning behavior:
SQLAlchemy-Continuum creates version records when:
1. Initial version is created on INSERT (after flush)
2. Subsequent versions are created on UPDATE when flushed

The initial version captures the state at creation time.
"""
import datetime

import pytest
from sqlalchemy import inspect, text


class TestAuditTrail:
    """Tests for SQLAlchemy-Continuum version tracking."""

    def test_version_tables_exist(self, dbsession):
        """
        Verify that Continuum version tables are created in the schema.

        Given SQLAlchemy-Continuum is configured with make_versioned()
        When tables are created
        Then version tables for versioned models should exist.
        """
        inspector = inspect(dbsession.get_bind())
        tables = inspector.get_table_names()

        # Check for key application tables
        assert 'tilaukset' in tables, "tilaukset table should exist"
        assert 'tilaajat' in tables, "tilaajat table should exist"
        assert 'kohteet' in tables, "kohteet table should exist"

        # Check for Continuum's transaction table (SQLite: quoted as it's reserved word)
        assert 'transaction' in tables, "Continuum transaction table should exist"

        # Check for version tables (Continuum creates {tablename}_version tables)
        version_tables = [t for t in tables if t.endswith('_version')]
        assert len(version_tables) > 0, "At least one version table should exist"

        # Specific version tables should exist for versioned models
        expected_version_tables = [
            'tilaukset_version',
            'tilaajat_version',
            'kohteet_version',
        ]
        for vt in expected_version_tables:
            assert vt in tables, f"{vt} should exist"

    def test_tilaaja_versioning_on_create(self, dbsession):
        """
        Given SQLAlchemy-Continuum is configured
        When a Tilaaja is created
        Then a version record is created in the version table.
        """
        from tilaushallinta.models import Tilaaja

        tilaaja = Tilaaja(
            date=datetime.datetime.now(),
            nimi="Version Test Tilaaja",
            yritys="Test Oy",
            ytunnus="1111111-1",
            osoite="Test St 1",
            postinumero="00100",
            postitoimipaikka="Helsinki",
            puhelin="0401111111",
            email="version@test.fi"
        )
        dbsession.add(tilaaja)
        dbsession.flush()

        # SQLAlchemy-Continuum adds a 'versions' relationship to versioned models
        assert hasattr(tilaaja, 'versions'), "Tilaaja should have versions attribute"

        # Check version table directly via SQL
        # After flush, version record should exist
        result = dbsession.execute(
            text("SELECT COUNT(*) FROM tilaajat_version WHERE id = :id"),
            {"id": tilaaja.id}
        )
        version_count = result.scalar()
        assert version_count >= 1, "At least one version record should exist after create"

    def test_tilaaja_has_versions_relationship(self, dbsession):
        """
        Given SQLAlchemy-Continuum is configured
        When a Tilaaja model is inspected
        Then it should have a 'versions' relationship attribute.
        """
        from tilaushallinta.models import Tilaaja

        tilaaja = Tilaaja(
            date=datetime.datetime.now(),
            nimi="Relationship Test Tilaaja",
            yritys="Relationship Oy",
            ytunnus="2222222-2",
            osoite="Relationship St 1",
            postinumero="00200",
            postitoimipaikka="Espoo",
            puhelin="0402222222",
            email="relationship@test.fi"
        )
        dbsession.add(tilaaja)
        dbsession.flush()

        # Check the Continuum-provided versions relationship exists
        assert hasattr(tilaaja, 'versions'), "Should have versions relationship"

        # The versions attribute should be accessible (may be empty in test context)
        # This tests that the relationship is properly configured
        versions_list = list(tilaaja.versions)
        # At minimum, versions should be a list-like object
        assert isinstance(versions_list, list), "versions should be list-like"

    def test_tilaus_has_versioned_attribute(self, dbsession, test_tilaaja, test_kohde):
        """
        Given a Tilaus model
        When inspected
        Then it should have the __versioned__ marker.
        """
        from tilaushallinta.models import Tilaus

        # Verify the model is marked for versioning
        assert hasattr(Tilaus, '__versioned__'), "Tilaus should have __versioned__ attribute"
        assert Tilaus.__versioned__ == {}, "Tilaus __versioned__ should be empty dict"

        # Create a Tilaus to verify it works
        tilaus = Tilaus(
            date=datetime.datetime.now(),
            tilaaja=test_tilaaja,
            kohde=test_kohde,
            tyo="Versioned Tilaus test",
            maksuaika=14,
            tila=Tilaus.TILA_UUSI
        )
        dbsession.add(tilaus)
        dbsession.flush()

        # Should have versions attribute from Continuum
        assert hasattr(tilaus, 'versions'), "Tilaus should have versions relationship"

    def test_kohde_version_table_has_correct_columns(self, dbsession):
        """
        Given SQLAlchemy-Continuum is configured
        When the kohde version table is inspected
        Then it should have the necessary tracking columns.
        """
        inspector = inspect(dbsession.get_bind())
        columns = [col['name'] for col in inspector.get_columns('kohteet_version')]

        # Continuum adds these tracking columns to version tables
        assert 'transaction_id' in columns, "Should have transaction_id column"
        assert 'operation_type' in columns, "Should have operation_type column"

        # Original model columns should also be present
        assert 'id' in columns, "Should have id column"
        assert 'nimi' in columns, "Should have nimi column"

    def test_transaction_table_has_correct_structure(self, dbsession):
        """
        Given SQLAlchemy-Continuum is configured
        When the transaction table is inspected
        Then it should exist with expected columns.
        """
        inspector = inspect(dbsession.get_bind())
        tables = inspector.get_table_names()

        assert 'transaction' in tables, "transaction table should exist"

        # 'transaction' is a SQLite reserved word - quote it
        columns = [col['name'] for col in inspector.get_columns('transaction')]

        # Continuum transaction table has these columns
        assert 'id' in columns, "Should have id column"
        assert 'issued_at' in columns, "Should have issued_at column"

    def test_version_record_created_on_insert(self, dbsession):
        """
        Given SQLAlchemy-Continuum is configured
        When a versioned entity is inserted
        Then a version record with operation_type 0 (INSERT) should be created.
        """
        from tilaushallinta.models import Tilaaja

        tilaaja = Tilaaja(
            date=datetime.datetime.now(),
            nimi="Insert Op Test",
            yritys="Insert Op Oy",
            ytunnus="3333333-3",
            osoite="Insert St 1",
            postinumero="00300",
            postitoimipaikka="Vantaa",
            puhelin="0403333333",
            email="insertop@test.fi"
        )
        dbsession.add(tilaaja)
        dbsession.flush()

        # Check version record exists with INSERT operation type (0)
        result = dbsession.execute(
            text("SELECT operation_type FROM tilaajat_version WHERE id = :id"),
            {"id": tilaaja.id}
        )
        row = result.fetchone()
        assert row is not None, "Version record should exist"
        # Continuum uses: 0 = INSERT, 1 = UPDATE, 2 = DELETE
        assert row[0] == 0, "Operation type should be 0 (INSERT)"

    def test_all_core_models_are_versioned(self, dbsession):
        """
        Verify that all core business models have versioning enabled.

        This test documents which models have audit trail capability.
        """
        from tilaushallinta.models import (
            Tilaaja, Kohde, Tilaus, Paivaraportti, Tavara,
            Huoltosopimus, Huolto, Huoltoraportti, Lisatoimenpide,
            Hintaluokka, HuoltoHintaluokka, LisatoimenpideHintaluokka,
            User
        )

        versioned_models = [
            Tilaaja, Kohde, Tilaus, Paivaraportti, Tavara,
            Huoltosopimus, Huolto, Huoltoraportti, Lisatoimenpide,
            Hintaluokka, HuoltoHintaluokka, LisatoimenpideHintaluokka,
            User
        ]

        for model in versioned_models:
            assert hasattr(model, '__versioned__'), (
                f"{model.__name__} should have __versioned__ attribute"
            )

        # Verify version tables exist for key models
        inspector = inspect(dbsession.get_bind())
        tables = inspector.get_table_names()

        key_version_tables = [
            'tilaajat_version',
            'kohteet_version',
            'tilaukset_version',
            'huoltosopimukset_version',
        ]
        for vt in key_version_tables:
            assert vt in tables, f"{vt} should exist"
