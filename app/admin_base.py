from flask import abort
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user


class SuperuserModelView(ModelView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.is_superuser

    def inaccessible_callback(self, name, **kwargs):
        abort(403)
