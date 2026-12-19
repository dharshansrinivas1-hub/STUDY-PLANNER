import mysql.connector

def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",        # your MySQL username
        password="Root@123",        # your MySQL password
        database="study_planner"  #current project
    )
