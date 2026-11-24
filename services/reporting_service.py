import math

from datetime import datetime, timezone

from services.optimization_engine import (
    run_optimization_analysis,
)

from services.configuration_service import (
    initialize_database,
    list_configurations,
    get_configuration,
)

from services.estimation_service import (
    estimate_configuration,
)

import pandas as pd

from services.cost_service import (
    get_floci_costs,
    load_simulated_costs,
)


# ---------------------------------------------------------
# Reporting Data Sources
# ---------------------------------------------------------

SUPPORTED_DATA_SOURCES = [
    "Simulated Billing Data",
    "Floci Cost Explorer API",
]


# ---------------------------------------------------------
# Load Reporting Data
# ---------------------------------------------------------

def load_reporting_data(
    data_source="Simulated Billing Data",
    days=30,
):

    if data_source not in SUPPORTED_DATA_SOURCES:

        raise ValueError(
            f"Unsupported data source: {data_source}"
        )

    if (
        isinstance(days, bool)
        or not isinstance(days, int)
        or days <= 0
    ):

        raise ValueError(
            "Days must be a positive integer."
        )

    if data_source == "Floci Cost Explorer API":

        data = get_floci_costs(days=days)

    else:

        data = load_simulated_costs()

    return prepare_reporting_data(data)


# ---------------------------------------------------------
# Prepare Reporting Data
# ---------------------------------------------------------

def prepare_reporting_data(data):

    if not isinstance(data, pd.DataFrame):

        raise ValueError(
            "Reporting data must be a pandas DataFrame."
        )

    required_columns = [
        "Date",
        "Service",
        "Region",
        "Department",
        "Project",
        "ResourceId",
        "CostUSD",
        "Source",
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in data.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing reporting columns: {missing_columns}"
        )

    prepared = data.copy()

    prepared["Date"] = pd.to_datetime(
        prepared["Date"],
        errors="coerce",
    ).dt.normalize()

    prepared["CostUSD"] = pd.to_numeric(
        prepared["CostUSD"],
        errors="coerce",
    )

    if prepared["Date"].isna().any():

        raise ValueError(
            "Reporting data contains invalid dates."
        )

    if prepared["CostUSD"].isna().any():

        raise ValueError(
            "Reporting data contains invalid costs."
        )

    if prepared["CostUSD"].isin(
        [float("inf"), float("-inf")]
    ).any():

        raise ValueError(
            "Reporting costs must be finite."
        )

    if (prepared["CostUSD"] < 0).any():

        raise ValueError(
            "Negative costs are not supported "
            "by the current reporting model."
        )

    category_columns = [
        "Service",
        "Region",
        "Department",
        "Project",
        "ResourceId",
        "Source",
    ]

    for column in category_columns:

        prepared[column] = (
            prepared[column]
            .fillna("Unallocated")
            .astype(str)
            .str.strip()
            .replace("", "Unallocated")
        )

    prepared = (
        prepared
        .sort_values("Date")
        .reset_index(drop=True)
    )

    return prepared


# ---------------------------------------------------------
# Filter Reporting Data
# ---------------------------------------------------------

def filter_reporting_data(
    data,
    start_date=None,
    end_date=None,
    services=None,
    regions=None,
    departments=None,
    projects=None,
):

    filtered = prepare_reporting_data(data)

    start = (
        pd.Timestamp(start_date).normalize()
        if start_date is not None
        else None
    )

    end = (
        pd.Timestamp(end_date).normalize()
        if end_date is not None
        else None
    )

    if (
        start is not None
        and end is not None
        and start > end
    ):

        raise ValueError(
            "Start date cannot be after end date."
        )

    if start is not None:

        filtered = filtered[
            filtered["Date"] >= start
        ]

    if end is not None:

        filtered = filtered[
            filtered["Date"] <= end
        ]

    category_filters = {
        "Service": services,
        "Region": regions,
        "Department": departments,
        "Project": projects,
    }

    for column, values in category_filters.items():

        if values is not None:

            if isinstance(values, str):

                values = [values]

            filtered = filtered[
                filtered[column].isin(values)
            ]

    return filtered.reset_index(drop=True)


