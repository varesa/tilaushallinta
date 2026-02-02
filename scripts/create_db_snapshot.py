#!/usr/bin/env python
"""Generate synthetic database snapshot for upgrade compatibility testing.

Creates test data with audit trail history for Phase 6 verification.

This script generates synthetic data that mimics production patterns:
- Multiple tilaajat (customers) and kohteet (locations)
- Orders in various states with modifications (creates version history)
- Service contracts (huoltosopimukset)
- Price categories

Usage:
    # Create data in test database
    python scripts/create_db_snapshot.py --create-data

    # Dump to SQL file (requires mysqldump)
    python scripts/create_db_snapshot.py --dump > db_snapshot.sql

    # Both
    python scripts/create_db_snapshot.py --create-data --dump > db_snapshot.sql

    # Use custom database URL
    python scripts/create_db_snapshot.py --create-data --db-url mysql://user:pass@host/db

Environment variables:
    DB_URL: SQLAlchemy database URL (default: mysql://tilaushallinta:tilaushallinta@localhost/tilaushallinta_test)
"""
import argparse
import datetime
import os
import subprocess
import sys
from urllib.parse import urlparse


def get_db_url():
    """Get database URL from environment or default."""
    return os.environ.get(
        'DB_URL',
        'mysql://tilaushallinta:tilaushallinta@localhost/tilaushallinta_test'
    )


def setup_models():
    """Import and configure models."""
    from sqlalchemy.orm import configure_mappers

    # Import models to register them with SQLAlchemy
    # The tilaushallinta.models module calls configure_mappers() on import
    from tilaushallinta.models import (
        Base, DBSession,
        User, Tilaaja, Kohde, Tilaus, Paivaraportti, Tavara,
        Huoltosopimus, Huolto, Huoltoraportti, Lisatoimenpide,
        Hintaluokka, HuoltoHintaluokka, LisatoimenpideHintaluokka
    )

    return Base


def create_synthetic_data(session):
    """Create synthetic test data with audit history.

    Creates:
    - 2 users (admin + regular)
    - 3 hintaluokat (price categories)
    - 15 tilaajat (customers)
    - 15 kohteet (locations)
    - 20 tilaukset (orders) in various states
    - Daily reports for some orders
    - 10 huoltosopimukset (service contracts)

    Also modifies some records to create version history:
    - Updates 5 tilaajat
    - Transitions 5 tilaukset through states
    """
    from tilaushallinta.models import (
        User, Tilaaja, Kohde, Tilaus, Paivaraportti,
        Huoltosopimus, Hintaluokka, HuoltoHintaluokka, LisatoimenpideHintaluokka
    )

    print("Creating synthetic data...")

    # Create admin user
    admin = User(
        date=datetime.datetime.now(),
        name="Test Admin",
        email="admin@test.fi",
        admin=True,
        vuosihuoltosopimukset=True
    )
    admin.set_password("testadmin123")
    session.add(admin)

    # Create regular user
    user = User(
        date=datetime.datetime.now(),
        name="Test User",
        email="user@test.fi",
        admin=False,
        vuosihuoltosopimukset=False
    )
    user.set_password("testuser123")
    session.add(user)
    session.flush()
    print(f"  Created 2 users")

    # Create hintaluokat (price categories)
    # Note: Hintaluokka uses 'hintaluokka' as primary key, not 'id'
    for i in range(1, 4):
        hl = Hintaluokka(
            hintaluokka=i,
            tunnit=50.0 * i,
            matkat=30.0 * i,
            muut=20.0 * i
        )
        session.add(hl)

    # Create huoltohintaluokat
    for i in range(1, 4):
        hhl = HuoltoHintaluokka(
            hintaluokka=i,
            ek=40.0 * i,
            ke=45.0 * i,
            sy=45.0 * i,
            tk=35.0 * i
        )
        session.add(hhl)

    # Create lisatoimenpidehintaluokat
    for i in range(1, 4):
        lhl = LisatoimenpideHintaluokka(
            hintaluokka=i,
            tunnit=55.0 * i,
            matkat=25.0 * i,
            muut=15.0 * i
        )
        session.add(lhl)

    session.flush()
    print(f"  Created 3 hintaluokka entries (and huolto/lisatoimenpide variants)")

    # Create tilaajat (customers)
    tilaajat = []
    for i in range(1, 16):
        tilaaja = Tilaaja(
            date=datetime.datetime.now(),
            nimi=f"Tilaaja {i}",
            yritys=f"Yritys {i} Oy",
            ytunnus=f"{1000000 + i}-{i % 10}",
            osoite=f"Testikatu {i}",
            postinumero=f"0010{i % 10}",
            postitoimipaikka="Helsinki" if i % 2 == 0 else "Espoo",
            puhelin=f"040{1000000 + i}",
            email=f"tilaaja{i}@test.fi"
        )
        session.add(tilaaja)
        tilaajat.append(tilaaja)
    session.flush()
    print(f"  Created {len(tilaajat)} tilaajat")

    # Update some tilaajat to create version history
    for i, tilaaja in enumerate(tilaajat[:5]):
        tilaaja.nimi = f"Updated Tilaaja {i + 1}"
        tilaaja.puhelin = f"050{2000000 + i}"
    session.flush()
    print(f"  Updated 5 tilaajat (version history)")

    # Create kohteet (locations)
    kohteet = []
    for i in range(1, 16):
        kohde = Kohde(
            date=datetime.datetime.now(),
            nimi=f"Kohde {i}",
            yritys=f"Kohde Oy {i}",
            ytunnus=f"{2000000 + i}-{i % 10}",
            osoite=f"Kohdekatu {i}",
            postinumero=f"0020{i % 10}",
            postitoimipaikka="Vantaa" if i % 2 == 0 else "Tampere",
            puhelin=f"040{3000000 + i}",
            email=f"kohde{i}@test.fi"
        )
        session.add(kohde)
        kohteet.append(kohde)
    session.flush()
    print(f"  Created {len(kohteet)} kohteet")

    # Create tilaukset (orders) in various states
    tilaukset = []
    states = [
        Tilaus.TILA_UUSI,
        Tilaus.TILA_HYVAKSYTTY,
        Tilaus.TILA_ALOITETTU,
        Tilaus.TILA_ODOTTAA,
        Tilaus.TILA_VALMIS
    ]
    for i in range(1, 21):
        tilaus = Tilaus(
            date=datetime.datetime.now() - datetime.timedelta(days=i),
            tilaaja=tilaajat[i % len(tilaajat)],
            kohde=kohteet[i % len(kohteet)],
            tyo=f"Test work {i}: HVAC maintenance and repair",
            maksuaika=14 if i % 2 == 0 else 7,
            viitenumero=f"REF{1000 + i}",
            muut_yhteysh=f"Contact {i}" if i % 3 == 0 else "",
            tila=states[i % len(states)]
        )
        session.add(tilaus)
        tilaukset.append(tilaus)
    session.flush()
    print(f"  Created {len(tilaukset)} tilaukset")

    # Transition some orders through states (creates version history)
    for tilaus in tilaukset[:5]:
        tilaus.tila = Tilaus.TILA_HYVAKSYTTY
        session.flush()
        tilaus.tila = Tilaus.TILA_ALOITETTU
        session.flush()
        tilaus.tyo = f"{tilaus.tyo} (updated)"
    session.flush()
    print(f"  Updated 5 tilaukset (state transitions, version history)")

    # Create paivaraportit (daily reports) for some orders
    for tilaus in tilaukset[:10]:
        for j in range(1, 3):
            raportti = Paivaraportti(
                date=datetime.datetime.now(),
                tilaus_id=tilaus.id,
                teksti=f"Daily report {j} for order {tilaus.id}",
                hintaluokka=j,
                tunnit=2.0 * j,
                matkat=50.0,
                muut=10.0 * j
            )
            session.add(raportti)
    session.flush()
    print(f"  Created daily reports for 10 tilaukset")

    # Create huoltosopimukset (service contracts)
    for i in range(1, 11):
        sopimus = Huoltosopimus(
            date=datetime.datetime.now(),
            tilaaja=tilaajat[i % len(tilaajat)],
            kohde=kohteet[i % len(kohteet)],
            muut_yhteysh="",
            tyyppi_ke=i % 2 == 0,
            tyyppi_sy=i % 3 == 0,
            tyyppi_tk=i % 4 == 0,
            tila=Huoltosopimus.TILA_ACTIVE
        )
        session.add(sopimus)
    session.flush()
    print(f"  Created 10 huoltosopimukset")

    session.commit()
    print("Data creation complete!")


