from types import SimpleNamespace

import pytest
from werkzeug.datastructures import MultiDict

from app.extensions import db
from app.models import TherapyMedication, TherapyPurpose, TherapySource
from app.services.prescriptions_service import (
    is_analgesic_therapy,
    is_antibacterial_therapy,
    process_additional_medications,
    process_prescriptions,
    validate_additional_medication_fields,
)


@pytest.fixture
def app_context(app):
    with app.app_context():
        yield


@pytest.fixture
def therapy_data(app_context):
    """Создаёт тестовые цели терапии и препараты."""
    medications = {
        "meropenem": TherapyMedication(name="Меропенем"),
        "ceftriaxone": TherapyMedication(name="Цефтриаксон"),
        "saline": TherapyMedication(name="Натрия хлорид 0,9%"),
        "paracetamol": TherapyMedication(name="Парацетамол"),
        "ketorol": TherapyMedication(name="Кеторол"),
        "omeprazole": TherapyMedication(name="Омепразол"),
        "heparin": TherapyMedication(name="Гепарин"),
    }

    purposes = {
        "antibacterial": TherapyPurpose(
            name="Антибактериальная",
            output_value="Антибактериальная терапия",
            medications=[
                medications["meropenem"],
                medications["ceftriaxone"],
                medications["saline"],
            ],
        ),
        "analgesic": TherapyPurpose(
            name="Анальгетическая",
            output_value="Анальгетическая терапия",
            medications=[
                medications["paracetamol"],
                medications["ketorol"],
            ],
        ),
        "general": TherapyPurpose(
            name="Антисекреторная",
            output_value="Антисекреторная терапия",
            medications=[
                medications["omeprazole"],
                medications["saline"],
            ],
        ),
        "thrombosis": TherapyPurpose(
            name="Антитромботическая",
            output_value="Профилактика тромботических осложнений",
            medications=[medications["heparin"]],
        ),
    }

    db.session.add_all(medications.values())
    db.session.add_all(purposes.values())
    db.session.commit()

    return {
        "medications": medications,
        "purposes": purposes,
    }


def get_base_form():
    """Возвращает общие параметры интенсивной терапии."""
    return MultiDict(
        {
            "regime": "Постельный режим",
            "diet": "Стол № 15",
            "hydrotation": "нормогидратации",
            "volume": "1500",
        }
    )


def get_general_form(therapy_data, index=0):
    """Формирует обычное назначение."""
    form = get_base_form()

    purpose = therapy_data["purposes"]["general"]
    medication = therapy_data["medications"]["omeprazole"]

    form.update(
        {
            f"purpose_id[{index}]": str(purpose.id),
            f"medication_id[{index}][]": str(medication.id),
            f"dose[{index}][]": "40",
            f"unit[{index}][]": "мг",
            f"administration_method[{index}]": "внутривенно",
            f"frequency[{index}]": "2 р/сут",
            f"start_date[{index}]": "2026-11-30",
        }
    )

    return form


def get_antibacterial_form(therapy_data, index=0):
    """Формирует антибактериальное назначение."""
    form = get_base_form()

    purpose = therapy_data["purposes"]["antibacterial"]
    medication = therapy_data["medications"]["meropenem"]

    form.update(
        {
            f"purpose_id[{index}]": str(purpose.id),
            f"medication_id[{index}][]": str(medication.id),
            f"dose[{index}][]": "1000",
            f"unit[{index}][]": "мг",
            f"medication_method[{index}][]": "внутривенно",
            f"medication_frequency[{index}][]": "2 р/сут",
            f"medication_start_date[{index}][]": "2026-11-30",
        }
    )

    return form


