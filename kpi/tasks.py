"""Celery tasks for KPI management."""

import logging
import time
from decimal import Decimal
from typing import Any, Dict, List

from celery import Task, shared_task
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from kpi.models import (
    KPI,
    KPIRefreshJob,
    KPIRefreshJobLog,
    KPIRefreshJobLogStatus,
    KPIRefreshJobStatus,
    KPIRefreshPeriod,
)
from kpi.serializers import _extract_kpi_value_from_chart

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="kpi.tasks.refresh_kpi_snapshots",
    ignore_result=True,  # Don't store results in Redis - we log everything to DB
)
def refresh_kpi_snapshots(  # noqa: C901
    self: Task,
    force: bool = False,
    kpi_id: str | None = None,
) -> Dict[str, Any] | None:
    """Refresh KPI snapshots based on their refresh period.

    This task uses smart scheduling:
    - For yearly KPIs: Only processes if last_snapshot_date.year < current_year
    - For quarterly KPIs: Only processes if last snapshot quarter < current quarter

    Args:
        force: If True, refresh all KPIs regardless of refresh period
        kpi_id: If provided, refresh only this specific KPI

    Returns:
        dict with job statistics
    """
    # Create job log entry
    job = KPIRefreshJob.objects.create(status="running")
    job_start_time = time.time()

    try:
        logger.info(f"Starting KPI refresh job {job.id}")

        # Get KPIs to process
        if kpi_id:
            kpis = KPI.objects.filter(id=kpi_id)
            if not kpis.exists():
                error_msg = f"KPI with id '{kpi_id}' not found"
                logger.error(error_msg)
                job.status = KPIRefreshJobStatus.FAILED
                job.error_message = error_msg
                job.completed_at = timezone.now()
                job.execution_time_seconds = time.time() - job_start_time
                job.save()
                return {
                    "status": KPIRefreshJobStatus.FAILED,
                    "error": error_msg,
                }
        else:
            kpis = KPI.objects.all()

        # Filter KPIs that need refresh (unless force)
        if not force:
            kpis_to_refresh = _filter_kpis_needing_refresh(kpis)
        else:
            kpis_to_refresh = list(kpis)

        job.total_kpis = len(kpis_to_refresh)
        job.save()

        logger.info(f"Found {job.total_kpis} KPI(s) to process")

        if job.total_kpis == 0:
            logger.info("No KPIs need refresh at this time")
            job.status = KPIRefreshJobStatus.COMPLETED
            job.completed_at = timezone.now()
            job.execution_time_seconds = time.time() - job_start_time
            job.save()
            return {
                "status": KPIRefreshJobStatus.COMPLETED,
                "total_kpis": 0,
                "successful_kpis": 0,
                "failed_kpis": 0,
                "skipped_kpis": 0,
            }

        # Process each KPI
        successful_count = 0
        failed_count = 0
        skipped_count = 0

        for kpi in kpis_to_refresh:
            kpi_start_time = time.time()

            try:
                # Process KPI refresh
                result = _refresh_kpi(kpi, job, kpi_start_time)

                if result["status"] == KPIRefreshJobLogStatus.SUCCESS:
                    successful_count += 1
                    logger.info(
                        f"✅ {kpi.name_en} (ID: {kpi.id}): "
                        f"{result['previous_value']} → {result['new_value']}",
                    )
                elif result["status"] == KPIRefreshJobLogStatus.SKIPPED:
                    skipped_count += 1
                    logger.warning(
                        f"⏭️  {kpi.name_en} (ID: {kpi.id}): {result['reason']}",
                    )
                elif result["status"] == KPIRefreshJobLogStatus.FAILED:
                    failed_count += 1
                    logger.error(
                        f"❌ {kpi.name_en} (ID: {kpi.id}): {result['error']}",
                    )

            except Exception as exc:
                failed_count += 1
                error_msg = f"Unexpected error: {str(exc)}"
                logger.exception(f"Error processing KPI {kpi.id}: {exc}")

                KPIRefreshJobLog.objects.create(
                    job=job,
                    kpi=kpi,
                    status=KPIRefreshJobLogStatus.FAILED,
                    error_message=error_msg,
                    processing_time_seconds=time.time() - kpi_start_time,
                )

            job.processed_kpis += 1
            job.save()

        # Update job statistics
        job.successful_kpis = successful_count
        job.failed_kpis = failed_count
        job.skipped_kpis = skipped_count
        job.status = (
            KPIRefreshJobStatus.COMPLETED
            if failed_count == 0
            else KPIRefreshJobStatus.FAILED
        )
        job.completed_at = timezone.now()
        job.execution_time_seconds = time.time() - job_start_time
        job.save()

        logger.info(
            f"Job {job.id} completed: {successful_count} succeeded, "
            f"{failed_count} failed, {skipped_count} skipped "
            f"({job.execution_time_seconds:.2f}s)",
        )

        return {
            "status": KPIRefreshJobStatus.COMPLETED,
            "job_id": str(job.id),
            "total_kpis": job.total_kpis,
            "successful_kpis": successful_count,
            "failed_kpis": failed_count,
            "skipped_kpis": skipped_count,
            "execution_time_seconds": job.execution_time_seconds,
        }

    except Exception as exc:
        logger.exception(f"Job execution failed: {exc}")
        job.status = KPIRefreshJobStatus.FAILED
        job.error_message = f"Job execution failed: {str(exc)}"
        job.completed_at = timezone.now()
        job.execution_time_seconds = time.time() - job_start_time
        job.save()

        raise


