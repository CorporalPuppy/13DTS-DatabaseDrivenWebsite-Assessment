from flask import Flask, render_template, request, redirect, session, flash

import os
import sqlite3
from sqlite3 import Error
from flask_bcrypt import Bcrypt
from datetime import datetime
from werkzeug.utils import secure_filename

DATABASE = 'main_kitchen_db'
UPLOAD_FOLDER = "./static/assets/recipe_images"  # path to the folder used to upload recipe images
ALLOWED_EXTENSIONS = {"png", 'jpg', 'jpeg'}  # allowed file extensions for the images

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
bcrypt = Bcrypt(app)
app.secret_key = 'lordofthemysteries'


# FUNCTIONS
def is_logged_in():
    """
    function that returns whether a user is logged in & updated the session keys
    :return: returns true or false
    """
    if session.get('user_id') is None:
        print("Not Logged In")
        return False
    else:
        # confirm account still exists in db
        check_query = "SELECT user_id, user_email, user_firstname, is_admin FROM users WHERE user_id=?"
        user = execute_database_query(DATABASE, check_query, (session['user_id'],),
                                      row_factory_mode=True, fetch_one=True)
        if user is None:
            flash("account error - account suddenly does not exist")
            logout()
            return redirect("/login")

        # update account settings
        session['user_id'] = user['user_id']
        session['user_email'] = user['user_email']
        session['user_firstname'] = user['user_firstname']
        if user['is_admin'] == 1:
            session['is_admin'] = True
        else:
            session['is_admin'] = False

        print("Logged In")
        return True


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


def execute_database_query(db_file, query, field_parameters=(),
                           fetch_one=False, commit_mode=False, row_factory_mode=False):
    """
    creates an immutable table that contains all the specified query details
    essentially acting as a solution for all sqlite commands
    :param commit_mode: defaults to False and will be used when INSERT, UPDATE, DELETE are being used in the query
    :param row_factory_mode: defaults to False and will return a sqlite row object when True
    :param fetch_one: defaults to False and will return only 1 row if True
    :param field_parameters: contains either a tuple or list
            but defaults to an empty tuple of the parameters passed to the query
    :param db_file: a string that contains the database location
    :param query: a sqlite3 command that we will execute that contains the needs
    :return: returns a table that contains the query details and specifications
    """
    con = create_db_connection(db_file)

    # either we generate a row factory or a tuple based
    # credits to: https://zetcode.com/python/sqlite3-cursor-row-factory/
    if row_factory_mode:
        con.row_factory = sqlite3.Row

    cur = con.cursor()
    # this enables passing field parameters to the cursor execute
    if field_parameters:
        cur.execute(query, field_parameters)
    else:
        cur.execute(query)
    # either we are inserting or fetching we do different things
    if commit_mode:
        con.commit()
        con.close()
        return

    if fetch_one:
        results = cur.fetchone()
    else:
        results = cur.fetchall()
    con.close()
    return results


def allowed_file(filename):
    """
    checks if the file entered is in acceptable format
    :param filename: references the name of the file checked('example.jpg')
    :return: returns True or False
    """
    # credit to: https://flask.palletsprojects.com/en/stable/patterns/fileuploads/
    # essentially we are splitting the filename from the name and the extension
    # we then check if that extension matches any of the ones specified in ALLOWED_EXTENSIONS
    # rsplit() is just split() but starting from the right
    # sure we are separating the extensions and not anything else
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def convert_row_obj(row_obj):
    """
    Convert a sqlite3 row object to a native python object dictionary
    :param row_obj: contains the sqlite3 row object to be converted
    :return: returns a python dictionary
    """
    if isinstance(row_obj, dict):  # double checks that target is a sqlite row object
        return row_obj

    keys = row_obj.keys()
    values = list(row_obj)  # credit to: https://www.w3schools.com/python/ref_func_list.asp

    python_dict = dict.fromkeys(keys)  # credit to: https://www.w3schools.com/python/ref_dictionary_fromkeys.asp
    for i in range(len(python_dict)):
        python_dict[keys[i]] = values[i]

    return python_dict


def convert_list_of_rows(target_list):
    """
    converts a list of row objects to a list of python lists
    :param target_list: contains the list of row objects [RowObj, RowObj2, RowOb3]
    :return: returns a list of python dictionaries rather than a list of row objects
    """
    new_list = []
    # a fallback in case list is not a list of row objects
    try:
        for row in target_list:
            row = convert_row_obj(row)
            new_list.append(row)
    except IndexError:
        return target_list

    return new_list


def list_ingredients(recipe_id):
    """
    compiles all related ingredients and its information into a python list object
    :param recipe_id: contains the recipe that we are compiling ingredients for
    :return: returns a list of dictionaries each representing an ingredient in the recipe
    """
    # get all related products/ingredients to the recipe
    recipe_ingredients_query = "SELECT " \
                               "products.product_id, products.product_name, " \
                               "products.quantity AS amount_available, " \
                               "recipe_ingredients.amount AS amount_needed, " \
                               "recipe_ingredients.fk_recipe_id AS recipe_id " \
                               "FROM " \
                               "recipe_ingredients INNER JOIN products " \
                               "ON products.product_id = recipe_ingredients.fk_product_id " \
                               "WHERE recipe_id=?"
    recipe_ingredients = execute_database_query(DATABASE, recipe_ingredients_query, (recipe_id,), row_factory_mode=True)
    # compile contents into a list
    ingredients = convert_list_of_rows(recipe_ingredients)

    return ingredients


