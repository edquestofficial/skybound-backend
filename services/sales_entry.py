from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException

from core.config import db_query
from core.role import Role
from database import create_table, execute_company_query, execute_insert_query
from utility.dateutility import ist_now


_CENT = Decimal("0.01")


def create_sales_entry(entry, userinfo):
    create_table(db_query["SALES_ENTRY"]["CREATE"])
    entry_id = execute_insert_query(
        db_query["SALES_ENTRY"]["INSERT"],
        str(entry.quotation_sent_amount),
        str(entry.po_received_amount),
        str(entry.po_expected_tomorrow_amount),
        str(entry.po_expected_this_week_amount),
        userinfo["id"],
    )
    return {"sales_entry_id": entry_id, "entry_date": ist_now().split(" ")[0]}


def _period_date_range(entry_date=None, week=None, month=None, year=None):
    selected_periods = sum(
        value is not None for value in (entry_date, week, month)
    )
    if selected_periods > 1:
        raise HTTPException(
            status_code=422,
            detail="Provide only one of date, week, or month",
        )
    if entry_date is not None and year is not None:
        raise HTTPException(
            status_code=422,
            detail="Do not provide year with date",
        )
    if entry_date is not None:
        start_date = entry_date
        end_date = (
            None if start_date == date.max else start_date + timedelta(days=1)
        )
    elif week is not None:
        if year is None:
            raise HTTPException(
                status_code=422,
                detail="Year is required with week",
            )
        try:
            start_date = date.fromisocalendar(year, week, 1)
        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail="Week is not valid for the specified year",
            ) from error
        end_date = (
            None
            if start_date > date.max - timedelta(days=7)
            else start_date + timedelta(days=7)
        )
    elif month is not None:
        if year is None:
            raise HTTPException(
                status_code=422,
                detail="Year is required with month",
            )
        start_date = date(year, month, 1)
        if month == 12 and year == 9999:
            end_date = None
        elif month == 12:
            end_date = date(year + 1, 1, 1)
        else:
            end_date = date(year, month + 1, 1)
    elif year is not None:
        start_date = date(year, 1, 1)
        end_date = date(year + 1, 1, 1) if year < 9999 else None
    else:
        return None, None

    return (
        start_date.isoformat(),
        end_date.isoformat() if end_date is not None else None,
    )


def fetch_sales_entries(
    userinfo,
    entry_date=None,
    week=None,
    month=None,
    year=None,
    group_by_month=False,
):
    create_table(db_query["SALES_ENTRY"]["CREATE"])
    sales_user_id = (
        userinfo["id"]
        if userinfo["role"] == Role.Sales.value
        else None
    )
    if group_by_month and any(
        value is not None for value in (entry_date, week, month)
    ):
        raise HTTPException(
            status_code=422,
            detail="Grouping by month cannot be combined with date, week, or month filters",
        )
    if group_by_month:
        create_table(db_query["INCENTIVE"]["CREATE_MONTHLY_TARGET"])
    start_date, end_date = _period_date_range(entry_date, week, month, year)
    query_key = "SELECT_TOTAL_BY_MONTH" if group_by_month else "SELECT_ALL"
    return execute_company_query(
        db_query["SALES_ENTRY"][query_key],
        sales_user_id,
        sales_user_id,
        start_date,
        start_date,
        end_date,
        end_date,
    )


def _create_incentive_tables():
    create_table(db_query["INCENTIVE"]["CREATE_MONTHLY_TARGET"])
    create_table(db_query["INCENTIVE"]["CREATE_ANNUAL_SALARY"])


def _require_salesperson(user_id):
    rows = execute_company_query(
        db_query["INCENTIVE"]["SELECT_SALESPERSON"],
        user_id,
        Role.Sales.value,
    )
    if not rows:
        raise HTTPException(
            status_code=404,
            detail="Salesperson not found",
        )
    return rows[0]


def set_monthly_target(target):
    _create_incentive_tables()
    salesperson = _require_salesperson(target.user_id)
    execute_company_query(
        db_query["INCENTIVE"]["UPSERT_MONTHLY_TARGET"],
        target.user_id,
        target.month,
        target.year,
        str(target.target_amount),
    )
    return {
        "user_id": target.user_id,
        "salesperson_name": salesperson["name"],
        "month": target.month,
        "year": target.year,
        "target_amount": float(target.target_amount),
    }


def set_annual_salary(salary):
    # _create_incentive_tables()
    salesperson = _require_salesperson(salary.user_id)
    execute_company_query(
        db_query["INCENTIVE"]["UPSERT_ANNUAL_SALARY"],
        salary.user_id,
        salary.year,
        str(salary.annual_salary),
    )
    return {
        "user_id": salary.user_id,
        "salesperson_name": salesperson["name"],
        "year": salary.year,
        "annual_salary": float(salary.annual_salary),
    }


