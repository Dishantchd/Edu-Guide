import json
import os
import base64
from groq import Groq
from dotenv import load_dotenv
from pdf2image import convert_from_path
import tempfile

load_dotenv()

# Configure Groq
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
def verify_and_fix_percentage(data: dict) -> dict:
    """
    Recalculates percentage from subject marks if available.
    This catches cases where the LLM miscalculates.
    """
    subjects = data.get("subjects", {})

    if subjects and len(subjects) > 0:
        try:
            total_obtained = sum(float(v) for v in subjects.values() if str(v).replace('.','').isdigit())
            total_maximum = len(subjects) * 100

            if total_obtained > 0:
                calculated_percentage = round((total_obtained / total_maximum) * 100, 2)
                data["total_marks_obtained"] = str(int(total_obtained))
                data["total_maximum_marks"] = str(total_maximum)
                data["percentage"] = str(calculated_percentage)
        except:
            pass

    return data

def pdf_to_image(pdf_path: str) -> str:
    """
    Converts first page of PDF to a temporary image file.
    Returns path to the image file.
    """
    pages = convert_from_path(pdf_path, dpi=200)
    
    # Save first page as image
    temp_file = tempfile.NamedTemporaryFile(
        suffix=".jpg",
        delete=False
    )
    pages[0].save(temp_file.name, "JPEG")
    return temp_file.name

def extract_student_data(image_path: str) -> dict:
    """
    Takes path to a marksheet image.
    Returns structured student data as a dictionary.
    """

    # If PDF, convert first page to image first
    if image_path.lower().endswith(".pdf"):
        image_path = pdf_to_image(image_path)

    # Load image and convert to base64
    with open(image_path, "rb") as f:
        image_bytes = f.read()
    
    image_base64 = base64.b64encode(image_bytes).decode("utf-8")

    # Detect image type
    if image_path.lower().endswith(".png"):
        mime_type = "image/png"
    else:
        mime_type = "image/jpeg"

    

    # Prompt engineered specifically for marksheets
    prompt = """
    You are an expert at reading academic marksheets and certificates from India and Nepal.
    
    Look at this marksheet carefully and extract the following information.
    
    Return ONLY a valid JSON object with these exact keys:
    {
        "student_name": "",
        "father_name": "",
        "roll_number": "",
        "board_or_university": "",
        "class_or_standard": "",
        "year_of_passing": "",
        "total_marks_obtained": "",
        "total_maximum_marks": "",
        "percentage": "",
        "grade_or_division": "",
        "subjects": {
            "subject_name": "marks_obtained"
        },
        "state": "",
        "category": "general"
    }
    
    Rules:
    - Search the entire marksheet thoroughly before marking any field as "not found"
    - Student name is usually at the top of the marksheet, look carefully
    - For subjects: only include subjects that have actual numeric marks in the TOTAL column
    - Do NOT include subjects that only have grades but no numeric marks (like Work Experience, Health, General Studies)
    - For percentage, calculate it if not directly written (obtained/maximum * 100)
    - Round percentage to 2 decimal places
    - For grade/division: if not written, calculate from percentage:
        90% and above = Distinction
        75% to 89% = First Division
        60% to 74% = Second Division
        45% to 59% = Third Division
        below 45% = Fail
    - For state: CBSE board = "All India", UP Board = "Uttar Pradesh",
        Maharashtra Board = "Maharashtra", Bihar Board = "Bihar",
        Rajasthan Board = "Rajasthan", MP Board = "Madhya Pradesh"
    - For category, put "general" if not mentioned
    - Return ONLY the JSON, no explanation, no extra text
    """

    # Send to Groq with vision
    response = client.chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{image_base64}"
                        }
                    },
                    {
                        "type": "text",
                        "text": prompt
                    }
                ]
            }
        ],
        temperature=0.1
    )

    # Clean and parse the response
    raw_text = response.choices[0].message.content.strip()

    # Remove markdown code blocks if model adds them
    if raw_text.startswith("```"):
        raw_text = raw_text.split("```")[1]
        if raw_text.startswith("json"):
            raw_text = raw_text[4:]

    # Parse JSON
    student_data = json.loads(raw_text.strip())
    student_data = verify_and_fix_percentage(student_data)
    return student_data


def display_extracted_data(data: dict) -> str:
    """
    Formats extracted data into readable text for the chat UI.
    """
    output = "**Extracted Information from your Marksheet:**\n\n"
    output += f"**Name:** {data.get('student_name', 'Not found')}\n"
    output += f"**Board/University:** {data.get('board_or_university', 'Not found')}\n"
    output += f"**Class/Standard:** {data.get('class_or_standard', 'Not found')}\n"
    output += f"**Year of Passing:** {data.get('year_of_passing', 'Not found')}\n"
    output += f"**Percentage:** {data.get('percentage', 'Not found')}%\n"
    output += f"**Grade/Division:** {data.get('grade_or_division', 'Not found')}\n"
    output += f"**State:** {data.get('state', 'Not found')}\n"
    output += f"**Category:** {data.get('category', 'General')}\n"

    return output


# Quick test — run this file directly to test
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python extractor.py <path_to_marksheet_image>")
    else:
        path = sys.argv[1]
        print("Sending to Groq...\n")
        data = extract_student_data(path)
        print("Raw extracted data:")
        print(json.dumps(data, indent=2))
        print("\nFormatted output:")
        print(display_extracted_data(data))