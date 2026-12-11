import os

basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key'
    # Use instance folder for database to keep it out of git
    DB_PATH = os.path.join(basedir, 'instance', 'app.db')
    # SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'instance', 'app.db')

    # Flask-WTF configuration
    WTF_CSRF_ENABLED = True
    WTF_CSRF_CHECK_DEFAULT = True

    # Flask debug toolbar configuration
    DEBUG_TB_INTERCEPT_REDIRECTS = False

    # Environment settings
    ENV = 'development'
    DEBUG = True

    # API settings
    API_TITLE = 'Employee Management API'
    API_VERSION = '2.0.0'

    # Flask-WTF configuration
    WTF_CSRF_ENABLED = True
    WTF_CSRF_CHECK_DEFAULT = True

    # Flask debug toolbar configuration
    DEBUG_TB_INTERCEPT_REDIRECTS = False

    # Environment settings
    ENV = 'development'
    DEBUG = True