def _calculate_incentive_amounts(sales_amount, target_amount, annual_salary):
    monthly_salary = (annual_salary / Decimal(12)).quantize(
        _CENT,
        rounding=ROUND_HALF_UP,
    )
    achievement_percentage = sales_amount * Decimal(100) / target_amount
    if sales_amount >= target_amount * Decimal(2):
        incentive_rate = Decimal(1)
    elif sales_amount >= target_amount * Decimal("1.5"):
        incentive_rate = Decimal("0.75")
    elif sales_amount >= target_amount:
        incentive_rate = Decimal("0.5")
    else:
        incentive_rate = Decimal(0)
    incentive_amount = (monthly_salary * incentive_rate).quantize(
        _CENT, rounding=ROUND_HALF_UP
    )
    return {
        "achievement_percentage": float(
            achievement_percentage.quantize(_CENT, rounding=ROUND_HALF_UP)
        ),
        "monthly_salary": float(monthly_salary),
        "incentive_amount": float(incentive_amount),
        "total_monthly_pay": float(monthly_salary + incentive_amount),
    }


def fetch_sales_targets(year):
    _create_incentive_tables()
    rows = execute_company_query(
        db_query["INCENTIVE"]["SELECT_SALESPERSON_TARGETS_BY_YEAR"],
        year,
        Role.Sales.value,
    )
    targets_by_user = {}
    for row in rows:
        salesperson_targets = targets_by_user.setdefault(
            row["user_id"],
            {
                "user_id": row["user_id"],
                "salesperson_name": row["salesperson_name"],
                "year": year,
                "monthly_targets": [
                    {"month": month, "target_amount": None}
                    for month in range(1, 13)
                ],
            },
        )
        if row["month"] is not None:
            salesperson_targets["monthly_targets"][row["month"] - 1][
                "target_amount"
            ] = float(row["target_amount"])
    return list(targets_by_user.values())


def fetch_sales_performance(month, year):
    create_table(db_query["SALES_ENTRY"]["CREATE"])
    _create_incentive_tables()
    rows = execute_company_query(
        db_query["INCENTIVE"]["SELECT_SALESPERSON_PERFORMANCE"],
        month,
        year,
        year,
        f"{year:04d}-{month:02d}",
        Role.Sales.value,
    )
    performance = []
    for row in rows:
        sales_amount = Decimal(str(row["sales_amount"]))
        target_amount = (
            Decimal(str(row["target_amount"]))
            if row["target_amount"] is not None
            else None
        )
        annual_salary = (
            Decimal(str(row["annual_salary"]))
            if row["annual_salary"] is not None
            else None
        )
        monthly_salary = (
            (annual_salary / Decimal(12)).quantize(
                _CENT,
                rounding=ROUND_HALF_UP,
            )
            if annual_salary is not None
            else None
        )
        incentive_details = (
            _calculate_incentive_amounts(
                sales_amount,
                target_amount,
                annual_salary,
            )
            if target_amount is not None and annual_salary is not None
            else None
        )
        performance.append(
            {
                "user_id": row["user_id"],
                "salesperson_name": row["salesperson_name"],
                "month": month,
                "year": year,
                "sales_amount": float(sales_amount),
                "target_amount": (
                    float(target_amount) if target_amount is not None else None
                ),
                "achievement_percentage": (
                    incentive_details["achievement_percentage"]
                    if incentive_details is not None
                    else None
                ),
                "annual_salary": (
                    float(annual_salary) if annual_salary is not None else None
                ),
                "monthly_salary": (
                    incentive_details["monthly_salary"]
                    if incentive_details is not None
                    else float(monthly_salary)
                    if monthly_salary is not None
                    else None
                ),
                "incentive_amount": (
                    incentive_details["incentive_amount"]
                    if incentive_details is not None
                    else None
                ),
                "total_monthly_pay": (
                    incentive_details["total_monthly_pay"]
                    if incentive_details is not None
                    else None
                ),
            }
        )
    return performance


def calculate_sales_incentive(user_id, month, year):
    # _create_incentive_tables()
    salesperson = _require_salesperson(user_id)

    targets = execute_company_query(
        db_query["INCENTIVE"]["SELECT_MONTHLY_TARGET"],
        user_id,
        month,
        year,
    )
    if not targets:
        raise HTTPException(
            status_code=404,
            detail="Monthly sales target not found",
        )

    salaries = execute_company_query(
        db_query["INCENTIVE"]["SELECT_ANNUAL_SALARY"],
        user_id,
        year,
    )
    if not salaries:
        raise HTTPException(
            status_code=404,
            detail="Annual salary not found",
        )

    sales_rows = execute_company_query(
        db_query["INCENTIVE"]["SUM_MONTHLY_PO_RECEIVED"],
        user_id,
        f"{year:04d}-{month:02d}",
    )
    sales_amount = Decimal(str(sales_rows[0]["sales_amount"]))
    target_amount = Decimal(str(targets[0]["target_amount"]))
    annual_salary = Decimal(str(salaries[0]["annual_salary"]))
    return {
        "user_id": user_id,
        "salesperson_name": salesperson["name"],
        "month": month,
        "year": year,
        "sales_amount": float(sales_amount),
        "target_amount": float(target_amount),
        "annual_salary": float(annual_salary),
        **_calculate_incentive_amounts(
            sales_amount,
            target_amount,
            annual_salary,
        ),
    }
