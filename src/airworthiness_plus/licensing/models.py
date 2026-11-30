"""Records of the Part-66 licence route (REQ-710 to REQ-719).

Each record belongs to a person of the organisation (``people.Person``). A
trainee need not have a sign-in: what they and their supervisors signed on
paper is recorded by a user whose roles permit it, and the history says who.
Nothing is deleted. A result, a confirmation or a countersignature, once
recorded, is not altered: the database refuses (``licensing.sql``).
"""

from datetime import date

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import F, Q

from airworthiness_plus.history.models import Record
from airworthiness_plus.organisations.models import Organisation
from airworthiness_plus.people.models import Person
from airworthiness_rules.licensing import MODULES, Category, Route


class HeldCategory(models.TextChoices):
    """Every category and subcategory of a Part-66 licence (66.A.3)."""

    A1 = "A1", "A1"
    A2 = "A2", "A2"
    A3 = "A3", "A3"
    A4 = "A4", "A4"
    B1_1 = "B1.1", "B1.1"
    B1_2 = "B1.2", "B1.2"
    B1_3 = "B1.3", "B1.3"
    B1_4 = "B1.4", "B1.4"
    B2 = "B2", "B2"
    B2L = "B2L", "B2L"
    B3 = "B3", "B3"
    C = "C", "C"
    L1C = "L1C", "L1C"
    L1 = "L1", "L1"
    L2C = "L2C", "L2C"
    L2 = "L2", "L2"
    L3H = "L3H", "L3H"
    L3G = "L3G", "L3G"
    L4H = "L4H", "L4H"
    L4G = "L4G", "L4G"
    L5 = "L5", "L5"


CATEGORY_CHOICES = [(category.value, category.value) for category in Category]
ROUTE_CHOICES = [(route.value, route.value) for route in Route]
EVERY_MODULE = sorted({module for modules in MODULES.values() for module in modules})


