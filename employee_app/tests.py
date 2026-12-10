import unittest
import os
import sys

# Add the app directory to the path
sys.path.insert(0, os.path.dirname(__file__))

from app import app, get_db, init_db
from config import Config


class TestEmployeeApp(unittest.TestCase):
    
    def setUp(self):
        # Set up test configuration
        app.config.from_object(Config)
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False  # Disable CSRF for testing
        app.config['DB_PATH'] = os.path.join(os.path.dirname(__file__), 'instance', 'test_app.db')
        
        self.app = app.test_client()
        self.ctx = app.app_context()
        self.ctx.push()
        
        # Initialize test database
        if os.path.exists(app.config['DB_PATH']):
            os.remove(app.config['DB_PATH'])
        init_db()
    
    def tearDown(self):
        # Clean up after test
        self.ctx.pop()
        if os.path.exists(app.config['DB_PATH']):
            os.remove(app.config['DB_PATH'])
    
    def test_home_route(self):
        """Test that home route returns 200"""
        response = self.app.get('/', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
    
    def test_list_employees_route(self):
        """Test that employees list route returns 200"""
        response = self.app.get('/employees', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
    
    def test_add_employee_get(self):
        """Test that add employee GET returns 200"""
        response = self.app.get('/employees/add', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
    
    def test_add_employee_post_valid(self):
        """Test adding a valid employee"""
        response = self.app.post('/employees/add', data={
            'name': 'Test User',
            'job_name': 'Developer',
            'email': 'test@example.com',
            'salary': '50000'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        # Check that success flash message is present
        self.assertIn(b'Employee added successfully', response.data) or self.assertIn(b'Employee added successfully', str(response.data).encode())
    
    def test_add_employee_missing_fields(self):
        """Test adding employee with missing fields"""
        response = self.app.post('/employees/add', data={
            'name': '',
            'job_name': '',
            'email': '',
            'salary': ''
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        # Check that error flash message is present
        self.assertIn(b'All fields are required', response.data) or self.assertIn(b'All fields are required', str(response.data).encode())
    
    def test_add_employee_invalid_salary(self):
        """Test adding employee with invalid salary"""
        response = self.app.post('/employees/add', data={
            'name': 'Test User',
            'job_name': 'Developer',
            'email': 'test2@example.com',
            'salary': 'invalid'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        # Check that error flash message is present
        self.assertIn(b'Salary must be a number', response.data) or self.assertIn(b'Salary must be a number', str(response.data).encode())
    
    def test_edit_employee_get(self):
        """Test that edit employee GET returns 200"""
        # First add an employee
        self.app.post('/employees/add', data={
            'name': 'Edit Test',
            'job_name': 'Manager',
            'email': 'edit@example.com',
            'salary': '60000'
        }, follow_redirects=True)
        
        response = self.app.get('/employees/1/edit', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
    
    def test_edit_employee_post_valid(self):
        """Test editing an employee with valid data"""
        # First add an employee
        self.app.post('/employees/add', data={
            'name': 'Edit Test',
            'job_name': 'Manager',
            'email': 'edit@example.com',
            'salary': '60000'
        }, follow_redirects=True)
        
        response = self.app.post('/employees/1/edit', data={
            'name': 'Edited Name',
            'job_name': 'Senior Manager',
            'email': 'edit@example.com',
            'salary': '70000'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 302)  # Redirect after success
    
    def test_delete_employee(self):
        """Test deleting an employee"""
        # First add an employee
        self.app.post('/employees/add', data={
            'name': 'Delete Test',
            'job_name': 'Analyst',
            'email': 'delete@example.com',
            'salary': '55000'
        }, follow_redirects=True)
        
        response = self.app.post('/employees/1/delete', follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        # Check that success flash message is present
        self.assertIn(b'Employee deleted', response.data) or self.assertIn(b'Employee deleted', str(response.data).encode())
    
    def test_unique_email_constraint(self):
        """Test that duplicate email gives IntegrityError"""
        # First add an employee
        self.app.post('/employees/add', data={
            'name': 'User One',
            'job_name': 'Developer',
            'email': 'unique@example.com',
            'salary': '50000'
        }, follow_redirects=True)
        
        # Try to add another with same email
        response = self.app.post('/employees/add', data={
            'name': 'User Two',
            'job_name': 'Designer',
            'email': 'unique@example.com',
            'salary': '60000'
        }, follow_redirects=True)
        # Should show error about email must be unique
        self.assertIn(b'Email must be unique', response.data) or self.assertIn(b'Email must be unique', str(response.data).encode())


if __name__ == '__main__':
    unittest.main()