def invert_datetime_obj_format(target):
    """
    This function will return a string if a datetime is called or the other way around
    :param target: contains either the datetime or the string to be converted
    :return: returns the inverted object format
    """
    # credit to: https://www.w3schools.com/python/python_datetime.asp
    standard_format = "%Y-%m-%d %H:%M"

    if isinstance(target, datetime):  # convert datetime to string
        # convert to a string
        inverted_result = target.strftime(standard_format)
        return inverted_result
    else:  # convert string to datetime
        # credit to: https://www.geeksforgeeks.org/python/python-datetime-strptime-function/
        inverted_result = datetime.strptime(target, standard_format)
        return inverted_result


def is_craftable(recipe_id):
    """
    checks whether the recipe is craftable or not
    :param recipe_id: refers to the recipe that is being checked
    :return: returns a true or false
    """
    # get all ingredients of the recipe into a 2d list
    ingredients = list_ingredients(recipe_id)
    craftable = False
    craftable_points = 0  # should match the length of the ingredient list
    for product in ingredients:
        if product['amount_available'] >= product['amount_needed']:
            craftable_points += 1
    if craftable_points == len(ingredients):
        craftable = True

    return craftable


# ROUTES
@app.route('/')
def render_home_page():
    """
    renders the home page of the website
    :return: returns a rendered website
    """
    return render_template('home.html', is_logged_in=is_logged_in())


@app.route('/products', methods=["GET", "POST"])
def render_products():
    """
    renders a list viewer that displays all the products in the database
    :return: returns a rendered view of the products
    """
    # get sort settings
    if request.form.get("sort") is not None:
        sort_entered = request.form.get("sort")
    else:
        sort_entered = "name_asc"

    sort_dict = {  # used for convertion of string name keys to actually query commands
        "name_asc": "product_name ASC",
        "name_desc": "product_name DESC",
        "quantity_asc": "quantity ASC",
        "quantity_desc": "quantity DESC"
    }
    # credit to: https://www.w3schools.com/python/ref_dictionary_get.asp
    sort_entered = sort_dict.get(sort_entered, "product_name ASC")

    list_product_query = "SELECT " \
                         "products.product_id, products.product_name, products.quantity, products.size, " \
                         "categories.category_id, categories.category_name " \
                         "FROM products INNER JOIN categories ON categories.category_id = products.fk_category_id " \
                         f"ORDER BY {sort_entered}"
    row_products = execute_database_query(DATABASE, list_product_query, row_factory_mode=True)
    products = convert_list_of_rows(row_products)

    # revert sort entered to original
    sort_entered = request.form.get('sort')
    return render_template('products.html', products=products, is_logged_in=is_logged_in(), sort_entered=sort_entered)


@app.route('/product/<product_id>', methods=['GET', 'POST'])
def render_product(product_id):
    """
    renders a page with all the details of the specified product
    :param product_id: the primary key of the product being displayed
    :return: a rendered detailed viewer
    """
    list_product_query = "SELECT " \
                         "products.product_id, products.product_name, products.quantity, products.size, " \
                         "categories.category_id, categories.category_name " \
                         "FROM products INNER JOIN categories ON categories.category_id = products.fk_category_id " \
                         "WHERE product_id=?"
    product = execute_database_query(DATABASE, list_product_query, (product_id,), row_factory_mode=True, fetch_one=True)
    product = convert_row_obj(product)

    return render_template('product.html', product=product, is_logged_in=is_logged_in())


@app.route('/products/new', methods=['GET', 'POST'])
def render_new_products():
    """
    renders a form to fill out for new products you want to add
    :return: a form for a new product entry
    """
    if request.method == 'POST':
        product_name_entered = request.form.get('product_name_entered').title()
        product_quantity_entered = int(request.form.get('product_quantity_entered'))
        category_id_entered = int(request.form.get('category_id_entered'))
        # default size entered to 0
        try:
            average_size_entered = int(request.form.get('average_size_entered'))
        except ValueError:
            average_size_entered = 0

        products_query = "SELECT product_name FROM products WHERE product_name=?"
        results = execute_database_query(DATABASE, products_query, (product_name_entered,))
        # check if a product matches the one entered
        for row in results:
            if row[0] == product_name_entered:
                flash(f"{product_name_entered} already exists")
                return redirect('/new_entries?error=product+already+exists')

        insert_new_product_query = "INSERT INTO products (product_name, fk_category_id, quantity, size)" \
                                   "VALUES (?,?,?,?)"
        execute_database_query(DATABASE, insert_new_product_query,
                               (product_name_entered, category_id_entered,
                                product_quantity_entered, average_size_entered), commit_mode=True)
        flash(f"{product_name_entered} has been added to the index")
        return redirect('/products')

    # display categories available
    category_query = "SELECT category_id, category_name FROM categories"
    categories = execute_database_query(DATABASE, category_query)

    return render_template('new_product.html', categories=categories, is_logged_in=is_logged_in())


