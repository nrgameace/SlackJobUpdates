def make_listing(**overrides) -> dict:
    listing = {
        "id": "listing-1",
        "company_name": "Acme",
        "title": "Software Engineer Intern",
        "url": "https://example.com/apply",
        "category": "Software",
        "terms": ["Summer 2027"],
        "locations": ["New York, NY"],
        "active": True,
        "is_visible": True,
        "date_posted": 100,
    }
    listing.update(overrides)
    return listing
