import re

from pathlib import Path

import chromadb

from sentence_transformers import SentenceTransformer


# ==================================================
# 1. CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

KB_DIR = BASE_DIR / "knowledge_base"

CHROMA_DIR = BASE_DIR / "chroma_db"

COLLECTION_NAME = "cedartech_policies"

EMBEDDING_MODEL = "all-MiniLM-L6-v2"


# ==================================================
# 2. INITIALIZE EMBEDDING MODEL AND VECTOR DATABASE
# ==================================================

class PolicyRAG:

    def __init__(self):

        self.embedding_model = SentenceTransformer(
            EMBEDDING_MODEL,
            device="cpu"
        )

        self.client = chromadb.PersistentClient(
            path=str(CHROMA_DIR)
        )

        self.collection = (
            self.client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"}
            )
        )


    # ==============================================
    # 3. EXTRACT DOCUMENT METADATA
    # ==============================================

    def extract_metadata(self, text, path, status):

        document_id = re.search(
            r"Document ID:\s*([^\r\n]+)",
            text,
            re.IGNORECASE
        )

        version = re.search(
            r"Version:\s*([^\r\n]+)",
            text,
            re.IGNORECASE
        )

        return {
            "document_id": (
                document_id.group(1).strip()
                if document_id
                else path.stem
            ),
            "version": (
                version.group(1).strip()
                if version
                else "unknown"
            ),
            "status": status,
            "source": path.name,
            "category": path.stem
        }


    # ==============================================
    # 4. BUILD VECTOR DATABASE
    # ==============================================

    def build_index(self):

        documents = []
        metadata_list = []
        ids = []

        for folder, status in [
            ("active", "ACTIVE"),
            ("archived", "ARCHIVED")
        ]:

            directory = KB_DIR / folder

            for path in sorted(
                directory.glob("*.txt")
            ):

                text = path.read_text(
                    encoding="utf-8"
                ).strip()

                if not text:
                    continue

                metadata = self.extract_metadata(
                    text,
                    path,
                    status
                )

                documents.append(text)

                metadata_list.append(metadata)

                ids.append(
                    f"{folder}_{path.stem}"
                )

        if not documents:

            raise ValueError(
                "No knowledge base documents found."
            )

        # Generate document embeddings

        embeddings = self.embedding_model.encode(
            documents,
            normalize_embeddings=True,
            show_progress_bar=True
        ).tolist()

        # Rebuild index to remove obsolete entries

        existing_ids = self.collection.get()["ids"]

        if existing_ids:

            self.collection.delete(
                ids=existing_ids
            )

        self.collection.add(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadata_list
        )

        active_count = sum(
            item["status"] == "ACTIVE"
            for item in metadata_list
        )

        archived_count = sum(
            item["status"] == "ARCHIVED"
            for item in metadata_list
        )

        return {
            "total_documents": len(documents),
            "active_documents": active_count,
            "archived_documents": archived_count,
            "embedding_dimension": len(
                embeddings[0]
            )
        }


    # ==============================================
    # 5. SEMANTIC POLICY RETRIEVAL
    # ==============================================

    def retrieve(self, query, top_k=2):

        query = query.strip()

        if not query:

            return {
                "success": False,
                "error": "Empty policy query."
            }

        active_documents = self.collection.get(
            where={"status": "ACTIVE"}
        )

        active_count = len(
            active_documents["ids"]
        )

        if active_count == 0:

            return {
                "success": False,
                "error": "No active policies indexed."
            }

        query_embedding = (
            self.embedding_model.encode(
                [query],
                normalize_embeddings=True
            ).tolist()
        )

        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=min(top_k, active_count),
            where={"status": "ACTIVE"},
            include=[
                "documents",
                "metadatas",
                "distances"
            ]
        )

        retrieved_documents = []

        for document, metadata, distance in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0]
        ):

            similarity = 1 - distance

            retrieved_documents.append({
                "document_id":
                    metadata["document_id"],
                "source":
                    metadata["source"],
                "version":
                    metadata["version"],
                "status":
                    metadata["status"],
                "similarity":
                    round(float(similarity), 4),
                "content":
                    document
            })

        return {
            "success": True,
            "data": {
                "query": query,
                "documents": retrieved_documents,
                "retrieved_count": len(
                    retrieved_documents
                ),
                "source_authority":
                    "approved_active_policy_documents"
            }
        }


    # ==============================================
    # 6. INDEX STATISTICS
    # ==============================================

    def get_statistics(self):

        active = self.collection.get(
            where={"status": "ACTIVE"}
        )

        archived = self.collection.get(
            where={"status": "ARCHIVED"}
        )

        return {
            "total_documents":
                self.collection.count(),
            "active_documents":
                len(active["ids"]),
            "archived_documents":
                len(archived["ids"])
        }


# ==================================================
# 7. LAZY INITIALIZATION
# ==================================================

_rag_engine = None


def get_rag_engine():

    global _rag_engine

    if _rag_engine is None:

        _rag_engine = PolicyRAG()

    return _rag_engine


def retrieve_policy(query):

    try:

        engine = get_rag_engine()

        return engine.retrieve(query)

    except Exception:

        return {
            "success": False,
            "error": (
                "Policy retrieval is temporarily "
                "unavailable."
            )
        }