class LicenceAim(Record):
    """A person working toward a licence category, and the route of 66.A.30(a) (REQ-710)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="licence_aims")
    category = models.CharField("Category", max_length=8, choices=CATEGORY_CHOICES)
    route = models.CharField("Basic Experience Route", max_length=80, choices=ROUTE_CHOICES)

    class Meta:
        ordering = ["person__full_name", "category", "id"]
        constraints = [
            models.UniqueConstraint(fields=["person", "category"], name="licence_aim_once"),
            models.CheckConstraint(
                condition=Q(category__in=[c.value for c in Category])
                & Q(route__in=[r.value for r in Route]),
                name="licence_aim_category_and_route_known",
            ),
        ]


class CategoryHeld(Record):
    """A category of a Part-66 licence a person holds, and from when (REQ-711)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="categories_held")
    category = models.CharField("Category", max_length=8, choices=HeldCategory.choices)
    licence_number = models.CharField("Licence Number", max_length=40)
    held_since = models.DateField("Held Since")

    class Meta:
        ordering = ["person__full_name", "category", "id"]
        constraints = [
            models.UniqueConstraint(fields=["person", "category"], name="category_held_once"),
            models.CheckConstraint(
                condition=Q(category__in=HeldCategory.values) & ~Q(licence_number=""),
                name="category_held_known_with_a_licence_number",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.category}, {self.licence_number}"


class Examiner(models.TextChoices):
    """Who conducts a basic examination (66.A.25(a))."""

    PART_147 = "Part-147 Organisation", "Part-147 Organisation"
    AUTHORITY = "Civil Aviation Authority", "Civil Aviation Authority"


class ExaminationAttempt(Record):
    """One sitting, or a booking, of one module toward one category (REQ-712).

    A booking has no marks. Its result is recorded once; after that the
    attempt does not change.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="examinations")
    category = models.CharField("Category", max_length=8, choices=CATEGORY_CHOICES)
    module = models.CharField("Module", max_length=3)
    sat_on = models.DateField("Date")
    examiner = models.CharField("Examined By", max_length=30, choices=Examiner.choices)
    examining_organisation = models.CharField(
        "Part-147 Organisation and Approval", max_length=200, blank=True
    )
    after_retraining = models.BooleanField(
        "After Part-147 Retraining in the Failed Subjects", default=False
    )
    multi_choice_mark = models.PositiveSmallIntegerField("Multi-Choice Mark", null=True, blank=True)
    essay_mark = models.PositiveSmallIntegerField("Essay Mark", null=True, blank=True)
    certificate_reference = models.CharField(
        "Certificate of Recognition", max_length=80, blank=True
    )

    class Meta:
        ordering = ["person__full_name", "category", "module", "sat_on", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["person", "category", "module", "sat_on"],
                name="examination_attempt_once_a_day",
            ),
            models.CheckConstraint(
                condition=Q(category__in=[c.value for c in Category])
                & Q(module__in=EVERY_MODULE)
                & Q(examiner__in=Examiner.values)
                & (Q(examiner=Examiner.AUTHORITY) | ~Q(examining_organisation="")),
                name="examination_attempt_known_with_its_examiner",
            ),
            models.CheckConstraint(
                condition=(Q(multi_choice_mark__isnull=True) | Q(multi_choice_mark__lte=100))
                & (Q(essay_mark__isnull=True) | Q(essay_mark__lte=100)),
                name="examination_marks_are_percentages",
            ),
        ]

    @property
    def booked(self) -> bool:
        return self.multi_choice_mark is None and self.essay_mark is None


class ActivityType(models.TextChoices):
    """The activity types of CAP 741 Section 3.1, after Appendix III to Part-66."""

    LOCATION = "Location", "Location"
    TEST = "Functional or Operational Test", "Functional or Operational Test"
    SERVICING = "Service and Ground Handling", "Service and Ground Handling"
    REMOVAL = "Removal or Installation", "Removal or Installation"
    LIST = "Minimum Equipment List", "Minimum Equipment List"
    TROUBLESHOOTING = "Troubleshooting", "Troubleshooting"
    REPAIR = "Repair", "Repair"
    WIRING = "Electrical or Wiring", "Electrical or Wiring"
    MODIFICATION = "Modification", "Modification"


class EmploymentPeriod(Record):
    """One employer of the CAP 741 Employment Record, Section 1.3 (REQ-714).

    Only practical maintenance experience on operating aircraft counts
    toward 66.A.30(a), and only a period the employer has confirmed.
    ``recent_for`` names the categories whose aircraft the work was on, for
    recent experience (66.A.30(d)).
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="employment_periods")
    employer = models.CharField("Employer", max_length=200)
    position = models.CharField("Position in Company", max_length=120)
    duties = models.CharField("Nature of Duties", max_length=300)
    aircraft_types = models.CharField("Types of Aircraft", max_length=300)
    first_day = models.DateField("From")
    last_day = models.DateField("To", null=True, blank=True)
    on_operating_aircraft = models.BooleanField(
        "Practical Maintenance Experience on Operating Aircraft", default=True
    )
    recent_for = ArrayField(
        models.CharField(max_length=8, choices=CATEGORY_CHOICES),
        verbose_name="On Aircraft of the Categories",
        default=list,
        blank=True,
    )
    confirmed_by = models.CharField("Confirmed By", max_length=200, blank=True)
    confirmed_by_position = models.CharField("Their Position", max_length=120, blank=True)
    confirmed_on = models.DateField("Confirmed On", null=True, blank=True)

    class Meta:
        ordering = ["person__full_name", "-first_day", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(employer="") & ~Q(position="") & ~Q(duties=""),
                name="employment_has_employer_position_and_duties",
            ),
            models.CheckConstraint(
                condition=Q(last_day__isnull=True) | Q(last_day__gte=F("first_day")),
                name="employment_ends_after_it_starts",
            ),
            models.CheckConstraint(
                condition=Q(confirmed_on__isnull=True, confirmed_by="", confirmed_by_position="")
                | (
                    Q(confirmed_on__isnull=False, confirmed_on__gte=F("first_day"))
                    & ~Q(confirmed_by="")
                    & ~Q(confirmed_by_position="")
                ),
                name="employment_confirmed_whole_or_not_at_all",
            ),
        ]

    @property
    def confirmed(self) -> bool:
        return self.confirmed_on is not None


