
from flask import Flask,render_template, request, redirect, url_for, session, flash, jsonify
from db_config import get_db_connection
from werkzeug.utils import secure_filename
import os
app = Flask(__name__)
app.secret_key = 'your_secret_key_change_this'

def fetch_categories():
    conn = get_db_connection()
    if conn is None:
        return []

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM categories")
        return cursor.fetchall()
    except Exception as e:
        print(f"Database error: {e}")
        return []
    finally:
        cursor.close()
        conn.close()


def fetch_products():
    conn = get_db_connection()
    if conn is None:
        return []

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT p.*, c.name AS category_name FROM products p "
            "LEFT JOIN categories c ON p.category_id = c.id"
        )
        return cursor.fetchall()
    except Exception as e:
        print(f"Database error: {e}")
        return []
    finally:
        cursor.close()
        conn.close()


def ensure_products_table():
    conn = get_db_connection()
    if conn is None:
        return

    try:
        cursor = conn.cursor()
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS products ("
            "id INT AUTO_INCREMENT PRIMARY KEY, "
            "name VARCHAR(255) NOT NULL, "
            "description TEXT, "
            "price DECIMAL(10,2) NOT NULL DEFAULT 0.00, "
            "image_url VARCHAR(255), "
            "category_id INT, "
            "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, "
            "FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL) "
            "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        )
        conn.commit()
    except Exception as e:
        print(f"Error ensuring products table: {e}")
    finally:
        cursor.close()
        conn.close()


def ensure_inquiry_table():
    conn = get_db_connection()
    if conn is None:
        return

    try:
        cursor = conn.cursor()
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS inquiry ("
            "id INT AUTO_INCREMENT PRIMARY KEY, "
            "name VARCHAR(255) NOT NULL, "
            "email VARCHAR(255) NOT NULL, "
            "subject VARCHAR(255) NOT NULL, "
            "message TEXT NOT NULL, "
            "`read` BOOLEAN DEFAULT FALSE, "
            "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP) "
            "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        )
        conn.commit()
        
        # Add 'read' column if it doesn't exist
        try:
            cursor.execute("ALTER TABLE inquiry ADD COLUMN `read` BOOLEAN DEFAULT FALSE")
            conn.commit()
        except:
            pass  # Column already exists
    except Exception as e:
        print(f"Error ensuring inquiry table: {e}")
    finally:
        cursor.close()
        conn.close()


@app.route("/")
def index():
    ensure_products_table()
    categories = fetch_categories()
    products = fetch_products()
    return render_template("index.html", categories=categories, products=products)


@app.route('/product')
def product():
    ensure_products_table()
    categories = fetch_categories()
    products = fetch_products()
    return render_template('product.html', categories=categories, products=products)


@app.route('/about')
def about():
    categories = fetch_categories()
    return render_template('about.html', categories=categories)

@app.route('/contact')
def contact():
    ensure_inquiry_table()
    categories = fetch_categories()
    return render_template('contact.html', categories=categories)

@app.route('/admin')
def admin():
    return render_template('login.html')

@app.route('/login', methods=['POST'])
def login():
    username = request.form.get('username')
    password = request.form.get('password')
    
    if not username or not password:
        return render_template('login.html', error='Please fill in all fields')
    
    conn = get_db_connection()
    if conn is None:
        return render_template('login.html', error='Database connection error')
    
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM user WHERE username = %s AND password = %s", (username, password))
        user = cursor.fetchone()
        
        if user:
            # Login successful, store user in session and redirect to dashboard
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            # Invalid credentials
            return render_template('login.html', error='Invalid username or password')
    except Exception as e:
        print(f"Login error: {e}")
        return render_template('login.html', error='An error occurred during login')
    finally:
        cursor.close()
        conn.close()

@app.route('/dashboard')
def dashboard():
    ensure_inquiry_table()
    categories = fetch_categories()
    unread_count = get_unread_count()
    return render_template('dashboard.html', categories=categories, unread_count=unread_count)

@app.route('/categories')
def category_list():
    categories = fetch_categories()
    return render_template('category_list.html', categories=categories)

@app.route('/manage-product', methods=['GET', 'POST'])
def manage_product():
    ensure_products_table()
    categories = fetch_categories()
    products = fetch_products()

    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = request.form.get('price')
        category_id = request.form.get('category_id')
        image_file = request.files.get('image')

        if not name or not price or not category_id or not image_file:
            flash('Please fill in all required fields', 'error')
            return redirect(url_for('manage_product'))

        try:
            price_value = float(price)
        except ValueError:
            flash('Price must be a valid number', 'error')
            return redirect(url_for('manage_product'))

        if image_file.filename == '':
            flash('Please select an image file', 'error')
            return redirect(url_for('manage_product'))

        try:
            category_id_value = int(category_id)
        except (ValueError, TypeError):
            flash('Selected category is invalid', 'error')
            return redirect(url_for('manage_product'))

        conn = get_db_connection()
        if conn is None:
            flash('Database connection error. Please try again', 'error')
            return redirect(url_for('manage_product'))

        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO products (name, description, price, category_id) VALUES (%s, %s, %s, %s)",
                (name, description, price_value, category_id_value)
            )
            conn.commit()

            cursor.execute("SELECT LAST_INSERT_ID()")
            result = cursor.fetchone()
            product_id = result[0]

            upload_folder = os.path.join(os.path.dirname(__file__), 'static', 'img')
            if not os.path.exists(upload_folder):
                os.makedirs(upload_folder)

            filename = secure_filename(image_file.filename)
            file_ext = os.path.splitext(filename)[1]
            new_filename = f"product-{product_id}{file_ext}"
            filepath = os.path.join(upload_folder, new_filename)
            image_file.save(filepath)

            cursor.execute(
                "UPDATE products SET image_url = %s WHERE id = %s",
                (new_filename, product_id)
            )
            conn.commit()

            flash(f'Product "{name}" created successfully!', 'success')
        except Exception as e:
            print(f"Error adding product: {e}")
            flash('Something went wrong. Please try again', 'error')
            conn.rollback()
        finally:
            cursor.close()
            conn.close()

        return redirect(url_for('manage_product'))

    return render_template('manage_product.html', categories=categories, products=products)


@app.route('/add-category', methods=['POST'])
def add_category():
    name = request.form.get('name')
    description = request.form.get('description')
    image_file = request.files.get('image')
    
    if not name or not image_file:
        flash('Please fill in all required fields', 'error')
        return redirect(url_for('category_list'))
    
    # Check if file has a filename
    if image_file.filename == '':
        flash('Please select an image file', 'error')
        return redirect(url_for('category_list'))
    
    conn = get_db_connection()
    if conn is None:
        flash('Database connection error. Please try again', 'error')
        return redirect(url_for('category_list'))
    
    try:
        cursor = conn.cursor()
        # First, insert category without image
        cursor.execute("INSERT INTO categories (name, description) VALUES (%s, %s)", 
                      (name, description))
        conn.commit()
        
        # Get the last inserted category ID
        cursor.execute("SELECT LAST_INSERT_ID()")
        result = cursor.fetchone()
        category_id = result[0]
        
        # Now save the image with the new name format
        upload_folder = os.path.join(os.path.dirname(__file__), 'static', 'img')
        
        # Create folder if it doesn't exist
        if not os.path.exists(upload_folder):
            os.makedirs(upload_folder)
        
        # Get file extension
        file_ext = os.path.splitext(image_file.filename)[1]
        
        # Create new filename as product-{id}{extension}
        new_filename = f"product-{category_id}{file_ext}"
        filepath = os.path.join(upload_folder, new_filename)
        
        # Save the image
        image_file.save(filepath)
        
        # Update the category with the full image filename
        cursor.execute("UPDATE categories SET image = %s WHERE id = %s", 
                      (new_filename, category_id))
        conn.commit()
        
        flash(f'Category "{name}" created successfully!', 'success')
    except Exception as e:
        print(f"Error adding category: {e}")
        flash('Something went wrong. Please try again', 'error')
        conn.rollback()
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('category_list'))

