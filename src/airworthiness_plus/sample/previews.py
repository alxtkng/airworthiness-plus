"""Browser-only exercises for the sample deployment."""

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe


@require_safe
def finding_f03(request: HttpRequest) -> HttpResponse:
    """Show the fictitious review exercise without reading or writing records."""
    return render(request, "sample/f03.html")
