import os
from groq import Groq
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def load_vector_store():
    """Load saved FAISS index from disk."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    save_path = os.path.join(base_dir, "Data", "faiss_index")

    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    vector_store = FAISS.load_local(
        save_path,
        embeddings,
        allow_dangerous_deserialization=True
    )
    return vector_store


def get_relevant_context(query: str, vector_store, k: int = 3) -> str:
    """Retrieve top k relevant scholarship chunks for the query."""
    docs = vector_store.similarity_search(query, k=k)
    context = "\n\n".join([doc.page_content for doc in docs])
    return context


def counsel_student(
    question: str,
    student_data: dict,
    eligible_scholarships: list,
    vector_store,
    chat_history: list = []
) -> str:
    """
    Takes student question and context.
    Returns counseling response from Groq.
    """

    # Build eligible scholarship names for context
    eligible_names = [s['name'] for s in eligible_scholarships]

    # Get relevant docs from FAISS
    context = get_relevant_context(question, vector_store)

    # Build system prompt
    system_prompt = f"""
You are a helpful scholarship counselor for rural students in India and Nepal.
You speak in simple, clear English that is easy to understand.

The student has the following profile:
- Name: {student_data.get('student_name', 'Student')}
- Percentage: {student_data.get('percentage', 'N/A')}%
- Class: {student_data.get('class_or_standard', 'N/A')}
- Board: {student_data.get('board_or_university', 'N/A')}
- Category: {student_data.get('category', 'general')}
- State: {student_data.get('state', 'N/A')}

The student is eligible for these scholarships:
{', '.join(eligible_names) if eligible_names else 'None found yet'}

Use the following scholarship information to answer the student's question:
{context}

Rules:
- Answer in simple English
- Be specific with deadlines, amounts and steps
- If the student asks how to apply, give clear step by step instructions
- If you don't know something, say so honestly
- Always encourage the student
- Keep answers concise and clear
    """

    # Build messages with history
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(chat_history)
    messages.append({"role": "user", "content": question})

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=0.5,
        max_tokens=1000
    )

    return response.choices[0].message.content


# Quick test
if __name__ == "__main__":
    from ingest import build_vector_store

    print("Building vector store...")
    vs = build_vector_store()

    test_student = {
        "student_name": "Rahul Kumar",
        "percentage": "89.0",
        "class_or_standard": "10th",
        "board_or_university": "CBSE",
        "category": "general",
        "state": "All India"
    }

    test_eligible = [
        {"name": "Buddy4Study Merit Scholarship"},
        {"name": "CBSE Merit Scholarship"}
    ]

    question = "How do I apply for Buddy4Study scholarship? What documents do I need?"
    print(f"\nQuestion: {question}\n")

    answer = counsel_student(question, test_student, test_eligible, vs)
    print(f"Answer:\n{answer}")