"""Celery tasks for KPI management."""

import logging
import time
from datetime import timedelta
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
    KPIWithTrends,
)
from kpi.serializers import _extract_kpi_value_from_chart
from kpi.utils import extract_trend_data_from_chart, update_kpi_with_trends_cache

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


@shared_task(
    bind=True,
    name="kpi.tasks.refresh_kpi_with_trends_cache",
    ignore_result=True,  # Don't store results in Redis - we log everything to DB
)
def refresh_kpi_with_trends_cache(  # noqa: C901
    self: Task,
    force: bool = False,
    kpi_with_trends_id: str | None = None,
) -> Dict[str, Any] | None:
    """Refresh KPI With Trends cache based on their refresh interval.

    This task checks if the cache needs to be refreshed based on:
    - `last_cached_at` + `cache_refresh_interval_hours` < current time
    - Or if `last_cached_at` is None (first time caching)

    Args:
        force: If True, refresh all KPI With Trends regardless of refresh interval
        kpi_with_trends_id: If provided, refresh only this specific KPI With Trends

    Returns:
        dict with job statistics
    """
    logger.info("Starting KPI With Trends cache refresh job")

    try:
        # Get KPI With Trends to process
        if kpi_with_trends_id:
            kpis_with_trends = KPIWithTrends.objects.filter(id=kpi_with_trends_id)
            if not kpis_with_trends.exists():
                error_msg = f"KPI With Trends with id '{kpi_with_trends_id}' not found"
                logger.error(error_msg)
                return {
                    "status": "failed",
                    "error": error_msg,
                }
        else:
            kpis_with_trends = KPIWithTrends.objects.all()

        # Filter KPIs that need refresh (unless force)
        if not force:
            kpis_to_refresh = _filter_kpi_with_trends_needing_refresh(kpis_with_trends)
        else:
            kpis_to_refresh = list(kpis_with_trends)

        total_kpis = len(kpis_to_refresh)
        logger.info(f"Found {total_kpis} KPI With Trends to process")

        if total_kpis == 0:
            logger.info("No KPI With Trends need cache refresh at this time")
            return {
                "status": "completed",
                "total_kpis": 0,
                "successful_kpis": 0,
                "failed_kpis": 0,
            }

        # Process each KPI With Trends
        successful_count = 0
        failed_count = 0
        job_start_time = time.time()

        for kpi_with_trends in kpis_to_refresh:
            kpi_start_time = time.time()

            try:
                # Fetch trend data from Superset
                trend_data = extract_trend_data_from_chart(
                    kpi_with_trends.superset_chart_id,
                )

                if trend_data is None:
                    error_msg = (
                        "Failed to fetch trend data from Superset (returned None)"
                    )
                    logger.warning(
                        f"⏭️  {kpi_with_trends.name_en} (ID: {kpi_with_trends.id}): {error_msg}",
                    )
                    failed_count += 1
                    continue

                # Update cache using helper function
                if update_kpi_with_trends_cache(kpi_with_trends, trend_data):
                    successful_count += 1
                    processing_time = time.time() - kpi_start_time
                    current_value = trend_data.get("current_value")
                    year = trend_data.get("year")
                    trend_points = trend_data.get("trend_points", [])
                    logger.info(
                        f"✅ {kpi_with_trends.name_en} (ID: {kpi_with_trends.id}): "
                        f"Cached value: {current_value}, Year: {year}, "
                        f"Trend points: {len(trend_points)} ({processing_time:.2f}s)",
                    )
                else:
                    failed_count += 1

            except Exception as exc:
                failed_count += 1
                error_msg = f"Error refreshing KPI With Trends cache: {str(exc)}"
                logger.exception(
                    f"Error processing KPI With Trends {kpi_with_trends.id}: {exc}",
                )

        execution_time = time.time() - job_start_time
        logger.info(
            f"Cache refresh completed: {successful_count} succeeded, "
            f"{failed_count} failed ({execution_time:.2f}s)",
        )

        return {
            "status": "completed",
            "total_kpis": total_kpis,
            "successful_kpis": successful_count,
            "failed_kpis": failed_count,
            "execution_time_seconds": execution_time,
        }

    except Exception as exc:
        logger.exception(f"Job execution failed: {exc}")
        raise


def _filter_kpi_with_trends_needing_refresh(
    kpis_with_trends: QuerySet[KPIWithTrends] | List[KPIWithTrends],
) -> List[KPIWithTrends]:
    """Filter KPI With Trends that need cache refresh based on their refresh interval.

    Args:
        kpis_with_trends: QuerySet or list of KPIWithTrends instances

    Returns:
        List of KPIWithTrends that need refresh
    """
    now = timezone.now()
    kpis_needing_refresh = []

    for kpi_with_trends in kpis_with_trends:
        # If never cached, needs refresh
        if kpi_with_trends.last_cached_at is None:
            kpis_needing_refresh.append(kpi_with_trends)
            continue

        # Check if refresh interval has passed
        refresh_interval_hours = kpi_with_trends.cache_refresh_interval_hours or 24
        next_refresh_time = kpi_with_trends.last_cached_at + timedelta(
            hours=refresh_interval_hours,
        )

        if now >= next_refresh_time:
            kpis_needing_refresh.append(kpi_with_trends)

    return kpis_needing_refresh