def dump_database():
    """Dump database using mysqldump."""
    db_url = get_db_url()

    # Parse MySQL connection info from SQLAlchemy URL
    # Format: mysql://user:pass@host/dbname
    parsed = urlparse(db_url)

    host = parsed.hostname or 'localhost'
    user = parsed.username or 'tilaushallinta'
    password = parsed.password or ''
    database = parsed.path.lstrip('/') or 'tilaushallinta_test'

    cmd = [
        'mysqldump',
        f'--host={host}',
        f'--user={user}',
        '--single-transaction',
        '--routines',
        '--triggers',
        database
    ]

    env = os.environ.copy()
    if password:
        env['MYSQL_PWD'] = password

    result = subprocess.run(cmd, env=env, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"mysqldump failed: {result.stderr}", file=sys.stderr)
        sys.exit(1)

    print(result.stdout)


def main():
    parser = argparse.ArgumentParser(
        description='Create database snapshot for upgrade testing',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --create-data
      Create synthetic data in the database

  %(prog)s --dump > snapshot.sql
      Dump database to SQL file

  %(prog)s --create-data --dump > snapshot.sql
      Create data then dump

  %(prog)s --create-data --db-url mysql://user:pass@host/db
      Create data with custom database URL
"""
    )
    parser.add_argument(
        '--create-data',
        action='store_true',
        help='Create synthetic data in the database'
    )
    parser.add_argument(
        '--dump',
        action='store_true',
        help='Dump database to SQL (stdout)'
    )
    parser.add_argument(
        '--db-url',
        help='Database URL (overrides DB_URL env)'
    )

    args = parser.parse_args()

    if args.db_url:
        os.environ['DB_URL'] = args.db_url

    if not args.create_data and not args.dump:
        parser.print_help()
        sys.exit(1)

    if args.create_data:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        Base = setup_models()
        engine = create_engine(get_db_url())
        Base.metadata.create_all(engine)

        Session = sessionmaker(bind=engine)
        session = Session()

        try:
            create_synthetic_data(session)
        except Exception as e:
            session.rollback()
            print(f"Error creating data: {e}", file=sys.stderr)
            raise

    if args.dump:
        dump_database()


if __name__ == '__main__':
    main()
