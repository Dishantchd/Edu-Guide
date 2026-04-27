import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import chainlit as cl
from dotenv import load_dotenv

from OCR.extractor import extract_student_data, display_extracted_data
from eligibility.engine import check_eligibility, format_eligible_scholarships
from RAG.retriever import load_vector_store, counsel_student

load_dotenv()

# Load vector store once at startup
vector_store = load_vector_store()


@cl.on_chat_start
async def start():
    cl.user_session.set("student_data", None)
    cl.user_session.set("eligible_scholarships", [])
    cl.user_session.set("chat_history", [])
    cl.user_session.set("stage", "upload")  # Tracks where user is in the flow

    await cl.Message(
        content="""**Welcome to the Scholarship Counselor!**

I help rural students find scholarships based on their academic performance.

**How it works:**
1. Upload your marksheet (JPG, PNG or PDF)
2. Answer 3 quick questions
3. See scholarships you qualify for
4. Ask me anything about how to apply

 **Please upload your marksheet to get started.**"""
    ).send()


@cl.on_message
async def main(message: cl.Message):
    stage = cl.user_session.get("stage")
    student_data = cl.user_session.get("student_data")
    eligible_scholarships = cl.user_session.get("eligible_scholarships")
    chat_history = cl.user_session.get("chat_history")

    # --- STAGE 1: Marksheet Upload ---
    if message.elements:
        for element in message.elements:
            if hasattr(element, "path") and element.path:

                valid_extensions = [".jpg", ".jpeg", ".png", ".pdf"]
                file_ext = os.path.splitext(element.path)[1].lower()
                if file_ext not in valid_extensions:
                    await cl.Message(
                        content="Please upload JPG, PNG or PDF only."
                    ).send()
                    return

                await cl.Message(content="Reading your marksheet... please wait.").send()

                try:
                    student_data = extract_student_data(element.path)
                    cl.user_session.set("student_data", student_data)

                    extracted_text = display_extracted_data(student_data)
                    await cl.Message(content=extracted_text).send()

                    # Move to gender question
                    cl.user_session.set("stage", "ask_gender")
                    await cl.Message(
                        content="**Question 1 of 3**\n\nWhat is your gender?\n\nType: **male**, **female**, or **other**"
                    ).send()

                except Exception as e:
                    await cl.Message(
                        content=f"Could not read marksheet. Error: {str(e)}\n\nPlease make sure the image is clear and try again."
                    ).send()
        return

    # --- STAGE 2: Gender Question ---
    if stage == "ask_gender":
        gender = message.content.strip().lower()
        if gender not in ["male", "female", "other"]:
            await cl.Message(
                content="Please type **male**, **female**, or **other**"
            ).send()
            return

        student_data["gender"] = gender
        cl.user_session.set("student_data", student_data)
        cl.user_session.set("stage", "ask_category")

        await cl.Message(
            content="**Question 2 of 3**\n\nWhat is your category?\n\nType one: **general**, **obc**, **sc**, **st**, or **minority**"
        ).send()
        return

    # --- STAGE 3: Category Question ---
    if stage == "ask_category":
        category = message.content.strip().lower()
        valid_categories = ["general", "obc", "sc", "st", "minority"]
        if category not in valid_categories:
            await cl.Message(
                content="Please type one of: **general**, **obc**, **sc**, **st**, **minority**"
            ).send()
            return

        student_data["category"] = category
        cl.user_session.set("student_data", student_data)
        cl.user_session.set("stage", "ask_income")

        await cl.Message(
            content="**Question 3 of 3**\n\n What is your annual family income?\n\nType the amount in rupees. Example: **250000**\n\nIf you don't know, type **0**"
        ).send()
        return

    # --- STAGE 4: Income Question ---
    if stage == "ask_income":
        try:
            income = int(message.content.strip().replace(",", ""))
        except:
            await cl.Message(
                content="Please type a number. Example: **250000**"
            ).send()
            return

        student_data["income"] = income
        cl.user_session.set("student_data", student_data)
        cl.user_session.set("stage", "counseling")

        await cl.Message(content="🔍 Checking your eligibility...").send()

        # Run eligibility engine
        eligible_scholarships = check_eligibility(student_data)
        cl.user_session.set("eligible_scholarships", eligible_scholarships)

        scholarship_text = format_eligible_scholarships(eligible_scholarships)
        await cl.Message(content=scholarship_text).send()

        if eligible_scholarships:
            await cl.Message(
                content=" You can now ask me anything about these scholarships.\n\nExamples:\n- *How do I apply for NSP?*\n- *What documents do I need?*\n- *What is the deadline?*"
            ).send()
        return

    # --- STAGE 5: Counseling Chat ---
    if stage == "counseling":
        if not message.content.strip():
            return

        async with cl.Step(name="Searching scholarship information..."):
            answer = counsel_student(
                question=message.content,
                student_data=student_data,
                eligible_scholarships=eligible_scholarships,
                vector_store=vector_store,
                chat_history=chat_history
            )

        chat_history.append({"role": "user", "content": message.content})
        chat_history.append({"role": "assistant", "content": answer})
        cl.user_session.set("chat_history", chat_history)

        await cl.Message(content=answer).send()
        return

    # --- Fallback ---
    await cl.Message(
        content=" Please upload your marksheet first to get started."
    ).send()