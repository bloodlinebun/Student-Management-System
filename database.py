import mysql.connector

def get_db_connection():
    connection = mysql.connector.connect(
        host="localhost",
        user="root",
        password="iamblood4604@",
        database="student_management"
    )

    return connection