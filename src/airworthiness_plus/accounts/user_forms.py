"""Forms for the Users page, the change of password and the display settings."""

from typing import Any

from django import forms

from airworthiness_plus.accounts import passwords, totp
from airworthiness_plus.accounts.models import Appearance, Contrast, Density, ReduceMotion, TextSize
from airworthiness_plus.accounts.roles import Role
from airworthiness_plus.interface.forms import Form
from airworthiness_plus.people.models import Person


class AddUserForm(Form):
    """Add a user with their roles and a first password.

    The sign-in is for a new person, named here, or for a person already
    recorded who has no sign-in, chosen here. Nobody is found by name
    (REQ-204).
    """

    person = forms.ModelChoiceField(
        label="Recorded Person with No Sign-In",
        queryset=Person.objects.none(),
        required=False,
        empty_label="A New Person",
    )
    full_name = forms.CharField(label="Full Name of a New Person", max_length=200, required=False)
    username = forms.EmailField(label="User Name", max_length=254)
    roles = forms.MultipleChoiceField(
        label="Roles", choices=Role.choices, widget=forms.CheckboxSelectMultiple, required=False
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for name in ("username", "full_name"):
            self.fields[name].widget.attrs["autocomplete"] = "off"
        # People of the organisation, still here, who have no sign-in.
        without = Person.objects.filter(user__isnull=True, left_on__isnull=True)
        self.fields["person"].queryset = without  # type: ignore[attr-defined]

    def clean(self) -> dict[str, Any]:
        """A new person has a name; a person chosen brings their own."""
        data = super().clean() or {}
        if data.get("person") is None and not (data.get("full_name") or "").strip():
            self.add_error("full_name", "Give a Full Name, or Choose a Person")
        return data


class RolesForm(Form):
    """Set the roles a user holds."""

    roles = forms.MultipleChoiceField(
        label="Roles", choices=Role.choices, widget=forms.CheckboxSelectMultiple, required=False
    )


class ChangePasswordForm(Form):
    """Change the signed-in user's own password."""

    current = forms.CharField(
        label="Current Password", widget=forms.PasswordInput, max_length=200, strip=False
    )
    new = forms.CharField(
        label="New Password", widget=forms.PasswordInput, max_length=200, strip=False
    )
    again = forms.CharField(
        label="New Password Again", widget=forms.PasswordInput, max_length=200, strip=False
    )
    code = forms.CharField(
        label="Code From Your Authenticator Application",
        max_length=12,
        required=False,
        error_messages={"max_length": "A Code Is 6 Digits"},
    )

    def __init__(self, *args: Any, code_needed: bool = True, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if not code_needed:
            del self.fields["code"]
        minimum = passwords.minimum_length()
        for name in ("current", "new", "again"):
            field = self.fields[name]
            field.error_messages["required"] = "Not Given"
            attrs = field.widget.attrs
            # Enforce the existing upper limit on the server and explain the error.
            # Browser truncation would silently change what was pasted.
            attrs.pop("maxlength", None)
            attrs["autocomplete"] = "current-password" if name == "current" else "new-password"
            if name != "current":
                if minimum:
                    attrs["minlength"] = minimum
                attrs["passwordrules"] = (
                    f"minlength: {minimum}; " if minimum else ""
                ) + "allowed: unicode;"
        self.fields["new"].help_text = passwords.rule_text()

    def clean_code(self) -> str:
        return totp.normalise(self.cleaned_data["code"])

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        # When the other fields are usable, the service checks this code and
        # accounts for the attempt. On an already-invalid form, show its error too.
        if self.errors and "code" in data and (reason := totp.format_problem(data["code"])):
            self.add_error("code", reason)
        return data


class DisplayForm(Form):
    """The person's own display settings (REQ-405 to REQ-410), each a set of radio buttons."""

    appearance = forms.ChoiceField(
        label="Appearance", choices=Appearance.choices, widget=forms.RadioSelect
    )
    contrast = forms.ChoiceField(
        label="Contrast", choices=Contrast.choices, widget=forms.RadioSelect
    )
    text_size = forms.ChoiceField(
        label="Text Size", choices=TextSize.choices, widget=forms.RadioSelect
    )
    density = forms.ChoiceField(label="Density", choices=Density.choices, widget=forms.RadioSelect)
    reduce_motion = forms.ChoiceField(
        label="Reduce Motion", choices=ReduceMotion.choices, widget=forms.RadioSelect
    )