class ExperienceEntry(Record):
    """One task of the CAP 741 Maintenance Experience, Section 3.1 (REQ-715, REQ-716).

    The supervisor's name and licence are kept as they stood when the entry
    was recorded. The holder never countersigns their own entry.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="experience_entries")
    done_on = models.DateField("Date")
    aircraft_registration = models.CharField("Aircraft Registration", max_length=16)
    aircraft_type = models.CharField("Aircraft Type", max_length=150)
    ata_chapter = models.PositiveSmallIntegerField("ATA Chapter")
    job_number = models.CharField("Job Number", max_length=80)
    task_detail = models.CharField("Task Detail", max_length=500)
    activity_type = models.CharField("Activity Type", max_length=40, choices=ActivityType.choices)
    supervisor = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="+")
    supervisor_name = models.CharField(max_length=200)
    supervisor_licence = models.CharField(max_length=200)
    countersigned_on = models.DateField("Countersigned On", null=True, blank=True)

    class Meta:
        ordering = ["person__full_name", "-done_on", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(aircraft_registration="")
                & ~Q(aircraft_type="")
                & ~Q(job_number="")
                & ~Q(task_detail="")
                & Q(ata_chapter__gte=1, ata_chapter__lte=99)
                & Q(activity_type__in=ActivityType.values),
                name="experience_entry_is_complete",
            ),
            models.CheckConstraint(
                condition=~Q(supervisor=F("person")),
                name="experience_entry_not_supervised_by_its_holder",
            ),
            models.CheckConstraint(
                condition=Q(countersigned_on__isnull=True) | Q(countersigned_on__gte=F("done_on")),
                name="experience_entry_countersigned_after_the_task",
            ),
        ]

    @property
    def chapter_text(self) -> str:
        return f"{self.ata_chapter:02d}"


# Type training and on the job training (REQ-720 to REQ-729)


class TypeCategory(models.TextChoices):
    """The categories type training and type ratings are for (66.A.45(a), Appendix III)."""

    B1_1 = "B1.1", "B1.1"
    B1_2 = "B1.2", "B1.2"
    B1_3 = "B1.3", "B1.3"
    B1_4 = "B1.4", "B1.4"
    B2 = "B2", "B2"
    C = "C", "C"


class AircraftGroup(models.TextChoices):
    """The groups of 66.A.5 that decide which routes a type rating may take."""

    GROUP_1 = "Group 1", "Group 1"
    GROUP_2 = "Group 2", "Group 2"
    GROUP_3 = "Group 3", "Group 3"


class TypeCourse(Record):
    """A type course of Appendix III: its theory, examination and practical element (REQ-720).

    Recorded when it is booked; its results are added as they come. Once its
    certificate of recognition is recorded nothing of it changes.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="type_courses")
    type_rating = models.CharField("Type Rating", max_length=150)
    category = models.CharField("Category", max_length=8, choices=TypeCategory.choices)
    aircraft_group = models.CharField(
        "Aircraft Group", max_length=10, choices=AircraftGroup.choices
    )
    provider = models.CharField("Part-147 Organisation and Approval", max_length=200)
    theory_starts_on = models.DateField("Theory From")
    theory_ends_on = models.DateField("Theory To")
    attendance_percent = models.PositiveSmallIntegerField("Attendance", null=True, blank=True)
    examination_on = models.DateField("Examination", null=True, blank=True)
    examination_mark = models.PositiveSmallIntegerField("Examination Mark", null=True, blank=True)
    practical_starts_on = models.DateField("Practical From", null=True, blank=True)
    practical_ends_on = models.DateField("Practical To", null=True, blank=True)
    practical_assessed_on = models.DateField("Practical Assessed", null=True, blank=True)
    practical_assessor = models.CharField("Designated Assessor", max_length=200, blank=True)
    certificate_reference = models.CharField(
        "Certificate of Recognition", max_length=80, blank=True
    )
    certificate_on = models.DateField("Certificate Issued", null=True, blank=True)

    class Meta:
        ordering = ["person__full_name", "theory_starts_on", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(type_rating="")
                & ~Q(provider="")
                & Q(category__in=TypeCategory.values)
                & Q(aircraft_group__in=AircraftGroup.values)
                & Q(theory_ends_on__gte=F("theory_starts_on")),
                name="type_course_is_complete_and_in_order",
            ),
            models.CheckConstraint(
                condition=(Q(attendance_percent__isnull=True) | Q(attendance_percent__lte=100))
                & (Q(examination_mark__isnull=True) | Q(examination_mark__lte=100))
                & (
                    Q(practical_ends_on__isnull=True)
                    | Q(practical_ends_on__gte=F("practical_starts_on"))
                ),
                name="type_course_marks_and_practical_in_order",
            ),
            models.CheckConstraint(
                condition=Q(certificate_on__isnull=True, certificate_reference="")
                | (Q(certificate_on__isnull=False) & ~Q(certificate_reference="")),
                name="type_course_certificate_whole_or_not_at_all",
            ),
        ]