@app.route('/edit-category', methods=['POST'])
def edit_category():
    category_id = request.form.get('category_id')
    name = request.form.get('name')
    description = request.form.get('description')
    image_file = request.files.get('image')

    if not category_id or not name:
        flash('Please provide a valid category and name.', 'error')
        return redirect(url_for('category_list'))

    try:
        category_id_value = int(category_id)
    except (ValueError, TypeError):
        flash('Invalid category ID.', 'error')
        return redirect(url_for('category_list'))

    conn = get_db_connection()
    if conn is None:
        flash('Database connection error. Please try again', 'error')
        return redirect(url_for('category_list'))

    try:
        cursor = conn.cursor()
        if image_file and image_file.filename != '':
            upload_folder = os.path.join(os.path.dirname(__file__), 'static', 'img')
            if not os.path.exists(upload_folder):
                os.makedirs(upload_folder)

            filename = secure_filename(image_file.filename)
            file_ext = os.path.splitext(filename)[1]
            new_filename = f"product-{category_id_value}{file_ext}"
            filepath = os.path.join(upload_folder, new_filename)
            image_file.save(filepath)

            cursor.execute(
                "UPDATE categories SET name = %s, description = %s, image = %s WHERE id = %s",
                (name, description, new_filename, category_id_value)
            )
        else:
            cursor.execute(
                "UPDATE categories SET name = %s, description = %s WHERE id = %s",
                (name, description, category_id_value)
            )
        conn.commit()
        flash(f'Category "{name}" updated successfully!', 'success')
    except Exception as e:
        print(f"Error updating category: {e}")
        flash('Something went wrong. Please try again', 'error')
        conn.rollback()
    finally:
        cursor.close()
        conn.close()

    return redirect(url_for('category_list'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('admin'))

@app.route('/delete-category')
def delete_category():
    category_id = request.args.get('category_id')
    
    if not category_id:
        flash('Category not found', 'error')
        return redirect(url_for('category_list'))
    
    conn = get_db_connection()
    if conn is None:
        flash('Database connection error. Please try again', 'error')
        return redirect(url_for('category_list'))
    
    try:
        cursor = conn.cursor(dictionary=True)
        # Get category name before deleting
        cursor.execute("SELECT name FROM categories WHERE id = %s", (category_id,))
        result = cursor.fetchone()
        category_name = result['name'] if result else 'Unknown'
        
        cursor.execute("DELETE FROM categories WHERE id = %s", (category_id,))
        conn.commit()
        flash(f'Category "{category_name}" deleted successfully!', 'success')
    except Exception as e:
        print(f"Error deleting category: {e}")
        flash('Something went wrong. Please try again', 'error')
        conn.rollback()
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('category_list'))

