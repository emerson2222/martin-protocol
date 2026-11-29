from django.urls import path

from . import views

urlpatterns = [
    path("bookings/", views.book, name="api-book"),
    path("quotes/", views.quote, name="api-quote"),
    path("subscribe/", views.subscribe, name="api-subscribe"),
    path("availability/", views.availability, name="api-availability"),
]
