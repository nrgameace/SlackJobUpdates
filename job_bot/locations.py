"""Decide whether a listing is in the United States, based on how Simplify writes locations.

Simplify writes US locations as "City, ST" ("Atlanta, GA"), a bare state name
("Texas"), or a short form ("NYC", "SF", "Remote in USA"). Foreign ones end in a
country ("Bath, UK", "Toronto, ON, Canada", "Remote in Canada").
"""

US_STATE_CODES = frozenset(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ "
    "NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR".split()
)

US_STATE_NAMES = frozenset({
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
    "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
    "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi",
    "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico",
    "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania",
    "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont",
    "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming", "Puerto Rico",
})

US_COUNTRY_NAMES = frozenset({"United States", "USA", "US"})

US_SHORT_NAMES = frozenset({"NYC", "SF", "South SF", "LA", "Remote in USA", "Remote in US"})

US_WHOLE_LOCATIONS = US_STATE_NAMES | US_COUNTRY_NAMES | US_SHORT_NAMES
US_LAST_PARTS = US_STATE_CODES | US_COUNTRY_NAMES


def is_us_location(location: str) -> bool:
    """True if one location string is in the US."""
    location = location.strip()
    last_part = location.rsplit(",", 1)[-1].strip()
    return location in US_WHOLE_LOCATIONS or last_part in US_LAST_PARTS


def has_us_location(listing: dict) -> bool:
    """True if any of the listing's locations is in the US."""
    locations = listing.get("locations") or []
    return any(isinstance(location, str) and is_us_location(location) for location in locations)
