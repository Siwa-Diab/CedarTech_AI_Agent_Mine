import pytest

from rag import get_rag_engine


@pytest.fixture(scope="module")
def engine():

    rag = get_rag_engine()

    assert rag.collection.count() > 0

    return rag


def test_total_documents(engine):

    stats = engine.get_statistics()

    assert stats["total_documents"] == 7


def test_active_documents(engine):

    stats = engine.get_statistics()

    assert stats["active_documents"] == 6


def test_archived_documents(engine):

    stats = engine.get_statistics()

    assert stats["archived_documents"] == 1


def test_return_policy_retrieval(engine):

    result = engine.retrieve(
        "What is your return policy?"
    )

    assert result["success"] is True

    sources = [
        doc["source"]
        for doc in result["data"]["documents"]
    ]

    assert "return_policy.txt" in sources


def test_shipping_policy_retrieval(engine):

    result = engine.retrieve(
        "How long does shipping take?"
    )

    sources = [
        doc["source"]
        for doc in result["data"]["documents"]
    ]

    assert "shipping_policy.txt" in sources


def test_archived_policy_excluded(engine):

    result = engine.retrieve(
        "Can I return a product within 30 days?",
        top_k=6
    )

    for document in result["data"]["documents"]:

        assert document["status"] == "ACTIVE"

        assert (
            document["source"]
            != "return_policy_v1.txt"
        )


def test_current_return_policy_version(engine):

    result = engine.retrieve(
        "What is the return period?",
        top_k=6
    )

    current_policy = next(
        doc
        for doc in result["data"]["documents"]
        if doc["source"] == "return_policy.txt"
    )

    assert current_policy["version"] == "2.0"

    assert "14 calendar" in current_policy["content"]


def test_empty_query(engine):

    result = engine.retrieve("")

    assert result["success"] is False


def test_embedding_dimension(engine):

    embedding = engine.embedding_model.encode(
        "CedarTech customer support"
    )

    assert len(embedding) == 384


def test_retrieval_metadata(engine):

    result = engine.retrieve(
        "How do refunds work?"
    )

    for document in result["data"]["documents"]:

        assert "document_id" in document

        assert "version" in document

        assert "source" in document

        assert "similarity" in document

        assert "content" in document
