from flask import Flask, render_template, request, redirect, flash, session, url_for
from database import get_db_connection
from mysql.connector import IntegrityError
from validation import validate_student
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps
from pathlib import Path
from datetime import date, timedelta
from secrets import token_hex, compare_digest


app = Flask(__name__)
app.secret_key = (
    Path(__file__).resolve().parent / 'secret_key.txt'
).read_text().strip()

app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# LOGIN PROTECTION

def login_required(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        if 'admin_id' not in session:

            flash('Please login to continue.', 'error')

            return redirect('/login')

        return func(*args, **kwargs)

    return wrapper


# ADMIN LOGIN ROUTE

@app.route('/login', methods=['GET', 'POST'])
def login():

    if 'admin_id' in session:

        return redirect('/')

    if request.method == 'POST':

        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not username or not password:

            flash('Please enter username and password.', 'error')

            return render_template('login.html')

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        try:

            cursor.execute(
                "SELECT * FROM admins WHERE username=%s",
                (username,)
            )

            admin = cursor.fetchone()

        finally:

            cursor.close()
            db.close()

        if admin and check_password_hash(
            admin['password_hash'], password
        ):

            session.clear()

            session['admin_id'] = admin['id']
            session['admin_username'] = admin['username']

            flash('Login successful! Welcome to StudentHub.', 'success')

            return redirect('/')

        else:

            flash('Invalid username or password!', 'error')

    return render_template('login.html')


# ADMIN LOGOUT ROUTE

@app.route('/logout', methods=['POST'])
@login_required
def logout():

    session.clear()

    flash('You have been logged out successfully.', 'success')

    return redirect('/login')

# 1. DASHBOARD ROUTE

@app.route('/')
@login_required
def home():

    today = date.today()

    start_date = today - timedelta(days=6)

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        # TOTAL STUDENTS

        cursor.execute(
            "SELECT COUNT(*) AS total FROM students"
        )

        total_students = cursor.fetchone()['total']


        # TOTAL COURSES

        cursor.execute(
            "SELECT COUNT(*) AS total FROM courses"
        )

        total_courses = cursor.fetchone()['total']


        # OVERALL ATTENDANCE

        cursor.execute("""
            SELECT
                COUNT(*) AS total_marked,

                COUNT(
                    CASE WHEN status = 'Present'
                    THEN 1 END
                ) AS total_present

            FROM attendance
            WHERE attendance_date <= %s
        """, (today,))

        attendance_data = cursor.fetchone()

        total_marked = attendance_data['total_marked']

        total_present = attendance_data['total_present']

        overall_attendance = (
            round(total_present * 100 / total_marked, 2)
            if total_marked > 0
            else None
        )


        # TODAY'S ATTENDANCE

        cursor.execute("""
            SELECT

                COUNT(
                    CASE WHEN status = 'Present'
                    THEN 1 END
                ) AS present,

                COUNT(
                    CASE WHEN status = 'Absent'
                    THEN 1 END
                ) AS absent

            FROM attendance
            WHERE attendance_date = %s
        """, (today,))

        today_attendance = cursor.fetchone()

        today_present = today_attendance['present']

        today_absent = today_attendance['absent']

        today_marked = today_present + today_absent

        today_pending = max(
            0,
            total_students - today_marked
        )

        today_percentage = (
            round(today_present * 100 / today_marked, 2)
            if today_marked > 0
            else None
        )


        # LAST 7 DAYS ATTENDANCE TREND

        cursor.execute("""
            SELECT

                attendance_date,

                COUNT(*) AS total,

                COUNT(
                    CASE WHEN status = 'Present'
                    THEN 1 END
                ) AS present

            FROM attendance

            WHERE attendance_date BETWEEN %s AND %s

            GROUP BY attendance_date

            ORDER BY attendance_date
        """, (start_date, today))

        trend_records = cursor.fetchall()

        trend_map = {
            record['attendance_date']: record
            for record in trend_records
        }

        chart_labels = []

        chart_values = []

        for i in range(7):

            current_date = start_date + timedelta(days=i)

            chart_labels.append(
                current_date.strftime('%d %b')
            )

            record = trend_map.get(current_date)

            if record and record['total'] > 0:

                percentage = round(
                    record['present'] * 100 / record['total'],
                    2
                )

                chart_values.append(percentage)

            else:

                chart_values.append(None)


        # RECENT STUDENTS

        cursor.execute("""
            SELECT
                roll_number,
                name,
                course,
                year

            FROM students

            ORDER BY id DESC

            LIMIT 5
        """)

        recent_students = cursor.fetchall()


        return render_template(

            'dashboard.html',

            total_students=total_students,

            total_courses=total_courses,

            overall_attendance=overall_attendance,

            today_present=today_present,

            today_absent=today_absent,

            today_pending=today_pending,

            today_percentage=today_percentage,

            chart_labels=chart_labels,

            chart_values=chart_values,

            recent_students=recent_students,

            today=today.strftime('%d %B %Y')

        )

    finally:

        cursor.close()
        db.close()

# 2. ADD STUDENT ROUTE

@app.route('/add_student', methods=['GET', 'POST'])
@login_required
def add_student():

    course_list = get_all_courses()

    if request.method == 'POST':

        roll_number = request.form.get('roll_number', '').strip()
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        course = request.form.get('course', '').strip()
        year = request.form.get('year', '').strip()

        error = validate_student(
            roll_number, name, email, phone, course, year
        )

        if error:

            flash(error, 'error')

            return render_template(
                'add_student.html',
                courses=course_list
            )

        db = get_db_connection()
        cursor = db.cursor()

        try:

            query = """
            INSERT INTO students
            (roll_number, name, email, phone, course, year)
            VALUES (%s, %s, %s, %s, %s, %s)
            """

            values = (
                roll_number,
                name,
                email,
                phone,
                course,
                int(year)
            )

            cursor.execute(query, values)

            db.commit()

            flash('Student registered successfully!', 'success')

            return redirect('/students')

        except IntegrityError as e:

            db.rollback()

            if e.errno == 1062:

                flash(
                    f'Roll number {roll_number} already exists!',
                    'error'
                )

            else:

                flash('Unable to register student.', 'error')

            return render_template(
                'add_student.html',
                courses=course_list
            )

        finally:

            cursor.close()
            db.close()

    return render_template(
        'add_student.html',
        courses=course_list
    )

#3. VIEW STUDENT ROUTE
@app.route('/students')
@login_required
def students():

    search = request.args.get('search', '')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    if search:

        query = """
        SELECT * FROM students
        WHERE name LIKE %s
        OR CAST(roll_number AS CHAR) LIKE %s
        """

        value = f"%{search}%"

        cursor.execute(query, (value, value))

    else:

        cursor.execute("SELECT * FROM students")

    student_list = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        'students.html',
        students=student_list,
        search=search
    )

