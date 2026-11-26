# MyWealth

## Deploy on Windows

Run the deployment script from the project folder:

```powershell
py deploy.py
```

The script copies the application files to `C:\Program Files\PersonalCentre`.
Run PowerShell as an administrator if Windows requests permission. It preserves
existing account and transaction data while updating the application files and
wealth configuration. After copying the application files, `deploy.py` calls
the migration function in `migration.py` directly. It applies each required
adjacent-version migration to the deployment data and updates the deployment
folder's `VERSION` file. `deploy.py` and `migration.py` are not copied to the
deployment folder. Installations without a version file are treated as
v1.0.6. When migrating v1.0.6 category data, deployment asks whether each
category should be included in income and expense statistics; pressing Enter
or answering `Y` includes it, while `N` excludes it. Starting the app with
`py main.py` does not run migrations.
Install the runtime dependencies in the Python environment used to run it:

```powershell
py -m pip install Flask pandas waitress
```

The wealth overview retrieves the latest exchange rates from
`cdn.moneyconvert.net`. Internet access is required for converted totals; if a
rate lookup fails, the affected converted total and rate are shown as
unavailable.

## Start automatically with Windows Task Scheduler

Create a task in Windows Task Scheduler and add an **At startup** trigger. In
the **Action** tab, choose **Start a program** and fill in:

| Field          | Value                                                                                   |
| -------------- | --------------------------------------------------------------------------------------- |
| Program/script | Full path to `waitress-serve.exe` in the Python environment where Waitress is installed |
| Add arguments  | `--host=127.0.0.1 --port=80 --threads=1 main:app`                                       |
| Start in       | `C:\Program Files\PersonalCentre`                                                       |

Use the full executable path rather than just `waitress-serve.exe`; find it with
`where.exe waitress-serve` in the corresponding Python environment. Set the
task to run under a Windows account that can write to the deployment folder,
because the app stores account and transaction data there.
