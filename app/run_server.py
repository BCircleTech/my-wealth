import threading
import webbrowser
import pystray
from PIL import Image
from waitress import create_server
from json_config import config_json, APP_DIR, APP_VERSION, GITHUB_RELEASE_URL
import flask_service
import ai_agent
import time_services


def main():
    # Keep the address fixed for this process, even if config.json changes later.
    host = config_json.get("server_host")
    port = config_json.get("server_port")
    server_url = f"http://{host}:{port}"

    server = create_server(
        flask_service.app,
        host=host,
        port=port,
        threads=config_json.get("server_threads"),
    )
    server_thread = threading.Thread(target=server.run, name="mywealth-server", daemon=True)
    server_thread.start()

    # ai agent
    ai_agent.start_ai_agent()
    # time service
    time_services.start_utc_sync()

    # The installer places this file beside the executable under {app}/static.
    icon_path = APP_DIR / "static" / "favicon.png"
    icon_image = Image.open(icon_path)

    def open_browser(icon, menu_item):
        webbrowser.open(server_url)

    def exit_application(icon, menu_item):
        icon.stop()

    def open_github_release(icon, menu_item):
        webbrowser.open(GITHUB_RELEASE_URL)

    tray_icon = pystray.Icon(
        "MyWealth",
        icon_image,
        "MyWealth",
        menu=pystray.Menu(
            pystray.MenuItem("打开", open_browser),
            pystray.MenuItem("退出", exit_application),
            pystray.MenuItem(f"{APP_VERSION}", open_github_release),
        ),
    )

    try:
        tray_icon.run()
    finally:
        server.close()
        ai_agent.stop_ai_agent()
        time_services.stop_utc_sync()


if __name__ == "__main__":
    main()
