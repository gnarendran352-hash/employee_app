
import os
import sqlite3
import time
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file
from config import Config

# Rate limiting configuration
REQUESTS_PER_MINUTE = 60
REQUESTS_PER_HOUR = 500
REQUESTS_PER_DAY = 5000

@app.route("/health")
def health():
    """Health check endpoint for monitoring and deployment"""
    conn = get_db()
    try:
        conn.execute("SELECT 1")
        db_status = "healthy"
        employee_count = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    except Exception:
        db_status = "unhealthy"
        employee_count = 0
    finally:
        conn.close()
    
    status_code = 200 if db_status == "healthy" else 503
    return jsonify({
        "status": db_status,
        "database": db_status,
        "employees": employee_count,
        "timestamp": time.time()
    }), status_code

# Simple in-memory rate limiter
_request_counts = {}


def check_rate_limit(client_id):
    """Check if the client has exceeded rate limits."""
    now = time.time()
    
    if client_id not in _request_counts:
        _request_counts[client_id] = {
            'minute': [],
            'hour': [],
            'day': []
        }
    
    counts = _request_counts[client_id]
    
    # Remove old entries outside the window
    counts['minute'] = [t for t in counts['minute'] if now - t < 60]
    counts['hour'] = [t for t in counts['hour'] if now - t < 3600]
    counts['day'] = [t for t in counts['day'] if now - t < 86400]
    
    # Check limits
    if len(counts['minute']) >= REQUESTS_PER_MINUTE:
        return False, 'Too many requests per minute'
    if len(counts['hour']) >= REQUESTS_PER_HOUR:
        return False, 'Too many requests per hour'
    if len(counts['day']) >= REQUESTS_PER_DAY:
        return False, 'Too many requests per day'
    
    # Add current request timestamp
    counts['minute'].append(now)
    counts['hour'].append(now)
    counts['day'].append(now)
    
    return True, None

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = app.config['SECRET_KEY']

# Rate limiting and request timing middleware
@app.before_request
def before_request():
    # Check rate limit for API routes
    if request.path.startswith('/api'):
        client_id = request.remote_addr or 'unknown'
        allowed, reason = check_rate_limit(client_id)
        if not allowed:
            return jsonify({'error': reason}), 429
    
    request.start_time = time.time()

@app.after_request
def after_request(response):
    elapsed = 0
    if hasattr(request, 'start_time'):
        elapsed = time.time() - request.start_time
        response.headers['X-Response-Time'] = f"{elapsed:.3f}s"
    
    # Log request details
    if hasattr(request, 'client_ip') and hasattr(request, 'method_path'):
        status = response.status_code
        app.logger.info(
            f'{request.method_path} | IP: {request.client_ip} | Status: {status} | Time: {elapsed:.3f}s'
        )
    
    return response

# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

# Database error handler
@app.errorhandler(405)
def method_not_allowed_error(error):
    return jsonify({'error': 'Method not allowed'}), 405

@app.route("/about")
def about():
    """About page with application information and links"""
    return render_template("about.html")

@app.route("/sitemap")
def sitemap():
    """Sitemap route with all application links and XML sitemap generation"""
    links = [
        url_for('home', _external=True),
        url_for('list_employees', _external=True),
        url_for('about', _external=True),
        url_for('add_employee', _external=True),
    ]
    # Generate XML sitemap
    xml_lines = ['<?xml version="1.0" encoding="UTF-8"?>']
    xml_lines.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')
    for link in links:
        xml_lines.append(f'<url><loc>{link}</loc></url>')
    xml_lines.append('</urlset>')
    return '\n'.join(xml_lines), 200, {'Content-Type': 'application/xml'}

# Flask debug toolbar configuration
if app.debug:
    from flask_debugtoolbar import DebugToolbarExtension
    app.config['DEBUG_TB_INTERCEPT_REDIRECTS'] = False
    toolbar = DebugToolbarExtension(app)

app.secret_key = app.config['SECRET_KEY']

