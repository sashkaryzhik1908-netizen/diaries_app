from morning_report.constants import (
    ADDITIONAL_INDICATORS,
    BIOCHEMISTRY_INDICATORS,
    CBC_INDICATORS,
    COAGULOGRAM_INDICATORS,
    DEFAULT_FLUID_INDICATORS,
    FLUID_START_ROW,
    MIN_TABLE_ROWS,
    OPTIONAL_CBC_INDICATORS,
)
from morning_report.services.laboratory_service import (
    get_display_value,
)


def get_patient_age(patient, report_date):
    """Рассчитывает возраст пациента на дату сводки."""

    birth_date = patient.birth_date

    return (
        report_date.year
        - birth_date.year
        - ((report_date.month, report_date.day) < (birth_date.month, birth_date.day))
    )


def get_laboratory_values(patient, report_date):
    """Возвращает лабораторные значения по кодам показателей."""

    return {
        result.indicator.code: get_display_value(
            result,
            report_date,
        )
        for result in patient.lab_results
    }


def build_indicator_column(indicators, values):
    """Формирует столбец лабораторных показателей."""

    return [(name, values.get(code, "")) for code, name in indicators]


def build_fluid_column(patient):
    """Формирует столбец показателей гидробаланса."""

    fluid_values = {
        item.name: (str(item.value) if item.value is not None else "")
        for item in patient.fluid_balances
    }

    rows = [(name, fluid_values.get(name, "")) for name in DEFAULT_FLUID_INDICATORS]

    for item in patient.fluid_balances:
        if item.name in DEFAULT_FLUID_INDICATORS:
            continue

        rows.append(
            (
                item.name,
                str(item.value) if item.value is not None else "",
            )
        )

    return rows


def build_additional_column(patient, values):
    """Объединяет дополнительные анализы и гидробаланс."""

    rows = build_indicator_column(
        ADDITIONAL_INDICATORS,
        values,
    )

    while len(rows) < FLUID_START_ROW:
        rows.append(("", ""))

    rows.extend(build_fluid_column(patient))

    return rows


def build_patient_table(patient, report_date):
    """Формирует строки таблицы из восьми столбцов."""

    values = get_laboratory_values(
        patient,
        report_date,
    )

    columns = [
        build_cbc_column(values),
        
        build_indicator_column(
            COAGULOGRAM_INDICATORS,
            values,
        ),
        build_indicator_column(
            BIOCHEMISTRY_INDICATORS,
            values,
        ),
        build_additional_column(
            patient,
            values,
        ),
    ]

    row_count = max(
        MIN_TABLE_ROWS,
        max(len(column) for column in columns),
    )

    rows = []

    for index in range(row_count):
        row = []

        for column in columns:
            if index < len(column):
                row.extend(column[index])
            else:
                row.extend(("", ""))

        rows.append(row)

    return rows


def build_cbc_column(values):
    """Формирует столбец ОАК с опциональными показателями."""

    optional_indicators = tuple(
        (code, name)
        for code, name in OPTIONAL_CBC_INDICATORS
        if code in values
    )

    indicators = (
        CBC_INDICATORS[:5]
        + optional_indicators
        + CBC_INDICATORS[5:]
    )

    return build_indicator_column(indicators, values)
