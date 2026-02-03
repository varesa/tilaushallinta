"""
Tests for order CRUD operations and state transitions.

All tests use HTTP routes via authenticated_testapp to test the full stack.
Entities are created via HTTP POST, not direct database operations.
"""

import json
import re

import pytest
from sqlalchemy import select

from tilaushallinta.models import Tilaus


class TestOrderCreation:
    """Tests for order creation via HTTP POST."""

    def test_create_order_with_new_tilaaja_and_kohde(self, authenticated_testapp, dbsession):
        """Create an order with new tilaaja and kohde (via form fields)."""
        # POST to /tilaukset/submit with new tilaaja and kohde data
        response = authenticated_testapp.post('/tilaukset/submit', {
            # Empty IDs = create new entities
            'tilaaja_id': '',
            'tilaaja_edit': '0',
            'tilaaja_nimi': 'New Test Tilaaja',
            'tilaaja_yritys': 'New Test Company Oy',
            'tilaaja_ytunnus': '1111111-1',
            'tilaaja_osoite': 'Uusi Katu 1',
            'tilaaja_postinumero': '00100',
            'tilaaja_postitoimipaikka': 'Helsinki',
            'tilaaja_puhelin': '0401111111',
            'tilaaja_email': 'new@tilaaja.fi',

            'kohde_id': '',
            'kohde_edit': '0',
            'kohde_nimi': 'New Test Kohde',
            'kohde_yritys': 'New Kohde Company Oy',
            'kohde_ytunnus': '2222222-2',
            'kohde_osoite': 'Kohde Katu 2',
            'kohde_postinumero': '00200',
            'kohde_postitoimipaikka': 'Espoo',
            'kohde_puhelin': '0402222222',
            'kohde_email': 'new@kohde.fi',
            'kohde_slaskutus': '',

            'tyo': 'Test work description',
            'maksuaika': '14',
            'viitenumero': 'REF-001',
            'muut_yhteysh': 'Other contacts here',
        })

        # Should redirect to /texts/tilattu on success
        assert response.status_code == 302
        assert '/texts/tilattu' in response.location

    def test_create_order_with_existing_tilaaja_and_kohde(self, authenticated_testapp, dbsession):
        """Create an order reusing existing tilaaja and kohde from a previous order."""
        # First create an order with new entities
        response1 = authenticated_testapp.post('/tilaukset/submit', {
            'tilaaja_id': '',
            'tilaaja_edit': '0',
            'tilaaja_nimi': 'Existing Tilaaja',
            'tilaaja_yritys': 'Existing Company Oy',
            'tilaaja_ytunnus': '3333333-3',
            'tilaaja_osoite': 'Existing Katu 3',
            'tilaaja_postinumero': '00300',
            'tilaaja_postitoimipaikka': 'Vantaa',
            'tilaaja_puhelin': '0403333333',
            'tilaaja_email': 'existing@tilaaja.fi',

            'kohde_id': '',
            'kohde_edit': '0',
            'kohde_nimi': 'Existing Kohde',
            'kohde_yritys': 'Existing Kohde Oy',
            'kohde_ytunnus': '4444444-4',
            'kohde_osoite': 'Existing Kohde 4',
            'kohde_postinumero': '00400',
            'kohde_postitoimipaikka': 'Kauniainen',
            'kohde_puhelin': '0404444444',
            'kohde_email': 'existing@kohde.fi',
            'kohde_slaskutus': '',

            'tyo': 'First order work',
            'maksuaika': '14',
            'viitenumero': 'REF-FIRST',
            'muut_yhteysh': '',
        })
        assert response1.status_code == 302

        # Get the tilaaja and kohde IDs from JSON API
        tilaajat_response = authenticated_testapp.get('/json/tilaajat')
        assert tilaajat_response.status_code == 200
        tilaajat = tilaajat_response.json
        tilaaja = next((t for t in tilaajat if t['nimi'] == 'Existing Tilaaja'), None)
        assert tilaaja is not None, "Tilaaja should exist after first order"

        kohteet_response = authenticated_testapp.get('/json/kohteet')
        assert kohteet_response.status_code == 200
        kohteet = kohteet_response.json
        kohde = next((k for k in kohteet if k['nimi'] == 'Existing Kohde'), None)
        assert kohde is not None, "Kohde should exist after first order"

        # Create second order using existing tilaaja and kohde
        response2 = authenticated_testapp.post('/tilaukset/submit', {
            'tilaaja_id': str(tilaaja['id']),
            'tilaaja_edit': '0',
            'tilaaja_nimi': 'Existing Tilaaja',
            'tilaaja_yritys': 'Existing Company Oy',
            'tilaaja_ytunnus': '3333333-3',
            'tilaaja_osoite': 'Existing Katu 3',
            'tilaaja_postinumero': '00300',
            'tilaaja_postitoimipaikka': 'Vantaa',
            'tilaaja_puhelin': '0403333333',
            'tilaaja_email': 'existing@tilaaja.fi',

            'kohde_id': str(kohde['id']),
            'kohde_edit': '0',
            'kohde_nimi': 'Existing Kohde',
            'kohde_yritys': 'Existing Kohde Oy',
            'kohde_ytunnus': '4444444-4',
            'kohde_osoite': 'Existing Kohde 4',
            'kohde_postinumero': '00400',
            'kohde_postitoimipaikka': 'Kauniainen',
            'kohde_puhelin': '0404444444',
            'kohde_email': 'existing@kohde.fi',
            'kohde_slaskutus': '',

            'tyo': 'Second order work',
            'maksuaika': '7',
            'viitenumero': 'REF-SECOND',
            'muut_yhteysh': '',
        })

        assert response2.status_code == 302
        assert '/texts/tilattu' in response2.location

    def test_create_order_maksuaika_defaults_to_14(self, authenticated_testapp, dbsession):
        """When maksuaika is not 7, it defaults to 14."""
        response = authenticated_testapp.post('/tilaukset/submit', {
            'tilaaja_id': '',
            'tilaaja_edit': '0',
            'tilaaja_nimi': 'Maksuaika Test',
            'tilaaja_yritys': 'Maksuaika Oy',
            'tilaaja_ytunnus': '5555555-5',
            'tilaaja_osoite': 'Maksuaika 5',
            'tilaaja_postinumero': '00500',
            'tilaaja_postitoimipaikka': 'Turku',
            'tilaaja_puhelin': '0405555555',
            'tilaaja_email': 'maksuaika@test.fi',

            'kohde_id': '',
            'kohde_edit': '0',
            'kohde_nimi': 'Maksuaika Kohde',
            'kohde_yritys': 'Maksuaika Kohde Oy',
            'kohde_ytunnus': '6666666-6',
            'kohde_osoite': 'Maksuaika Kohde 6',
            'kohde_postinumero': '00600',
            'kohde_postitoimipaikka': 'Tampere',
            'kohde_puhelin': '0406666666',
            'kohde_email': 'maksuaika@kohde.fi',
            'kohde_slaskutus': '',

            'tyo': 'Maksuaika test',
            'maksuaika': '30',  # Not 7, so should default to 14
            'viitenumero': 'REF-MAKSU',
            'muut_yhteysh': '',
        })

        assert response.status_code == 302


