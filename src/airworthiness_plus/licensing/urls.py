"""Addresses of the Aircraft Maintenance Licence section, added to the root ``urls.py``."""

from django.urls import URLPattern, path

from airworthiness_plus.licensing import views

urlpatterns: list[URLPattern] = [
    path("training/licence/", views.basic_examinations, name="basic_examinations"),
    path("training/licence/aims/add/", views.record_licence_aim, name="record_licence_aim"),
    path(
        "training/licence/categories-held/add/",
        views.record_category_held,
        name="record_category_held",
    ),
    path(
        "training/licence/examinations/add/",
        views.record_examination,
        name="record_examination",
    ),
    path(
        "training/licence/examinations/<uuid:attempt_id>/result/",
        views.record_examination_result,
        name="record_examination_result",
    ),
    path("training/licence/logbook/", views.experience_logbook, name="experience_logbook"),
    path(
        "training/licence/logbook/employment/add/",
        views.record_employment,
        name="record_employment",
    ),
    path(
        "training/licence/logbook/employment/<uuid:period_id>/confirm/",
        views.confirm_employment,
        name="confirm_employment",
    ),
    path(
        "training/licence/logbook/employment/<uuid:period_id>/end/",
        views.end_employment,
        name="end_employment",
    ),
    path(
        "training/licence/logbook/entries/add/",
        views.record_experience_entry,
        name="record_experience_entry",
    ),
    path(
        "training/licence/logbook/entries/<uuid:entry_id>/countersign/",
        views.countersign_experience_entry,
        name="countersign_experience_entry",
    ),
    path(
        "training/licence/logbook/<uuid:person_id>/application/",
        views.experience_logbook_application,
        name="experience_logbook_application",
    ),
    path(
        "training/licence/logbook/<uuid:person_id>/application.csv",
        views.experience_logbook_csv,
        name="experience_logbook_csv",
    ),
    path("training/licence/type-training/", views.type_training, name="type_training"),
    path(
        "training/licence/type-training/courses/add/",
        views.record_type_course,
        name="record_type_course",
    ),
    path(
        "training/licence/type-training/courses/<uuid:course_id>/results/",
        views.record_course_results,
        name="record_course_results",
    ),
    path(
        "training/licence/type-training/examinations/add/",
        views.record_type_examination,
        name="record_type_examination",
    ),
]
