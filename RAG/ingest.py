import json
import os
from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings

def load_scholarship_documents() -> list:
    """Convert scholarships JSON into LangChain documents."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    json_path = os.path.join(base_dir, "Data", "scholarship.json")

    with open(json_path, "r") as f:
        scholarships = json.load(f)

    documents = []
    for s in scholarships:
        # Build a rich text description for each scholarship
        content = f"""
Scholarship Name: {s['name']}
Full Name: {s['full_name']}
Provider: {s['provider']}
Amount: {s['amount']}
Deadline: {s['deadline']}
Description: {s['description']}
Minimum Percentage Required: {s['eligibility']['min_percentage']}%
Eligible Categories: {', '.join(s['eligibility']['category'])}
State: {s['eligibility']['state']}
Documents Required: {', '.join(s['documents_required'])}
How to Apply: {s['how_to_apply']}
Apply Link: {s['apply_link']}
        """.strip()

        doc = Document(
            page_content=content,
            metadata={"scholarship_name": s['name'], "id": s['id']}
        )
        documents.append(doc)

    return documents


def build_vector_store():
    """Build and save FAISS vector store from scholarship documents."""
    print("Loading scholarship documents...")
    documents = load_scholarship_documents()

    print(f"Building embeddings for {len(documents)} scholarships...")
    embeddings = HuggingFaceEmbeddings(
        model_name="all-MiniLM-L6-v2"
    )

    vector_store = FAISS.from_documents(documents, embeddings)

    # Save to disk
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    save_path = os.path.join(base_dir, "data", "faiss_index")
    vector_store.save_local(save_path)

    print(f"Vector store saved to {save_path}")
    return vector_store


if __name__ == "__main__":
    build_vector_store()
    print("Done. FAISS index is ready.")