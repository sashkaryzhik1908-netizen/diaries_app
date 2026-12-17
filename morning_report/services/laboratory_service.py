from datetime import datetime

from sqlalchemy import select

from app.extensions import db
from laboratory.models import LaboratoryIndicator
from laboratory.parser import parse_laboratory_text
from laboratory.services import format_indicator_value
from morning_report.models import (
    MorningReport,
    MorningReportLabResult,
    MorningReportPatient,
)


def format_lab_value(value, precision):
    """Форматирует лабораторный показатель для утренней сводки."""
    return format_indicator_value(
        value.strip(),
        precision,
    ).replace(".", ",")


def get_latest_results(source_text, report_date):
    """Возвращает последние результаты по каждому показателю."""

    parsed_results = parse_laboratory_text(source_text)

    latest_results = {}

    for result in parsed_results:
        result_datetime = datetime.strptime(
            result["datetime"],
            "%d.%m.%Y %H:%M",
        )

        if result_datetime.date() > report_date:
            continue

        indicator_id = result["indicator_id"]
        existing = latest_results.get(indicator_id)

        if existing is None or result_datetime > existing["result_datetime"]:
            latest_results[indicator_id] = {
                "indicator_id": indicator_id,
                "value": result["value"],
                "result_datetime": result_datetime,
            }

    return latest_results


def save_lab_results(report_patient, source_text):
    """Сохраняет и обновляет лабораторные результаты пациента."""

    latest_results = get_latest_results(
        source_text=source_text,
        report_date=report_patient.report.report_date,
    )

    existing_results = {
        result.indicator_id: result for result in report_patient.lab_results
    }

    added = 0
    updated = 0
    skipped = 0

    for indicator_id, result in latest_results.items():
        existing = existing_results.get(indicator_id)

        if (
            existing is not None
            and existing.result_datetime >= result["result_datetime"]
        ):
            skipped += 1
            continue

        indicator = db.session.get(
            LaboratoryIndicator,
            indicator_id,
        )

        if indicator is None:
            skipped += 1
            continue

        value = format_lab_value(
            result["value"],
            indicator.precision,
        )

        if len(value) > 50:
            skipped += 1
            continue

        if existing is None:
            report_patient.lab_results.append(
                MorningReportLabResult(
                    indicator_id=indicator_id,
                    value=value,
                    result_datetime=result["result_datetime"],
                )
            )

            added += 1

        else:
            existing.value = value
            existing.result_datetime = result["result_datetime"]

            updated += 1

    db.session.commit()

    return {
        "added": added,
        "updated": updated,
        "skipped": skipped,
    }


def get_display_value(result, report_date):
    """Формирует значение для отображения в сводке."""

    if result is None:
        return ""

    if result.result_datetime.date() == report_date:
        return result.value

    result_date = result.result_datetime.strftime("%d.%m")

    return f"{result.value} ({result_date})"


def copy_previous_lab_results(report_patient, patient_id, report_date):
    """Переносит последние анализы пациента из предыдущих сводок."""

    if patient_id is None:
        return 0

    statement = (
        select(MorningReportLabResult)
        .join(MorningReportPatient)
        .join(MorningReport)
        .where(
            MorningReportPatient.patient_id == patient_id,
            MorningReport.report_date < report_date,
        )
        .order_by(
            MorningReportLabResult.result_datetime.desc(),
            MorningReport.report_date.desc(),
            MorningReportLabResult.id.desc(),
        )
    )

    previous_results = db.session.scalars(statement).all()

    existing_ids = {result.indicator_id for result in report_patient.lab_results}

    copied = 0

    for result in previous_results:
        if result.indicator_id in existing_ids:
            continue

        if result.result_datetime.date() > report_date:
            continue

        report_patient.lab_results.append(
            MorningReportLabResult(
                indicator_id=result.indicator_id,
                value=result.value,
                result_datetime=result.result_datetime,
            )
        )

        existing_ids.add(result.indicator_id)
        copied += 1

    return copied
