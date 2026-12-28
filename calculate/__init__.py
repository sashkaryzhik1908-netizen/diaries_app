from flask import Blueprint

bp = Blueprint(
    "calculate",
    __name__,
    url_prefix="/calculate",
    template_folder="templates",
)

from . import routes  # noqa: F401