@app.route('/delete-product')
def delete_product():
    product_id = request.args.get('product_id')
    
    if not product_id:
        flash('Product not found', 'error')
        return redirect(url_for('manage_product'))
    
    conn = get_db_connection()
    if conn is None:
        flash('Database connection error. Please try again', 'error')
        return redirect(url_for('manage_product'))
    
    try:
        cursor = conn.cursor(dictionary=True)
        # Get product name before deleting
        cursor.execute("SELECT name, image_url FROM products WHERE id = %s", (product_id,))
        result = cursor.fetchone()
        product_name = result['name'] if result else 'Unknown'
        image_url = result['image_url'] if result else None
        
        # Delete the product
        cursor.execute("DELETE FROM products WHERE id = %s", (product_id,))
        conn.commit()
        
        # Delete the associated image file if it exists
        if image_url:
            image_path = os.path.join(os.path.dirname(__file__), 'static', 'img', image_url)
            if os.path.exists(image_path):
                os.remove(image_path)
        
        flash(f'Product "{product_name}" deleted successfully!', 'success')
    except Exception as e:
        print(f"Error deleting product: {e}")
        flash('Something went wrong. Please try again', 'error')
        conn.rollback()
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('manage_product'))


@app.route('/api/product/<int:product_id>')
def get_product(product_id):
    conn = get_db_connection()
    if conn is None:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM products WHERE id = %s", (product_id,))
        product = cursor.fetchone()
        
        if product:
            return jsonify({
                'success': True,
                'product': {
                    'id': product['id'],
                    'name': product['name'],
                    'description': product['description'],
                    'price': str(product['price']),
                    'category_id': product['category_id'],
                    'image_url': product['image_url']
                }
            })
        else:
            return jsonify({'success': False, 'error': 'Product not found'}), 404
    except Exception as e:
        print(f"Error fetching product: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        cursor.close()
        conn.close()


@app.route('/edit-product', methods=['POST'])
def edit_product():
    product_id = request.form.get('product_id')
    name = request.form.get('name')
    description = request.form.get('description')
    price = request.form.get('price')
    category_id = request.form.get('category_id')
    image_file = request.files.get('image')
    
    if not product_id or not name or not price or not category_id:
        flash('Please fill in all required fields', 'error')
        return redirect(url_for('manage_product'))
    
    try:
        price_value = float(price)
    except ValueError:
        flash('Price must be a valid number', 'error')
        return redirect(url_for('manage_product'))
    
    try:
        category_id_value = int(category_id)
    except (ValueError, TypeError):
        flash('Selected category is invalid', 'error')
        return redirect(url_for('manage_product'))
    
    conn = get_db_connection()
    if conn is None:
        flash('Database connection error. Please try again', 'error')
        return redirect(url_for('manage_product'))
    
    try:
        cursor = conn.cursor(dictionary=True)
        
        # Get current product data
        cursor.execute("SELECT image_url FROM products WHERE id = %s", (product_id,))
        current_product = cursor.fetchone()
        current_image = current_product['image_url'] if current_product else None
        
        image_url = current_image  # Keep existing image by default
        
        # Handle new image upload
        if image_file and image_file.filename != '':
            upload_folder = os.path.join(os.path.dirname(__file__), 'static', 'img')
            if not os.path.exists(upload_folder):
                os.makedirs(upload_folder)
            
            filename = secure_filename(image_file.filename)
            file_ext = os.path.splitext(filename)[1]
            new_filename = f"product-{product_id}{file_ext}"
            filepath = os.path.join(upload_folder, new_filename)
            image_file.save(filepath)
            
            # Delete old image if it exists and is different
            if current_image:
                old_image_path = os.path.join(upload_folder, current_image)
                if os.path.exists(old_image_path) and current_image != new_filename:
                    os.remove(old_image_path)
            
            image_url = new_filename
        
        # Update product
        cursor.execute(
            "UPDATE products SET name = %s, description = %s, price = %s, category_id = %s, image_url = %s WHERE id = %s",
            (name, description, price_value, category_id_value, image_url, product_id)
        )
        conn.commit()
        
        flash(f'Product "{name}" updated successfully!', 'success')
    except Exception as e:
        print(f"Error updating product: {e}")
        flash('Something went wrong. Please try again', 'error')
        conn.rollback()
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('manage_product'))


