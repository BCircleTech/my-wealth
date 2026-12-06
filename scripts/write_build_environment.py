from __future__ import annotations

import argparse
import importlib.metadata
import platform
from datetime import datetime, timezone
from pathlib import Path


DEPENDENCIES = (
    ("pip", "pip"),
    ("Flask", "Flask"),
    ("PyInstaller", "PyInstaller"),
    ("pystray", "pystray"),
    ("Waitress", "Waitress"),
    ("Pillow", "Pillow"),
    ("tzdata", "tzdata"),
    ("LiteLLM", "litellm"),
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write the environment details for a completed Windows build."
    )
    parser.add_argument("--inno-setup-version", required=True)
    parser.add_argument("--powershell-version", required=True)
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    app_version = (project_root / "VERSION").read_text(encoding="utf-8").strip()
    build_time = datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )

    versions = [
        ("PowerShell", args.powershell_version),
        ("Python", platform.python_version()),
        ("Inno Setup", args.inno_setup_version),
    ]
    versions.extend(
        (display_name, importlib.metadata.version(distribution))
        for display_name, distribution in DEPENDENCIES
    )

    lines = [
        "# 构建环境",
        "",
        "本项目的 Windows 安装包是在以下软件及依赖版本环境下构建完成的: ",
        "",
        "| 软件 / 依赖 | 版本 |",
        "|---|---:|",
    ]
    lines.extend(f"| {name} | {version} |" for name, version in versions)
    lines.extend(
        [
            "",
            "## 构建信息",
            "",
            f"- 应用版本: {app_version}",
            f"- 构建完成时间(UTC): {build_time}",
            f"- 操作系统: {platform.system()} {platform.release()} ({platform.machine()})",
            f"- 构建产物: `MyWealth-Setup-{app_version}.exe`",
            "",
        ]
    )

    output_path = project_root / "installer-output" / "BUILD-ENVIRONMENT.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Build environment report written to: {output_path}")


if __name__ == "__main__":
    main()