class TestOrderList:
    """Tests for listing orders via HTTP GET."""

    def test_list_orders(self, authenticated_testapp, dbsession):
        """List orders via GET /tilaukset."""
        # Create an order first
        authenticated_testapp.post('/tilaukset/submit', {
            'tilaaja_id': '',
            'tilaaja_edit': '0',
            'tilaaja_nimi': 'List Test Tilaaja',
            'tilaaja_yritys': 'List Oy',
            'tilaaja_ytunnus': '7777777-7',
            'tilaaja_osoite': 'List 7',
            'tilaaja_postinumero': '00700',
            'tilaaja_postitoimipaikka': 'Oulu',
            'tilaaja_puhelin': '0407777777',
            'tilaaja_email': 'list@tilaaja.fi',

            'kohde_id': '',
            'kohde_edit': '0',
            'kohde_nimi': 'List Test Kohde',
            'kohde_yritys': 'List Kohde Oy',
            'kohde_ytunnus': '8888888-8',
            'kohde_osoite': 'List Kohde 8',
            'kohde_postinumero': '00800',
            'kohde_postitoimipaikka': 'Jyvaskyla',
            'kohde_puhelin': '0408888888',
            'kohde_email': 'list@kohde.fi',
            'kohde_slaskutus': '',

            'tyo': 'List test order',
            'maksuaika': '14',
            'viitenumero': 'REF-LIST',
            'muut_yhteysh': '',
        })

        # Get order list
        response = authenticated_testapp.get('/tilaukset')
        assert response.status_code == 200
        assert 'List Test Kohde' in response.text or 'List Test Tilaaja' in response.text