# ---------------------------------------------------------
# Cost Summary
# ---------------------------------------------------------

def calculate_cost_summary(data):

    prepared = prepare_reporting_data(data)

    if prepared.empty:

        return {
            "total_cost": 0.0,
            "average_daily_cost": 0.0,
            "projected_monthly_cost": 0.0,
            "annualized_cost": 0.0,
            "peak_daily_cost": 0.0,
            "peak_cost_date": None,
            "start_date": None,
            "end_date": None,
            "reporting_days": 0,
            "record_count": 0,
            "service_count": 0,
            "region_count": 0,
            "department_count": 0,
            "resource_count": 0,
            "data_sources": [],
        }

    start_date = prepared["Date"].min()

    end_date = prepared["Date"].max()

    reporting_days = (
        end_date - start_date
    ).days + 1

    total_cost = float(
        prepared["CostUSD"].sum()
    )

    average_daily_cost = (
        total_cost / reporting_days
    )

    daily_costs = (
        prepared
        .groupby("Date")["CostUSD"]
        .sum()
    )

    resources = prepared.loc[
        prepared["ResourceId"] != "Unallocated",
        "ResourceId",
    ]

    departments = prepared.loc[
        prepared["Department"] != "Unallocated",
        "Department",
    ]

    regions = prepared.loc[
        ~prepared["Region"].isin([
            "Unallocated",
            "Not provided",
        ]),
        "Region",
    ]

    return {
        "total_cost": total_cost,

        "average_daily_cost": average_daily_cost,

        "projected_monthly_cost": (
            average_daily_cost * 30
        ),

        "annualized_cost": (
            average_daily_cost * 365
        ),

        "peak_daily_cost": float(
            daily_costs.max()
        ),

        "peak_cost_date": daily_costs.idxmax(),

        "start_date": start_date,

        "end_date": end_date,

        "reporting_days": reporting_days,

        "record_count": len(prepared),

        "service_count": int(
            prepared["Service"].nunique()
        ),

        "region_count": int(
            regions.nunique()
        ),

        "department_count": int(
            departments.nunique()
        ),

        "resource_count": int(
            resources.nunique()
        ),

        "data_sources": sorted(
            prepared["Source"].unique().tolist()
        ),
    }


# ---------------------------------------------------------
# Daily Cost Trends
# ---------------------------------------------------------

def calculate_daily_costs(data):

    prepared = prepare_reporting_data(data)

    if prepared.empty:

        return pd.DataFrame(
            columns=[
                "Date",
                "Cost (USD)",
                "Cumulative Cost (USD)",
                "7-Day Moving Average (USD)",
            ]
        )

    daily = (
        prepared
        .groupby("Date")["CostUSD"]
        .sum()
        .reset_index()
        .rename(
            columns={
                "CostUSD": "Cost (USD)"
            }
        )
        .sort_values("Date")
    )

    daily["Cumulative Cost (USD)"] = (
        daily["Cost (USD)"].cumsum()
    )

    daily["7-Day Moving Average (USD)"] = (
        daily
        .set_index("Date")["Cost (USD)"]
        .rolling("7D", min_periods=1)
        .mean()
        .to_numpy()
    )

    return daily.reset_index(drop=True)


# ---------------------------------------------------------
# Monthly Cost Trends
# ---------------------------------------------------------

