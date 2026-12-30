from app.admin_base import SuperuserModelView


class FluidBalanceIndicatorAdmin(SuperuserModelView):
    column_list = (
        "name",
        "is_default",
        "position",
    )

    column_labels = {
        "name": "Название показателя",
        "is_default": "По умолчанию",
        "position": "Порядок",
    }

    form_columns = (
        "name",
        "is_default",
        "position",
    )

    column_searchable_list = ("name",)
    column_filters = ("is_default",)
    column_default_sort = ("position", False)

    can_delete = False


class SanaviaOutcomeAdmin(SuperuserModelView):
    column_list = (
        "name",
        "position",
    )

    column_labels = {
        "name": "Исход пребывания",
        "position": "Порядок",
    }

    form_columns = (
        "name",
        "position",
    )

    column_searchable_list = ("name",)
    column_default_sort = ("position", False)


class SanaviaTreatmentAdmin(SuperuserModelView):
    column_list = (
        "name",
        "position",
    )

    column_labels = {
        "name": "Вид лечения",
        "position": "Порядок",
    }

    form_columns = (
        "name",
        "position",
    )

    column_searchable_list = ("name",)
    column_default_sort = ("position", False)