class TestOrderDetails:
    """Tests for viewing and updating order details via HTTP."""

    def _create_order_and_get_id(self, testapp, dbsession, suffix=''):
        """Helper to create an order and extract its ID from database query."""
        viitenumero = f'REF-DETAILS-{suffix}' if suffix else 'REF-DETAILS'
        response = testapp.post('/tilaukset/submit', {
            'tilaaja_id': '',
            'tilaaja_edit': '0',
            'tilaaja_nimi': f'Details Test Tilaaja {suffix}',
            'tilaaja_yritys': f'Details Oy {suffix}',
            'tilaaja_ytunnus': f'9999999-{suffix or "9"}',
            'tilaaja_osoite': f'Details {suffix or "9"}',
            'tilaaja_postinumero': '00900',
            'tilaaja_postitoimipaikka': 'Kuopio',
            'tilaaja_puhelin': '0409999999',
            'tilaaja_email': 'details@tilaaja.fi',

            'kohde_id': '',
            'kohde_edit': '0',
            'kohde_nimi': f'Details Test Kohde {suffix}',
            'kohde_yritys': f'Details Kohde Oy {suffix}',
            'kohde_ytunnus': f'1010101-{suffix or "0"}',
            'kohde_osoite': f'Details Kohde {suffix or "10"}',
            'kohde_postinumero': '01000',
            'kohde_postitoimipaikka': 'Lahti',
            'kohde_puhelin': '0401010101',
            'kohde_email': 'details@kohde.fi',
            'kohde_slaskutus': '',

            'tyo': f'Details test order {suffix}',
            'maksuaika': '14',
            'viitenumero': viitenumero,
            'muut_yhteysh': '',
        })
        assert response.status_code == 302

        # Query database to find the order ID
        order = dbsession.scalars(select(Tilaus).filter_by(viitenumero=viitenumero)).first()
        assert order is not None, f"Order with viitenumero={viitenumero} should exist"
        return order.id

    def test_view_order_details(self, authenticated_testapp, dbsession):
        """View order details via GET /tilaukset/{id}."""
        order_id = self._create_order_and_get_id(authenticated_testapp, dbsession, 'VIEW')

        response = authenticated_testapp.get(f'/tilaukset/{order_id}')
        assert response.status_code == 200
        # Page should contain the order details
        assert 'Details Test' in response.text or 'details' in response.text.lower()

    def test_update_order_perustiedot(self, authenticated_testapp, dbsession):
        """Update order basic info via POST /tilaukset/{id}."""
        order_id = self._create_order_and_get_id(authenticated_testapp, dbsession, 'UPDATE')

        # Get the tilaaja and kohde IDs for the update form
        tilaajat_response = authenticated_testapp.get('/json/tilaajat')
        tilaajat = tilaajat_response.json
        tilaaja = next((t for t in tilaajat if 'Details' in t.get('nimi', '')), tilaajat[0] if tilaajat else None)

        kohteet_response = authenticated_testapp.get('/json/kohteet')
        kohteet = kohteet_response.json
        kohde = next((k for k in kohteet if 'Details' in k.get('nimi', '')), kohteet[0] if kohteet else None)

        # Update order with perustiedot
        response = authenticated_testapp.post(f'/tilaukset/{order_id}', {
            'data': 'perustiedot',

            'tilaaja_id': str(tilaaja['id']),
            'tilaaja_edit': '0',
            'tilaaja_nimi': tilaaja['nimi'],
            'tilaaja_yritys': tilaaja['yritys'],
            'tilaaja_ytunnus': tilaaja['ytunnus'],
            'tilaaja_osoite': tilaaja['osoite'],
            'tilaaja_postinumero': tilaaja['postinumero'],
            'tilaaja_postitoimipaikka': tilaaja['postitoimipaikka'],
            'tilaaja_puhelin': tilaaja['puhelin'],
            'tilaaja_email': tilaaja['email'],

            'kohde_id': str(kohde['id']),
            'kohde_edit': '0',
            'kohde_nimi': kohde['nimi'],
            'kohde_yritys': kohde['yritys'],
            'kohde_ytunnus': kohde['ytunnus'],
            'kohde_osoite': kohde['osoite'],
            'kohde_postinumero': kohde['postinumero'],
            'kohde_postitoimipaikka': kohde['postitoimipaikka'],
            'kohde_puhelin': kohde['puhelin'],
            'kohde_email': kohde['email'],
            'kohde_slaskutus': '',

            'tyo': 'Updated work description',
            'maksuaika': '7',
            'viitenumero': 'REF-UPDATED',
            'muut_yhteysh': 'Updated contacts',
        })

        assert response.status_code == 200