@app.route('/product/update/<product_id>/<field>', methods=['GET', 'POST'])
def render_update_products(product_id, field):
    """
    renders a page that handles the change of a value in products
    :param product_id: the primary key of the product
    :param field: the table field that is affected and changed
    :return: a rendered form to fill out to update product details
    """
    # find out what table the field is related to
    if "category" in field:
        table_name = 'categories'
    else:
        table_name = 'products'

    # get product details just for viewing purposes
    product_name_query = "SELECT product_id, product_name, category_id, category_name FROM products " \
                         "INNER JOIN categories ON products.fk_category_id = categories.category_id " \
                         "WHERE product_id=?"
    product = execute_database_query(DATABASE, product_name_query, (product_id,),
                                     fetch_one=True, row_factory_mode=True)

    # get the field type of the field updated
    # remember to include other tables when needed
    type_of_query = f"SELECT typeof({field}) FROM products " \
                    f"INNER JOIN categories ON categories.category_id = products.fk_category_id"
    type_of = execute_database_query(DATABASE, type_of_query, fetch_one=True)
    if type_of[0] == "integer":
        type_of = 'number'
    else:
        type_of = 'text'

    # get all categories to display excluding current category
    categories_query = "SELECT category_id, category_name FROM categories WHERE category_id != ?"
    row_categories = execute_database_query(DATABASE, categories_query, (product['category_id'],),
                                            row_factory_mode=True)
    # convert sqlite row objects to python objects
    categories = convert_list_of_rows(row_categories)

    # handle post request to update values
    if request.method == 'POST':
        # get new value intended to be updated
        input_update = request.form.get(f"{field}_entered")
        if type_of == 'number':
            input_update = int(request.form.get(f"{field}_entered"))
        if field == 'category_name':
            input_update = int(request.form.get(f"category_id_entered"))

        # update values in the product table
        if table_name == 'categories':
            update_query = f"UPDATE products SET fk_category_id=? WHERE product_id=?"
            execute_database_query(DATABASE, update_query, (input_update, product_id), commit_mode=True)
        else:
            update_query = f"UPDATE products SET {field}=? WHERE product_id=?"
            execute_database_query(DATABASE, update_query, (input_update, product_id), commit_mode=True)

        flash(f"Updated {field}")
        return redirect(f'/product/{product_id}')

    return render_template('update_product.html', field=field, product=product, type_of=type_of, categories=categories,
                           is_logged_in=is_logged_in())