def add_additional_medication(form, therapy_data):
    """Добавляет совместный препарат."""
    medication = therapy_data["medications"]["saline"]

    form.add("additional_medication_id[0][0][]", str(medication.id))
    form.add("additional_dose[0][0][]", "20")
    form.add("additional_unit[0][0][]", "мл")


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Анальгетическая", True),
        ("АНАЛЬГЕТИЧЕСКАЯ", True),
        ("анальгетическая", True),
        ("Антибактериальная", False),
        ("Антисекреторная", False),
        ("", False),
    ],
)
def test_is_analgesic_therapy(name, expected):
    purpose = SimpleNamespace(name=name)

    assert is_analgesic_therapy(purpose) is expected


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Антибактериальная", True),
        ("АНТИБАКТЕРИАЛЬНАЯ", True),
        ("антибактериальная", True),
        ("Анальгетическая", False),
        ("Антисекреторная", False),
        ("", False),
    ],
)
def test_is_antibacterial_therapy(name, expected):
    purpose = SimpleNamespace(name=name)

    assert is_antibacterial_therapy(purpose) is expected


def test_validate_without_additional_medications():
    form = MultiDict(
        {
            "purpose_id[0]": "1",
            "medication_id[0][]": "1",
        }
    )

    assert validate_additional_medication_fields(form, ["0"]) == []


def test_validate_valid_additional_fields():
    form = MultiDict(
        {
            "medication_id[0][]": "1",
            "additional_medication_id[0][0][]": "2",
            "additional_dose[0][0][]": "20",
            "additional_unit[0][0][]": "мл",
        }
    )

    assert validate_additional_medication_fields(form, ["0"]) == []


@pytest.mark.parametrize(
    "field_name",
    [
        "additional_medication_id",
        "additional_medication_id[0]",
        "additional_medication_id[0][0]",
        "additional_dose[x][0][]",
        "additional_unit[0][x][]",
        "additional_medication_id[-1][0][]",
        "additional_medication_id[0][-1][]",
    ],
)
def test_validate_invalid_additional_field_format(field_name):
    form = MultiDict({field_name: "1"})

    errors = validate_additional_medication_fields(form, ["0"])

    assert errors == ["Некорректный формат поля совместного препарата."]


def test_additional_medication_nonexistent_group():
    form = MultiDict(
        {
            "additional_medication_id[5][0][]": "1",
        }
    )

    errors = validate_additional_medication_fields(form, ["0"])

    assert errors == ["Совместный препарат относится к несуществующей группе."]


@pytest.mark.parametrize("medication_index", ["1", "5", "00", "01"])
def test_additional_medication_invalid_main_index(medication_index):
    form = MultiDict(
        {
            "medication_id[0][]": "1",
            f"additional_medication_id[0][{medication_index}][]": "2",
        }
    )

    errors = validate_additional_medication_fields(form, ["0"])

    assert errors == ["Совместный препарат не связан с основным препаратом."]


def test_additional_medication_second_main_medication():
    form = MultiDict(
        [
            ("medication_id[0][]", "1"),
            ("medication_id[0][]", "2"),
            ("additional_medication_id[0][1][]", "3"),
        ]
    )

    assert validate_additional_medication_fields(form, ["0"]) == []


def test_validate_multiple_additional_field_errors():
    form = MultiDict(
        {
            "additional_medication_id": "1",
            "additional_dose[5][0][]": "20",
            "additional_unit[0][0][]": "мл",
        }
    )

    errors = validate_additional_medication_fields(form, ["0"])

    assert errors == [
        "Некорректный формат поля совместного препарата.",
        "Совместный препарат относится к несуществующей группе.",
        "Совместный препарат не связан с основным препаратом.",
    ]


@pytest.fixture
def additional_medication_context(therapy_data):
    medications = therapy_data["medications"]
    purpose = therapy_data["purposes"]["antibacterial"]

    return {
        "medications_dict": {
            medication.id: medication for medication in medications.values()
        },
        "allowed_medication_ids": {medication.id for medication in purpose.medications},
        "allowed_units": {"мг", "гр", "мл"},
    }


