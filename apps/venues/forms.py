from django import forms
from django.utils.text import slugify

from .models import Venue, VenueStatus


class VenueSuggestionForm(forms.ModelForm):
    """Public "add a gallery" form. Mirrors EventSubmissionForm: anonymous
    visitors must leave contact info, and the result lands in the admin as a
    pending venue for Dave or Peggy to approve."""

    submitter_name = forms.CharField(max_length=200, required=False, label='Your name')
    submitter_email = forms.EmailField(
        required=False,
        label='Your email',
        help_text='We may contact you if we have questions about this listing.',
    )
    # Honeypot: humans never see it, bots fill it in.
    nickname = forms.CharField(required=False)

    class Meta:
        model = Venue
        fields = ['name', 'address', 'city', 'state', 'zip_code',
                  'website', 'phone', 'description', 'logo']
        labels = {
            'name': 'Gallery / organization name',
            'address': 'Street address',
            'zip_code': 'ZIP code',
            'description': 'About this gallery',
        }
        help_texts = {
            'description': 'A sentence or two: what you show, hours, anything visitors should know.',
            'logo': 'Optional. Square or wide logos work best; PNG with a transparent background is ideal.',
        }

    def __init__(self, *args, require_contact=False, **kwargs):
        super().__init__(*args, **kwargs)
        if require_contact:
            self.fields['submitter_name'].required = True
            self.fields['submitter_email'].required = True
        self.fields['city'].initial = 'Dayton'

    def clean_nickname(self):
        if self.cleaned_data.get('nickname'):
            raise forms.ValidationError('Submission rejected.')
        return ''

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        existing = find_existing_venue(name)
        if existing is not None:
            if existing.status == VenueStatus.PENDING:
                raise forms.ValidationError(
                    f'"{existing.name}" has already been suggested and is awaiting review.'
                )
            if existing.is_active:
                raise forms.ValidationError(
                    f'"{existing.name}" is already listed in our directory.'
                )
            raise forms.ValidationError(
                f'"{existing.name}" is already in our records. '
                'Email us if you think it should be listed.'
            )
        return name


def find_existing_venue(name):
    """Match the way import_listing does: exact name, then slug, then a
    punctuation-insensitive comparison, so "Dayton Society of Artists" and
    "dayton society of artists." both hit the same row."""
    venue = Venue.objects.filter(name__iexact=name).first()
    if venue:
        return venue
    key = slugify(name)
    if not key:
        return None
    venue = Venue.objects.filter(slug=key).first()
    if venue:
        return venue
    for candidate in Venue.objects.only('id', 'name', 'status', 'is_active'):
        if slugify(candidate.name) == key:
            return candidate
    return None
