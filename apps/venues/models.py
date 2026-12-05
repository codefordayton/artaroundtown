from django.conf import settings
from django.db import models
from django.utils.text import slugify


class VenueStatus(models.TextChoices):
    PENDING = 'pending', 'Pending Review'
    APPROVED = 'approved', 'Approved'
    REJECTED = 'rejected', 'Rejected'


class Venue(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True, max_length=220)
    address = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2, default='OH')
    zip_code = models.CharField(max_length=10, blank=True)
    logo = models.ImageField(upload_to='venues/logos/', blank=True)
    website = models.URLField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    # Review state for galleries suggested through the public form. Venues
    # created in the admin or by importers are approved from the start. A
    # pending or rejected venue is also is_active=False, so every public
    # listing hides it without having to check status.
    status = models.CharField(
        max_length=20,
        choices=VenueStatus.choices,
        default=VenueStatus.APPROVED,
        db_index=True,
    )
    submitter_name = models.CharField(max_length=200, blank=True)
    submitter_email = models.EmailField(blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='suggested_venues',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'venue'
        verbose_name_plural = 'venues'

    def __str__(self):
        return self.name

    def approve(self):
        self.status = VenueStatus.APPROVED
        self.is_active = True
        self.save(update_fields=['status', 'is_active'])

    def reject(self):
        self.status = VenueStatus.REJECTED
        self.is_active = False
        self.save(update_fields=['status', 'is_active'])

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)
            slug = base
            n = 1
            while Venue.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{n}'
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)