def process_additional(form, context):
    return process_additional_medications(
        form=form,
        group_index="0",
        medication_index=0,
        **context,
    )


def test_process_empty_additional_medications(
    additional_medication_context,
):
    parts, errors = process_additional(
        MultiDict(),
        additional_medication_context,
    )

    assert parts == []
    assert errors == []


def test_process_valid_additional_medication(
    therapy_data,
    additional_medication_context,
):
    form = MultiDict()
    add_additional_medication(form, therapy_data)

    parts, errors = process_additional(
        form,
        additional_medication_context,
    )

    assert parts == ["Натрия хлорид 0,9% 20 мл"]
    assert errors == []


def test_process_multiple_additional_medications(
    therapy_data,
    additional_medication_context,
):
    form = MultiDict()
    add_additional_medication(form, therapy_data)

    medication = therapy_data["medications"]["ceftriaxone"]

    form.add(
        "additional_medication_id[0][0][]",
        str(medication.id),
    )
    form.add("additional_dose[0][0][]", "1000")
    form.add("additional_unit[0][0][]", "мг")

    parts, errors = process_additional(
        form,
        additional_medication_context,
    )

    assert parts == [
        "Натрия хлорид 0,9% 20 мл",
        "Цефтриаксон 1000 мг",
    ]
    assert errors == []


@pytest.mark.parametrize(
    "field_name",
    [
        "additional_medication_id[0][0][]",
        "additional_dose[0][0][]",
        "additional_unit[0][0][]",
    ],
)
def test_additional_medication_parameter_count_mismatch(
    therapy_data,
    additional_medication_context,
    field_name,
):
    form = MultiDict()
    add_additional_medication(form, therapy_data)
    form.poplist(field_name)

    parts, errors = process_additional(
        form,
        additional_medication_context,
    )

    assert parts == []
    assert errors == ["Количество совместных препаратов и их параметров не совпадает."]


@pytest.mark.parametrize("medication_id", ["", "abc", "-1", "999999"])
def test_invalid_additional_medication_id(
    therapy_data,
    additional_medication_context,
    medication_id,
):
    form = MultiDict()
    add_additional_medication(form, therapy_data)

    form["additional_medication_id[0][0][]"] = medication_id

    parts, errors = process_additional(
        form,
        additional_medication_context,
    )

    assert parts == []
    assert errors == ["Выберите корректный совместный препарат."]


def test_additional_medication_wrong_purpose(
    therapy_data,
    additional_medication_context,
):
    form = MultiDict()
    add_additional_medication(form, therapy_data)

    medication = therapy_data["medications"]["omeprazole"]

    form["additional_medication_id[0][0][]"] = str(medication.id)

    parts, errors = process_additional(
        form,
        additional_medication_context,
    )

    assert parts == []
    assert errors == ["Совместный препарат не соответствует цели терапии."]


@pytest.mark.parametrize("dose", ["", "   "])
def test_additional_medication_empty_dose(
    therapy_data,
    additional_medication_context,
    dose,
):
    form = MultiDict()
    add_additional_medication(form, therapy_data)

    form["additional_dose[0][0][]"] = dose

    parts, errors = process_additional(
        form,
        additional_medication_context,
    )

    assert parts == []
    assert errors == ["Укажите дозу совместного препарата."]


@pytest.mark.parametrize("dose", ["0", "-1", "abc"])
def test_additional_medication_invalid_dose(
    therapy_data,
    additional_medication_context,
    dose,
):
    form = MultiDict()
    add_additional_medication(form, therapy_data)

    form["additional_dose[0][0][]"] = dose

    parts, errors = process_additional(
        form,
        additional_medication_context,
    )

    assert parts == []
    assert errors == [
        "Дозировка совместного препарата должна быть положительным числом."
    ]


