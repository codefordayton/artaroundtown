from django.urls import path
from . import views

urlpatterns = [
    path('galleries/', views.VenueListView.as_view(), name='venue-list'),
    # Must precede the slug route so "suggest" is not treated as a venue slug.
    path('galleries/suggest/', views.suggest_venue, name='venue-suggest'),
    path('galleries/suggest/success/', views.suggest_success, name='venue-suggest-success'),
    path('galleries/<slug:slug>/', views.VenueDetailView.as_view(), name='venue-detail'),
]
