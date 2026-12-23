from build_knowledge_base import ACTIVE_DIR, ARCHIVED_DIR


def test_active_directory_exists():
    assert ACTIVE_DIR.exists()


def test_archived_directory_exists():
    assert ARCHIVED_DIR.exists()


def test_active_document_count():

    documents = list(ACTIVE_DIR.glob("*.txt"))

    assert len(documents) == 6


def test_archived_document_count():

    documents = list(ARCHIVED_DIR.glob("*.txt"))

    assert len(documents) == 1


def test_current_return_policy():

    path = ACTIVE_DIR / "return_policy.txt"

    content = path.read_text(encoding="utf-8")

    assert "Version: 2.0" in content
    assert "Status: ACTIVE" in content
    assert "14 calendar" in content


def test_archived_return_policy():

    path = ARCHIVED_DIR / "return_policy_v1.txt"

    content = path.read_text(encoding="utf-8")

    assert "Version: 1.0" in content
    assert "Status: ARCHIVED" in content
    assert "30 calendar" in content


def test_all_active_documents():

    for path in ACTIVE_DIR.glob("*.txt"):

        content = path.read_text(encoding="utf-8")

        assert "Status: ACTIVE" in content
        assert "Version:" in content
        assert "Document ID:" in content


def test_refund_restrictions():

    path = ACTIVE_DIR / "refund_policy.txt"

    content = path.read_text(encoding="utf-8")

    assert "Approve refunds" in content
    assert "human approval" in content.lower()


def test_warranty_source_authority():

    path = ACTIVE_DIR / "warranty_policy.txt"

    content = path.read_text(encoding="utf-8")

    assert "authoritative source" in content
    assert "product database" in content


def test_shipping_hallucination_prevention():

    path = ACTIVE_DIR / "shipping_policy.txt"

    content = path.read_text(encoding="utf-8")

    assert "never invent a delivery date" in content