# 4. EDIT STUDENT ROUTE

@app.route('/edit_student/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_student(id):

    course_list = get_all_courses()

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        cursor.execute(
            "SELECT * FROM students WHERE id=%s",
            (id,)
        )

        student = cursor.fetchone()

        if student is None:

            flash('Student not found!', 'error')

            return redirect('/students')

        if request.method == 'POST':

            roll_number = request.form.get('roll_number', '').strip()
            name = request.form.get('name', '').strip()
            email = request.form.get('email', '').strip()
            phone = request.form.get('phone', '').strip()
            course = request.form.get('course', '').strip()
            year = request.form.get('year', '').strip()

            error = validate_student(
                roll_number, name, email, phone, course, year
            )

            if error:

                flash(error, 'error')

                return redirect(f'/edit_student/{id}')

            query = """
            UPDATE students
            SET roll_number=%s,
                name=%s,
                email=%s,
                phone=%s,
                course=%s,
                year=%s
            WHERE id=%s
            """

            values = (
                roll_number,
                name,
                email,
                phone,
                course,
                int(year),
                id
            )

            try:

                cursor.execute(query, values)

                db.commit()

                flash('Student updated successfully!', 'success')

                return redirect('/students')

            except IntegrityError as e:

                db.rollback()

                if e.errno == 1062:

                    flash(
                        f'Roll number {roll_number} already exists!',
                        'error'
                    )

                else:

                    flash('Unable to update student.', 'error')

                return redirect(f'/edit_student/{id}')

        return render_template(
            'edit_student.html',
            student=student,
            courses=course_list
        )

    finally:

        cursor.close()
        db.close()

#5. DELETE STUDENT ROUTE

@app.route('/delete_student/<int:id>', methods=['POST'])
@login_required
def delete_student(id):

    db = get_db_connection()
    cursor = db.cursor()

    try:

        cursor.execute(
            "DELETE FROM students WHERE id=%s",
            (id,)
        )

        if cursor.rowcount == 0:

            flash('Student not found!', 'error')

        else:

            db.commit()

            flash('Student deleted successfully!', 'success')

    except IntegrityError:

        db.rollback()

        flash('Unable to delete student.', 'error')

    finally:

        cursor.close()
        db.close()

    return redirect('/students')


# 6. VIEW COURSES ROUTE

@app.route('/courses')
@login_required
def courses():

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        query = """
        SELECT
            c.id,
            c.course_name,
            c.course_code,
            c.duration,
            COUNT(s.id) AS total_students
        FROM courses c
        LEFT JOIN students s
            ON c.course_name = s.course
        GROUP BY
            c.id,
            c.course_name,
            c.course_code,
            c.duration
        ORDER BY c.id
        """

        cursor.execute(query)

        course_list = cursor.fetchall()

        return render_template(
            'courses.html',
            courses=course_list,
            total_courses=len(course_list)
        )

    finally:

        cursor.close()
        db.close()


# 7. ADD COURSE ROUTE

@app.route('/add_course', methods=['GET', 'POST'])
@login_required
def add_course():

    if request.method == 'POST':

        course_name = request.form.get('course_name', '').strip()
        course_code = request.form.get('course_code', '').strip().upper()
        duration = request.form.get('duration', '').strip()

        # VALIDATION

        if not course_name or not course_code:

            flash('All fields are required.', 'error')

            return render_template('add_course.html')

        if len(course_name) > 50 or len(course_code) > 20:

            flash('Course name or code is too long.', 'error')

            return render_template('add_course.html')

        if duration not in ['1', '2', '3', '4', '5']:

            flash('Please select a valid course duration.', 'error')

            return render_template('add_course.html')

        db = get_db_connection()
        cursor = db.cursor()

        try:

            query = """
            INSERT INTO courses
            (course_name, course_code, duration)
            VALUES (%s, %s, %s)
            """

            values = (course_name, course_code, int(duration))

            cursor.execute(query, values)

            db.commit()

            flash('Course added successfully!', 'success')

            return redirect('/courses')

        except IntegrityError as e:

            db.rollback()

            if e.errno == 1062:

                flash(
                    'Course name or course code already exists!',
                    'error'
                )

            else:

                flash('Unable to add course.', 'error')

            return render_template('add_course.html')

        finally:

            cursor.close()
            db.close()

    return render_template('add_course.html')

# 8. EDIT COURSE ROUTE

@app.route('/edit_course/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_course(id):

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

                        # VALIDATE SUBJECT AND EXAMINATION YEARS

        cursor.execute(
            "SELECT * FROM courses WHERE id=%s",
            (id,)
        )

        course = cursor.fetchone()

        if course is None:

            flash('Course not found!', 'error')

            return redirect('/courses')

        if request.method == 'POST':

            course_name = request.form.get('course_name', '').strip()
            course_code = request.form.get('course_code', '').strip().upper()
            duration = request.form.get('duration', '').strip()

            # VALIDATION

            if not course_name or not course_code:

                flash('All fields are required.', 'error')

                return redirect(f'/edit_course/{id}')

            if len(course_name) > 50 or len(course_code) > 20:

                flash('Course name or code is too long.', 'error')

                return redirect(f'/edit_course/{id}')

            if duration not in ['1', '2', '3', '4', '5']:

                flash('Please select a valid course duration.', 'error')

                return redirect(f'/edit_course/{id}')

            old_course_name = course['course_name']

            try:

                # CHECK EXISTING STUDENT YEARS

                cursor.execute(
                    """
                    SELECT MAX(year) AS max_year
                    FROM students
                    WHERE course=%s
                    """,
                    (old_course_name,)
                )

                result = cursor.fetchone()

                if result['max_year'] is not None:

                    if int(duration) < result['max_year']:

                        flash(
                            'Duration cannot be less than the current year of registered students.',
                            'error'
                        )

                        return redirect(f'/edit_course/{id}')

                # UPDATE COURSE DETAILS

                cursor.execute(
                    """
                    UPDATE courses
                    SET course_name=%s,
                        course_code=%s,
                        duration=%s
                    WHERE id=%s
                    """,
                    (course_name, course_code, int(duration), id)
                )

                # UPDATE ASSOCIATED STUDENT RECORDS

                

                db.commit()

                flash('Course updated successfully!', 'success')

                return redirect('/courses')

            except IntegrityError as e:

                db.rollback()

                if e.errno == 1062:

                    flash(
                        'Course name or course code already exists!',
                        'error'
                    )

                else:

                    flash('Unable to update course.', 'error')

                return redirect(f'/edit_course/{id}')

        return render_template(
            'edit_course.html',
            course=course
        )

    finally:

        cursor.close()
        db.close()


# 9. DELETE COURSE ROUTE

@app.route('/delete_course/<int:id>', methods=['POST'])
@login_required
def delete_course(id):

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        # CHECK COURSE EXISTS

        cursor.execute(
            "SELECT * FROM courses WHERE id=%s",
            (id,)
        )

        course = cursor.fetchone()

        if course is None:

            flash('Course not found!', 'error')

            return redirect('/courses')

        # CHECK REGISTERED STUDENTS

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM students
            WHERE course=%s
            """,
            (course['course_name'],)
        )

        result = cursor.fetchone()

        if result['total'] > 0:

            flash(
                'Cannot delete this course because students are registered in it.',
                'error'
            )

            return redirect('/courses')

        # DELETE COURSE

        cursor.execute(
            "DELETE FROM courses WHERE id=%s",
            (id,)
        )

        db.commit()

        flash('Course deleted successfully!', 'success')

    except IntegrityError:

        db.rollback()

        flash('Unable to delete course.', 'error')

    finally:

        cursor.close()
        db.close()

    return redirect('/courses')


# FETCH AVAILABLE COURSES

def get_all_courses():

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        cursor.execute(
            """
            SELECT course_name, duration
            FROM courses
            ORDER BY course_name
            """
        )

        return cursor.fetchall()

    finally:

        cursor.close()
        db.close()


# 10. ATTENDANCE MANAGEMENT ROUTE

@app.route('/attendance')
@login_required
def attendance():

    course_list = get_all_courses()

    selected_date = request.args.get(
        'date', date.today().isoformat()
    )

    selected_course = request.args.get('course', '').strip()

    selected_year = request.args.get('year', '').strip()

    student_list = []

    filters_applied = False

    if selected_course and selected_year:

        # DATE VALIDATION

        try:

            attendance_date = date.fromisoformat(selected_date)

            if attendance_date > date.today():

                flash('Future attendance is not allowed.', 'error')

                return redirect('/attendance')

        except ValueError:

            flash('Please select a valid date.', 'error')

            return redirect('/attendance')

        # COURSE VALIDATION

        course_details = next(
            (
                course for course in course_list
                if course['course_name'] == selected_course
            ),
            None
        )

        if course_details is None:

            flash('Please select a valid course.', 'error')

            return redirect('/attendance')

        # YEAR VALIDATION

        if (
            selected_year not in ['1', '2', '3', '4', '5']
            or int(selected_year) > course_details['duration']
        ):

            flash('Please select a valid year.', 'error')

            return redirect('/attendance')

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        try:

            query = """
            SELECT
                s.id,
                s.roll_number,
                s.name,
                s.course,
                s.year,
                a.status
            FROM students s
            LEFT JOIN attendance a
                ON s.id = a.student_id
                AND a.attendance_date = %s
            WHERE s.course = %s
                AND s.year = %s
            ORDER BY s.roll_number
            """

            cursor.execute(
                query,
                (
                    attendance_date,
                    selected_course,
                    int(selected_year)
                )
            )

            student_list = cursor.fetchall()

            filters_applied = True

        finally:

            cursor.close()
            db.close()

    return render_template(
        'attendance.html',
        courses=course_list,
        students=student_list,
        selected_date=selected_date,
        selected_course=selected_course,
        selected_year=selected_year,
        filters_applied=filters_applied,
        today=date.today().isoformat()
    )


# 11. SAVE ATTENDANCE ROUTE

@app.route('/save_attendance', methods=['POST'])
@login_required
def save_attendance():

    selected_date = request.form.get('date', '').strip()
    selected_course = request.form.get('course', '').strip()
    selected_year = request.form.get('year', '').strip()

    # DATE VALIDATION

    try:

        attendance_date = date.fromisoformat(selected_date)

        if attendance_date > date.today():

            flash('Future attendance is not allowed.', 'error')

            return redirect('/attendance')

    except ValueError:

        flash('Please select a valid date.', 'error')

        return redirect('/attendance')

    # COURSE AND YEAR VALIDATION

    course_list = get_all_courses()

    course_details = next(
        (
            course for course in course_list
            if course['course_name'] == selected_course
        ),
        None
    )

    if course_details is None:

        flash('Please select a valid course.', 'error')

        return redirect('/attendance')

    if (
        selected_year not in ['1', '2', '3', '4', '5']
        or int(selected_year) > course_details['duration']
    ):

        flash('Please select a valid year.', 'error')

        return redirect('/attendance')

    redirect_url = url_for(
        'attendance',
        date=selected_date,
        course=selected_course,
        year=selected_year
    )

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        # FETCH VALID STUDENTS

        cursor.execute(
            """
            SELECT id
            FROM students
            WHERE course=%s AND year=%s
            FOR UPDATE
            """,
            (selected_course, int(selected_year))
        )

        student_list = cursor.fetchall()

        if not student_list:

            flash('No students found.', 'error')

            return redirect(redirect_url)

        attendance_records = []

        # VALIDATE ATTENDANCE STATUS

        for student in student_list:

            student_id = student['id']

            status = request.form.get(
                f'status_{student_id}'
            )

            if status not in ['Present', 'Absent']:

                flash(
                    'Please mark attendance for every student.',
                    'error'
                )

                return redirect(redirect_url)

            attendance_records.append(
                (student_id, attendance_date, status)
            )

        # INSERT OR UPDATE ATTENDANCE

        query = """
        INSERT INTO attendance
        (student_id, attendance_date, status)
        VALUES (%s, %s, %s) AS new_record
        ON DUPLICATE KEY UPDATE
        status = new_record.status
        """

        cursor.executemany(
            query,
            attendance_records
        )

        db.commit()

        flash(
            'Attendance saved successfully!',
            'success'
        )

    except IntegrityError:

        db.rollback()

        flash('Unable to save attendance.', 'error')

    finally:

        cursor.close()
        db.close()

    return redirect(redirect_url)


# 12. ATTENDANCE HISTORY ROUTE

@app.route('/attendance_history')
@login_required
def attendance_history():

    course_list = get_all_courses()

    selected_course = request.args.get('course', '').strip()
    selected_year = request.args.get('year', '').strip()
    from_date = request.args.get('from_date', '').strip()
    to_date = request.args.get('to_date', '').strip()
    search = request.args.get('search', '').strip()

    student_id = request.args.get('student_id', type=int)

    # DATE VALIDATION

    try:

        start = date.fromisoformat(from_date) if from_date else None
        end = date.fromisoformat(to_date) if to_date else None

        if start and end and start > end:

            flash('From Date cannot be after To Date.', 'error')

            return redirect('/attendance_history')

        if (
            (start and start > date.today())
            or (end and end > date.today())
        ):

            flash('Future dates are not allowed.', 'error')

            return redirect('/attendance_history')

    except ValueError:

        flash('Please select valid dates.', 'error')

        return redirect('/attendance_history')

    # COURSE VALIDATION

    if selected_course:

        course_details = next(
            (
                course for course in course_list
                if course['course_name'] == selected_course
            ),
            None
        )

        if course_details is None:

            flash('Invalid course selected.', 'error')

            return redirect('/attendance_history')

        if selected_year:

            if (
                selected_year not in ['1', '2', '3', '4', '5']
                or int(selected_year) > course_details['duration']
            ):

                flash('Invalid year selected.', 'error')

                return redirect('/attendance_history')

    elif selected_year:

        flash('Please select a course first.', 'error')

        return redirect('/attendance_history')

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        # ATTENDANCE REPORT QUERY

        query = """
        SELECT
            s.id,
            s.roll_number,
            s.name,
            s.course,
            s.year,

            COUNT(a.id) AS total_days,

            SUM(
                CASE WHEN a.status = 'Present'
                THEN 1 ELSE 0 END
            ) AS present_days,

            SUM(
                CASE WHEN a.status = 'Absent'
                THEN 1 ELSE 0 END
            ) AS absent_days,

            ROUND(
                SUM(
                    CASE WHEN a.status = 'Present'
                    THEN 1 ELSE 0 END
                ) * 100.0 / NULLIF(COUNT(a.id), 0),
                2
            ) AS attendance_percentage

        FROM students s

        LEFT JOIN attendance a
            ON s.id = a.student_id
        """

        params = []

        # DATE FILTERS

        if start:

            query += " AND a.attendance_date >= %s"
            params.append(start)

        if end:

            query += " AND a.attendance_date <= %s"
            params.append(end)

        query += " WHERE 1=1"

        # COURSE FILTER

        if selected_course:

            query += " AND s.course = %s"
            params.append(selected_course)

        # YEAR FILTER

        if selected_year:

            query += " AND s.year = %s"
            params.append(int(selected_year))

        # SEARCH FILTER

        if search:

            query += """
                AND (
                    s.name LIKE %s
                    OR s.roll_number LIKE %s
                )
            """

            params.extend(
                [f'%{search}%', f'%{search}%']
            )

        query += """
            GROUP BY
                s.id,
                s.roll_number,
                s.name,
                s.course,
                s.year

            ORDER BY s.name, s.id
        """

        cursor.execute(query, tuple(params))

        attendance_report = cursor.fetchall()

        # SUMMARY CALCULATIONS

        total_students = len(attendance_report)

        percentages = [
            float(student['attendance_percentage'])
            for student in attendance_report
            if student['attendance_percentage'] is not None
        ]

        average_attendance = (
            round(sum(percentages) / len(percentages), 2)
            if percentages else None
        )

        good_attendance = sum(
            1 for percentage in percentages
            if percentage >= 75
        )

        low_attendance = sum(
            1 for percentage in percentages
            if percentage < 75
        )

        no_attendance = total_students - len(percentages)

        # INDIVIDUAL STUDENT HISTORY

        selected_student = None
        student_history = []

        if student_id is not None:

            selected_student = next(
                (
                    student
                    for student in attendance_report
                    if student['id'] == student_id
                ),
                None
            )

            if selected_student:

                history_query = """
                    SELECT attendance_date, status
                    FROM attendance
                    WHERE student_id = %s
                """

                history_params = [student_id]

                if start:

                    history_query += " AND attendance_date >= %s"
                    history_params.append(start)

                if end:

                    history_query += " AND attendance_date <= %s"
                    history_params.append(end)

                history_query += " ORDER BY attendance_date DESC"

                cursor.execute(
                    history_query,
                    tuple(history_params)
                )

                student_history = cursor.fetchall()

            else:

                flash('Student not found in selected filters.', 'error')

        return render_template(
            'attendance_history.html',
            courses=course_list,
            report=attendance_report,
            total_students=total_students,
            average_attendance=average_attendance,
            good_attendance=good_attendance,
            low_attendance=low_attendance,
            no_attendance=no_attendance,
            selected_course=selected_course,
            selected_year=selected_year,
            from_date=from_date,
            to_date=to_date,
            search=search,
            selected_student=selected_student,
            student_history=student_history,
            today=date.today().isoformat()
        )

    finally:

        cursor.close()
        db.close()


# 13. ADMIN SETTINGS ROUTE

@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():

    if 'settings_token' not in session:
        session['settings_token'] = token_hex(32)

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    try:

        cursor.execute(
            "SELECT * FROM admins WHERE id=%s",
            (session['admin_id'],)
        )

        admin = cursor.fetchone()

        if admin is None:
            session.clear()
            flash('Please login again.', 'error')
            return redirect('/login')

        if request.method == 'POST':

            # FORM SECURITY

            token = request.form.get('csrf_token', '')

            if not compare_digest(
                session['settings_token'], token
            ):
                flash('Invalid request. Please try again.', 'error')
                return redirect('/settings')

            action = request.form.get('action', '')

            current_password = request.form.get(
                'current_password', ''
            )

            # VERIFY CURRENT PASSWORD

            if not check_password_hash(
                admin['password_hash'], current_password
            ):

                flash('Current password is incorrect.', 'error')
                return redirect('/settings')

            # CHANGE USERNAME

            if action == 'change_username':

                new_username = request.form.get(
                    'new_username', ''
                ).strip()

                if not 3 <= len(new_username) <= 50:

                    flash(
                        'Username must contain 3 to 50 characters.',
                        'error'
                    )

                    return redirect('/settings')

                if not all(
                    char.isalnum() or char == '_'
                    for char in new_username
                ):

                    flash(
                        'Username can only contain letters, numbers and underscores.',
                        'error'
                    )

                    return redirect('/settings')

                if new_username == admin['username']:

                    flash('Username is already the same.', 'error')
                    return redirect('/settings')

                cursor.execute(
                    "UPDATE admins SET username=%s WHERE id=%s",
                    (new_username, session['admin_id'])
                )

                db.commit()

                session['admin_username'] = new_username

                flash(
                    'Username updated successfully!',
                    'success'
                )

                return redirect('/settings')

            # CHANGE PASSWORD

            elif action == 'change_password':

                new_password = request.form.get(
                    'new_password', ''
                )

                confirm_password = request.form.get(
                    'confirm_password', ''
                )

                if not 8 <= len(new_password) <= 128:

                    flash(
                        'Password must contain 8 to 128 characters.',
                        'error'
                    )

                    return redirect('/settings')

                if new_password != confirm_password:

                    flash('New passwords do not match.', 'error')
                    return redirect('/settings')

                if new_password == current_password:

                    flash(
                        'New password must be different from current password.',
                        'error'
                    )

                    return redirect('/settings')

                password_hash = generate_password_hash(
                    new_password
                )

                cursor.execute(
                    """
                    UPDATE admins
                    SET password_hash=%s
                    WHERE id=%s
                    """,
                    (password_hash, session['admin_id'])
                )

                db.commit()

                session.clear()

                flash(
                    'Password updated successfully. Please login again.',
                    'success'
                )

                return redirect('/login')

            else:

                flash('Invalid action.', 'error')
                return redirect('/settings')

        return render_template(
            'settings.html',
            admin=admin
        )

    except IntegrityError:

        db.rollback()

        flash('Username already exists.', 'error')

        return redirect('/settings')

    finally:

        cursor.close()
        db.close()



if __name__ == '__main__':
    app.run(debug=True)