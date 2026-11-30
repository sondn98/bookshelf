from django.core.management import call_command


def test_django_check() -> None:
    call_command("check", "--fail-level", "WARNING")
