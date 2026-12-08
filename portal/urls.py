from django.urls import path

from . import views

app_name = "portal"

urlpatterns = [
    path("login/", views.PortalLoginView.as_view(), name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("bookings/", views.bookings_list, name="bookings"),
    path("bookings/add/", views.booking_add, name="booking_add"),
    path("bookings/<int:pk>/delete/", views.booking_delete, name="booking_delete"),
    path("bookings/<int:pk>/", views.booking_detail, name="booking_detail"),
    path("orders/", views.quotes_list, name="orders"),
    path("orders/<int:pk>/delete/", views.quote_delete, name="quote_delete"),
    path("orders/<int:pk>/", views.quote_detail, name="quote_detail"),
    path("enquiries/", views.enquiries, name="enquiries"),
    path("clients/", views.clients, name="clients"),
    path("export/<slug:kind>.xlsx", views.export_excel, name="export_excel"),
    path("services/", views.services, name="services"),
    path("services/groups/add/", views.service_form, {"kind": "group"}, name="group_add"),
    path("services/groups/<int:pk>/edit/", views.service_form, {"kind": "group"}, name="group_edit"),
    path("services/groups/<int:pk>/delete/", views.service_group_delete, name="group_delete"),
    path("services/groups/<int:pk>/", views.service_group_detail, name="group_detail"),
    path("services/add/", views.service_form, {"kind": "service"}, name="service_add"),
    path("services/<int:pk>/edit/", views.service_form, {"kind": "service"}, name="service_edit"),
    path("services/<int:pk>/delete/", views.service_delete, name="service_delete"),
    path("content/", views.content_home, name="content"),
    path("content/<slug:kind>/", views.content_list, name="content_list"),
    path("content/<slug:kind>/add/", views.content_edit, name="content_add"),
    path("content/<slug:kind>/<int:pk>/edit/", views.content_edit, name="content_edit"),
    path("content/<slug:kind>/<int:pk>/delete/", views.content_delete, name="content_delete"),
    path("settings/", views.settings_view, name="settings"),
    path("blocked-dates/", views.blocked_dates_redirect, name="blocked_dates"),
    path("settings/dates/<int:pk>/delete/", views.blocked_date_delete, name="blocked_date_delete"),
    path("reports/", views.reports, name="reports"),
    path("reports/export.csv", views.report_csv, name="report_csv"),
]
