import sys
from pathlib import Path

from fastapi.staticfiles import StaticFiles

from mt3d_backend.api import create_app


def create_desktop_app():
    if getattr(sys, "frozen", False):
        # 打包后：从打包资源目录寻找前端页面。
        frontend_dist = Path(sys._MEIPASS) / "frontend_dist"
    else:
        # 开发时：从项目目录寻找前端页面。
        project_root = Path(__file__).resolve().parents[3]
        frontend_dist = project_root / "frontend" / "dist"

    if not (frontend_dist / "index.html").is_file():
        raise RuntimeError(
            f"找不到前端页面，请检查构建或打包资源：{frontend_dist}"
        )

    app = create_app()
    app.mount(
        "/",
        StaticFiles(directory=str(frontend_dist), html=True),
        name="frontend",
    )
    return app