class TypeExamination(Record):
    """A type examination in place of type training, Group 2 or 3 only (REQ-722).

    66.A.45(d); Appendix III Section 5. The examiner was not involved in the
    applicant's training (5(h)3). Recorded with its result and not changed.
    """

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="type_examinations")
    type_rating = models.CharField("Type Rating", max_length=150)
    category = models.CharField("Category", max_length=8, choices=TypeCategory.choices)
    aircraft_group = models.CharField(
        "Aircraft Group", max_length=10, choices=AircraftGroup.choices
    )
    sat_on = models.DateField("Date")
    examiner = models.CharField("Examined By", max_length=30, choices=Examiner.choices)
    examining_organisation = models.CharField(
        "Part-147 Organisation and Approval", max_length=200, blank=True
    )
    passed = models.BooleanField("Passed")
    report_reference = models.CharField("Examiner's Report", max_length=80)

    class Meta:
        ordering = ["person__full_name", "type_rating", "sat_on", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["person", "type_rating", "category", "sat_on"],
                name="type_examination_once_a_day",
            ),
            models.CheckConstraint(
                condition=Q(aircraft_group__in=[AircraftGroup.GROUP_2, AircraftGroup.GROUP_3])
                & ~Q(type_rating="")
                & ~Q(report_reference="")
                & (Q(examiner=Examiner.AUTHORITY) | ~Q(examining_organisation="")),
                name="type_examination_for_groups_2_and_3_with_its_report",
            ),
        ]


class DesignationRole(models.TextChoices):
    """The two roles of on the job training the organisation designates (Appendix III Section 6)."""

    MENTOR = "Mentor", "Mentor"
    ASSESSOR = "Assessor", "Assessor"


class TrainingDesignation(Record):
    """A person designated by the organisation as a mentor or an assessor (REQ-724)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="designations")
    role = models.CharField("Role", max_length=10, choices=DesignationRole.choices)
    designated_on = models.DateField("Designated From")
    reference = models.CharField("Exposition Reference", max_length=120)
    ended_on = models.DateField("Ended", null=True, blank=True)

    class Meta:
        ordering = ["role", "person__full_name", "designated_on", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(role__in=DesignationRole.values) & ~Q(reference=""),
                name="designation_has_a_role_and_a_reference",
            ),
            models.CheckConstraint(
                condition=Q(ended_on__isnull=True) | Q(ended_on__gte=F("designated_on")),
                name="designation_ends_after_it_starts",
            ),
        ]

    def in_force_on(self, on: date) -> bool:
        return self.designated_on <= on and (self.ended_on is None or on <= self.ended_on)


class ProgrammeKind(models.TextChoices):
    """A task logbook for on the job training, or for the practical experience of 66.A.45(d)."""

    ON_THE_JOB = "On the Job Training", "On the Job Training"
    PRACTICAL = "Practical Experience", "Practical Experience"


class TaskProgramme(Record):
    """A programme of tasks for one person, one type rating and one category (REQ-725)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="task_programmes")
    kind = models.CharField("Programme", max_length=30, choices=ProgrammeKind.choices)
    type_rating = models.CharField("Type Rating", max_length=150)
    category = models.CharField("Category", max_length=8, choices=TypeCategory.choices)
    reference = models.CharField("Programme Reference", max_length=120)
    tasks_required = models.PositiveSmallIntegerField("Tasks Required")
    location = models.CharField("Location", max_length=200)
    mentor = models.ForeignKey(
        Person, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    assessor = models.ForeignKey(
        Person, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    attempt_number = models.PositiveIntegerField(default=1)
    recommended_on = models.DateField("Mentor Recommendation", null=True, blank=True)

    class Meta:
        ordering = ["person__full_name", "type_rating", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["person", "kind", "type_rating", "category", "attempt_number"],
                name="task_programme_attempt_once",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=ProgrammeKind.values)
                & ~Q(type_rating="")
                & ~Q(reference="")
                & ~Q(location="")
                & Q(tasks_required__gte=1),
                name="task_programme_is_complete",
            ),
            models.CheckConstraint(
                condition=Q(kind=ProgrammeKind.PRACTICAL)
                | (Q(mentor__isnull=False, assessor__isnull=False) & ~Q(person=F("mentor"))),
                name="on_the_job_training_has_its_mentor_and_assessor",
            ),
        ]


