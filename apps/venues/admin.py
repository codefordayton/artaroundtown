from django.contrib import admin
from .models import Venue


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ['name', 'city', 'state', 'phone', 'status', 'is_active', 'created_at']
    list_filter = ['status', 'is_active', 'city', 'state']
    search_fields = ['name', 'city', 'address', 'submitter_name', 'submitter_email']
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ['created_at', 'submitted_by', 'submitter_name', 'submitter_email']
    actions = ['approve_venues', 'reject_venues']

    fieldsets = (
        (None, {'fields': ('name', 'slug', 'status', 'is_active')}),
        ('Suggested by', {'fields': ('submitted_by', 'submitter_name', 'submitter_email')}),
        ('Location', {'fields': ('address', 'city', 'state', 'zip_code')}),
        ('Details', {'fields': ('website', 'phone', 'description', 'logo')}),
        ('Metadata', {'fields': ('created_at',)}),
    )

    @admin.action(description='Approve selected venues (publish to the directory)')
    def approve_venues(self, request, queryset):
        for venue in queryset:
            venue.approve()
        self.message_user(request, f'Approved {queryset.count()} venue(s).')

    @admin.action(description='Reject selected venues (keep hidden)')
    def reject_venues(self, request, queryset):
        for venue in queryset:
            venue.reject()
        self.message_user(request, f'Rejected {queryset.count()} venue(s).')
