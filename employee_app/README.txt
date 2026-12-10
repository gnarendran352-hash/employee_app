
# Employee App (Flask + SQLite)

## Run locally
1. (Optional) Create and activate a venv
   - Windows PowerShell:
     ```
     py -m venv .venv
     .\.venv\Scripts\Activate
     ```
2. Install dependencies
   ```
   py -m pip install -r requirements.txt
   ```
3. Start the app
   ```
   py app.py
   ```
   Open http://127.0.0.1:5000

## Use with ngrok
Run the app, then in a second terminal:
```
ngrok http 5000
```
Open the https URL ngrok prints.

## Notes
- The database file `database.db` will be created automatically on first run.
- Fields: name, job_name, email (unique), salary.