def calculate_monthly_costs(data):

    prepared = prepare_reporting_data(data)

    if prepared.empty:

        return pd.DataFrame(
            columns=[
                "Month",
                "Cost (USD)",
                "Observed Days",
                "Calendar Days",
                "Complete Month",
                "Average Daily Cost (USD)",
                "Month-over-Month Change (%)",
            ]
        )

    prepared["Month"] = (
        prepared["Date"]
        .dt.to_period("M")
        .astype(str)
    )

    monthly = (
        prepared
        .groupby("Month")
        .agg(
            **{
                "Cost (USD)": (
                    "CostUSD",
                    "sum",
                ),
                "Observed Days": (
                    "Date",
                    "nunique",
                ),
            }
        )
        .reset_index()
        .sort_values("Month")
    )

    monthly["Calendar Days"] = (
        pd.to_datetime(monthly["Month"])
        .dt.days_in_month
    )

    monthly["Complete Month"] = (
        monthly["Observed Days"]
        == monthly["Calendar Days"]
    )

    monthly["Average Daily Cost (USD)"] = (
        monthly["Cost (USD)"]
        / monthly["Observed Days"]
    )

    previous_cost = monthly[
        "Cost (USD)"
    ].shift(1)

    previous_complete = monthly[
        "Complete Month"
    ].shift(1, fill_value=False)

    comparable_months = (
        monthly["Complete Month"]
        & previous_complete
        & (previous_cost > 0)
    )

    monthly["Month-over-Month Change (%)"] = (
        (
            monthly["Cost (USD)"]
            - previous_cost
        )
        / previous_cost.where(previous_cost > 0)
        * 100
    ).where(comparable_months)

    return monthly.reset_index(drop=True)


# ---------------------------------------------------------
# Cost Breakdown
# ---------------------------------------------------------

def calculate_cost_breakdown(
    data,
    group_by="Service",
):

    supported_groups = [
        "Service",
        "Region",
        "Department",
        "Project",
        "ResourceId",
        "Source",
    ]

    if group_by not in supported_groups:

        raise ValueError(
            f"Unsupported grouping: {group_by}"
        )

    prepared = prepare_reporting_data(data)

    breakdown = (
        prepared
        .groupby(group_by)["CostUSD"]
        .sum()
        .reset_index()
        .rename(
            columns={
                "CostUSD": "Cost (USD)"
            }
        )
        .sort_values(
            "Cost (USD)",
            ascending=False,
        )
        .reset_index(drop=True)
    )

    total_cost = breakdown[
        "Cost (USD)"
    ].sum()

    if total_cost > 0:

        breakdown["Cost Share (%)"] = (
            breakdown["Cost (USD)"]
            / total_cost
            * 100
        )

    else:

        breakdown["Cost Share (%)"] = 0.0

    return breakdown


# ---------------------------------------------------------
# Historical Period Comparison
# ---------------------------------------------------------

def compare_reporting_periods(
    data,
    period_days=30,
    end_date=None,
):

    if (
        isinstance(period_days, bool)
        or not isinstance(period_days, int)
        or period_days <= 0
    ):

        raise ValueError(
            "Period days must be a positive integer."
        )

    prepared = prepare_reporting_data(data)

    if prepared.empty:

        raise ValueError(
            "Cannot compare empty reporting data."
        )

    current_end = (
        pd.Timestamp(end_date).normalize()
        if end_date is not None
        else prepared["Date"].max()
    )

    current_start = (
        current_end
        - pd.Timedelta(days=period_days - 1)
    )

    previous_end = (
        current_start
        - pd.Timedelta(days=1)
    )

    previous_start = (
        previous_end
        - pd.Timedelta(days=period_days - 1)
    )

    current_data = filter_reporting_data(
        prepared,
        start_date=current_start,
        end_date=current_end,
    )

    previous_data = filter_reporting_data(
        prepared,
        start_date=previous_start,
        end_date=previous_end,
    )

    current_cost = float(
        current_data["CostUSD"].sum()
    )

    previous_cost = float(
        previous_data["CostUSD"].sum()
    )

    current_observed_days = int(
        current_data["Date"].nunique()
    )

    previous_observed_days = int(
        previous_data["Date"].nunique()
    )

    comparison_complete = (
        current_observed_days == period_days
        and previous_observed_days == period_days
    )

    cost_change = (
        current_cost - previous_cost
    )

    percentage_change = (
        cost_change / previous_cost * 100
        if previous_cost > 0
        and comparison_complete
        else None
    )

    return {
        "period_days": period_days,

        "current_start": current_start,

        "current_end": current_end,

        "previous_start": previous_start,

        "previous_end": previous_end,

        "current_cost": current_cost,

        "previous_cost": previous_cost,

        "cost_change": cost_change,

        "percentage_change": percentage_change,

        "current_observed_days": (
            current_observed_days
        ),

        "previous_observed_days": (
            previous_observed_days
        ),

        "comparison_complete": (
            comparison_complete
        ),
    }