@pytest.mark.parametrize("unit", ["", "кг", "invalid"])
def test_additional_medication_invalid_unit(
    therapy_data,
    additional_medication_context,
    unit,
):
    form = MultiDict()
    add_additional_medication(form, therapy_data)

    form["additional_unit[0][0][]"] = unit

    parts, errors = process_additional(
        form,
        additional_medication_context,
    )

    assert parts == []
    assert errors == ["Выберите корректную единицу измерения совместного препарата."]


def test_additional_medication_strips_dose(
    therapy_data,
    additional_medication_context,
):
    form = MultiDict()
    add_additional_medication(form, therapy_data)

    form["additional_dose[0][0][]"] = "  20  "

    parts, errors = process_additional(
        form,
        additional_medication_context,
    )

    assert parts == ["Натрия хлорид 0,9% 20 мл"]
    assert errors == []


@pytest.mark.parametrize(
    "source_name",
    [
        "Единицы измерения",
        "Способы введения",
        "Кратность",
    ],
)
def test_missing_required_source(therapy_data, source_name):
    source = TherapySource.query.filter_by(name=source_name).one()

    db.session.delete(source)
    db.session.commit()

    form = get_general_form(therapy_data)

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == [f"Отсутствует справочник «{source_name}»."]


def test_process_prescriptions_without_groups(app_context):
    text, errors = process_prescriptions(get_base_form())

    assert text is None
    assert errors == ["Добавьте хотя бы одно назначение."]


def test_process_prescriptions_invalid_group_index(app_context):
    form = get_base_form()
    form["purpose_id[abc]"] = "1"

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Добавьте хотя бы одно назначение."]


def test_process_prescriptions_invalid_additional_field(therapy_data):
    form = get_antibacterial_form(therapy_data)
    form["additional_medication_id[0]"] = "1"

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Некорректный формат поля совместного препарата."]


@pytest.mark.parametrize("purpose_id", ["", "abc", "-1", "999999"])
def test_process_prescriptions_invalid_purpose(
    therapy_data,
    purpose_id,
):
    form = get_general_form(therapy_data)
    form["purpose_id[0]"] = purpose_id

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Выберите корректную цель терапии."]


def test_process_prescriptions_without_medications(therapy_data):
    form = get_general_form(therapy_data)
    form.poplist("medication_id[0][]")

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Добавьте хотя бы один препарат."]


@pytest.mark.parametrize("medication_id", ["", "abc", "-1", "999999"])
def test_process_prescriptions_invalid_medication(
    therapy_data,
    medication_id,
):
    form = get_general_form(therapy_data)
    form["medication_id[0][]"] = medication_id

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Выберите корректный препарат."]


def test_process_prescriptions_medication_wrong_purpose(therapy_data):
    form = get_general_form(therapy_data)

    medication = therapy_data["medications"]["meropenem"]
    form["medication_id[0][]"] = str(medication.id)

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == [
        "Выберите препараты, соответствующие цели терапии «Антисекреторная»."
    ]


def test_additional_medications_forbidden_in_general_therapy(
    therapy_data,
):
    form = get_general_form(therapy_data)
    add_additional_medication(form, therapy_data)

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == [
        "Совместные препараты доступны только для антибактериальной терапии."
    ]


def test_process_valid_general_prescription(therapy_data):
    form = get_general_form(therapy_data)

    text, errors = process_prescriptions(form)

    assert errors == []
    assert text is not None
    assert (
        "3. Антисекреторная терапия: "
        "Омепразол 40 мг внутривенно 2 р/сут (с 30.11.2026);" in text
    )


def test_process_general_multiple_medications(therapy_data):
    form = get_general_form(therapy_data)

    medication = therapy_data["medications"]["saline"]

    form.add("medication_id[0][]", str(medication.id))
    form.add("dose[0][]", "20")
    form.add("unit[0][]", "мл")

    text, errors = process_prescriptions(form)

    assert errors == []
    assert (
        "Омепразол 40 мг + Натрия хлорид 0,9% 20 мл "
        "внутривенно 2 р/сут (с 30.11.2026)" in text
    )


