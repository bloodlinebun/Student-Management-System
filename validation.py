import re
from database import get_db_connection


def validate_student(roll_number, name, email, phone, course, year):

    if not roll_number.strip():
        return "Roll number is required."

    if len(roll_number) > 20:
        return "Roll number is too long."

    if not name.strip():
        return "Student name is required."

    if len(name) > 100:
        return "Student name is too long."

    if not any(char.isalpha() for char in name):
        return "Please enter a valid student name."

    if email:

        if len(email) > 100:
            return "Email address is too long."

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            return "Please enter a valid email address."

    if phone:

        if not re.fullmatch(r"(?:\+91\s?)?[6-9][0-9]{9}", phone):
            return "Please enter a valid Indian mobile number."

    # DYNAMIC COURSE VALIDATION

    if not course:
        return "Please select a course."

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        cursor.execute(
            "SELECT duration FROM courses WHERE course_name=%s",
            (course,)
        )

        selected_course = cursor.fetchone()

        if selected_course is None:
            return "Please select a valid course."

        # DYNAMIC YEAR VALIDATION

        if str(year) not in ['1', '2', '3', '4', '5']:
            return "Please select a valid year."

        if int(year) > selected_course['duration']:
            return "Selected year exceeds the course duration."

    finally:

        cursor.close()
        db.close()

    return None