# ---------------------------------------------------------
# Generate Historical Cost Report
# ---------------------------------------------------------

def generate_historical_report(
    data,
    start_date=None,
    end_date=None,
    services=None,
    regions=None,
    departments=None,
    projects=None,
):

    filtered = filter_reporting_data(
        data=data,
        start_date=start_date,
        end_date=end_date,
        services=services,
        regions=regions,
        departments=departments,
        projects=projects,
    )

    return {
        "summary": calculate_cost_summary(
            filtered
        ),

        "daily_costs": calculate_daily_costs(
            filtered
        ),

        "monthly_costs": calculate_monthly_costs(
            filtered
        ),

        "service_breakdown": (
            calculate_cost_breakdown(
                filtered,
                group_by="Service",
            )
        ),

        "region_breakdown": (
            calculate_cost_breakdown(
                filtered,
                group_by="Region",
            )
        ),

        "department_breakdown": (
            calculate_cost_breakdown(
                filtered,
                group_by="Department",
            )
        ),

        "project_breakdown": (
            calculate_cost_breakdown(
                filtered,
                group_by="Project",
            )
        ),

        "resource_breakdown": (
            calculate_cost_breakdown(
                filtered,
                group_by="ResourceId",
            )
        ),

        "source_breakdown": (
            calculate_cost_breakdown(
                filtered,
                group_by="Source",
            )
        ),

        "billing_records": filtered,
    }


# ---------------------------------------------------------
# Infrastructure Configuration Reporting
# ---------------------------------------------------------

