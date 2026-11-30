"""Addresses of the Part-CAMO and Part-145 procedures (REQ-740 to REQ-779)."""

from django.urls import URLPattern, path

from airworthiness_plus.approval_procedures import views

urlpatterns: list[URLPattern] = [
    path("maintenance-data/inaccuracies/", views.data_inaccuracies, name="data_inaccuracies"),
    path(
        "maintenance-data/inaccuracies/report/",
        views.report_data_inaccuracy,
        name="report_data_inaccuracy",
    ),
    path(
        "maintenance-data/inaccuracies/<uuid:report_id>/",
        views.data_inaccuracy,
        name="data_inaccuracy",
    ),
    path(
        "maintenance-data/inaccuracies/<uuid:report_id>/follow-up/",
        views.follow_up_data_inaccuracy,
        name="follow_up_data_inaccuracy",
    ),
]
