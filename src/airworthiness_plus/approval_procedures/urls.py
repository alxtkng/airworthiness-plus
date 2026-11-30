"""Addresses of the Part-CAMO and Part-145 procedures (REQ-740 to REQ-779)."""

from django.urls import URLPattern, path

from airworthiness_plus.approval_procedures import views

urlpatterns: list[URLPattern] = [
    path(
        "documentation/procedures-by-approval/",
        views.procedures_by_approval,
        name="procedures_by_approval",
    ),
    path("engineering/designs/", views.designs, name="designs"),
    path("engineering/designs/record/", views.record_design, name="record_design"),
    path("engineering/designs/<uuid:record_id>/", views.design, name="design"),
    path(
        "engineering/designs/<uuid:record_id>/progress/",
        views.progress_design,
        name="progress_design",
    ),
    path("management/concessions/", views.concessions, name="concessions"),
    path("management/concessions/record/", views.record_concession, name="record_concession"),
    path("management/concessions/<uuid:record_id>/", views.concession, name="concession"),
    path(
        "management/concessions/<uuid:record_id>/progress/",
        views.progress_concession,
        name="progress_concession",
    ),
    path("planning/external-teams/", views.external_teams, name="external_teams"),
    path(
        "planning/external-teams/record/", views.record_external_team, name="record_external_team"
    ),
    path("planning/external-teams/<uuid:record_id>/", views.external_team, name="external_team"),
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