def generate_infrastructure_report(db_path=None):

    initialize_database(db_path=db_path)

    configurations = list_configurations(
        db_path=db_path
    )

    configuration_rows = []

    component_frames = []

    configuration_details = []

    warnings = []

    # -----------------------------------------------------
    # Estimate each saved configuration
    # -----------------------------------------------------

    for configuration in configurations:

        configuration_id = configuration["id"]

        details = get_configuration(
            configuration_id,
            db_path=db_path,
        )

        if details is None:

            warnings.append(
                f"Configuration {configuration_id} "
                "could not be retrieved."
            )

            continue

        estimate = estimate_configuration(
            details
        )

        breakdown = estimate["breakdown"].copy()

        estimate_warnings = estimate["warnings"]

        is_complete = estimate["is_complete"]

        resource_count = estimate["resource_count"]

        if resource_count == 0:

            is_complete = False

            warnings.append(
                f"{details['name']}: "
                "Configuration contains no resources."
            )

        configuration_rows.append({
            "Configuration ID": configuration_id,

            "Configuration": details["name"],

            "Resource Entries": resource_count,

            "Resource Units": estimate[
                "total_resource_units"
            ],

            "Hourly Cost (USD)": estimate[
                "hourly_cost"
            ],

            "Daily Cost (USD)": estimate[
                "daily_cost"
            ],

            "Monthly Cost (USD)": estimate[
                "monthly_cost"
            ],

            "Annual Cost (USD)": estimate[
                "annual_cost"
            ],

            "Estimate Complete": is_complete,

            "Warning Count": (
                len(estimate_warnings)
                + int(resource_count == 0)
            ),
        })

        # -------------------------------------------------
        # Preserve individual cost components
        # -------------------------------------------------

        if not breakdown.empty:

            breakdown.insert(
                0,
                "Configuration ID",
                configuration_id,
            )

            breakdown.insert(
                1,
                "Configuration",
                details["name"],
            )

            component_frames.append(
                breakdown
            )

        # -------------------------------------------------
        # Preserve configuration-specific warnings
        # -------------------------------------------------

        for warning in estimate_warnings:

            warnings.append(
                f"{details['name']}: {warning}"
            )

        configuration_details.append({
            "configuration_id": configuration_id,

            "configuration_name": details["name"],

            "configuration": details,

            "estimate": estimate,

            "is_complete": is_complete,
        })

    # -----------------------------------------------------
    # Build configuration summary
    # -----------------------------------------------------

    configuration_summary = pd.DataFrame(
        configuration_rows,
        columns=[
            "Configuration ID",
            "Configuration",
            "Resource Entries",
            "Resource Units",
            "Hourly Cost (USD)",
            "Daily Cost (USD)",
            "Monthly Cost (USD)",
            "Annual Cost (USD)",
            "Estimate Complete",
            "Warning Count",
        ],
    )

    if not configuration_summary.empty:

        configuration_summary = (
            configuration_summary
            .sort_values(
                "Monthly Cost (USD)",
                ascending=False,
            )
            .reset_index(drop=True)
        )

    # -----------------------------------------------------
    # Consolidate cost components
    # -----------------------------------------------------

    if component_frames:

        cost_components = pd.concat(
            component_frames,
            ignore_index=True,
        )

    else:

        cost_components = pd.DataFrame(
            columns=[
                "Configuration ID",
                "Configuration",
                "Service",
                "Resource Type",
                "Region",
                "Quantity",
                "Cost Component",
                "Usage",
                "Unit",
                "Unit Price (USD)",
                "Monthly Cost (USD)",
                "Pricing Source",
                "Notes",
                "Resource ID",
            ]
        )

    # -----------------------------------------------------
    # Count complete and incomplete estimates
    # -----------------------------------------------------

    configuration_count = len(
        configuration_summary
    )

    complete_count = int(
        configuration_summary[
            "Estimate Complete"
        ].sum()
    )

    incomplete_count = (
        configuration_count
        - complete_count
    )

    # -----------------------------------------------------
    # Return infrastructure report
    # -----------------------------------------------------

    return {
        "configuration_count": configuration_count,

        "complete_configuration_count": (
            complete_count
        ),

        "incomplete_configuration_count": (
            incomplete_count
        ),

        "configuration_summary": (
            configuration_summary
        ),

        "cost_components": cost_components,

        "configuration_details": (
            configuration_details
        ),

        "warnings": warnings,

        "currency": "USD",

        "data_source": (
            "Saved hypothetical infrastructure "
            "configurations"
        ),
    }


# ---------------------------------------------------------
# Individual Configuration Cost Breakdown
# ---------------------------------------------------------

def generate_configuration_breakdown(
    infrastructure_report,
    configuration_id,
    group_by="Service",
):

    supported_groups = [
        "Service",
        "Region",
        "Resource Type",
        "Cost Component",
        "Pricing Source",
    ]

    if group_by not in supported_groups:

        raise ValueError(
            f"Unsupported grouping: {group_by}"
        )

    configuration_summary = (
        infrastructure_report[
            "configuration_summary"
        ]
    )

    if configuration_id not in (
        configuration_summary[
            "Configuration ID"
        ].values
    ):

        raise ValueError(
            f"Configuration {configuration_id} "
            "was not found in the report."
        )

    components = infrastructure_report[
        "cost_components"
    ]

    filtered = components[
        components["Configuration ID"]
        == configuration_id
    ].copy()

    if filtered.empty:

        return pd.DataFrame(
            columns=[
                group_by,
                "Monthly Cost (USD)",
                "Annual Cost (USD)",
                "Cost Share (%)",
            ]
        )

    breakdown = (
        filtered
        .groupby(group_by)[
            "Monthly Cost (USD)"
        ]
        .sum()
        .reset_index()
        .sort_values(
            "Monthly Cost (USD)",
            ascending=False,
        )
        .reset_index(drop=True)
    )

    breakdown["Annual Cost (USD)"] = (
        breakdown["Monthly Cost (USD)"] * 12
    )

    total_cost = breakdown[
        "Monthly Cost (USD)"
    ].sum()

    if total_cost > 0:

        breakdown["Cost Share (%)"] = (
            breakdown["Monthly Cost (USD)"]
            / total_cost
            * 100
        )

    else:

        breakdown["Cost Share (%)"] = 0.0

    return breakdown


