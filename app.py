from flask import Flask, render_template, request, redirect

import sqlite3
from sqlite3 import Error

from flask_bcrypt import Bcrypt

app = Flask(__name__)
bcrypt = Bcrypt(app)
app.secret_key = 'lordofthemysteries'

DATABASE = 'main_kitchen_db'


# FUNCTIONS
def create_db_connection(db_file):
    """
       creates a connection with the specified database
       :param db_file: a string that contains the location of the database file
       :return: returns the connection to the database
    """
    try:
        connection = sqlite3.connect(db_file)
        return connection
    except Error as e:
        print(e)
    return None


def create_table(db_file, query, field_parameters=()):
    """
    creates the table or the results from a specified database with the query(command)
    :param field_parameters: contains either a tuple or list but defaults to an empty tuple
    :param db_file: a string that contains the database location
    :param query: a sqlite3 command that we will execute that contains the needs
    :return: returns as 2d list with the records from the database
    """
    con = create_db_connection(db_file)
    cur = con.cursor()

    # this enables passing field parameters to the cursor execute
    if field_parameters:
        cur.execute(query, field_parameters)
    else:
        cur.execute(query)

    results = cur. fetchall()
    con.close()
    return results


@app.route('/')
def render_home_page():  # put application's code here
    return render_template('home.html')


@app.route('/login', methods=['GET', 'POST'])
def render_login_page():

    """
    renders and handles the login route
    :return: either redirects back to home page indicating a successful login
            or stays in the page indicating some form of error
    """
    if request.method == "POST":
        email_entered = request.form.get("email_entered").strip().lower()
        password_entered = request.form.get("password_entered")

        query = "SELECT user_email FROM users WHERE user_password=?"
        matching_users = create_table(DATABASE, query, (password_entered,))
        if matching_users:
            for user in matching_users:
                pass

        return redirect("/")
    return render_template('login.html')


@app.route('/signup', methods=['GET', 'POST'])
def render_signup_page():
    return render_template('signup.html')


# MAIN
if __name__ == '__main__':
    app.run()
