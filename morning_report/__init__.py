from flask import Blueprint

bp = Blueprint(
    "morning_report",
    __name__,
    url_prefix="/morning-reports",
    template_folder="templates",
)

from . import routes  # noqa: F401
from . import sanavia_routes  # noqa: F401