# ---------------------------------------------------------
# Optimization Reporting
# ---------------------------------------------------------

def generate_optimization_report(
    maximum_implementation_risk="Medium",
    monthly_budget=None,
    dataset=None,
):

    supported_risks = [
        "Low",
        "Medium",
        "High",
    ]

    if maximum_implementation_risk not in supported_risks:

        raise ValueError(
            "Maximum implementation risk must be "
            "Low, Medium or High."
        )

    if monthly_budget is not None:

        if (
            isinstance(monthly_budget, bool)
            or not isinstance(monthly_budget, (int, float))
            or not math.isfinite(monthly_budget)
            or monthly_budget <= 0
        ):

            raise ValueError(
                "Monthly budget must be a positive "
                "finite number."
            )

    # -----------------------------------------------------
    # Run existing optimization engine
    # -----------------------------------------------------

    analysis = run_optimization_analysis(
        maximum_implementation_risk=(
            maximum_implementation_risk
        ),
        dataset=dataset,
    )

    budget = (
        float(monthly_budget)
        if monthly_budget is not None
        else analysis["monthly_budget"]
    )

    baseline_cost = analysis[
        "baseline_monthly_cost"
    ]

    optimized_cost = analysis[
        "optimized_monthly_cost"
    ]

    monthly_savings = analysis[
        "monthly_savings"
    ]

    annual_savings = analysis[
        "annual_savings"
    ]

    # -----------------------------------------------------
    # Executive financial summary
    # -----------------------------------------------------

    summary = {
        "organization": analysis["organization"],

        "currency": analysis["currency"],

        "monthly_budget": budget,

        "baseline_monthly_cost": baseline_cost,

        "optimized_monthly_cost": optimized_cost,

        "baseline_annual_cost": (
            baseline_cost * 12
        ),

        "optimized_annual_cost": (
            optimized_cost * 12
        ),

        "monthly_savings": monthly_savings,

        "annual_savings": annual_savings,

        "first_year_net_savings": analysis[
            "first_year_net_savings"
        ],

        "transition_costs": analysis[
            "transition_costs"
        ],

        "savings_percentage": analysis[
            "savings_percentage"
        ],

        "target_percentage": analysis[
            "target_percentage"
        ],

        "target_monthly_savings": analysis[
            "target_monthly_savings"
        ],

        "target_achieved": analysis[
            "target_achieved"
        ],

        "remaining_target_savings": analysis[
            "remaining_target_savings"
        ],

        "current_budget_variance": (
            budget - baseline_cost
        ),

        "optimized_budget_variance": (
            budget - optimized_cost
        ),

        "current_budget_utilization": (
            baseline_cost / budget * 100
        ),

        "optimized_budget_utilization": (
            optimized_cost / budget * 100
        ),

        "currently_over_budget": (
            baseline_cost > budget
        ),

        "optimized_within_budget": (
            optimized_cost <= budget
        ),

        "maximum_implementation_risk": (
            maximum_implementation_risk
        ),

        "resource_count": analysis[
            "resource_count"
        ],

        "analyzed_baseline_cost": analysis[
            "analyzed_baseline_cost"
        ],

        "unanalyzed_baseline_cost": analysis[
            "unanalyzed_baseline_cost"
        ],

        "total_recommendations": analysis[
            "total_recommendations"
        ],

        "selected_count": analysis[
            "selected_count"
        ],

        "alternative_count": analysis[
            "alternative_count"
        ],

        "ineligible_count": analysis[
            "ineligible_count"
        ],

        "risk_excluded_count": analysis[
            "risk_excluded_count"
        ],
    }

    # -----------------------------------------------------
    # Selected optimization recommendations
    # -----------------------------------------------------

    selected = analysis[
        "selected_recommendations"
    ].copy()

    if not selected.empty:

        selected = (
            selected
            .sort_values(
                "Monthly Savings (USD)",
                ascending=False,
            )
            .reset_index(drop=True)
        )

    # -----------------------------------------------------
    # Recommendation status breakdown
    # -----------------------------------------------------

    recommendation_status = pd.DataFrame([
        {
            "Status": "Selected",
            "Count": analysis["selected_count"],
        },
        {
            "Status": "Alternative Excluded",
            "Count": analysis["alternative_count"],
        },
        {
            "Status": "Ineligible",
            "Count": analysis["ineligible_count"],
        },
        {
            "Status": "Risk Excluded",
            "Count": analysis["risk_excluded_count"],
        },
    ])

    # -----------------------------------------------------
    # Savings by optimization category
    # -----------------------------------------------------

    if selected.empty:

        category_savings = pd.DataFrame(
            columns=[
                "Category",
                "Recommendations",
                "Monthly Savings (USD)",
                "Annual Savings (USD)",
                "Savings Share (%)",
            ]
        )

    else:

        category_savings = (
            selected
            .groupby("Category")
            .agg(
                **{
                    "Recommendations": (
                        "Recommendation ID",
                        "count",
                    ),
                    "Monthly Savings (USD)": (
                        "Monthly Savings (USD)",
                        "sum",
                    ),
                    "Annual Savings (USD)": (
                        "Annual Savings (USD)",
                        "sum",
                    ),
                }
            )
            .reset_index()
            .sort_values(
                "Monthly Savings (USD)",
                ascending=False,
            )
            .reset_index(drop=True)
        )

        category_savings["Savings Share (%)"] = (
            category_savings["Monthly Savings (USD)"]
            / monthly_savings
            * 100
            if monthly_savings > 0
            else 0.0
        )

    # -----------------------------------------------------
    # Budget and optimization comparison
    # -----------------------------------------------------

    budget_comparison = pd.DataFrame([
        {
            "Scenario": "Current Infrastructure",
            "Monthly Cost (USD)": baseline_cost,
            "Monthly Budget (USD)": budget,
            "Budget Variance (USD)": (
                budget - baseline_cost
            ),
            "Within Budget": (
                baseline_cost <= budget
            ),
        },
        {
            "Scenario": "Optimized Infrastructure",
            "Monthly Cost (USD)": optimized_cost,
            "Monthly Budget (USD)": budget,
            "Budget Variance (USD)": (
                budget - optimized_cost
            ),
            "Within Budget": (
                optimized_cost <= budget
            ),
        },
    ])

    # -----------------------------------------------------
    # Return optimization report
    # -----------------------------------------------------

    return {
        "summary": summary,

        "recommendations": analysis[
            "recommendations"
        ].copy(),

        "selected_recommendations": selected,

        "recommendation_status": (
            recommendation_status
        ),

        "category_savings": category_savings,

        "budget_comparison": budget_comparison,

        "service_summary": analysis[
            "service_summary"
        ].copy(),

        "department_summary": analysis[
            "department_summary"
        ].copy(),

        "resource_inventory": analysis[
            "resource_inventory"
        ].copy(),

        "data_source": analysis[
            "data_source"
        ],

        "analysis": analysis,
    }


