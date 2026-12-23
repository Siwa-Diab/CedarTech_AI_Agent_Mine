from rag import get_rag_engine

print("=" * 55)
print("CEDARTECH - BUILDING RAG INDEX")
print("=" * 55)

print("\nLoading embedding model...")

engine = get_rag_engine()

print("\nIndexing knowledge base documents...")

result = engine.build_index()

print("\n--- INDEX SUMMARY ---")

print(
    "Total documents:",
    result["total_documents"]
)

print(
    "Active documents:",
    result["active_documents"]
)

print(
    "Archived documents:",
    result["archived_documents"]
)

print(
    "Embedding dimension:",
    result["embedding_dimension"]
)

print("\nRAG index created successfully!")