@pytest.mark.parametrize(
    "field_name",
    [
        "dose[0][]",
        "unit[0][]",
    ],
)
def test_general_prescription_parameter_count_mismatch(
    therapy_data,
    field_name,
):
    form = get_general_form(therapy_data)
    form.poplist(field_name)

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == [
        "Количество препаратов, дозировок и единиц измерения не совпадает."
    ]


@pytest.mark.parametrize("dose", ["", "   "])
def test_general_prescription_empty_dose(therapy_data, dose):
    form = get_general_form(therapy_data)
    form["dose[0][]"] = dose

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Укажите дозу каждого препарата."]


@pytest.mark.parametrize("dose", ["0", "-1", "abc"])
def test_general_prescription_invalid_dose(therapy_data, dose):
    form = get_general_form(therapy_data)
    form["dose[0][]"] = dose

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Дозировка должна быть положительным числом."]


@pytest.mark.parametrize("unit", ["", "кг", "invalid"])
def test_general_prescription_invalid_unit(therapy_data, unit):
    form = get_general_form(therapy_data)
    form["unit[0][]"] = unit

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Выберите корректную единицу измерения."]


@pytest.mark.parametrize("method", ["", "invalid"])
def test_general_prescription_invalid_method(therapy_data, method):
    form = get_general_form(therapy_data)
    form["administration_method[0]"] = method

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Выберите корректный способ введения."]


def test_general_prescription_invalid_frequency(therapy_data):
    form = get_general_form(therapy_data)
    form["frequency[0]"] = "invalid"

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Выберите корректную кратность."]


@pytest.mark.parametrize(
    "start_date",
    [
        "30.11.2026",
        "2026-02-30",
        "invalid",
    ],
)
def test_general_prescription_invalid_date(therapy_data, start_date):
    form = get_general_form(therapy_data)
    form["start_date[0]"] = start_date

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Укажите корректную дату начала."]


def test_general_prescription_without_frequency(therapy_data):
    form = get_general_form(therapy_data)
    form["frequency[0]"] = ""

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "Омепразол 40 мг внутривенно (с 30.11.2026);" in text


def test_general_prescription_without_start_date(therapy_data):
    form = get_general_form(therapy_data)
    form["start_date[0]"] = ""

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "Омепразол 40 мг внутривенно 2 р/сут;" in text


def test_general_prescription_without_optional_fields(therapy_data):
    form = get_general_form(therapy_data)

    form.poplist("frequency[0]")
    form.poplist("start_date[0]")

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "Омепразол 40 мг внутривенно;" in text


def test_general_prescription_strips_whitespace(therapy_data):
    form = get_general_form(therapy_data)

    form["dose[0][]"] = " 40 "
    form["frequency[0]"] = " 2 р/сут "
    form["start_date[0]"] = " 2026-11-30 "

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "Омепразол 40 мг внутривенно 2 р/сут (с 30.11.2026);" in text


def get_analgesic_form(therapy_data, index=0):
    form = get_base_form()

    purpose = therapy_data["purposes"]["analgesic"]
    medication = therapy_data["medications"]["paracetamol"]

    form.update(
        {
            f"purpose_id[{index}]": str(purpose.id),
            f"medication_id[{index}][]": str(medication.id),
        }
    )

    return form


def test_process_analgesic_prescription(therapy_data):
    form = get_analgesic_form(therapy_data)

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "3. Анальгетическая терапия (Парацетамол);" in text


def test_process_multiple_analgesic_medications(therapy_data):
    form = get_analgesic_form(therapy_data)

    medication = therapy_data["medications"]["ketorol"]
    form.add("medication_id[0][]", str(medication.id))

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "3. Анальгетическая терапия (Парацетамол, Кеторол);" in text


