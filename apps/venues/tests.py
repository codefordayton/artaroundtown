import datetime
import io
import tempfile

import yaml
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.events.models import Event, EventStatus
from .forms import VenueSuggestionForm
from .models import Venue, VenueStatus


class MergeVenuesTests(TestCase):
    def setUp(self):
        self.keep = Venue.objects.create(name='The Contemporary', address='25 W. 4th Street', city='Dayton')
        self.dup = Venue.objects.create(name='The Contemporary Dayton', address='25 W 4th Street',
                                        city='Dayton', zip_code='45402', website='https://codayton.org')
        self.event = Event.objects.create(title='Show', start_date=datetime.date(2026, 1, 1),
                                          description='x', status=EventStatus.APPROVED, venue=self.dup)
        self.plan = {'merges': [{
            'keep': 'The Contemporary',
            'absorb': ['The Contemporary Dayton'],
            'set': {'name': 'The Contemporary Dayton', 'address': '25 W. 4th St.'},
        }]}

    def run_plan(self, plan=None, **opts):
        with tempfile.NamedTemporaryFile('w', suffix='.yaml', delete=False) as fh:
            yaml.safe_dump(plan or self.plan, fh)
        call_command('merge_venues', fh.name, stdout=io.StringIO(), **opts)

    def test_dry_run_changes_nothing(self):
        self.run_plan(dry_run=True)
        self.assertEqual(Venue.objects.count(), 2)
        self.event.refresh_from_db()
        self.assertEqual(self.event.venue, self.dup)

    def test_merge_moves_events_fills_gaps_and_deletes(self):
        old_slug = self.keep.slug
        self.run_plan()
        self.assertEqual(Venue.objects.count(), 1)
        v = Venue.objects.get()
        self.assertEqual(v.pk, self.keep.pk)
        self.assertEqual(v.slug, old_slug)                     # URL unchanged
        self.assertEqual(v.name, 'The Contemporary Dayton')
        self.assertEqual(v.address, '25 W. 4th St.')
        self.assertEqual(v.zip_code, '45402')                   # filled from duplicate
        self.assertEqual(v.website, 'https://codayton.org')
        self.event.refresh_from_db()
        self.assertEqual(self.event.venue, v)

    def test_falls_back_to_absorb_when_keep_missing(self):
        self.keep.delete()
        self.run_plan()
        v = Venue.objects.get()
        self.assertEqual(v.pk, self.dup.pk)
        self.assertEqual(v.name, 'The Contemporary Dayton')

    def test_missing_everything_is_skipped(self):
        self.run_plan({'merges': [{'keep': 'Nope', 'absorb': ['Nada']}]})
        self.assertEqual(Venue.objects.count(), 2)


class VenueSuggestionTests(TestCase):
    def setUp(self):
        self.existing = Venue.objects.create(name='Dayton Society of Artists', city='Dayton')
        self.url = reverse('venue-suggest')

    def data(self, **kw):
        base = {
            'name': 'New Gallery', 'address': '1 Main St', 'city': 'Dayton', 'state': 'OH',
            'website': 'https://example.com', 'description': 'A gallery.',
            'submitter_name': 'Pat', 'submitter_email': 'pat@example.com',
        }
        base.update(kw)
        return base

    def test_page_renders_and_is_linked_from_gallery_list(self):
        self.assertContains(self.client.get(self.url), 'name="name"')
        self.assertContains(self.client.get(reverse('venue-list')), self.url)
        self.assertContains(self.client.get(reverse('submit-event')), self.url)

    def test_anonymous_needs_contact_info(self):
        resp = self.client.post(self.url, self.data(submitter_name='', submitter_email=''))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Venue.objects.filter(name='New Gallery').exists())

    def test_submission_is_pending_hidden_and_emails_admins(self):
        with self.settings(ADMINS=[('Admin', 'admin@example.com')]):
            resp = self.client.post(self.url, self.data())
        self.assertRedirects(resp, reverse('venue-suggest-success'))
        v = Venue.objects.get(name='New Gallery')
        self.assertEqual(v.status, VenueStatus.PENDING)
        self.assertFalse(v.is_active)
        self.assertEqual(v.submitter_email, 'pat@example.com')
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('New Gallery', mail.outbox[0].subject)
        # hidden from public pages and the event form's venue picker
        self.assertNotContains(self.client.get(reverse('venue-list')), 'New Gallery')
        self.assertEqual(self.client.get(reverse('venue-detail', args=[v.slug])).status_code, 404)
        self.assertNotContains(self.client.get(reverse('submit-event')), 'New Gallery')

    def test_approve_publishes(self):
        self.client.post(self.url, self.data())
        v = Venue.objects.get(name='New Gallery')
        v.approve()
        self.assertContains(self.client.get(reverse('venue-list')), 'New Gallery')
        self.assertEqual(self.client.get(reverse('venue-detail', args=[v.slug])).status_code, 200)

    def test_duplicate_detection_is_punctuation_insensitive(self):
        for name in ['Dayton Society of Artists', 'dayton society of artists.', 'Dayton Society Of Artists!']:
            form = VenueSuggestionForm(self.data(name=name))
            self.assertFalse(form.is_valid(), name)
            self.assertIn('already listed', form.errors['name'][0])

    def test_pending_duplicate_message(self):
        self.client.post(self.url, self.data())
        form = VenueSuggestionForm(self.data(name='new gallery'))
        self.assertFalse(form.is_valid())
        self.assertIn('awaiting review', form.errors['name'][0])

    def test_honeypot_blocks_bots(self):
        resp = self.client.post(self.url, self.data(nickname='buy now'))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Venue.objects.filter(name='New Gallery').exists())

    def test_logged_in_user_is_recorded(self):
        user = get_user_model().objects.create_user('peg', 'peg@example.com', 'pw', first_name='Peggy')
        self.client.force_login(user)
        self.client.post(self.url, self.data(submitter_name='', submitter_email=''))
        v = Venue.objects.get(name='New Gallery')
        self.assertEqual(v.submitted_by, user)
        self.assertEqual(v.submitter_name, 'Peggy')
        self.assertEqual(v.submitter_email, 'peg@example.com')
