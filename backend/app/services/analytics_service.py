from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.transaction import PaymentTransaction
from app.models.vip_entitlement import (
    VipEntitlement,
    active_entitlement_predicate,
)
from app.models.vip_package import VipPackage
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    AnalyticsSummary,
    PackagePerformance,
    PackagePerformanceResponse,
    RevenueChartResponse,
    RevenueDataPoint,
    RetentionData,
    RetentionResponse,
    TransactionStatusResponse,
    TransactionStatusSummary,
)


def _as_aware_utc(value: datetime | None) -> datetime | None:
    """Normalize DB datetimes to aware UTC (SQLite returns naive)."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class AnalyticsService:
    def __init__(self, db: Session):
        self.db = db

    def get_analytics_overview(
        self, period: str = "monthly"
    ) -> AnalyticsOverviewResponse:
        """Get comprehensive analytics overview"""
        summary = self._get_summary()
        revenue_chart = self._get_revenue_chart(period)
        package_performance = self._get_package_performance()
        retention = self._get_retention_data()
        transaction_status = self._get_transaction_status()

        return AnalyticsOverviewResponse(
            summary=summary,
            revenue_chart=revenue_chart,
            package_performance=package_performance,
            retention=retention,
            transaction_status=transaction_status,
        )

    def _get_summary(self) -> AnalyticsSummary:
        """Get summary metrics"""
        # Total revenue from approved transactions
        total_revenue_result = self.db.execute(
            select(func.coalesce(func.sum(PaymentTransaction.harga_bayar), 0)).where(
                PaymentTransaction.status == "approved"
            )
        )
        total_revenue = total_revenue_result.scalar() or 0

        # Total transactions
        total_transactions_result = self.db.execute(
            select(func.count(PaymentTransaction.id))
        )
        total_transactions = total_transactions_result.scalar() or 0

        # Active members
        active_members_result = self.db.execute(
            select(func.count(VipEntitlement.id)).where(
                active_entitlement_predicate()
            )
        )
        active_members = active_members_result.scalar() or 0

        # Average transaction value
        avg_transaction = (
            total_revenue / total_transactions if total_transactions > 0 else 0
        )

        # Revenue today
        today = datetime.now().date()
        revenue_today_result = self.db.execute(
            select(func.coalesce(func.sum(PaymentTransaction.harga_bayar), 0)).where(
                PaymentTransaction.status == "approved",
                func.date(PaymentTransaction.created_at) == today,
            )
        )
        revenue_today = revenue_today_result.scalar() or 0

        # Revenue this month
        month_start = today.replace(day=1)
        revenue_month_result = self.db.execute(
            select(func.coalesce(func.sum(PaymentTransaction.harga_bayar), 0)).where(
                PaymentTransaction.status == "approved",
                func.date(PaymentTransaction.created_at) >= month_start,
            )
        )
        revenue_this_month = revenue_month_result.scalar() or 0

        return AnalyticsSummary(
            total_revenue=total_revenue,
            total_transactions=total_transactions,
            active_members=active_members,
            average_transaction_value=avg_transaction,
            revenue_today=revenue_today,
            revenue_this_month=revenue_this_month,
        )

    def _get_revenue_chart(self, period: str) -> RevenueChartResponse:
        """Get revenue over time data"""
        if period == "daily":
            # Last 30 days
            start_date = datetime.now() - timedelta(days=30)
            date_format = func.date(PaymentTransaction.created_at)
            date_trunc = "day"
        elif period == "weekly":
            # Last 12 weeks
            start_date = datetime.now() - timedelta(weeks=12)
            date_format = func.date_trunc("week", PaymentTransaction.created_at)
            date_trunc = "week"
        else:  # monthly
            # Last 12 months
            start_date = datetime.now() - timedelta(days=365)
            date_format = func.date_trunc("month", PaymentTransaction.created_at)
            date_trunc = "month"

        query = (
            select(
                date_format.label("date"),
                func.coalesce(func.sum(PaymentTransaction.harga_bayar), 0).label(
                    "revenue"
                ),
                func.count(PaymentTransaction.id).label("transaction_count"),
            )
            .where(
                PaymentTransaction.status == "approved",
                PaymentTransaction.created_at >= start_date,
            )
            .group_by(date_format)
            .order_by(date_format)
        )

        result = self.db.execute(query)
        rows = result.all()

        data_points = [
            RevenueDataPoint(
                date=str(row.date), revenue=row.revenue, transaction_count=row.transaction_count
            )
            for row in rows
        ]

        return RevenueChartResponse(period=period, data=data_points)

    def _get_package_performance(self) -> PackagePerformanceResponse:
        """Get package performance data"""
        query = (
            select(
                VipPackage.id.label("package_id"),
                VipPackage.nama.label("package_name"),
                func.coalesce(func.sum(PaymentTransaction.harga_bayar), 0).label(
                    "total_revenue"
                ),
                func.count(PaymentTransaction.id).label("transaction_count"),
            )
            .join(
                PaymentTransaction,
                PaymentTransaction.package_label == VipPackage.nama,
            )
            .where(PaymentTransaction.status == "approved")
            .group_by(VipPackage.id, VipPackage.nama)
            .order_by(func.sum(PaymentTransaction.harga_bayar).desc())
        )

        result = self.db.execute(query)
        rows = result.all()

        total_revenue = sum(row.total_revenue for row in rows) if rows else 0

        package_data = [
            PackagePerformance(
                package_id=row.package_id,
                package_name=row.package_name or "Unknown",
                total_revenue=row.total_revenue,
                transaction_count=row.transaction_count,
                percentage=(
                    (row.total_revenue / total_revenue * 100) if total_revenue > 0 else 0
                ),
            )
            for row in rows
        ]

        return PackagePerformanceResponse(data=package_data)

    def _get_retention_data(self) -> RetentionResponse:
        """Get customer retention data"""
        # Get new users vs returning users by month
        # Use a single aware-UTC snapshot so Python-side month boundaries
        # compare consistently with timestamptz values from PostgreSQL.
        now = datetime.now(timezone.utc)
        start_date = now - timedelta(days=180)  # Last 6 months

        # Get all users and their first transaction date
        first_transactions = self.db.execute(
            select(
                PaymentTransaction.user_id,
                func.min(PaymentTransaction.created_at).label("first_date"),
            )
            .where(PaymentTransaction.user_id.isnot(None))
            .group_by(PaymentTransaction.user_id)
        )

        user_first_dates = {
            row.user_id: _as_aware_utc(row.first_date) for row in first_transactions
        }

        # Group by month
        retention_data = []
        current_date = start_date
        while current_date <= now:
            month_start = current_date.replace(
                day=1, hour=0, minute=0, second=0, microsecond=0
            )
            next_month_start = (month_start + timedelta(days=32)).replace(
                day=1, hour=0, minute=0, second=0, microsecond=0
            )
            month_end = next_month_start - timedelta(microseconds=1)

            # New users this month
            new_users = sum(
                1
                for first_date in user_first_dates.values()
                if month_start <= first_date <= month_end
            )

            # Returning users (users who had transaction before this month and again this month)
            returning_users = 0
            # Churned users (users who had last transaction before this month and no activity since)
            churned_users = 0

            retention_rate = (
                (returning_users / (new_users + returning_users) * 100)
                if (new_users + returning_users) > 0
                else 0
            )

            retention_data.append(
                RetentionData(
                    period=month_start.strftime("%Y-%m"),
                    new_users=new_users,
                    returning_users=returning_users,
                    churned_users=churned_users,
                    retention_rate=retention_rate,
                )
            )

            # Advance to the exact next-month boundary. Adding one day to
            # month_end carries 23:59:59.999999 into the next month and can
            # skip the current month during the first day of UTC.
            current_date = next_month_start

        return RetentionResponse(data=retention_data)

    def _get_transaction_status(self) -> TransactionStatusResponse:
        """Get transaction status breakdown"""
        query = (
            select(
                PaymentTransaction.status,
                func.count(PaymentTransaction.id).label("count"),
                func.coalesce(func.sum(PaymentTransaction.harga_bayar), 0).label(
                    "total_revenue"
                ),
            )
            .group_by(PaymentTransaction.status)
            .order_by(func.count(PaymentTransaction.id).desc())
        )

        result = self.db.execute(query)
        rows = result.all()

        status_data = [
            TransactionStatusSummary(
                status=row.status or "unknown",
                count=row.count,
                total_revenue=row.total_revenue,
            )
            for row in rows
        ]

        return TransactionStatusResponse(data=status_data)