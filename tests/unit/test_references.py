"""Finding reference lists without mistaking normal text for one."""

from app.ingestion.references import find_references

SOURCE = (
    "Smith, J. K., & Jones, A. (2019). Soil and water. Journal of Soil, 12(3), 45-67. "
    "https://doi.org/10.1000/xyz123"
)
BODY = (
    "Healthy soil stores water and carbon (Smith et al., 2019). Farmers can protect it by "
    "keeping the ground covered, using fewer machines, and growing more kinds of plants."
)
LINK = "Useful site: https://example.com/page"


def test_a_reference_list_is_found_and_the_text_around_it_is_not():
    assert find_references([BODY, BODY, SOURCE, SOURCE, SOURCE, BODY, BODY]) == (
        [False] * 2 + [True] * 3 + [False] * 2
    )


def test_a_weak_chunk_inside_the_list_belongs_to_it():
    title_only = "Forests under climate change: gaps in understanding."

    assert find_references([BODY] * 4 + [SOURCE, SOURCE, title_only, SOURCE])[4:] == [True] * 4


def test_a_few_citations_are_not_a_list():
    assert not any(find_references([BODY, SOURCE, SOURCE, BODY, BODY, SOURCE, BODY]))


def test_a_list_of_links_is_not_a_list_of_sources():
    assert not any(find_references([BODY, BODY, LINK, LINK, LINK, LINK]))


def test_a_document_with_only_sources_stays_searchable():
    assert not any(find_references([SOURCE] * 10))
    assert find_references([]) == []
