"""The sidebar icons, as the Sidebar board of the canvas draws them (REQ-420).

Each is the path data of a 24 by 24 outline icon, drawn with a 1.75 stroke.
``ITEM`` gives each sidebar item its icon. An item of ours that is not on the
board takes the nearest icon of the board. ``tests/test_navigation.py`` fails
if an item of the sidebar has none.
"""

PATHS: dict[str, str] = {
    "home": "M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z",
    "aircraft": "M22 2L11 13M22 2l-7 20-4-9-9-4z",
    "hazard": "M12 3l10 18H2zM12 10v4M12 17.5v.01",
    "defect": "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 8v5M12 16.5v.01",
    "programme": "M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3",
    "directive": "M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6zM9 12l2 2 4-4",
    "repeat": "M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3M18 3v4h-4M6 21v-4h4",
    "transfer": "M4 8h14M14 4l4 4-4 4M20 16H6M10 12l-4 4 4 4",
    "report": "M4 4h16v12H9l-5 4z",
    "audit": "M9 12l2 2 4-4M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
    "workpackage": "M8 4h8v3H8zM6 6H5v15h14V6h-1M9 12h6M9 16h4",
    "actions": "M10 6h10M10 12h10M10 18h10M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2",
    "planning": "M4 5h16v16H4zM4 10h16M9 3v4M15 3v4",
    "parts": "M3 7l9-4 9 4-9 4zM3 7v10l9 4 9-4V7M12 11v10",
    "tools": (
        "M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.8-.7-.7-2.8z"
    ),
    "people": "M16 21v-2a4 4 0 0 0-8 0v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
    "settings": "M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1M15 4v4M9 10v4M17 16v4",
    "market": (
        "M4 9l1.5-5h13L20 9M4 9h16v2a3 3 0 0 1-5.3 2 3 3 0 0 1-5.4 0A3 3 0 0 1 4 11z"
        "M5 13v8h14v-8M10 21v-5h4v5"
    ),
    "release": "M5 12l5 5L20 7",
    "contract": "M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h4",
    "occurrence": "M12 3v4M12 17v4M3 12h4M17 12h4M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    "goodsin": "M4 13h4l2 3h4l2-3h4M4 13l2-8h12l2 8v6H4zM12 3v7M9 7l3 3 3-3",
    "supplier": (
        "M3 7h11v10H3zM14 10h4l3 3v4h-7M7 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4z"
        "M17 20a2 2 0 1 0 0-4 2 2 0 0 0 0 4z"
    ),
    "badge": "M4 5h16v14H4zM9 11a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM6 16a3 3 0 0 1 6 0M14 9h4M14 13h4",
    "training": "M2 9l10-5 10 5-10 5zM6 11v5c3 2 9 2 12 0v-5",
    "approval": (
        "M12 3l2.5 2 3.2-.3.8 3.1 2.7 1.8-1.3 2.9 1.3 2.9-2.7 1.8-.8 3.1-3.2-.3L12 21"
        "l-2.5-2-3.2.3-.8-3.1-2.7-1.8 1.3-2.9-1.3-2.9 2.7-1.8.8-3.1 3.2.3zM9 12l2 2 4-4"
    ),
    "manual": "M4 4h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H4zM20 4h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6z",
    "reading": "M4 5h10v14H4zM7 9h4M7 12h4M14 15l2 2 4-4",
    "notice": "M4 10v4h3l6 4V6l-6 4zM17 9a4 4 0 0 1 0 6",
    "help": (
        "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.5 9a2.5 2.5 0 1 1 3.5 2.3"
        "c-.6.3-1 .9-1 1.6v.6M12 17v.01"
    ),
}

# Each sidebar item's icon, as the board gives it.
ITEM: dict[str, str] = {
    "Dashboard": "home",
    "Aircraft": "aircraft",
    "Defects": "defect",
    "Maintenance Programmes": "programme",
    "Aircraft Configuration": "directive",
    "Release to Service": "release",
    "Contracts": "contract",
    "Hazard Log": "hazard",
    "Safety Reports": "report",
    "Occurrence Reports": "occurrence",
    "Compliance Monitoring": "audit",
    "Actions": "actions",
    "Work Packages": "workpackage",
    # The board's Manhours and Capacity.
    "Staffing and Capacity": "planning",
    "Goods In": "goodsin",
    "Stores": "parts",
    "Tools and Equipment": "tools",
    "Suppliers": "supplier",
    "Staff": "people",
    "Authorisations": "badge",
    "Recurrent Training": "repeat",
    "Aircraft Maintenance Licence": "training",
    "Competency Assessments": "audit",
    "Manuals and Procedures": "manual",
    "Maintenance Data": "manual",
    "Revisions": "repeat",
    "Required Reading": "reading",
    "Notices": "notice",
    "Approval and Scope": "approval",
    "Changes": "repeat",
    "Oversight": "audit",
    # Ours: records in and out, and the accounts.
    "Records": "transfer",
    "Users": "people",
    "Marketplace": "market",
    "Enquiries and Quotes": "report",
    "Customers": "people",
    "Invoices": "programme",
    "Settings": "settings",
    "Help": "help",
    # Ours, Phase 10: the Part-CAMO and Part-145 procedures.
    "External Working Teams": "people",
    "Concessions": "approval",
    "Modification and Repair Designs": "manual",
    "Procedures by Approval": "manual",
    "Data Inaccuracy Reports": "report",
}


def icon(label: str) -> str:
    """Return the path data of the icon of the sidebar item ``label``."""
    return PATHS[ITEM[label]]
