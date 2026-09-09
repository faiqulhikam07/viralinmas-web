from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class RevenueDataPoint(BaseModel):
    date: str
    revenue: int
    transaction_count: int


class PackagePerformance(BaseModel):
    package_id: int
    package_name: str
    total_revenue: int
    transaction_count: int
    percentage: float


class RetentionData(BaseModel):
    period: str
    new_users: int
    returning_users: int
    churned_users: int
    retention_rate: float


class TransactionStatusSummary(BaseModel):
    status: str
    count: int
    total_revenue: int


class AnalyticsSummary(BaseModel):
    total_revenue: int
    total_transactions: int
    active_members: int
    average_transaction_value: float
    revenue_today: int
    revenue_this_month: int


class RevenueChartResponse(BaseModel):
    period: str
    data: list[RevenueDataPoint]


class PackagePerformanceResponse(BaseModel):
    data: list[PackagePerformance]


class RetentionResponse(BaseModel):
    data: list[RetentionData]


class TransactionStatusResponse(BaseModel):
    data: list[TransactionStatusSummary]


class AnalyticsOverviewResponse(BaseModel):
    summary: AnalyticsSummary
    revenue_chart: RevenueChartResponse
    package_performance: PackagePerformanceResponse
    retention: RetentionResponse
    transaction_status: TransactionStatusResponse