def test_analgesic_prescription_ignores_dosage_fields(therapy_data):
    form = get_analgesic_form(therapy_data)

    form["dose[0][]"] = "invalid"
    form["unit[0][]"] = "invalid"
    form["administration_method[0]"] = "invalid"
    form["frequency[0]"] = "invalid"
    form["start_date[0]"] = "invalid"

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "3. Анальгетическая терапия (Парацетамол);" in text
    assert "invalid" not in text


def test_analgesic_prescription_without_colon(therapy_data):
    form = get_analgesic_form(therapy_data)

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "Анальгетическая терапия:" not in text


def test_analgesic_prescription_forbids_additional_medications(
    therapy_data,
):
    form = get_analgesic_form(therapy_data)
    add_additional_medication(form, therapy_data)

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == [
        "Совместные препараты доступны только для антибактериальной терапии."
    ]


def test_process_valid_antibacterial_prescription(therapy_data):
    form = get_antibacterial_form(therapy_data)

    text, errors = process_prescriptions(form)

    assert errors == []
    assert (
        "3. Антибактериальная терапия: "
        "Меропенем 1000 мг внутривенно 2 р/сут (с 30.11.2026);" in text
    )


def test_antibacterial_prescription_with_additional_medication(
    therapy_data,
):
    form = get_antibacterial_form(therapy_data)
    add_additional_medication(form, therapy_data)

    text, errors = process_prescriptions(form)

    assert errors == []
    assert (
        "Меропенем 1000 мг + Натрия хлорид 0,9% 20 мл "
        "внутривенно 2 р/сут (с 30.11.2026);" in text
    )


def test_antibacterial_multiple_medications(therapy_data):
    form = get_antibacterial_form(therapy_data)

    medication = therapy_data["medications"]["ceftriaxone"]

    form.add("medication_id[0][]", str(medication.id))
    form.add("dose[0][]", "2000")
    form.add("unit[0][]", "мг")
    form.add("medication_method[0][]", "внутривенно")
    form.add("medication_frequency[0][]", "1 р/сут")
    form.add("medication_start_date[0][]", "2026-11-29")

    text, errors = process_prescriptions(form)

    assert errors == []
    assert (
        "Меропенем 1000 мг внутривенно 2 р/сут (с 30.11.2026), "
        "Цефтриаксон 2000 мг внутривенно 1 р/сут (с 29.11.2026);" in text
    )


@pytest.mark.parametrize(
    "field_name",
    [
        "dose[0][]",
        "unit[0][]",
        "medication_method[0][]",
        "medication_frequency[0][]",
        "medication_start_date[0][]",
    ],
)
def test_antibacterial_parameter_count_mismatch(
    therapy_data,
    field_name,
):
    form = get_antibacterial_form(therapy_data)
    form.poplist(field_name)

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Количество препаратов и их параметров не совпадает."]


@pytest.mark.parametrize("dose", ["", "   "])
def test_antibacterial_empty_dose(therapy_data, dose):
    form = get_antibacterial_form(therapy_data)
    form["dose[0][]"] = dose

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Укажите дозу каждого препарата."]


@pytest.mark.parametrize("dose", ["0", "-1", "abc"])
def test_antibacterial_invalid_dose(therapy_data, dose):
    form = get_antibacterial_form(therapy_data)
    form["dose[0][]"] = dose

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Дозировка должна быть положительным числом."]


@pytest.mark.parametrize("unit", ["", "кг", "invalid"])
def test_antibacterial_invalid_unit(therapy_data, unit):
    form = get_antibacterial_form(therapy_data)
    form["unit[0][]"] = unit

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Выберите корректную единицу измерения."]


@pytest.mark.parametrize("method", ["", "invalid"])
def test_antibacterial_invalid_method(therapy_data, method):
    form = get_antibacterial_form(therapy_data)
    form["medication_method[0][]"] = method

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Выберите корректный способ введения каждого препарата."]