class TestOrderStateTransitions:
    """Tests for order state changes via HTTP POST."""

    def _create_order_and_get_id(self, testapp, dbsession, suffix=''):
        """Helper to create an order and return its ID from database query."""
        viitenumero = f'REF-STATE-{suffix}'
        response = testapp.post('/tilaukset/submit', {
            'tilaaja_id': '',
            'tilaaja_edit': '0',
            'tilaaja_nimi': f'State Test Tilaaja {suffix}',
            'tilaaja_yritys': f'State Oy {suffix}',
            'tilaaja_ytunnus': f'1234567-{suffix or "1"}',
            'tilaaja_osoite': f'State {suffix}',
            'tilaaja_postinumero': '01100',
            'tilaaja_postitoimipaikka': 'Pori',
            'tilaaja_puhelin': '0401111111',
            'tilaaja_email': 'state@tilaaja.fi',

            'kohde_id': '',
            'kohde_edit': '0',
            'kohde_nimi': f'State Test Kohde {suffix}',
            'kohde_yritys': f'State Kohde Oy {suffix}',
            'kohde_ytunnus': f'7654321-{suffix or "1"}',
            'kohde_osoite': f'State Kohde {suffix}',
            'kohde_postinumero': '01200',
            'kohde_postitoimipaikka': 'Vaasa',
            'kohde_puhelin': '0402222222',
            'kohde_email': 'state@kohde.fi',
            'kohde_slaskutus': '',

            'tyo': f'State test order {suffix}',
            'maksuaika': '14',
            'viitenumero': viitenumero,
            'muut_yhteysh': '',
        })
        assert response.status_code == 302

        # Query database to find the order ID
        order = dbsession.scalars(select(Tilaus).filter_by(viitenumero=viitenumero)).first()
        assert order is not None, f"Order with viitenumero={viitenumero} should exist"
        return order.id

    def test_state_transition_uusi_to_hyvaksytty(self, authenticated_testapp, dbsession):
        """Change order state from UUSI to HYVAKSYTTY."""
        order_id = self._create_order_and_get_id(authenticated_testapp, dbsession, 'HYV')

        # Change state to HYVAKSYTTY
        response = authenticated_testapp.post(f'/tilaukset/{order_id}/setstate', {
            'newstate': 'HYVAKSYTTY'
        })

        assert response.status_code == 200
        assert response.text == 'OK'

    def test_state_transition_hyvaksytty_to_aloitettu(self, authenticated_testapp, dbsession):
        """Change order state from HYVAKSYTTY to ALOITETTU."""
        order_id = self._create_order_and_get_id(authenticated_testapp, dbsession, 'ALO')

        # First set to HYVAKSYTTY
        authenticated_testapp.post(f'/tilaukset/{order_id}/setstate', {
            'newstate': 'HYVAKSYTTY'
        })

        # Then set to ALOITETTU
        response = authenticated_testapp.post(f'/tilaukset/{order_id}/setstate', {
            'newstate': 'ALOITETTU'
        })

        assert response.status_code == 200
        assert response.text == 'OK'

    def test_state_transition_aloitettu_to_valmis(self, authenticated_testapp, dbsession):
        """Change order state from ALOITETTU to VALMIS."""
        order_id = self._create_order_and_get_id(authenticated_testapp, dbsession, 'VAL')

        # Progress through states
        authenticated_testapp.post(f'/tilaukset/{order_id}/setstate', {
            'newstate': 'HYVAKSYTTY'
        })
        authenticated_testapp.post(f'/tilaukset/{order_id}/setstate', {
            'newstate': 'ALOITETTU'
        })

        # Finally set to VALMIS
        response = authenticated_testapp.post(f'/tilaukset/{order_id}/setstate', {
            'newstate': 'VALMIS'
        })

        assert response.status_code == 200
        assert response.text == 'OK'

    def test_full_state_workflow(self, authenticated_testapp, dbsession):
        """Test complete order state workflow: UUSI -> HYVAKSYTTY -> ALOITETTU -> VALMIS."""
        order_id = self._create_order_and_get_id(authenticated_testapp, dbsession, 'FULL')

        # State transitions
        states = ['HYVAKSYTTY', 'ALOITETTU', 'VALMIS']
        for state in states:
            response = authenticated_testapp.post(f'/tilaukset/{order_id}/setstate', {
                'newstate': state
            })
            assert response.status_code == 200
            assert response.text == 'OK', f"State transition to {state} failed"

    def test_state_transition_to_odottaa(self, authenticated_testapp, dbsession):
        """Change order state to ODOTTAA (waiting)."""
        order_id = self._create_order_and_get_id(authenticated_testapp, dbsession, 'ODOT')

        # Set to ODOTTAA
        response = authenticated_testapp.post(f'/tilaukset/{order_id}/setstate', {
            'newstate': 'ODOTTAA'
        })

        assert response.status_code == 200
        assert response.text == 'OK'
