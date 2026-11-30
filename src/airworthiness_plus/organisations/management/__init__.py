import getpass

from django.core.management.base import CommandError


def prompt_administrator_password() -> str:
    password = getpass.getpass("Administrator Password: ")
    if password != getpass.getpass("Administrator Password Again: "):
        raise CommandError("The two passwords differ")
    return password
