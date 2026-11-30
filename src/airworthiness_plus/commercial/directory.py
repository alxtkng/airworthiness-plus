"""Build and read the test site's contact-free projection of the CAA directory snapshot."""

import json
import re
import sys
from functools import cache
from pathlib import Path
from typing import NotRequired, TypedDict
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5


class SourceRow(TypedDict):
    n: str
    r: str
    a: str
    st: str
    ac: NotRequired[list[str]]
    e: NotRequired[str]
    ch: NotRequired[str]
    pc: NotRequired[str]
    w: NotRequired[str]
    rt: list[list[str]]
    sc: NotRequired[list[list[str]]]
    rf: NotRequired[list[str]]


class Source(TypedDict):
    date: str
    orgs: list[SourceRow]


class Approval(TypedDict):
    reference: str
    kind: str
    scopes: list[str]
    ratings: list[str]


class Entity(TypedDict):
    key: str
    name: str
    company: str
    website: str
    approvals: list[Approval]


class Catalogue(TypedDict):
    date: str
    entities: list[Entity]


def clean(value: str) -> str:
    """Omit a source field containing any email-shaped value, also in free text."""
    return "" if "@" in value else " ".join(value.split())


def website(value: str) -> str:
    value = clean(value)
    if not value:
        return ""
    if not re.match(r"^https?://", value, re.I):
        value = "https://" + value
    try:
        url = urlsplit(value)
        if (
            not url.hostname
            or not re.fullmatch(r"[A-Za-z0-9.-]+", url.hostname)
            or "." not in url.hostname
        ):
            return ""
    except ValueError:
        return ""
    return f"{url.scheme}://{url.hostname}"


def project(source: Source) -> Catalogue:
    grouped: dict[str, Entity] = {}
    for row in source["orgs"]:
        name, reference = clean(row["n"]), clean(row["r"])
        if row["st"] != "Approved" or not name:
            continue
        company = clean(row.get("ch", "")).upper()
        if not re.fullmatch(r"[0-9A-Z]{8}", company):
            company = ""
        # Without a company number, join records only on both legal name and postcode.
        # Leave a listing on its own approval reference where no postcode is available.
        locality = clean(row.get("pc", "")).upper().replace(" ", "")
        identity = (
            f"company:{company}"
            if company
            else f"listing:{name.casefold()}:{locality or reference}"
        )

        key = str(uuid5(NAMESPACE_URL, "airworthiness-plus/marketplace/" + identity))
        if key not in grouped:
            grouped[key] = {
                "key": key,
                "name": name,
                "company": company,
                "website": website(row.get("w", "")),
                "approvals": [],
            }
        entity = grouped[key]
        scopes = [
            clean(" — ".join(filter(None, parts))) for parts in row.get("sc", []) or row["rt"]
        ]
        entity["approvals"].append(
            {
                "reference": reference,
                "kind": clean(row["a"]),
                "scopes": sorted(set(filter(None, scopes))),
                "ratings": sorted(set(filter(None, (clean(v) for v in row.get("rf", []))))),
            }
        )
    return {
        "date": clean(source["date"]),
        "entities": sorted(
            grouped.values(), key=lambda entity: (entity["name"].casefold(), entity["key"])
        ),
    }


@cache
def catalogue() -> Catalogue:
    packaged = Path(__file__).with_name("marketplace-directory.json")
    if packaged.is_file():
        result: Catalogue = json.loads(packaged.read_bytes())
        return result
    original = Path(__file__).resolve().parents[3] / "data/caa/marketplace5.json"
    return project(json.loads(original.read_bytes()))


def _words(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def matching_approvals(
    entity: Entity, rating: str, manufacturer: str, designation: str
) -> list[Approval]:
    """Find explicit type text for this aircraft. The filter does not certify capability."""
    primary = rating.split("(")[0].split(" Series")[0]
    # An alternative maker/type spelling such as Cessna/Reims-Cessna 152/F152
    # carries the maker and the primary designation in the middle phrase.
    aliases = [primary, f"{manufacturer} {designation}" if manufacturer and designation else ""]
    if "/" in primary:
        aliases.extend(part for part in primary.split("/") if " " in part.strip())
        makers = primary.split("/")[0].strip()
        model = re.search(r"\b(\d+[A-Za-z]*)\b", primary)
        if model and not any(char.isdigit() for char in makers):
            aliases.append(f"{makers} {model[1]}")
    phrases = {
        " " + _words(alias) + " "
        for alias in aliases
        if any(ch.isdigit() for ch in alias) and any(ch.isalpha() for ch in alias)
    }
    return [
        approval
        for approval in entity["approvals"]
        if any(
            phrase in " " + _words(scope) + " "
            for scope in approval["scopes"]
            for phrase in phrases
        )
    ]


if __name__ == "__main__":
    original, output = map(Path, sys.argv[1:])
    output.write_text(
        json.dumps(
            project(json.loads(original.read_bytes())), ensure_ascii=False, separators=(",", ":")
        ),
        encoding="utf-8",
    )
