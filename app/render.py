"""模板渲染与 flash 消息。"""

from __future__ import annotations

import os

from fastapi import Request
from fastapi.templating import Jinja2Templates

from . import config

templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))

templates.env.filters["money"] = lambda v: f"{float(v or 0):,.2f}"
templates.env.filters["dt"] = lambda v: v.strftime("%Y-%m-%d %H:%M") if v else ""


def flash(request: Request, kind: str, msg: str) -> None:
    request.session["flash"] = {"kind": kind, "msg": msg}


def render(request: Request, name: str, **ctx):
    ctx.setdefault("user", request.session.get("user"))
    ctx.setdefault("flash", request.session.pop("flash", None))
    ctx.setdefault("app_name", config.APP_NAME)
    return templates.TemplateResponse(request, name, ctx)