def test_antibacterial_invalid_frequency(therapy_data):
    form = get_antibacterial_form(therapy_data)
    form["medication_frequency[0][]"] = "invalid"

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Выберите корректную кратность."]


@pytest.mark.parametrize(
    "start_date",
    [
        "30.11.2026",
        "2026-02-30",
        "invalid",
    ],
)
def test_antibacterial_invalid_date(therapy_data, start_date):
    form = get_antibacterial_form(therapy_data)
    form["medication_start_date[0][]"] = start_date

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Укажите корректную дату начала каждого препарата."]


def test_antibacterial_without_frequency(therapy_data):
    form = get_antibacterial_form(therapy_data)
    form["medication_frequency[0][]"] = ""

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "Меропенем 1000 мг внутривенно (с 30.11.2026);" in text


def test_antibacterial_without_start_date(therapy_data):
    form = get_antibacterial_form(therapy_data)
    form["medication_start_date[0][]"] = ""

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "Меропенем 1000 мг внутривенно 2 р/сут;" in text


def test_antibacterial_without_optional_values(therapy_data):
    form = get_antibacterial_form(therapy_data)

    form["medication_frequency[0][]"] = ""
    form["medication_start_date[0][]"] = ""

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "Меропенем 1000 мг внутривенно;" in text


def test_antibacterial_strips_whitespace(therapy_data):
    form = get_antibacterial_form(therapy_data)

    form["dose[0][]"] = " 1000 "
    form["medication_frequency[0][]"] = " 2 р/сут "
    form["medication_start_date[0][]"] = " 2026-11-30 "

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "Меропенем 1000 мг внутривенно 2 р/сут (с 30.11.2026);" in text


def test_antibacterial_invalid_additional_medication(therapy_data):
    form = get_antibacterial_form(therapy_data)
    add_additional_medication(form, therapy_data)

    form["additional_dose[0][0][]"] = "0"

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == [
        "Дозировка совместного препарата должна быть положительным числом."
    ]


def test_antibacterial_additional_medication_wrong_purpose(
    therapy_data,
):
    form = get_antibacterial_form(therapy_data)
    add_additional_medication(form, therapy_data)

    medication = therapy_data["medications"]["omeprazole"]
    form["additional_medication_id[0][0][]"] = str(medication.id)

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Совместный препарат не соответствует цели терапии."]


def test_antibacterial_additional_medication_for_second_drug(
    therapy_data,
):
    form = get_antibacterial_form(therapy_data)

    medication = therapy_data["medications"]["ceftriaxone"]
    saline = therapy_data["medications"]["saline"]

    form.add("medication_id[0][]", str(medication.id))
    form.add("dose[0][]", "2000")
    form.add("unit[0][]", "мг")
    form.add("medication_method[0][]", "внутривенно")
    form.add("medication_frequency[0][]", "1 р/сут")
    form.add("medication_start_date[0][]", "")

    form.add("additional_medication_id[0][1][]", str(saline.id))
    form.add("additional_dose[0][1][]", "20")
    form.add("additional_unit[0][1][]", "мл")

    text, errors = process_prescriptions(form)

    assert errors == []
    assert (
        "Меропенем 1000 мг внутривенно 2 р/сут (с 30.11.2026), "
        "Цефтриаксон 2000 мг + Натрия хлорид 0,9% 20 мл "
        "внутривенно 1 р/сут;" in text
    )


def test_prescriptions_header(therapy_data):
    text, errors = process_prescriptions(get_general_form(therapy_data))

    assert errors == []
    assert text.startswith("В плане интенсивной терапии:\n")


def test_prescriptions_regime_and_diet(therapy_data):
    text, errors = process_prescriptions(get_general_form(therapy_data))

    assert errors == []
    assert "1. Постельный режим, диета Стол № 15;" in text