# ---------------------------------------------------------
# Consolidated Management Report
# ---------------------------------------------------------

def generate_management_report(
    data_source="Simulated Billing Data",
    days=60,
    start_date=None,
    end_date=None,
    services=None,
    regions=None,
    departments=None,
    projects=None,
    comparison_days=30,
    maximum_implementation_risk="Medium",
    monthly_budget=None,
    db_path=None,
    billing_data=None,
    optimization_dataset=None,
):

    # -----------------------------------------------------
    # Historical billing report
    # -----------------------------------------------------

    if billing_data is None:

        data = load_reporting_data(
            data_source=data_source,
            days=days,
        )

    else:

        data = prepare_reporting_data(
            billing_data
        )

    historical_report = generate_historical_report(
        data=data,
        start_date=start_date,
        end_date=end_date,
        services=services,
        regions=regions,
        departments=departments,
        projects=projects,
    )

    # -----------------------------------------------------
    # Historical period comparison
    # -----------------------------------------------------

    comparison_data = filter_reporting_data(
        data=data,
        services=services,
        regions=regions,
        departments=departments,
        projects=projects,
    )

    comparison_end = (
        end_date
        if end_date is not None
        else historical_report["summary"]["end_date"]
    )

    if (
        comparison_data.empty
        or historical_report["billing_records"].empty
    ):

        period_comparison = None

    else:

        period_comparison = compare_reporting_periods(
            data=comparison_data,
            period_days=comparison_days,
            end_date=comparison_end,
        )

    historical_report["period_comparison"] = (
        period_comparison
    )

    # -----------------------------------------------------
    # Infrastructure configuration report
    # -----------------------------------------------------

    infrastructure_report = (
        generate_infrastructure_report(
            db_path=db_path
        )
    )

    # -----------------------------------------------------
    # Optimization report
    # -----------------------------------------------------

    optimization_report = (
        generate_optimization_report(
            maximum_implementation_risk=(
                maximum_implementation_risk
            ),
            monthly_budget=monthly_budget,
            dataset=optimization_dataset,
        )
    )

    # -----------------------------------------------------
    # Report metadata and data provenance
    # -----------------------------------------------------

    metadata = {
        "report_title": (
            "Cloud FinOps Management Report"
        ),

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "currency": "USD",

        "historical_data_sources": (
            historical_report["summary"][
                "data_sources"
            ]
        ),

        "infrastructure_data_source": (
            infrastructure_report["data_source"]
        ),

        "optimization_data_source": (
            optimization_report["data_source"]
        ),

        "maximum_implementation_risk": (
            maximum_implementation_risk
        ),

        "comparison_days": comparison_days,

        "historical_filters": {
            "start_date": (
                str(start_date)
                if start_date is not None
                else None
            ),
            "end_date": (
                str(end_date)
                if end_date is not None
                else None
            ),
            "services": services,
            "regions": regions,
            "departments": departments,
            "projects": projects,
        },

        "limitations": [
            (
                "Historical billing, infrastructure "
                "estimates and optimization projections "
                "represent separate financial scenarios."
            ),
            (
                "Historical costs must not be added to "
                "hypothetical infrastructure estimates "
                "or optimization portfolio costs."
            ),
            (
                "Historical projections use a simple "
                "average daily spending run rate."
            ),
            (
                "Period comparisons may include dates "
                "outside the selected reporting window."
            ),
            (
                "Infrastructure estimates may use "
                "illustrative pricing assumptions and "
                "exclude certain AWS charges."
            ),
            (
                "Optimization recommendations use "
                "synthetic evidence and modeled savings."
            ),
            (
                "Projected savings require workload "
                "validation before production adoption."
            ),
            (
                "Annual recurring savings assume that "
                "the modeled monthly savings persist."
            ),
        ],
    }

    # -----------------------------------------------------
    # Consolidated report
    # -----------------------------------------------------

    return {
        "metadata": metadata,

        "historical": historical_report,

        "infrastructure": infrastructure_report,

        "optimization": optimization_report,
    }