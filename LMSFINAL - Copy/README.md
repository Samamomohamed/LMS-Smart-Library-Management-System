# Library Management System (LMS)

A comprehensive Flask-based Library Management System with user management, book cataloging, loan tracking, and recommendation features.

## Features

- **User Management**: Admin, Staff, and User roles with different permissions
- **Book Management**: Add, edit, delete books with genres and categories
- **Loan System**: Issue, return, and renew books with automatic fine calculation
- **Reservation System**: Book reservations with approval workflow
- **Fine Management**: Automatic fine calculation and payment tracking
- **Recommendation System**: Book recommendations based on user preferences
- **Reporting**: Comprehensive reports and analytics
- **Audit Logging**: Track all system activities

## Prerequisites

Before running this application, make sure you have:

1. **Python 3.8+** installed
2. **MySQL Server** installed and running
3. **MySQL Python connector** (PyMySQL)

## Installation

### 1. Clone or Download the Project

Navigate to your project directory:

```bash
cd "path/to/your/project"
```

### 2. Install Python Dependencies

Install all required Python packages:

```bash
pip install -r requirements.txt
```

### 3. Database Setup

#### Create MySQL Database

1. Open MySQL command line or MySQL Workbench
2. Create a new database:

```sql
CREATE DATABASE library_management_system;
```

#### Configure Database Connection

The application is configured to connect to MySQL with these default settings:

- **Host**: localhost
- **Database**: library_management_system
- **Username**: root
- **Password**: password

If your MySQL setup is different, update the database URI in `app.py`:

```python
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://username:password@localhost/library_management_system'
```

#### Initialize Database Tables

Run the database setup script:

```bash
python setup_db.py
```

This will:

- Create all necessary database tables
- Create default user roles (admin, staff, user)
- Create a default admin user
- Create default book genres
- Set up default fine rules

### 4. Run the Application

Start the Flask development server:

```bash
python app.py
```

The application will be available at: **http://localhost:5000**

## Default Login Credentials

After running the setup script, you can log in with:

- **Username**: admin10
- **Password**: admin123
- **Role**: Administrator

## User Roles and Permissions

### Administrator

- Full system access
- User management
- System settings
- Reports and analytics
- Audit logs

### Staff

- Book issue/return operations
- Reservation management
- Fine management
- Inventory management

### User

- Browse books
- Place reservations
- View loan history
- Pay fines
- Manage profile

## Project Structure

```
├── app.py                 # Main Flask application
├── recommendation.py      # Book recommendation system
├── setup_db.py           # Database initialization script
├── requirements.txt      # Python dependencies
├── static/               # Static files (CSS, JS, images)
├── templates/            # HTML templates
└── README.md            # This file
```

## API Endpoints

The application provides various API endpoints for:

- User authentication
- Book management
- Loan operations
- Reservation handling
- Fine management
- Reporting

## Troubleshooting

### Common Issues

1. **Database Connection Error**

   - Ensure MySQL server is running
   - Verify database credentials in `app.py`
   - Check if the database exists

2. **Import Errors**

   - Make sure all dependencies are installed: `pip install -r requirements.txt`
   - Check Python version (requires 3.8+)

3. **Port Already in Use**
   - Change the port in `app.py`: `app.run(debug=True, port=5001)`

### Getting Help

If you encounter any issues:

1. Check the console output for error messages
2. Verify all prerequisites are installed
3. Ensure database is properly configured
4. Check file permissions

## Development

To run in development mode with auto-reload:

```bash
python app.py
```

The application runs in debug mode by default, which provides:

- Auto-reload on code changes
- Detailed error messages
- Debug toolbar

## Production Deployment

For production deployment:

1. Set `debug=False` in `app.py`
2. Use a production WSGI server (Gunicorn, uWSGI)
3. Configure proper database credentials
4. Set up HTTPS
5. Configure logging

## License

This project is for educational purposes.
