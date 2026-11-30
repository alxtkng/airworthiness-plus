"""Every form that takes or sets a credential (REQ-780 to REQ-789).

What a password manager, a browser and a screen reader are told about each
field, and what a refusal says. The sources are in design-system/Decisions.md,
Standards. The people are those of design-system/SampleData.md. Passwords are
made afresh for each run.
"""

import re
import secrets
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from django.http import HttpResponse
from django.test import Client

from airworthiness_plus.accounts import passwords, sign_in, users
from airworthiness_plus.accounts.models import AccessEntry, User
from airworthiness_plus.accounts.roles import Role
from airworthiness_plus.accounts.user_forms import ChangePasswordForm
from airworthiness_plus.history.session import working_for
from tests.conftest import as_owner
from tests.support import Sample, page, post, signed_in
from tests.test_sign_in import Clock, code_now, give_password
from tests.test_users import FIRST, NEW, SECOND, sign_in_with

pytestmark = pytest.mark.django_db

SOURCE = Path(__file__).parent.parent / "src" / "airworthiness_plus"
# What Chrome put in the code field on 30 November 2026: an email address of 23 characters.
EMAIL = "someone@elsewhere.tests"
CODE_LABEL = "Code From Your Authenticator Application"


class Fields(HTMLParser):
    """The controls of a page in the order they are written, and the text of each identifier."""

    def __init__(self) -> None:
        super().__init__()
        self.controls: list[dict[str, str | None]] = []
        self.text: dict[str, str] = {}
        self._open: list[tuple[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        if tag == "input":
            self.controls.append(found)
            return
        if tag not in ("br", "meta", "link", "img", "hr"):
            self._open.append((tag, found.get("id")))

    def handle_endtag(self, tag: str) -> None:
        while self._open:
            if self._open.pop()[0] == tag:
                break

    def handle_data(self, data: str) -> None:
        for _, identifier in self._open:
            if identifier:
                self.text[identifier] = self.text.get(identifier, "") + data


def fields(body: str) -> Fields:
    found = Fields()
    found.feed(body)
    return found


def control(body: str, identifier: str) -> dict[str, str | None]:
    matching = [one for one in fields(body).controls if one.get("id") == identifier]
    assert len(matching) == 1, identifier
    return matching[0]


def described(body: str, identifier: str) -> str:
    """Return the words a screen reader reads with a field: what its ``aria-describedby`` names."""
    parsed = fields(body)
    names = (control(body, identifier).get("aria-describedby") or "").split()
    return " ".join(" ".join(parsed.text[name].split()) for name in names)


def summary(body: str) -> str:
    """Return the words of the summary at the top of a form sent back."""
    found = re.search(r"<div class=\"error-summary\".*?</div>", body, re.DOTALL)
    assert found is not None, "no summary"
    assert "There Is a Problem" in found.group(0)
    return " ".join(re.sub(r"<[^>]+>", " ", found.group(0)).split())


def is_a_code_field(found: dict[str, str | None]) -> None:
    """REQ-783. The one-time code: its purpose, a number pad, and a shape of 6 digits."""
    assert found["name"] == "code"
    assert found["type"] == "text"
    assert found["autocomplete"] == "one-time-code"
    assert found["inputmode"] == "numeric"
    pattern = re.compile(str(found["pattern"]))
    for accepted in ("494223", "494 223", " 494223 "):
        assert pattern.fullmatch(accepted), accepted
    for refused in ("49422", "4942233", "49422a", EMAIL):
        assert not pattern.fullmatch(refused), refused
    # Room for the 6 digits and the spaces an authenticator shows between them.
    assert 7 <= int(str(found["maxlength"])) <= 12
    assert "required" in found
    assert found["autocapitalize"] == "none"
    assert found["spellcheck"] == "false"


def failures(user: User) -> list[str]:
    with as_owner():
        return [
            entry.detail
            for entry in AccessEntry.objects.filter(user_id=user.pk, kind="Sign-In Failed")
        ]


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    moving = Clock()
    monkeypatch.setattr(sign_in, "current_time", moving.read)
    return moving


@pytest.fixture
def new_user(sample: Sample) -> User:
    """A user added by the Administrator with a first password."""
    with working_for(sample.ours.id, sample.administrator.id):
        return users.add_user(
            organisation=sample.ours,
            username=NEW,
            full_name="[New Person]",
            roles=[Role.PLANNING_AND_RECORDS],
            password=FIRST,
        )


def change(client: Client, **values: str) -> HttpResponse:
    return post(client, "/account/password/", **values)


@pytest.fixture
def stale(new_user: User, clock: Clock) -> Client:
    """The new user, past their first password, signed in more than 5 minutes ago."""
    client = Client()
    sign_in_with(client, clock, NEW, FIRST)
    assert change(client, current=FIRST, new=SECOND, again=SECOND).status_code == 302
    clock.advance(minutes=6)
    return client


# What each form tells the browser


def test_sign_in_names_the_user_name_and_the_current_password() -> None:
    """REQ-780, REQ-781. WCAG 2.2 SC 1.3.5; WHATWG HTML, Autofill."""
    body = page(Client(), "/sign-in/")
    username = control(body, "username")
    assert (username["name"], username["autocomplete"]) == ("username", "username")
    password = control(body, "password")
    assert (password["name"], password["type"]) == ("password", "password")
    assert password["autocomplete"] == "current-password"
    order = [one.get("id") for one in fields(body).controls]
    assert order.index("username") < order.index("password")


def test_the_code_pages_name_the_one_time_code(sample: Sample, new_user: User) -> None:
    """REQ-783. Set Up Authenticator and Authenticator Code."""
    client = Client()
    assert give_password(client, NEW, FIRST)["Location"] == "/sign-in/set-up/"
    is_a_code_field(control(page(client, "/sign-in/set-up/"), "code"))
    returning = Client()
    with as_owner():
        User.objects.filter(pk=new_user.pk).update(second_factor_confirmed=True)
    assert give_password(returning, NEW, FIRST)["Location"] == "/sign-in/code/"
    body = page(returning, "/sign-in/code/")
    is_a_code_field(control(body, "code"))
    # The code is the only thing asked for: nothing here can be taken for a user name.
    shown = [one for one in fields(body).controls if one.get("type") != "hidden"]
    assert [one["id"] for one in shown] == ["code"]
    assert described(body, "code") == "6 Digits"


def test_change_password_gives_the_user_name_and_names_each_password(
    sample: Sample, new_user: User, clock: Clock
) -> None:
    """REQ-780 to REQ-782. Chromium, Password Form Styles: the user name is in the form
    that sets a password, so the password manager saves it against the right account."""
    client = Client()
    sign_in_with(client, clock, NEW, FIRST)
    body = page(client, "/account/password/")
    name = control(body, "account-user-name")
    assert (name["value"], name["autocomplete"], name["type"]) == (NEW, "username", "text")
    assert "readonly" in name
    assert 'for="account-user-name">User Name</label>' in body
    current = control(body, "id_current")
    assert (current["name"], current["type"]) == ("current", "password")
    assert current["autocomplete"] == "current-password"
    for identifier, called in (("id_new", "new"), ("id_again", "again")):
        new = control(body, identifier)
        assert (new["name"], new["type"]) == (called, "password")
        assert new["autocomplete"] == "new-password"
        assert new["minlength"] == "12"
    expected_rules = "minlength: 12; allowed: unicode;"
    assert control(body, "id_new")["passwordrules"] == expected_rules
    shown = [one["id"] for one in fields(body).controls if one.get("type") != "hidden"]
    assert shown[:4] == ["account-user-name", "id_current", "id_new", "id_again"]
    # No password is written into the page, and none is cut short without a word.
    for identifier in ("id_current", "id_new", "id_again"):
        assert "value" not in control(body, identifier)
        assert "maxlength" not in control(body, identifier)
    # Just signed in, no code is asked for.
    assert "id_code" not in shown
    clock.advance(minutes=6)
    body = page(client, "/account/password/")
    is_a_code_field(control(body, "id_code"))
    shown = [one["id"] for one in fields(body).controls if one.get("type") != "hidden"]
    assert shown[:5] == ["account-user-name", "id_current", "id_new", "id_again", "id_code"]


def test_the_password_rules_on_the_page_are_the_rules_that_are_checked(
    sample: Sample, new_user: User, clock: Clock, settings: Any
) -> None:
    """REQ-784. The length, password rules and help follow AUTH_PASSWORD_VALIDATORS."""
    client = Client()
    sign_in_with(client, clock, NEW, FIRST)
    body = page(client, "/account/password/")
    rules = described(body, "id_new")
    assert "At Least 12 Characters" in rules
    assert "Not a Common Password" in rules
    assert "Not Like Your User Name" in rules
    assert "name of the product, the regulator or your organisation" in rules
    assert passwords.minimum_length() == 12
    validators = list(settings.AUTH_PASSWORD_VALIDATORS)
    settings.AUTH_PASSWORD_VALIDATORS = [
        {
            "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
            "OPTIONS": {"min_length": 15},
        }
    ]
    body = page(client, "/account/password/")
    assert control(body, "id_new")["minlength"] == "15"
    assert control(body, "id_again")["minlength"] == "15"
    expected_rules = "minlength: 15; allowed: unicode;"
    assert control(body, "id_new")["passwordrules"] == expected_rules
    assert described(body, "id_new") == "At Least 15 Characters"
    settings.AUTH_PASSWORD_VALIDATORS = validators


def test_the_prompt_to_verify_again_gives_the_user_name(
    sample: Sample, new_user: User, stale: Client
) -> None:
    """REQ-780, REQ-781, REQ-783. Password and code, or the code alone."""
    body = post(stale, "/account/passkeys/").content.decode()
    name = control(body, "account-user-name")
    assert (name["value"], name["autocomplete"]) == (NEW, "username")
    assert "readonly" in name
    # It is shown and not sent, so it cannot be mistaken for a value of the action.
    assert "name" not in name
    password = control(body, "verification-password")
    assert (password["name"], password["type"]) == ("verification_password", "password")
    assert password["autocomplete"] == "current-password"
    is_a_code_field(control(body, "code"))
    shown = [one["id"] for one in fields(body).controls if one.get("type") != "hidden"]
    assert shown == ["account-user-name", "verification-password", "code"]
    # The code alone: ending the user's other sessions.
    body = post(stale, "/account/sessions/").content.decode()
    is_a_code_field(control(body, "code"))
    assert 'type="password"' not in body


def test_adding_a_user_asks_for_no_password_and_is_not_filled_with_the_administrators(
    sample: Sample,
) -> None:
    """REQ-785. The user name on the Users page is another person's: the browser leaves it."""
    body = page(signed_in(sample.administrator), "/users/")
    assert 'type="password"' not in body
    assert control(body, "id_username")["autocomplete"] == "off"
    assert control(body, "id_full_name")["autocomplete"] == "off"


def test_nothing_stops_a_paste_or_a_password_manager() -> None:
    """REQ-786. OWASP ASVS 5.0, 6.2.7. No page and no script listens for a paste."""
    written = list((SOURCE / "accounts" / "templates").rglob("*.html"))
    written += list((SOURCE / "interface" / "static" / "interface").glob("*.js"))
    written.append(SOURCE / "interface" / "templates" / "base.html")
    assert len(written) > 10
    for one in written:
        text = one.read_text(encoding="utf-8").lower()
        for stopped in ("onpaste", "oncopy", "oncut", "ondrop", '"paste"', "'paste'", "clipboard"):
            assert stopped not in text, (one.name, stopped)
    # A password field is never switched off for the password manager.
    for one in (SOURCE / "accounts" / "templates").rglob("*.html"):
        for field in fields(one.read_text(encoding="utf-8")).controls:
            if field.get("type") == "password":
                assert field.get("autocomplete") in ("current-password", "new-password"), one.name
                assert "readonly" not in field


# What the form does with a code


def test_spaces_in_a_code_are_removed_and_a_code_too_long_is_refused_by_name() -> None:
    """REQ-783, REQ-787. The form itself, with no database."""
    given = {"current": "a", "new": "b", "again": "b"}
    form = ChangePasswordForm({**given, "code": " 494 223 "}, code_needed=True)
    assert form.is_valid()
    assert form.cleaned_data["code"] == "494223"
    form = ChangePasswordForm({**given, "code": EMAIL}, code_needed=True)
    assert not form.is_valid()
    assert form.errors == {"code": ["A Code Is 6 Digits"]}
    # Where no code is asked for, none is read.
    form = ChangePasswordForm({**given, "code": EMAIL}, code_needed=False)
    assert form.is_valid()
    assert "code" not in form.cleaned_data


def test_an_email_address_in_the_code_field_is_refused_by_name(
    sample: Sample, new_user: User, stale: Client
) -> None:
    """REQ-787. The fault of 30 November 2026: the browser filled the code field with an
    email address, and the page said Give the Current Password and the New Password Twice."""
    third = secrets.token_urlsafe(18)
    assert len(EMAIL) == 23
    refused = change(stale, current=SECOND, new=third, again=third, code=EMAIL)
    body = refused.content.decode()
    assert refused.status_code == 200
    assert "Give the Current Password and the New Password Twice" not in body
    assert summary(body) == f"There Is a Problem {CODE_LABEL}, A Code Is 6 Digits"
    assert 'href="#id_code"' in body
    code = control(body, "id_code")
    assert code["aria-invalid"] == "true"
    assert "A Code Is 6 Digits" in described(body, "id_code")
    # Only the code field is in error.
    for identifier in ("id_current", "id_new", "id_again"):
        assert "aria-invalid" not in control(body, identifier)
    # Nothing typed is written back: not the passwords, and not what was in the code field.
    for secret in (SECOND, third, EMAIL):
        assert secret not in body
    assert "value" not in code
    assert control(body, "account-user-name")["value"] == NEW
    # Nothing was changed, and nothing was entered in the access log, as before.
    assert failures(new_user) == []
    with as_owner():
        assert User.objects.get(pk=new_user.pk).check_password(SECOND)


def test_a_code_typed_with_a_space_is_accepted(
    sample: Sample, new_user: User, stale: Client, clock: Clock
) -> None:
    """REQ-783. As an authenticator application shows it: 494 223."""
    third = secrets.token_urlsafe(18)
    code = code_now(NEW, clock)
    spaced = f"{code[:3]} {code[3:]}"
    done = change(stale, current=SECOND, new=third, again=third, code=spaced)
    assert (done.status_code, done["Location"]) == (302, "/dashboard/")
    # At sign-in as well.
    clock.advance(seconds=31)
    client = Client()
    assert give_password(client, NEW, third)["Location"] == "/sign-in/code/"
    code = code_now(NEW, clock)
    signed = post(client, "/sign-in/code/", code=f" {code[:3]} {code[3:]} ")
    assert (signed.status_code, signed["Location"]) == (302, "/dashboard/")
    # And where a code alone is asked for again.
    clock.advance(minutes=6)
    code = code_now(NEW, clock)
    ended = post(client, "/account/sessions/", code=f"{code[:3]} {code[3:]}")
    assert (ended.status_code, ended["Location"]) == (302, "/account/password/")


# What a refusal says


def test_each_refusal_of_a_change_of_password_names_its_field(
    sample: Sample, new_user: User, stale: Client, clock: Clock
) -> None:
    """REQ-787, REQ-788. WCAG 2.2 SC 3.3.1: the field in error is identified and the error
    is described in text. Each message is read with its field, and a summary leads."""
    third = secrets.token_urlsafe(18)
    other = secrets.token_urlsafe(18)
    code = code_now(NEW, clock)
    refusals = [
        (
            {"current": other, "new": third, "again": third},
            "id_current",
            "Current Password",
            "The Current Password Is Not Right",
        ),
        (
            {"current": SECOND, "new": third, "again": other},
            "id_again",
            "New Password Again",
            "The Two New Passwords Differ",
        ),
        (
            {"current": SECOND, "new": "short", "again": "short"},
            "id_new",
            "New Password",
            "This password is too short. It must contain at least 12 characters.",
        ),
        (
            {"current": SECOND, "new": SECOND, "again": SECOND},
            "id_new",
            "New Password",
            "The New Password Is the Same as the Current One",
        ),
        ({"current": SECOND, "new": third}, "id_again", "New Password Again", "Not Given"),
    ]
    for values, identifier, label, message in refusals:
        body = change(stale, **values, code=code).content.decode()
        assert summary(body) == f"There Is a Problem {label}, {message}", message
        assert f'href="#{identifier}"' in body
        assert control(body, identifier)["aria-invalid"] == "true"
        assert message in described(body, identifier)
        others = {"id_current", "id_new", "id_again", "id_code"} - {identifier}
        for untouched in others:
            assert "aria-invalid" not in control(body, untouched), (message, untouched)
        for secret in (*values.values(), code):
            assert f'value="{secret}"' not in body
        assert control(body, "account-user-name")["value"] == NEW
        # The code was not used up, so the next attempt can use it.
    wrong = change(stale, current=SECOND, new=third, again=third, code="000 000")
    body = wrong.content.decode()
    message = "The Code From Your Authenticator Application Is Not Right"
    assert summary(body) == f"There Is a Problem {CODE_LABEL}, {message}"
    assert message in described(body, "id_code")
    assert failures(new_user) == ["Wrong Code at a Change of Password"]
    done = change(stale, current=SECOND, new=third, again=third, code=code)
    assert (done.status_code, done["Location"]) == (302, "/dashboard/")


def test_two_fields_in_error_are_both_named(sample: Sample, new_user: User, stale: Client) -> None:
    """REQ-787. Everything the form itself can tell is told at once."""
    body = change(stale, current="", new="", again="", code=EMAIL).content.decode()
    found = summary(body)
    for label in ("Current Password", "New Password", "New Password Again", CODE_LABEL):
        assert f"{label}, " in found
    assert failures(new_user) == []


def test_a_refused_sign_in_does_not_say_which_field_was_wrong(
    sample: Sample, new_user: User
) -> None:
    """REQ-788. OWASP ASVS 5.0, 6.3.8. One message, read with both fields; an unknown
    user name and a wrong password give the same page."""
    wrong = secrets.token_urlsafe(18)
    known = give_password(Client(), NEW, wrong).content.decode()
    unknown = give_password(Client(), "nobody@your-organisation.example", wrong).content.decode()
    token = re.compile(r'name="csrfmiddlewaretoken" value="[^"]+"')
    assert token.sub("", known) == token.sub("", unknown)
    assert summary(known) == "There Is a Problem User Name or Password Not Accepted"
    for identifier in ("username", "password"):
        assert described(known, identifier) == "Error, User Name or Password Not Accepted"
        assert control(known, identifier)["aria-invalid"] == "true"
        assert "value" not in control(known, identifier)
    assert wrong not in known
    # Before anything is refused, nothing is marked.
    fresh = page(Client(), "/sign-in/")
    assert "aria-invalid" not in fresh
    assert "error-summary" not in fresh


def test_a_refused_code_is_read_with_the_code_field(
    sample: Sample, new_user: User, clock: Clock
) -> None:
    """REQ-787. Set Up Authenticator and Authenticator Code."""
    client = Client()
    assert give_password(client, NEW, FIRST)["Location"] == "/sign-in/set-up/"
    page(client, "/sign-in/set-up/")
    for path in ("/sign-in/set-up/", "/sign-in/code/"):
        if path == "/sign-in/code/":
            clock.advance(seconds=31)
            assert post(client, "/sign-in/set-up/", code=code_now(NEW, clock)).status_code == 302
            client = Client()
            assert give_password(client, NEW, FIRST)["Location"] == path
        body = post(client, path, code="000000").content.decode()
        assert summary(body) == f"There Is a Problem {CODE_LABEL}, Code Not Accepted"
        assert 'href="#code"' in body
        assert described(body, "code") == "6 Digits Error, Code Not Accepted"
        assert control(body, "code")["aria-invalid"] == "true"
        assert "value" not in control(body, "code")


def test_a_refusal_to_verify_again_does_not_say_which_was_wrong(
    sample: Sample, new_user: User, stale: Client, clock: Clock
) -> None:
    """REQ-788. Password and code are refused with one message, read with both fields."""
    wrong = secrets.token_urlsafe(18)
    message = "Password or Authenticator Code Is Not Right"
    wrong_password = post(
        stale, "/account/passkeys/", verification_password=wrong, code=code_now(NEW, clock)
    ).content.decode()
    wrong_code = post(
        stale, "/account/passkeys/", verification_password=SECOND, code="000000"
    ).content.decode()
    token = re.compile(r'name="csrfmiddlewaretoken" value="[^"]+"')
    assert token.sub("", wrong_password) == token.sub("", wrong_code)
    assert summary(wrong_code) == f"There Is a Problem {message}"
    assert described(wrong_code, "verification-password") == f"Error, {message}"
    assert described(wrong_code, "code") == f"6 Digits Error, {message}"
    for secret in (wrong, SECOND):
        assert secret not in wrong_password + wrong_code
    # The code alone.
    alone = post(stale, "/account/sessions/", code="000000").content.decode()
    message = "The Code From Your Authenticator Application Is Not Right"
    assert summary(alone) == f"There Is a Problem {CODE_LABEL}, {message}"
    assert described(alone, "code") == f"6 Digits Error, {message}"


def test_administrator_reset_names_the_target_and_reverification_names_the_actor(
    sample: Sample, new_user: User, clock: Clock
) -> None:
    admin = signed_in(sample.administrator)
    body = page(admin, "/users/")
    account = control(body, f"reset-user-name-{new_user.pk}")
    assert account["value"] == NEW and account["autocomplete"] == "username"
    assert "readonly" in account and "name" not in account
    clock.advance(minutes=6)
    for action in ("password", "second-factor"):
        prompt = post(admin, f"/users/{new_user.pk}/{action}/").content.decode()
        assert control(prompt, "account-user-name")["value"] == sample.administrator.username


def test_passkey_controls_describe_the_result(sample: Sample) -> None:
    registration = page(signed_in(sample.administrator), "/account/passkeys/")
    assert control(registration, "passkey-name")["autocomplete"] == "off"
    for body, action in ((registration, "register"), (page(Client(), "/sign-in/"), "sign-in")):
        assert re.search(
            rf'<button[^>]*data-passkey="{action}"[^>]*aria-describedby="passkey-message"', body
        )
        assert 'id="passkey-message"' in body


def test_short_malformed_code_still_counts_as_a_failed_attempt(
    sample: Sample, new_user: User, stale: Client
) -> None:
    """The six-digit hint must not bypass the attempt accounting on a form previously accepted."""
    new = secrets.token_urlsafe(18)
    body = change(stale, current=SECOND, new=new, again=new, code="not-a-code").content.decode()
    assert "A Code Is 6 Digits" in described(body, "id_code")
    assert failures(new_user) == ["Wrong Code at a Change of Password"]


def test_account_hint_cannot_change_whose_password_is_set(
    sample: Sample, new_user: User, clock: Clock
) -> None:
    client = Client()
    sign_in_with(client, clock, NEW, FIRST)
    account = control(page(client, "/account/password/"), "account-user-name")
    assert account["name"] == "username"
    done = change(
        client, current=FIRST, new=SECOND, again=SECOND, username=sample.administrator.username
    )
    assert done.status_code == 302
    with as_owner():
        assert User.objects.get(pk=new_user.pk).check_password(SECOND)
        assert not User.objects.get(pk=sample.administrator.pk).check_password(SECOND)


def test_absent_code_is_identified_and_keeps_its_attempt_accounting(
    sample: Sample, new_user: User, stale: Client
) -> None:
    new = secrets.token_urlsafe(18)
    for current in ("", SECOND):
        body = change(stale, current=current, new=new, again=new).content.decode()
        assert "Not Given" in described(body, "id_code")
    assert failures(new_user) == ["Wrong Code at a Change of Password"]


def test_an_overlength_password_is_refused_without_echo_or_truncation(
    sample: Sample, new_user: User, stale: Client, clock: Clock
) -> None:
    new = secrets.token_urlsafe(160)
    assert len(new) > 200
    body = change(
        stale, current=SECOND, new=new, again=new, code=code_now(NEW, clock)
    ).content.decode()
    for identifier in ("id_new", "id_again"):
        assert "200 characters" in described(body, identifier)
        assert "maxlength" not in control(body, identifier)
    assert new not in body
    assert failures(new_user) == []