@app.route('/recipes/new', methods=["GET", "POST"])
def render_new_recipes():
    """
    renders a form to fill out for new recipes you want to add
    :return: a form to fill out for all a new recipe entry
    """
    products_query = "SELECT product_id, product_name FROM products"
    products = execute_database_query(DATABASE, products_query, row_factory_mode=True)

    if request.method == "POST":
        recipe_name_entered = request.form.get('recipe_name_entered').title().strip()
        instructions_entered = request.form.get("instructions_entered")  # a string with \r\n to separate them

        # check if recipe name already exists
        match_query = "SELECT recipe_name FROM recipes WHERE recipe_name=?"
        recipe_match = execute_database_query(DATABASE, match_query, (recipe_name_entered,), fetch_one=True)
        if recipe_match is not None:
            flash(f"{recipe_name_entered} already exists")
            return redirect("/recipes/new")
        # credit to: https://flask.palletsprojects.com/en/stable/patterns/fileuploads/
        file = request.files.get("image_entered")
        if file and allowed_file(file.filename):
            # change the file name entered to a safer and more compatible format
            # save the file to the path with the new name
            filename = recipe_name_entered + "-" + file.filename
            filename = secure_filename(filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        # get ingredients
        ingredients_entered = []
        for product in products:
            if request.form.get(f"{product['product_id']}") is not None:
                amount_entered = request.form.get(f"{product['product_id']}_amount")
                # revert to default 1 amount if none specified
                if int(amount_entered) < 1:
                    amount_entered = 1
                ingredient = {"product_id": product['product_id'], "amount": int(amount_entered)}
                ingredients_entered.append(ingredient)

        # convert instructions into a list
        instructions_entered = instructions_entered.replace("\r", "").strip()
        instructions_entered = instructions_entered.split("\n")
        # convert instructions list into a string form
        instructions_entered = str(instructions_entered)

        # insert recipe
        if file and allowed_file(file.filename):
            insert_recipe_query = "INSERT INTO recipes (recipe_name, instructions, recipe_image) " \
                                  "VALUES (?,?,?)"
            execute_database_query(DATABASE, insert_recipe_query,
                                   (recipe_name_entered, instructions_entered, filename), commit_mode=True)
        else:
            insert_recipe_query = "INSERT INTO recipes (recipe_name, instructions) " \
                                  "VALUES (?,?)"
            execute_database_query(DATABASE, insert_recipe_query,
                                   (recipe_name_entered, instructions_entered), commit_mode=True)
        # get the recipe_id
        latest_recipe_query = "SELECT recipe_id FROM recipes ORDER BY recipe_id DESC"
        latest_recipe = execute_database_query(DATABASE, latest_recipe_query, fetch_one=True, row_factory_mode=True)

        # insert ingredients
        for ingredient in ingredients_entered:
            insert_ingredients_query = "INSERT INTO recipe_ingredients (fk_recipe_id, fk_product_id, amount) " \
                                       "VALUES (?,?,?)"
            execute_database_query(DATABASE, insert_ingredients_query,
                                   (latest_recipe["recipe_id"], ingredient['product_id'], ingredient['amount']),
                                   commit_mode=True)

        flash(f"{recipe_name_entered} has been added to the index")
        return redirect("/")

    return render_template('new_recipe.html', products=products, is_logged_in=is_logged_in())


@app.route('/recipe/update/<recipe_id>/<field>', methods=['GET', "POST"])
def render_recipe_update(recipe_id, field):
    """
    renders a page that handles the change of a value in a recipe
    :param recipe_id: the primary key of the recipe
    :param field: the table field name that is affected and change
    :return: a rendered form to fill out for new details
    """
    # get recipe details
    recipe_detail_query = "SELECT * FROM recipes WHERE recipe_id=?"
    recipe = execute_database_query(DATABASE, recipe_detail_query, (recipe_id,), fetch_one=True, row_factory_mode=True)
    recipe = convert_row_obj(recipe)

    # set input type of the field
    if field == "ingredients":
        # handle ingredients
        input_type = ""
    elif field == 'dietary_requirements':
        input_type = ""
    else:
        input_type_query = f"SELECT typeof({field}) FROM recipes " \
                           f"INNER JOIN recipe_ingredients ON recipes.recipe_id = recipe_ingredients.fk_recipe_id"
        input_type = execute_database_query(DATABASE, input_type_query, fetch_one=True)
        input_type = input_type[0]
        # change integer and text to relevant inputs
        if input_type == "integer":
            input_type = "number"
        else:
            input_type = "text"

        # handle instructions being a textarea
        if field == "instructions":
            input_type = 'textarea'

    # get all dietary requirements
    # credit to: https://www.sqlitetutorial.net/sqlite-left-join/
    dietary_query = "SELECT dietary_id, dietary_name, fk_recipe_id " \
                    "FROM dietary_requirements LEFT JOIN dietary_assignments " \
                    "ON dietary_requirements.dietary_id = dietary_assignments.fk_dietary_id " \
                    "AND dietary_assignments.fk_recipe_id=?"
    row_dietary = execute_database_query(DATABASE, dietary_query, (recipe_id,), row_factory_mode=True)
    dietary_requirements = convert_list_of_rows(row_dietary)

    # get all products
    # credit to: https://www.sqlitetutorial.net/sqlite-left-join/
    products_query = "SELECT products.product_id, products.product_name, " \
                     "recipe_ingredients.fk_recipe_id, recipe_ingredients.amount " \
                     "FROM products LEFT JOIN recipe_ingredients " \
                     "ON products.product_id = recipe_ingredients.fk_product_id " \
                     "AND recipe_ingredients.fk_recipe_id=?"
    row_products = execute_database_query(DATABASE, products_query, (recipe_id,), row_factory_mode=True)
    products = convert_list_of_rows(row_products)

    # handle post request
    if request.method == "POST":
        # handle inputs separate from ingredients and the rest
        if field == "recipe_name":
            input_entered = request.form.get(f"{field}_entered").title()
        elif field == "instructions":
            input_entered = request.form.get(f"{field}_entered")
            # split instructions to a list then back to str
            input_entered = input_entered.replace("\r", "").strip()
            input_entered = input_entered.split("\n")
            input_entered = str(input_entered)
        elif field == "crafting_count":
            input_entered = int(request.form.get(f"{field}_entered"))
        elif field == "bookmarked":
            input_entered = request.form.get(f"{field}_entered")
            if input_entered is not None:
                input_entered = 1
            else:
                input_entered = 0
        elif field == "ingredients":
            input_entered = []
            for product in products:
                if request.form.get(f"{product['product_id']}_status") is not None:
                    amount_entered = request.form.get(f"{product['product_id']}_amount")
                    # revert to default 1 amount if none specified
                    if int(amount_entered) < 1:
                        amount_entered = 1
                    ingredient = {"product_id": product['product_id'], "amount": int(amount_entered)}
                    input_entered.append(ingredient)
        elif field == 'dietary_requirements':
            input_entered = []
            for requirement in dietary_requirements:
                if request.form.get(f"{requirement['dietary_id']}_status") is not None:
                    requirements = {"dietary_id": requirement['dietary_id']}
                    input_entered.append(requirements)
        elif field == 'credits':
            input_entered = request.form.get(f"{field}_entered")
        else:
            flash("Internal Server Error - Contact Admin")
            return redirect('/recipes')

        # update values
        if field == 'ingredients':
            # delete all previous instances of ingredients in the recipe
            # credit to: https://www.sqlitetutorial.net/sqlite-delete/
            delete_query = "DELETE FROM recipe_ingredients WHERE fk_recipe_id=?"
            execute_database_query(DATABASE, delete_query, (recipe_id,), commit_mode=True)
            # insert new recipe_ingredients
            for ingredient in input_entered:
                insert_ingredient_query = "INSERT INTO recipe_ingredients (fk_recipe_id, fk_product_id, amount) " \
                                          "VALUES (?,?,?)"
                execute_database_query(DATABASE, insert_ingredient_query,
                                       (recipe_id, ingredient['product_id'], ingredient['amount']), commit_mode=True)

            flash(f"updated ingredients")
            return redirect(f"/recipe/{recipe_id}")
        elif field == 'dietary_requirements':
            # delete all previous instances of a dietary requirement in the assignment
            # credit to: https://www.sqlitetutorial.net/sqlite-delete/
            delete_query = "DELETE FROM dietary_assignments WHERE fk_recipe_id=?"
            execute_database_query(DATABASE, delete_query, (recipe_id,), commit_mode=True)
            # insert new requirements
            for requirement in input_entered:
                insert_requirement_query = "INSERT INTO dietary_assignments (fk_recipe_id, fk_dietary_id) VALUES (?,?)"
                execute_database_query(DATABASE, insert_requirement_query, (recipe_id, requirement['dietary_id']),
                                       commit_mode=True)
            flash("updated dietary tags")
            return redirect(f"/recipe/{recipe_id}")
        else:
            update_query = f"UPDATE recipes SET {field}=? WHERE recipe_id=?"
            execute_database_query(DATABASE, update_query, (input_entered, recipe_id), commit_mode=True)

            flash(f"updated {field.replace('_', ' ').title()}")
            return redirect(f"/recipe/{recipe_id}")
    return render_template('update_recipe.html', field=field, recipe=recipe, input_type=input_type, products=products,
                           dietary_requirements=dietary_requirements, is_logged_in=is_logged_in())


@app.route("/delete/<table>/<primary_field_name>/<primary_key>/<field_name>", methods=["GET", "POST"])
def render_delete_record_confirmation(table, primary_field_name, primary_key, field_name):
    """
    handles the confirmation of deletion of any record
    :param field_name: the table field name that is affected and whose value is being changed
    :param primary_field_name: the name of the primary key field name of the record
    :param table: the table that is being affected and used
    :param primary_key: contains the primary key of the record deleted
    :return: returns rendered confirmation page
    """
    if not is_logged_in():
        flash("need to be logged in to edit it")
        return redirect("/login")

    details_query = f"SELECT {field_name} FROM {table} WHERE {primary_field_name}=?"
    details = execute_database_query(DATABASE, details_query, (primary_key,), fetch_one=True)

    if request.method == 'POST':
        action = request.form.get("action")
        if action == "Delete":
            delete_query = f"DELETE FROM {table} WHERE {primary_field_name}=?"
            execute_database_query(DATABASE, delete_query, (primary_key,), commit_mode=True)

            if table == 'categories':
                # get all affected products id
                products_query = "SELECT product_id FROM products WHERE fk_category_id=?"
                row_product_id = execute_database_query(DATABASE, products_query, (primary_key,), row_factory_mode=True)
                product_id = []
                for product in row_product_id:
                    product = convert_row_obj(product)
                    product_id.append(int(product['product_id']))

                # delete from recipe ingredients
                for product in product_id:
                    delete_recipe_ingredient_query = "DELETE FROM recipe_ingredients WHERE fk_product_id=?"
                    execute_database_query(DATABASE, delete_recipe_ingredient_query, (product,), commit_mode=True)

                # delete product
                for product in product_id:
                    delete_product_query = "DELETE FROM products WHERE product_id=?"
                    execute_database_query(DATABASE, delete_product_query, (product,), commit_mode=True)

            if table == 'dietary_requirements':
                # get recipes affected
                dietary_id_query = "SELECT dietary_id FROM dietary_requirements"
                row_dietary_id = execute_database_query(DATABASE, dietary_id_query)
                dietary_id = []
                for dietary in row_dietary_id:
                    dietary_id.append(int(dietary[0]))

                delete_dietary_assignments_query = "DELETE FROM dietary_assignments WHERE fk_dietary_id=?"
                for dietary in dietary_id:
                    execute_database_query(DATABASE, delete_dietary_assignments_query, (dietary,), commit_mode=True)


            flash(f"{details[0]} deleted")
            return redirect("/admin")
        else:
            flash("deletion cancelled")
            return redirect("/admin")
    return render_template("delete_confirmation.html", details=details, is_logged_in=is_logged_in())


@app.route('/recipe/<recipe_id>', methods=['GET', "POST"])
def render_recipe(recipe_id):
    """
    renders a page with all the details of the specified recipe
    :param recipe_id: the primary key of the recipe being displayed
    :return: a rendered detailed recipe viewer
    """
    # get all relevant dietary tags
    dietary_requirements_query = "SELECT dietary_name, dietary_id, fk_recipe_id FROM dietary_assignments " \
                                 "INNER JOIN dietary_requirements ON dietary_id=fk_dietary_id " \
                                 "WHERE fk_recipe_id=?"
    row_dietary_requirements = execute_database_query(DATABASE, dietary_requirements_query, (recipe_id,),
                                                      row_factory_mode=True)
    dietary_requirements = convert_list_of_rows(row_dietary_requirements)

    # get all relevant crafting history details
    history_query = "SELECT " \
                    "crafting_history.date_crafted, " \
                    "users.user_firstname, users.user_lastname " \
                    "FROM crafting_history INNER JOIN users ON users.user_id = crafting_history.fk_user_id " \
                    "WHERE crafting_history.fk_recipe_id=?"
    row_history = execute_database_query(DATABASE, history_query, (recipe_id,), row_factory_mode=True)

    # convert history to a normal python
    history = []
    for record in row_history:
        record = convert_row_obj(record)
        record['date_crafted'] = invert_datetime_obj_format(record['date_crafted'])  # convert str to datetime
        record['date_crafted'] = record['date_crafted'].strftime("%d %b %Y - %I:%M%p")
        history.append(record)

    # get all relevant recipe details
    recipe_query = "SELECT recipes.recipe_id, recipes.recipe_name, recipes.instructions, " \
                   "recipes.recipe_image, recipes.crafting_count, recipes.bookmarked, recipes.credits " \
                   "FROM recipes WHERE recipes.recipe_id=?"
    recipe = execute_database_query(DATABASE, recipe_query, (recipe_id,), fetch_one=True, row_factory_mode=True)
    recipe = convert_row_obj(recipe)
    recipe['instructions'] = eval(recipe['instructions'])
    recipe['ingredients'] = list_ingredients(recipe_id)
    # create a new key,value with proper header names
    # pass the headings for the main details
    headers = {}
    for key in recipe.keys():
        new_key = key.replace("recipe_", "")
        new_key = new_key.title().strip()
        headers[key] = new_key
    recipe['headers'] = headers

    # check if we can craft recipe
    craftable = is_craftable(recipe_id)

    if request.method == 'POST':
        action = request.form.get("action")
        if action == "bookmark":
            # toggle bookmark
            bookmark_status_query = "SELECT bookmarked FROM recipes WHERE recipe_id=?"
            bookmark_status = execute_database_query(DATABASE, bookmark_status_query, (recipe_id,),
                                                     row_factory_mode=True, fetch_one=True)
            if bookmark_status['bookmarked'] == 1:
                new_status = 0
            else:
                new_status = 1
            update_query = "UPDATE recipes SET bookmarked=? WHERE recipe_id=?"
            execute_database_query(DATABASE, update_query, (new_status, recipe_id), commit_mode=True)
            flash("bookmark toggled")
            return redirect(f"/recipe/{recipe_id}")
        if action == "craft":
            # subtract products
            # credit to: https://www.sqlitetutorial.net/sqlite-update/
            for product in recipe['ingredients']:
                new_quantity = product['amount_available'] - product['amount_needed']
                update_query = "UPDATE products SET quantity=? WHERE product_id=?"
                # UPDATE and INSERT use the same .commit() that INSERT in execute_database_query() uses
                execute_database_query(DATABASE, update_query, (new_quantity, product['product_id']), commit_mode=True)
            # get current datetime
            current_datetime = invert_datetime_obj_format(datetime.now())
            # record craft to the log
            history_query = "INSERT INTO crafting_history (fk_recipe_id, date_crafted, fk_user_id) VALUES (?,?,?)"
            execute_database_query(DATABASE, history_query, (recipe['recipe_id'], current_datetime, session['user_id']),
                                   commit_mode=True)
            # update crafting_amount in recipes
            current_recipe_count_query = "SELECT crafting_count FROM recipes WHERE recipe_id=?"
            current_crafting_count = execute_database_query(DATABASE, current_recipe_count_query, (recipe_id,),
                                                            fetch_one=True, row_factory_mode=True)
            current_crafting_count = int(current_crafting_count['crafting_count'])

            recipe_count_query = "UPDATE recipes SET crafting_count=? WHERE recipe_id=?"
            execute_database_query(DATABASE, recipe_count_query, (current_crafting_count + 1, recipe_id),
                                   commit_mode=True)

            flash(f"{recipe['recipe_name']} has been crafted")
            return redirect('/recipes')
    return render_template('recipe.html', recipe=recipe,
                           craftable=craftable, history=history, dietary_requirements=dietary_requirements,
                           is_logged_in=is_logged_in())


@app.route('/recipes', methods=["GET", "POST"])
def render_recipes():
    """
    renders a viewer that displays all the recipes in the database
    :return: a rendered view of the recipes
    """
    # get filter set otherwise there are none
    if request.form.get("filter") is not None:
        filter_entered = request.form.get("filter")
    else:
        filter_entered = None

    # get sort values otherwise there are none
    if request.form.get("sort") is not None:
        sort_entered = request.form.get("sort")
    else:
        sort_entered = "name_asc"

    sort_dict = {  # a dictionary to bridge values received from html form to sqlite commands
        "name_asc": "recipe_name ASC",
        "name_desc": "recipe_name DESC",
        "count_asc": "crafting_count ASC",
        "count_desc": "crafting_count DESC"
    }
    # credit to: https://www.w3schools.com/python/ref_dictionary_get.asp
    sort_entered = sort_dict.get(sort_entered, "recipe_name ASC")
    # default option when no filters set and default ascending name sort
    recipe_query = f"SELECT * FROM recipes ORDER BY {sort_entered}"
    row_recipes = execute_database_query(DATABASE, recipe_query, row_factory_mode=True)

    # apply filters
    if filter_entered:
        if filter_entered == "craftable":
            # filter out recipes not craftable
            temp_row_recipes = []
            for recipe in row_recipes:
                if is_craftable(recipe['recipe_id']):
                    temp_row_recipes.append(recipe)
            row_recipes = temp_row_recipes
        elif filter_entered == 'bookmarked':
            recipe_query = f"SELECT * FROM recipes WHERE bookmarked=? ORDER BY {sort_entered}"
            row_recipes = execute_database_query(DATABASE, recipe_query, (1,), row_factory_mode=True)
        elif filter_entered == 'none':
            pass

    # convert sqlite3 row object to python obj dictionary
    recipes = []
    for recipe in row_recipes:
        modded_row = convert_row_obj(recipe)
        # convert instructions key and value pair to an actual list instead of a string
        # credit to: https://www.w3schools.com/python/ref_func_eval.asp
        modded_row['instructions'] = eval(modded_row['instructions'])
        modded_row['ingredients'] = list_ingredients(recipe['recipe_id'])
        # final modded_row layout
        # {'':'', '':'', ..... etc until ,'instructions':[] ,'ingredients':[{},{},{}]}
        recipes.append(modded_row)

    # revert sort_entered for visual purposes
    sort_entered = request.form.get('sort')
    return render_template('recipes.html', recipes=recipes, is_logged_in=is_logged_in(),
                           filter_entered=filter_entered, sort_entered=sort_entered)


@app.route("/category/new", methods=['GET', 'POST'])
def render_new_category_form():
    """
    renders a form to fill out for the creation of a new category
    :return: a rendered form to fill out for new category
            a redirect to home page upon successful addition
    """
    if not is_logged_in():
        flash("need to be logged in to edit it")
        return redirect("/login")

    if request.method == 'POST':
        category_name_entered = request.form.get("category_name_entered").title()
        # get all categories and try to similar check
        category_query = "SELECT category_name FROM categories"
        categories = execute_database_query(DATABASE, category_query, row_factory_mode=True)
        # check if category entered already exists
        for category in categories:
            if category['category_name'] == category_name_entered:
                flash(f"{category_name_entered} already exists")
                return redirect("/category/new")

        insert_query = "INSERT INTO categories (category_name) VALUES (?)"
        execute_database_query(DATABASE, insert_query, (category_name_entered,), commit_mode=True)

        flash(f"added {category_name_entered} as a new category")
        return redirect("/")
    return render_template("new_category.html", is_logged_in=is_logged_in())


@app.route("/dietary_requirements/new", methods=['GET', 'POST'])
def render_new_dietary_requirement_form():
    """
    renders a form to fill out for the creation of a new dietary requirement
    :return: a rendered form to fill out for new tags
            a redirect to home page upon successful addition
    """
    if not is_logged_in():
        flash("need to be logged in to edit it")
        return redirect("/login")

    if request.method == 'POST':
        dietary_name_entered = request.form.get('dietary_name_entered').title()
        # match and get all dietary requirements
        dietary_query = "SELECT dietary_name FROM dietary_requirements"
        dietary_requirements = execute_database_query(DATABASE, dietary_query, row_factory_mode=True)
        # check if dietary requirement entered already exists
        for dietary in dietary_requirements:
            if dietary['dietary_name'] == dietary_name_entered:
                flash(f"{dietary_name_entered} already exists")
                return redirect("/dietary_requirements/new")
        # insert new dietary
        insert_query = "INSERT INTO dietary_requirements (dietary_name) VALUES (?)"
        execute_database_query(DATABASE, insert_query, (dietary_name_entered,), commit_mode=True)

        flash(f"added {dietary_name_entered} as a new dietary tag")
        return redirect("/")
    return render_template("new_dietary_requirements.html", is_logged_in=is_logged_in())


@app.route('/admin', methods=['GET', "POST"])
def render_admin_page():
    """
    renders a page that handles the deletion of categories and dietary tags
    :return: returns a rendered page of the admin features
                or a redirect to a delete confirmation prompt
    """
    if not is_logged_in():
        flash("need to be logged in order to edit")
        return redirect("/login")

    if session['is_admin'] is None:
        flash("You are not admin")
        return redirect("/")

    # get all details needed for the website
    users_query = "SELECT * FROM users"
    users = execute_database_query(DATABASE, users_query, row_factory_mode=True)
    categories_query = "SELECT * FROM categories"
    categories = execute_database_query(DATABASE, categories_query, row_factory_mode=True)
    dietary_query = "SELECT * FROM dietary_requirements"
    dietary_requirements = execute_database_query(DATABASE, dietary_query, row_factory_mode=True)
    products_query = "SELECT * FROM products"
    products = execute_database_query(DATABASE, products_query, row_factory_mode=True)
    recipe_query = "SELECT * FROM recipes"
    recipes = execute_database_query(DATABASE, recipe_query, row_factory_mode=True)

    # handle changes
    if request.method == "POST":
        action = request.form.get('action')
        if action == "Apply Promotions/Demotions":
            for user in users:
                status = request.form.get(f"{user['user_id']}_status")
                update_query = "UPDATE users SET is_admin=? WHERE user_id=?"
                if status is not None:
                    execute_database_query(DATABASE, update_query, (1, user['user_id']), commit_mode=True)
                else:
                    execute_database_query(DATABASE, update_query, (0, user['user_id']), commit_mode=True)
            flash('updated user status')
            return redirect("/admin")
        elif "delete_user" in action:
            user_id = request.form.get('user_id')
            return redirect(f"/delete/users/user_id/{user_id}/user_email")
        elif "delete_category" in action:
            category_id = request.form.get('category_id')
            return redirect(f"/delete/categories/category_id/{category_id}/category_name")
        elif "delete_dietary" in action:
            dietary_id = request.form.get('dietary_id')
            return redirect(f"/delete/dietary_requirements/dietary_id/{dietary_id}/dietary_name")
        elif "delete_product" in action:
            product_id = request.form.get('product_id')
            return redirect(f"/delete/products/product_id/{product_id}/product_name")
        elif "delete_recipe" in action:
            recipe_id = request.form.get('recipe_id')
            return redirect(f"/delete/recipes/recipe_id/{recipe_id}/recipe_name")
    return render_template('admin.html', is_logged_in=is_logged_in(), users=users, categories=categories,
                           dietary_requirements=dietary_requirements, products=products, recipes=recipes)


@app.route('/login', methods=['GET', 'POST'])
def render_login_page():
    """
    renders and handles the login route
    :return: either redirects back to home page indicating a successful login
            or stays in the page indicating some form of error
    """
    if is_logged_in():
        flash("Already logged-in")
        return redirect('/?error=already+logged+in')

    if request.method == "POST":
        # get all input from page
        email_entered = request.form.get("email_entered").strip().lower()
        password_entered = request.form.get("password_entered")

        query = "SELECT user_id, user_email, user_firstname, user_password, is_admin FROM users WHERE user_email=?"
        user = execute_database_query(DATABASE, query, (email_entered,), row_factory_mode=True, fetch_one=True)

        # check if a user with the same email exists
        if user is None:
            flash("account does not exists")
            return redirect("/login")

        # add match password checking
        if not bcrypt.check_password_hash(user['user_password'], password_entered):
            flash("Password is incorrect")
            return redirect("/login?error=email+or+password+do+not+match")

        # save user details to session dictionary
        session['user_id'] = user['user_id']
        session['user_email'] = user['user_email']
        session['user_firstname'] = user['user_firstname']
        if user['is_admin'] == 1:
            session['is_admin'] = True
        else:
            session['is_admin'] = False

        flash(f"Welcome {session['user_firstname']}")
        return redirect("/")
    return render_template('login.html', is_logged_in=is_logged_in())


@app.route('/signup', methods=['GET', 'POST'])
def render_signup_page():
    """
    handles the creation of a new account in the database
    :return: a form to fill out for new users
    :return: the successful account creation message and redirect to home login page
    """
    if request.method == 'POST':
        first_name_entered = request.form.get('first_name_entered').strip().title()
        last_name_entered = request.form.get('last_name_entered').strip().title()
        email_entered = request.form.get('email_entered').lower().strip()
        password1_entered = request.form.get('password1_entered')
        password2_entered = request.form.get('password2_entered')

        if password1_entered != password2_entered:
            flash("Passwords do not match")
            return redirect("/signup?error=passwords+do+not+match")
        if len(password1_entered) < 8:
            flash("Length of password must be at least 8 characters long")
            return redirect("/signup?error=must+contain+at+least+9characters")

        check_query = "SELECT user_email FROM users WHERE user_email=?"
        matched_user_email = execute_database_query(DATABASE, check_query, (email_entered,), fetch_one=True)
        if matched_user_email is not None:
            flash(f"An account with {email_entered} already exists")
            return redirect("/signup?error=account+already+exists")

        hashed_password = bcrypt.generate_password_hash(password1_entered)
        signup_query = "INSERT INTO users (user_firstname, user_lastname, user_email, user_password) VALUES (?,?,?,?)"
        execute_database_query(DATABASE, signup_query,
                               (first_name_entered, last_name_entered, email_entered, hashed_password),
                               commit_mode=True)

        flash(f"An account with {email_entered} has been created. Log in to continue")
        return redirect("/login")
    return render_template('signup.html', is_logged_in=is_logged_in())


@app.route("/logout")
def logout():
    """
    logs and clears all the data of the user in the current session of the user
    :return: a logged out message and back to home page
    """
    flash(f"Goodbye {session['user_firstname']}")
    session.clear()

    return redirect("/?message=see+you+next+time")


# MAIN
if __name__ == '__main__':
    app.run()
