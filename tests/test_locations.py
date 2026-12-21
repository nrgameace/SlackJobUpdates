import pytest

from job_bot.locations import has_us_location, is_us_location
from tests.factories import make_listing


@pytest.mark.parametrize(
    "location",
    [
        "Atlanta, GA",
        "Arlington County, Arlington, VA",
        "Washington, DC",
        "San Juan, PR",
        "New Orleans, LA",
        "NYC",
        "SF",
        "South SF",
        "LA",
        "United States",
        "USA",
        "Remote in USA",
        "Texas",
        "New Jersey",
        "Washington",
        "Austin, TX, USA",
        "Boston, MA, United States",
        "  Seattle, WA  ",
    ],
)
def test_us_locations(location):
    assert is_us_location(location) is True


@pytest.mark.parametrize(
    "location",
    [
        "Bath, UK",
        "London, UK",
        "Glasgow, UK",
        "Toronto, ON, Canada",
        "Canada",
        "Remote in Canada",
        "Remote in Jersey",
        "Bengaluru, Karnataka, India",
        "Dubai - United Arab Emirates",
        "Tbilisi, Georgia",
        "Singapore",
        "",
    ],
)
def test_non_us_locations(location):
    assert is_us_location(location) is False


def test_listing_with_any_us_location_counts_as_us():
    assert has_us_location(make_listing(locations=["Toronto, ON, Canada", "New York, NY"])) is True


def test_listing_with_only_foreign_locations_is_not_us():
    assert has_us_location(make_listing(locations=["Bath, UK", "Dundee, UK"])) is False


@pytest.mark.parametrize("locations", [[], None, [None, 42]])
def test_listing_without_usable_locations_is_not_us(locations):
    assert has_us_location(make_listing(locations=locations)) is False


def test_listing_missing_locations_key_is_not_us():
    listing = make_listing()
    del listing["locations"]
    assert has_us_location(listing) is False