def fetch_inquiries():
    conn = get_db_connection()
    if conn is None:
        return []

    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM inquiry ORDER BY created_at DESC")
        return cursor.fetchall()
    except Exception as e:
        print(f"Database error: {e}")
        return []
    finally:
        cursor.close()
        conn.close()


def get_unread_count():
    conn = get_db_connection()
    if conn is None:
        return 0

    try:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM inquiry WHERE `read` = FALSE")
        result = cursor.fetchone()
        return result[0] if result else 0
    except Exception as e:
        print(f"Database error: {e}")
        return 0
    finally:
        cursor.close()
        conn.close()


@app.route('/mark-message-read/<int:message_id>', methods=['POST'])
def mark_message_read(message_id):
    conn = get_db_connection()
    if conn is None:
        return {'success': False}, 500

    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE inquiry SET `read` = TRUE WHERE id = %s", (message_id,))
        conn.commit()
        return {'success': True}
    except Exception as e:
        print(f"Error marking message as read: {e}")
        return {'success': False}, 500
    finally:
        cursor.close()
        conn.close()



@app.route('/submit-contact', methods=['POST'])
def submit_contact():
    ensure_inquiry_table()
    
    name = request.form.get('name')
    email = request.form.get('email')
    subject = request.form.get('subject')
    message = request.form.get('message')
    
    if not name or not email or not subject or not message:
        flash('Please fill in all fields', 'error')
        return redirect(url_for('contact'))
    
    conn = get_db_connection()
    if conn is None:
        flash('Database connection error. Please try again', 'error')
        return redirect(url_for('contact'))
    
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO inquiry (name, email, subject, message) VALUES (%s, %s, %s, %s)",
            (name, email, subject, message)
        )
        conn.commit()
        flash('Your message has been sent successfully!', 'success')
    except Exception as e:
        print(f"Error submitting contact form: {e}")
        flash('Something went wrong. Please try again', 'error')
        conn.rollback()
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('contact'))


@app.route('/api/products-by-category/<int:category_id>')
def get_products_by_category(category_id):
    conn = get_db_connection()
    if conn is None:
        return jsonify({'error': 'Database connection failed'}), 500
    
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT p.*, c.name AS category_name FROM products p "
            "LEFT JOIN categories c ON p.category_id = c.id "
            "WHERE p.category_id = %s ORDER BY p.name",
            (category_id,)
        )
        products = cursor.fetchall()
        
        # Also get category name
        cursor.execute("SELECT name FROM categories WHERE id = %s", (category_id,))
        category_result = cursor.fetchone()
        category_name = category_result['name'] if category_result else 'Unknown'
        
        return jsonify({
            'success': True,
            'category_name': category_name,
            'products': products,
            'count': len(products)
        })
    except Exception as e:
        print(f"Error fetching products: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        conn.close()


@app.route('/messages')
def messages():
    ensure_inquiry_table()
    inquiries = fetch_inquiries()
    unread_count = get_unread_count()
    return render_template('messages.html', inquiries=inquiries, unread_count=unread_count)