def _filter_kpis_needing_refresh(kpis: QuerySet[KPI] | List[KPI]) -> List[KPI]:
    """Filter KPIs that need refresh based on their refresh period."""
    now = timezone.now()
    current_year = now.year
    current_month = now.month
    current_quarter = (current_month - 1) // 3 + 1

    kpis_needing_refresh = []
    for kpi in kpis:
        if kpi.last_snapshot_date is None:
            # First time snapshot
            kpis_needing_refresh.append(kpi)
            continue

        last_snapshot = kpi.last_snapshot_date
        last_year = last_snapshot.year
        last_month = last_snapshot.month
        last_quarter = (last_month - 1) // 3 + 1

        if kpi.refresh_period == KPIRefreshPeriod.YEAR:
            # Yearly: refresh if year changed
            if last_year < current_year:
                kpis_needing_refresh.append(kpi)
        elif kpi.refresh_period == KPIRefreshPeriod.QUARTER:
            # Quarterly: refresh if year changed OR quarter changed within same year
            year_changed = last_year < current_year
            quarter_changed = (
                last_year == current_year and last_quarter < current_quarter
            )
            logger.info(f"quarter_changed: {quarter_changed}")
            if year_changed or quarter_changed:
                logger.info("I am here 2")
                kpis_needing_refresh.append(kpi)

    return kpis_needing_refresh


def _refresh_kpi(kpi: KPI, job: KPIRefreshJob, start_time: float) -> dict:
    """Refresh a single KPI snapshot.

    Args:
        kpi: The KPI instance to refresh
        job: The job log instance
        start_time: Start time for performance tracking

    Returns:
        dict with keys: status, previous_value, new_value, error, reason
    """
    try:
        # Fetch new value from Superset
        new_value = _extract_kpi_value_from_chart(kpi.superset_chart_id)

        if new_value is None:
            error_msg = "Failed to fetch value from Superset (returned None)"
            KPIRefreshJobLog.objects.create(
                job=job,
                kpi=kpi,
                status=KPIRefreshJobLogStatus.FAILED,
                previous_value=kpi.previous_value,
                error_message=error_msg,
                processing_time_seconds=time.time() - start_time,
            )
            return {
                "status": KPIRefreshJobLogStatus.FAILED,
                "error": error_msg,
            }

        # Convert to Decimal if needed
        if not isinstance(new_value, Decimal):
            try:
                new_value = Decimal(str(new_value))
            except (ValueError, TypeError) as exc:
                error_msg = f"Failed to convert value to Decimal: {exc}"
                KPIRefreshJobLog.objects.create(
                    job=job,
                    kpi=kpi,
                    status=KPIRefreshJobLogStatus.FAILED,
                    previous_value=kpi.previous_value,
                    error_message=error_msg,
                    processing_time_seconds=time.time() - start_time,
                )
                return {
                    "status": KPIRefreshJobLogStatus.FAILED,
                    "error": error_msg,
                }

        # Store previous value before update
        previous_value = kpi.current_value

        # Update KPI with transaction
        with transaction.atomic():
            # Move current to previous
            kpi.previous_value = kpi.current_value
            # Set new value as current
            kpi.current_value = new_value
            # Update snapshot date
            kpi.last_snapshot_date = timezone.now()
            kpi.save()

        # Create success log
        KPIRefreshJobLog.objects.create(
            job=job,
            kpi=kpi,
            status=KPIRefreshJobLogStatus.SUCCESS,
            previous_value=previous_value,
            new_value=new_value,
            processing_time_seconds=time.time() - start_time,
        )

        return {
            "status": KPIRefreshJobLogStatus.SUCCESS,
            "previous_value": previous_value,
            "new_value": new_value,
        }

    except Exception as exc:
        error_msg = f"Error refreshing KPI: {str(exc)}"
        logger.exception(f"Error refreshing KPI {kpi.id}: {exc}")

        KPIRefreshJobLog.objects.create(
            job=job,
            kpi=kpi,
            status=KPIRefreshJobLogStatus.FAILED,
            previous_value=kpi.previous_value,
            error_message=error_msg,
            processing_time_seconds=time.time() - start_time,
        )

        return {
            "status": KPIRefreshJobLogStatus.FAILED,
            "error": error_msg,
        }