# Database path from config
DB_PATH = app.config['DB_PATH']

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            job_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            salary REAL NOT NULL
        )"""
    )
    conn.commit()
    conn.close()

# Create table on startup (database file will be created when first used)
init_db()

@app.route("/")
def home():
    """Home page route"""
    return render_template("index.html")

@app.route("/employees", methods=["GET"])
def list_employees():
    """List employees with optional search query parameter and pagination"""
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 10, type=int)
    query = request.args.get("query", "")
    conn = get_db()
    if query:
        employees = conn.execute(
            "SELECT * FROM employees WHERE name LIKE ? OR job_name LIKE ? ORDER BY id DESC",
            (f"%{query}%", f"%{query}%"),
        ).fetchall()
    else:
        employees = conn.execute("SELECT * FROM employees ORDER BY id DESC").fetchall()
    conn.close()
    return render_template(
        "view_employees.html", employees=employees, query=query, page=page, per_page=per_page
    )

@app.route("/employees/add", methods=["GET", "POST"])
def add_employee():
    """Add new employee via form submission"""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        job_name = request.form.get("job_name", "").strip()
        email = request.form.get("email", "").strip()
        salary = request.form.get("salary", "").strip()

        if not (name and job_name and email and salary):
            flash("All fields are required.", "danger")
            return redirect(url_for("add_employee"))

        try:
            salary_val = float(salary)
        except ValueError:
            flash("Salary must be a number.", "danger")
            return redirect(url_for("add_employee"))

        try:
            conn = get_db()
            conn.execute(
                "INSERT INTO employees (name, job_name, email, salary) VALUES (?, ?, ?, ?)",
                (name, job_name, email, salary_val),
            )
            conn.commit()
            conn.close()
            flash("Employee added successfully!", "success")
            return redirect(url_for("list_employees"))
        except sqlite3.IntegrityError:
            flash("Email must be unique.", "danger")
            return redirect(url_for("add_employee"))

    return render_template("add_employee.html")

@app.route("/employees/<int:emp_id>/edit", methods=["GET", "POST"])
def edit_employee(emp_id):
    """Edit existing employee details via form submission"""
    conn = get_db()
    employee = conn.execute("SELECT * FROM employees WHERE id = ?", (emp_id,)).fetchone()

    if not employee:
        conn.close()
        flash("Employee not found.", "warning")
        return redirect(url_for("list_employees"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        job_name = request.form.get("job_name", "").strip()
        email = request.form.get("email", "").strip()
        salary = request.form.get("salary", "").strip()

        if not (name and job_name and email and salary):
            flash("All fields are required.", "danger")
            return redirect(url_for("edit_employee", emp_id=emp_id))

        try:
            salary_val = float(salary)
        except ValueError:
            flash("Salary must be a number.", "danger")
            return redirect(url_for("edit_employee", emp_id=emp_id))

        try:
            conn.execute(
                "UPDATE employees SET name=?, job_name=?, email=?, salary=? WHERE id=?",
                (name, job_name, email, salary_val, emp_id),
            )
            conn.commit()
            flash("Employee updated!", "success")
            return redirect(url_for("list_employees"))
        except sqlite3.IntegrityError:
            flash("Email must be unique.", "danger")
            return redirect(url_for("edit_employee", emp_id=emp_id))

    conn.close()
    return render_template("edit_employee.html", employee=employee)

@app.route("/employees/<int:emp_id>/delete", methods=["POST"])
def delete_employee(emp_id):
    """Delete employee record by ID"""
    conn = get_db()
    conn.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
    conn.commit()
    conn.close()
    flash("Employee deleted.", "info")
    return redirect(url_for("list_employees"))

# API endpoints
@app.route("/api/employees", methods=["GET"])
def api_list_employees():
    """API endpoint to list all employees as JSON"""
    conn = get_db()
    employees = conn.execute("SELECT * FROM employees ORDER BY id DESC").fetchall()
    conn.close()
    output = []
    for emp in employees:
        output.append({
            "id": emp["id"],
            "name": emp["name"],
            "job_name": emp["job_name"],
            "email": emp["email"],
            "salary": emp["salary"]
        })
    return jsonify({"employees": output})

@app.route("/api/employees/<int:emp_id>", methods=["GET"])
def api_get_employee(emp_id):
    """API endpoint to get a single employee by ID as JSON"""
    conn = get_db()
    employee = conn.execute("SELECT * FROM employees WHERE id = ?", (emp_id,)).fetchone()
    conn.close()
    if employee is None:
        return jsonify({"error": "Employee not found"}), 404
    return jsonify({
        "id": employee["id"],
        "name": employee["name"],
        "job_name": employee["job_name"],
        "email": employee["email"],
        "salary": employee["salary"]
    })

@app.route("/api/employees", methods=["POST"])
def api_add_employee():
    """API endpoint to add a new employee via JSON"""
    import re
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400

    name = data.get("name", "").strip()
    job_name = data.get("job_name", "").strip()
    email = data.get("email", "").strip()
    salary = data.get("salary", "")

    if not (name and job_name and email and salary):
        return jsonify({"error": "All fields are required"}), 400

    # Validate email format
    email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    if not re.match(email_pattern, email):
        return jsonify({"error": "Invalid email format"}), 400

    try:
        salary_val = float(salary)
    except (ValueError, TypeError):
        return jsonify({"error": "Salary must be a number"}), 400

    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO employees (name, job_name, email, salary) VALUES (?, ?, ?, ?)",
            (name, job_name, email, salary_val),
        )
        conn.commit()
        conn.close()
        return jsonify({"message": "Employee added successfully"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"error": "Email must be unique"}), 400


@app.route("/employees/export", methods=["GET"])
def export_employees():
    """Export employees as CSV"""
    import csv
    import io
    
    query = request.args.get("query", "")
    conn = get_db()
    if query:
        employees = conn.execute(
            "SELECT * FROM employees WHERE name LIKE ? OR job_name LIKE ? ORDER BY id DESC",
            (f"%{query}%", f"%{query}%"),
        ).fetchall()
    else:
        employees = conn.execute("SELECT * FROM employees ORDER BY id DESC").fetchall()
    conn.close()
    
    # Generate CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Name", "Job Title", "Email", "Salary"])
    for emp in employees:
        writer.writerow([emp["id"], emp["name"], emp["job_name"], emp["email"], emp["salary"]])
    
    csv_data = output.getvalue()
    return send_file(
        io.BytesIO(csv_data.encode()),
        mimetype="text/csv",
        as_attachment=True,
        download_name="employees.csv"
    )

@app.route("/api/employees/<int:emp_id>", methods=["PUT"])
def api_edit_employee(emp_id):
    """API endpoint to update an employee"""
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400

    name = data.get("name", "").strip()
    job_name = data.get("job_name", "").strip()
    email = data.get("email", "").strip()
    salary = data.get("salary", "")

    if not (name and job_name and email and salary):
        return jsonify({"error": "All fields are required"}), 400

    try:
        salary_val = float(salary)
    except (ValueError, TypeError):
        return jsonify({"error": "Salary must be a number"}), 400

    try:
        conn = get_db()
        conn.execute(
            "UPDATE employees SET name=?, job_name=?, email=?, salary=? WHERE id=?",
            (name, job_name, email, salary_val, emp_id),
        )
        conn.commit()
        conn.close()
        return jsonify({"message": "Employee updated!"})
    except sqlite3.IntegrityError:
        return jsonify({"error": "Email must be unique"}), 400

@app.route("/api/employees/<int:emp_id>", methods=["DELETE"])
def api_delete_employee(emp_id):
    """API endpoint to delete an employee"""
    conn = get_db()
    conn.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Employee deleted"})

@app.route("/api/docs")
def api_docs():
    """API documentation page"""
    docs = {
        "title": "Employee Management API",
        "version": "2.0.0",
        "description": "REST API for managing employees",
        "endpoints": {
            "GET /": "Home page",
            "GET /employees": "List employees with optional search query",
            "GET /employees/add": "Show add employee form",
            "POST /employees/add": "Add new employee (form data)",
            "GET /employees/<int:emp_id>/edit": "Show edit employee form",
            "PUT /api/employees/<int:emp_id>": "Update employee (JSON)",
            "DELETE /api/employees/<int:emp_id>": "Delete employee",
            "GET /api/employees": "List all employees (JSON API)",
            "GET /api/employees/<int:emp_id>": "Get single employee (JSON API)",
            "POST /api/employees": "Add employee (JSON API)",
            "PUT /api/employees/<int:emp_id>": "Update employee (JSON API)",
            "DELETE /api/employees/<int:emp_id>": "Delete employee (JSON API)",
        },
        "example_request": {
            "method": "POST /api/employees",
            "body": {
                "name": "John Doe",
                "job_name": "Developer",
                "email": "john@example.com",
                "salary": 50000
            }
        },
        "paths": {
            "/api/employees/{emp_id}": {
                "get": {"summary": "Get single employee by ID"},
                "put": {"summary": "Update employee"},
                "delete": {"summary": "Delete employee"}
            }
        }
    }
    return render_template("api_docs.html", docs=docs)

if __name__ == "__main__":
    # host=0.0.0.0 allows access via ngrok or LAN
    # Add Click database commands
    from flask.cli import with_appcontext
    import click
    
    @app.cli.command("init-db")
    @with_appcontext
    def init_db_command():
        """Clear existing data and create new tables."""
        init_db()
        click.echo('Initialized the database.')
    
    @app.cli.command("reset-db")
    @with_appcontext
    def reset_db_command():
        """Reset the database by dropping all tables and recreating."""
        import sqlite3
        import os
        
        db_path = app.config['DB_PATH']
        if os.path.exists(db_path):
            os.remove(db_path)
            click.echo('Removed existing database.')
        init_db()
        click.echo('Database reinitialized.')
    
    @app.cli.command("db-status")
    @with_appcontext
    def db_status_command():
        """Check database status and show employee count."""
        conn = get_db()
        count = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        conn.close()
        click.echo(f'Database has {count} employees.')
    
    # host=0.0.0.0 allows access via ngrok or LAN
    app.run(host="0.0.0.0", port=5000, debug=True)
