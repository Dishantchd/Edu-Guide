import json
import os


def load_scholarships() -> list:
    """Load scholarships from JSON file."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    json_path = os.path.join(base_dir, "Data", "scholarship.json")
    with open(json_path, "r") as f:
        return json.load(f)


def normalize(text: str) -> str:
    """Lowercase and strip text for comparison."""
    return str(text).lower().strip()


def check_eligibility(student_data: dict) -> list:
    scholarships = load_scholarships()
    eligible = []

    # Get percentage
    try:
        percentage = float(str(student_data.get("percentage", "0")).replace("%", ""))
    except:
        percentage = 0.0

    student_category = normalize(student_data.get("category", "general"))
    student_state = normalize(student_data.get("state", ""))
    student_gender = normalize(student_data.get("gender", ""))

    try:
        student_income = int(str(student_data.get("income", "999999999")).replace(",", ""))
    except:
        student_income = 999999999

    # Normalize class
    raw_class = normalize(student_data.get("class_or_standard", ""))
    student_class = raw_class.replace("th", "").replace("st", "").replace("nd", "").replace("rd", "").replace("class", "").replace(" ", "").strip()

    # Smart class detection
    if any(word in student_class for word in ["xii", "12", "senior", "higher"]):
        student_class = "12"
    elif any(word in student_class for word in ["x", "10", "secondary", "matric", "sslc"]):
        student_class = "10"
    elif any(word in student_class for word in ["viii", "8"]):
        student_class = "8"

    for scholarship in scholarships:
        rules = scholarship["eligibility"]

        # Check percentage
        if percentage < rules.get("min_percentage", 0):
            continue

        # Check class
        required_class = normalize(str(rules.get("class_required", "")))
        required_class = required_class.replace(" ", "")
        if required_class and student_class != required_class:
            continue

        # Check category
        allowed_categories = [normalize(c) for c in rules.get("category", [])]
        if allowed_categories and student_category not in allowed_categories:
            continue

        # Check state
        required_state = normalize(rules.get("state", "all india"))
        if required_state != "all india":
            if required_state not in student_state and student_state not in required_state:
                continue

        # Check income
        income_limit = rules.get("income_limit", 999999999)
        if student_income > income_limit:
            continue

        # Check gender
        required_gender = normalize(rules.get("gender", ""))
        if required_gender and required_gender != student_gender:
            continue

        eligible.append(scholarship)

    return eligible



def format_eligible_scholarships(eligible_list: list) -> str:
    """
    Formats the list of eligible scholarships for display in chat UI.
    """
    if not eligible_list:
        return "No scholarships found matching your profile. This may be due to incomplete data in your marksheet."

    output = f"You are eligible for {len(eligible_list)} scholarship(s):\n\n"

    for i, s in enumerate(eligible_list, 1):
        output += f"---\n"
        output += f"**{i}. {s['name']}**\n"
        output += f"Amount: {s['amount']}\n"
        output += f"Provider: {s['provider']}\n"
        output += f"Deadline: {s['deadline']}\n"
        output += f"{s['description']}\n"
        output += f" Apply at: {s['apply_link']}\n\n"

    return output


# Quick test
if __name__ == "__main__":

    # Simulated student data from OCR

    test_student = {
        "student_name": "Rahul Kumar",
        "board_or_university": "Central Board of Secondary Education",
        "class_or_standard": "10th",
        "year_of_passing": "2006",
        "percentage": "89.0",
        "grade_or_division": "First Division",
        "state": "All India",
        "category": "general"
    }

    print("Student Profile:")
    print(f"  Percentage: {test_student['percentage']}%")
    print(f"  Class: {test_student['class_or_standard']}")
    print(f"  Category: {test_student['category']}")
    print(f"  State: {test_student['state']}\n")

    eligible = check_eligibility(test_student)
    print(format_eligible_scholarships(eligible))