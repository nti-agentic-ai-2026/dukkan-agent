"""M3 tests: promotions policy chunking parity and Qdrant RAG retrieval."""
import pytest

from dukkan import config
from dukkan.db import find_policy
from dukkan.rag.chunking import chunk_file


def test_promotions_policies_have_identical_numbered_sections():
    en_sections = {c.section for c in chunk_file(config.POLICY_DIR / "promotions.en.md")}
    ar_sections = {c.section for c in chunk_file(config.POLICY_DIR / "promotions.ar.md")}
    expected = {"§1", "§2.1", "§2.2", "§3.1", "§3.2", "§4"}
    assert en_sections == expected
    assert ar_sections == expected
    assert find_policy("promotions", "en")["language"] == "en"
    assert find_policy("promotions", "ar")["language"] == "ar"


@pytest.mark.skip(reason="TODO(M3): refine policy wording & verify Qdrant retrieval")
def test_promotions_rag_retrieval_in_en_ar_and_franco(rag_store):
    raise AssertionError
