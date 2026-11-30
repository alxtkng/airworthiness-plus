"""The signed-in test-site directory uses legal entities, recorded scopes and the tenant's fleet."""

from datetime import date
from uuid import uuid4

import pytest
from django.test import override_settings

from airworthiness_plus.commercial import directory
from airworthiness_plus.history.session import working_for
from airworthiness_plus.sample import build
from tests.support import get, make_sample, page, post, signed_in


def source(
    name: str, ref: str, company: str, scope: str, status: str = "Approved"
) -> directory.SourceRow:
    return {
        "n": name,
        "r": ref,
        "a": "Part-CAO",
        "ch": company,
        "st": status,
        "rt": [["Aircraft", scope]],
        "sc": [],
        "ac": ["G-WRONG"],
        "e": "private@record.example",
        "w": "https://example.test",
    }


def test_entities_and_scopes_do_not_use_the_six_sample_registrations() -> None:
    data = directory.project(
        {
            "date": "12 November 2026",
            "orgs": [
                source("[Shop]", "TEST.1", "12345678", "Cessna 152 Series"),
                source("[Shop Trading Name]", "TEST.2", "12345678", "Beech 200 Series"),
                source("[Other Shop]", "TEST.3", "87654321", "Diamond DA 42"),
                source("[Suspended]", "TEST.4", "01234567", "Cessna 152", "Suspended"),
            ],
        }
    )
    assert len(data["entities"]) == 2
    assert "private@" not in str(data) and "G-WRONG" not in str(data)
    shop = next(e for e in data["entities"] if len(e["approvals"]) == 2)
    assert directory.matching_approvals(
        shop, "Cessna/Reims-Cessna 152/F152 Series (Lycoming)", "Cessna", "152"
    )
    assert not directory.matching_approvals(shop, "Cessna 172", "Cessna", "172")


@pytest.mark.django_db
@override_settings(
    MARKETPLACE_TEST_SITE=True, ALLOWED_HOSTS=["localhost", "testserver", "outside.example"]
)
def test_marketplace_access_and_outgoing_enquiry(monkeypatch: pytest.MonkeyPatch) -> None:
    sample = make_sample()
    fleet = build.add_fleet(sample)
    data = directory.project(
        {
            "date": "12 November 2026",
            "orgs": [source("[Sample Workshop]", "TEST.1", "12345678", "Cessna 152 Series")],
        }
    )
    monkeypatch.setattr(directory, "catalogue", lambda: data)
    reader = signed_in(sample.reader)
    planner = signed_in(sample.planner)
    reader.defaults["HTTP_HOST"] = planner.defaults["HTTP_HOST"] = "localhost"
    entity = data["entities"][0]
    path = f"/marketplace/{entity['key']}/"
    with override_settings(MARKETPLACE_TEST_SITE=False):
        assert get(reader, path).status_code == 404
        assert 'href="/marketplace/"' not in page(reader, "/")
    assert reader.get(path, secure=True, HTTP_HOST="outside.example").status_code == 404
    assert 'href="/marketplace/"' in page(reader, "/")
    assert "TEST.1" in page(reader, path)
    assert "[Sample Workshop]" in page(reader, "/marketplace/?aircraft=" + str(fleet["G-EJKL"].pk))
    assert get(reader, path + "enquire/").status_code == 403
    response = post(
        planner,
        path + "enquire/",
        submission=str(uuid4()),
        subject="Inspection Estimate",
        message="Please quote for an annual check.",
        aircraft=str(fleet["G-EJKL"].pk),
    )
    assert response.status_code == 302
    detail = response.headers["Location"]
    body = page(planner, detail)
    assert "mailto:?" in body and "Inspection Estimate" in body
    assert "private@" not in body
    assert (
        post(
            planner,
            detail + "sent/",
            sent_on=date(2026, 11, 18).isoformat(),
            reference="[Correspondence Reference]",
        ).status_code
        == 302
    )
    assert "[Correspondence Reference]" in page(reader, detail)
    outside = signed_in(sample.stranger)
    outside.defaults["HTTP_HOST"] = "localhost"
    assert get(outside, detail).status_code == 404
    with working_for(sample.other.id, sample.stranger.id):
        assert not fleet["G-EJKL"].__class__.objects.filter(pk=fleet["G-EJKL"].pk).exists()


def test_packaged_directory_projection_omits_contact_values() -> None:
    import json
    from pathlib import Path

    original = Path(__file__).resolve().parents[1] / "data/caa/marketplace5.json"
    rows: directory.Source = json.loads(original.read_bytes())
    built = directory.project(rows)
    assert sum(len(e["approvals"]) for e in built["entities"]) == sum(
        r["st"] == "Approved" for r in rows["orgs"]
    )
    assert "@" not in json.dumps(built)
    assert all(
        set(e) == {"key", "name", "company", "website", "approvals"} for e in built["entities"]
    )