def test_prescriptions_infusion_therapy(therapy_data):
    text, errors = process_prescriptions(get_general_form(therapy_data))

    assert errors == []
    assert (
        "2. Инфузионная терапия кристаллоидами, "
        "с учетом физ потребности, текущих и патологических потерь, "
        "в режиме нормогидратации, "
        "в общем объеме до 1500 мл/сут;" in text
    )


def test_prescriptions_monitoring(therapy_data):
    text, errors = process_prescriptions(get_general_form(therapy_data))

    assert errors == []
    assert (
        "4. Мониторинг витальных функций: "
        "АД, ЧСС/пульс, сатурация О2, почасовой диурез, "
        "Т-тела, ЭКГ-мониторинг во II отведении 3-ми электродами;" in text
    )


def test_prescriptions_general_care(therapy_data):
    text, errors = process_prescriptions(get_general_form(therapy_data))

    assert errors == []
    assert text.endswith(
        "5. Мероприятия общего ухода, "
        "суточный мониторинг, контроль лабораторных данных."
    )


def test_thrombosis_prescription_without_colon(therapy_data):
    form = get_general_form(therapy_data)

    purpose = therapy_data["purposes"]["thrombosis"]
    medication = therapy_data["medications"]["heparin"]

    form["purpose_id[0]"] = str(purpose.id)
    form["medication_id[0][]"] = str(medication.id)

    text, errors = process_prescriptions(form)

    assert errors == []
    assert "3. Профилактика тромботических осложнений Гепарин" in text
    assert "Профилактика тромботических осложнений:" not in text


def merge_prescription_forms(*forms):
    """Объединяет группы назначений в одну форму."""
    result = get_base_form()

    for form in forms:
        for key, value in form.items(multi=True):
            if key not in {
                "regime",
                "diet",
                "hydrotation",
                "volume",
            }:
                result.add(key, value)

    return result


def test_prescriptions_multiple_therapy_groups(therapy_data):
    form = merge_prescription_forms(
        get_general_form(therapy_data, index=0),
        get_analgesic_form(therapy_data, index=1),
        get_antibacterial_form(therapy_data, index=2),
    )

    text, errors = process_prescriptions(form)

    assert errors == []

    lines = text.splitlines()

    assert len(lines) == 8
    assert lines[3].startswith("3. Антисекреторная терапия:")
    assert lines[4].startswith("4. Анальгетическая терапия")
    assert lines[5].startswith("5. Антибактериальная терапия:")
    assert lines[6].startswith("6. Мониторинг витальных функций:")
    assert lines[7].startswith("7. Мероприятия общего ухода")


def test_prescriptions_groups_sorted_numerically(therapy_data):
    form = merge_prescription_forms(
        get_antibacterial_form(therapy_data, index=10),
        get_general_form(therapy_data, index=2),
        get_analgesic_form(therapy_data, index=1),
    )

    text, errors = process_prescriptions(form)

    assert errors == []

    lines = text.splitlines()

    assert lines[3].startswith("3. Анальгетическая терапия")
    assert lines[4].startswith("4. Антисекреторная терапия:")
    assert lines[5].startswith("5. Антибактериальная терапия:")


def test_prescriptions_accumulates_group_errors(therapy_data):
    general = get_general_form(therapy_data, index=0)
    antibacterial = get_antibacterial_form(therapy_data, index=1)

    general["dose[0][]"] = ""
    antibacterial["medication_method[1][]"] = "invalid"

    form = merge_prescription_forms(general, antibacterial)

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == [
        "Укажите дозу каждого препарата.",
        "Выберите корректный способ введения каждого препарата.",
    ]


def test_prescriptions_does_not_return_partial_text(therapy_data):
    general = get_general_form(therapy_data, index=0)
    antibacterial = get_antibacterial_form(therapy_data, index=1)

    antibacterial["dose[1][]"] = "0"

    form = merge_prescription_forms(general, antibacterial)

    text, errors = process_prescriptions(form)

    assert text is None
    assert errors == ["Дозировка должна быть положительным числом."]
