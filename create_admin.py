from database import get_db_connection
from werkzeug.security import generate_password_hash
from mysql.connector import IntegrityError
from getpass import getpass


username = "admin"

password = getpass("Enter admin password: ")
confirm_password = getpass("Confirm admin password: ")

if len(password) < 8:
    print("Password must contain at least 8 characters.")
    exit()

if password != confirm_password:
    print("Passwords do not match.")
    exit()


password_hash = generate_password_hash(password)

db = get_db_connection()
cursor = db.cursor()

try:

    query = """
    INSERT INTO admins (username, password_hash)
    VALUES (%s, %s)
    """

    values = (username, password_hash)

    cursor.execute(query, values)
    db.commit()

    print("Admin account created successfully!")
    print("Username:", username)

except IntegrityError as e:

    db.rollback()

    if e.errno == 1062:
        print("Admin username already exists!")
    else:
        print("Unable to create admin account.")

finally:

    cursor.close()
    db.close()