class TaskRecord(Record):
    """One task of a programme, signed by the trainee and countersigned (REQ-726)."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    programme = models.ForeignKey(TaskProgramme, on_delete=models.PROTECT, related_name="tasks")
    done_on = models.DateField("Date")
    aircraft_registration = models.CharField("Aircraft Registration", max_length=16)
    task = models.CharField("Task", max_length=300)
    job_card = models.CharField("Job Card or Work Package", max_length=80)
    supervisor = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="+")
    supervisor_name = models.CharField(max_length=200)
    supervisor_licence = models.CharField(max_length=200)
    countersigned_on = models.DateField("Countersigned On", null=True, blank=True)

    class Meta:
        ordering = ["programme", "-done_on", "id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(aircraft_registration="") & ~Q(task="") & ~Q(job_card=""),
                name="task_record_is_complete",
            ),
            models.CheckConstraint(
                condition=Q(countersigned_on__isnull=True) | Q(countersigned_on__gte=F("done_on")),
                name="task_record_countersigned_after_the_task",
            ),
        ]


class FinalAssessment(Record):
    """The final assessment of a completed on the job training (REQ-727). Not changed."""

    organisation = models.ForeignKey(Organisation, on_delete=models.PROTECT, related_name="+")
    programme = models.ForeignKey(
        TaskProgramme, on_delete=models.PROTECT, related_name="assessments"
    )
    assessed_on = models.DateField("Assessed On")
    assessor = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="+")
    assessor_name = models.CharField(max_length=200)
    passed = models.BooleanField("Passed")
    additional_training = models.BooleanField(
        "After Additional Training and a New Mentor Recommendation", default=False
    )
    note = models.CharField("Note", max_length=300, blank=True)

    class Meta:
        ordering = ["programme", "assessed_on", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["programme", "assessed_on"], name="final_assessment_once_a_day"
            ),
        ]


class TrainingRules(Record):
    """The organisation's own rules for on the job training (REQ-729, decision 6).

    None of these numbers is in the UK text; the defaults are the board's.
    """

    organisation = models.OneToOneField(
        Organisation, on_delete=models.PROTECT, related_name="training_rules"
    )
    mentor_years = models.PositiveSmallIntegerField(
        "Mentor Has Held the Category, Years", default=1
    )
    assessor_years = models.PositiveSmallIntegerField(
        "Assessor Has Held the Category, Years", default=3
    )
    assessor_may_be_mentor = models.BooleanField(
        "The Assessor May Be the Trainee's Mentor", default=False
    )
    retake_months = models.PositiveSmallIntegerField(
        "Months Before a Failed Final Assessment Is Taken Again", default=3
    )
    earlier_with_training = models.BooleanField(
        "Sooner After Additional Training and a New Mentor Recommendation", default=True
    )
    failures_before_repeat = models.PositiveSmallIntegerField(
        "Failures After Which the Whole Training Is Repeated", default=3
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(mentor_years__lte=20)
                & Q(assessor_years__lte=20)
                & Q(retake_months__gte=1, retake_months__lte=24)
                & Q(failures_before_repeat__gte=1, failures_before_repeat__lte=10),
                name="training_rules_within_limits",
            ),
        ]
