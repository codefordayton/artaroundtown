import logging

from django.core.mail import mail_admins
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.generic import ListView, DetailView

from apps.events.models import Event, EventStatus
from .forms import VenueSuggestionForm
from .models import Venue, VenueStatus

logger = logging.getLogger(__name__)


class VenueListView(ListView):
    model = Venue
    template_name = 'venues/venue_list.html'
    context_object_name = 'venues'
    queryset = Venue.objects.filter(is_active=True)


class VenueDetailView(DetailView):
    model = Venue
    template_name = 'venues/venue_detail.html'
    context_object_name = 'venue'
    queryset = Venue.objects.filter(is_active=True)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = timezone.localdate()
        events = Event.objects.filter(venue=self.object, status=EventStatus.APPROVED)
        # Current: already open and not yet closed. A single-day event with
        # no end_date counts as current only on its day.
        ctx['current_events'] = events.filter(
            Q(start_date__lte=today),
            Q(end_date__gte=today) | Q(end_date__isnull=True, start_date=today),
        ).order_by('end_date', 'start_date')
        ctx['upcoming_events'] = events.filter(
            start_date__gt=today,
        ).order_by('start_date')[:20]
        return ctx


def suggest_venue(request):
    """Public "add a gallery" form. Same shape as events.views.submit_event:
    the venue is saved inactive + pending, admins get an email, and it
    appears on the site only once approved in the admin."""
    anonymous = not request.user.is_authenticated

    if request.method == 'POST':
        form = VenueSuggestionForm(request.POST, request.FILES, require_contact=anonymous)
        if form.is_valid():
            venue = form.save(commit=False)
            venue.status = VenueStatus.PENDING
            venue.is_active = False

            if anonymous:
                venue.submitter_name = form.cleaned_data['submitter_name']
                venue.submitter_email = form.cleaned_data['submitter_email']
            else:
                user = request.user
                venue.submitted_by = user
                venue.submitter_name = user.get_full_name() or user.username
                venue.submitter_email = user.email

            venue.save()

            try:
                mail_admins(
                    subject=f'New gallery suggestion: {venue.name}',
                    message=(
                        f"A new gallery / venue has been suggested and is awaiting your review.\n\n"
                        f"Name: {venue.name}\n"
                        f"Address: {venue.address}, {venue.city}, {venue.state} {venue.zip_code}\n"
                        f"Website: {venue.website or '(none)'}\n"
                        f"Submitted by: {venue.submitter_name} ({venue.submitter_email})\n\n"
                        f"Review it under Venues in the admin panel and use "
                        f"\"Approve selected venues\" to publish it.\n"
                    ),
                )
            except Exception:  # noqa: BLE001 - never block the submitter on a mail failure
                logger.exception('Admin notification failed for venue %s', venue.pk)
            return redirect('venue-suggest-success')
    else:
        form = VenueSuggestionForm(require_contact=anonymous)

    return render(request, 'venues/venue_suggest.html', {
        'form': form,
        'anonymous': anonymous,
    })


def suggest_success(request):
    return render(request, 'venues/venue_suggest_success.html')
