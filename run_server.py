from waitress import serve
from main import app
from app_config import APP_CONFIG

serve(app, host=APP_CONFIG["server_host"], port=APP_CONFIG["server_port"], threads=APP_CONFIG["server_threads"])
