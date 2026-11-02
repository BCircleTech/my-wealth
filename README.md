# Personal Centre

## Deploy on Windows

Run the deployment script from the project folder:

```powershell
py deploy.py
```

The script copies the application files to `C:\Program Files\PersonalCentre`.
Run PowerShell as an administrator if Windows requests permission. It preserves
existing account and transaction data while updating the application files and
transaction options. Run the app from the deployment folder with `py main.py`.
Install Flask and pandas in the Python environment used to run it.