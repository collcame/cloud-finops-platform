from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from services.tagging_service import (
    load_tagging_assumptions,
    load_tagging_resources,
    validate_tagging_inventory,
    get_tagging_inventory_dataframe,
    initialize_tagging_database,
    seed_tagging_resources,
    list_tagging_resources,
    get_tagging_resource,
    load_persistent_tagging_inventory,
    get_tagging_database_summary,
    validate_tag_input,
    set_resource_tag,
    delete_resource_tag,
    replace_resource_tags,
    classify_tag_compliance,
    evaluate_resource_tag_compliance,
    generate_tag_compliance_report,
    prepare_tagging_billing_data,
    load_tagging_billing_data,
    filter_tagging_billing_data,
    integrate_billing_resource_tags,
    calculate_tag_allocation_breakdown,
    calculate_allocation_status_breakdown,
    calculate_allocation_coverage_summary,
    calculate_cost_weighted_compliance,
    calculate_compliance_cost_breakdown,
    calculate_daily_allocation_trends,
    generate_department_showback,
    generate_department_service_breakdown,
    compare_department_attribution,
    generate_department_chargeback,
    generate_tagging_report
)


# ---------------------------------------------------------
# Test Fixtures
# ---------------------------------------------------------

@pytest.fixture(scope="module")
def assumptions():

    return load_tagging_assumptions()


@pytest.fixture
def inventory():

    return load_tagging_resources()


@pytest.fixture(scope="module")
def billing():

    return load_tagging_billing_data()


@pytest.fixture
def database(tmp_path):

    db_path = tmp_path / "test_tagging.db"

    initialize_tagging_database(db_path)

    seed_tagging_resources(db_path=db_path)

    return db_path


@pytest.fixture(scope="module")
def integrated(billing):

    return integrate_billing_resource_tags(
        billing,
        inventory=load_tagging_resources()
    )


@pytest.fixture(scope="module")
def report(billing):

    return generate_tagging_report(
        billing_data=billing,
        inventory=load_tagging_resources()
    )


DIMENSIONS = [
    "Department",
    "Project",
    "Environment",
    "Owner",
    "CostCenter"
]


# =========================================================
# SECTION 1: ASSUMPTIONS AND INVENTORY
# =========================================================

def test_assumptions_currency(assumptions):

    assert assumptions["currency"] == "USD"


def test_required_tags(assumptions):

    assert assumptions["required_tags"] == DIMENSIONS


def test_allocation_dimensions(assumptions):

    assert assumptions["allocation_dimensions"] == DIMENSIONS


def test_compliance_target(assumptions):

    assert (
        assumptions["compliance_thresholds"][
            "target_percentage"
        ] == 100
    )


def test_department_cost_center_mapping(assumptions):

    assert assumptions["department_cost_centers"] == {
        "Development": "CC-100",
        "E-commerce": "CC-200",
        "Analytics": "CC-300",
        "Customer Services": "CC-400",
        "IT Operations": "CC-500"
    }


def test_inventory_resource_count(inventory):

    assert len(inventory["resources"]) == 14


def test_inventory_unique_resource_ids(inventory):

    ids = [
        resource["resource_id"]
        for resource in inventory["resources"]
    ]

    assert len(ids) == len(set(ids))


def test_inventory_preserves_internal_spaces(inventory):

    ids = [
        resource["resource_id"]
        for resource in inventory["resources"]
    ]

    assert "IT -001" in ids
    assert "IT -002" in ids


def test_inventory_dataframe(inventory):

    data = get_tagging_inventory_dataframe(
        inventory
    )

    assert len(data) == 14

    assert data["Required Tags Present"].sum() == 55


def test_duplicate_inventory_resource_rejected(inventory):

    inventory["resources"].append(
        deepcopy(inventory["resources"][0])
    )

    with pytest.raises(ValueError):

        validate_tagging_inventory(inventory)


@pytest.mark.parametrize(
    "field",
    [
        "resource_id",
        "resource_name",
        "service",
        "region",
        "tags"
    ]
)
def test_missing_resource_field_rejected(
    inventory,
    field
):

    del inventory["resources"][0][field]

    with pytest.raises(ValueError):

        validate_tagging_inventory(inventory)


def test_non_dictionary_tags_rejected(inventory):

    inventory["resources"][0]["tags"] = []

    with pytest.raises(ValueError):

        validate_tagging_inventory(inventory)


def test_non_string_tag_value_rejected(inventory):

    inventory["resources"][0]["tags"]["Owner"] = 123

    with pytest.raises(ValueError):

        validate_tagging_inventory(inventory)


# =========================================================
# SECTION 2: DATABASE PERSISTENCE
# =========================================================

def test_database_created(database):

    assert database.exists()


def test_database_seeded_resources(database):

    resources = list_tagging_resources(
        db_path=database
    )

    assert len(resources) == 14


def test_database_summary(database):

    summary = get_tagging_database_summary(
        db_path=database
    )

    assert summary["resource_count"] == 14
    assert summary["tag_count"] == 55
    assert summary["tagged_resource_count"] == 12
    assert summary["untagged_resource_count"] == 2
    assert summary["distinct_tag_key_count"] == 5


def test_database_reseeding_is_idempotent(database):

    result = seed_tagging_resources(
        db_path=database
    )

    assert result["inserted_resources"] == 0
    assert result["skipped_resources"] == 14
    assert result["inserted_tags"] == 0


def test_get_existing_resource(database):

    resource = get_tagging_resource(
        "DEV-001",
        db_path=database
    )

    assert resource["resource_id"] == "DEV-001"

    assert resource["tags"]["Department"] == "Development"


def test_get_unknown_resource(database):

    resource = get_tagging_resource(
        "UNKNOWN-001",
        db_path=database
    )

    assert resource is None


def test_persistent_inventory(database):

    inventory = load_persistent_tagging_inventory(
        db_path=database
    )

    assert len(inventory["resources"]) == 14


# =========================================================
# SECTION 3: TAG VALIDATION
# =========================================================

@pytest.mark.parametrize(
    "key,value",
    [
        ("Department", "Development"),
        ("Department", "Analytics"),
        ("Environment", "Production"),
        ("Environment", "Testing"),
        ("CostCenter", "CC-100"),
        ("CostCenter", "CC-500"),
        ("Owner", "Development Team"),
        ("Project", "Web Application"),
        ("Application", "FinOps")
    ]
)
def test_valid_tag_inputs(key, value):

    assert validate_tag_input(
        key,
        value
    ) == (key, value)


@pytest.mark.parametrize(
    "key,value",
    [
        ("", "Value"),
        ("Owner", ""),
        ("Owner", "   "),
        ("Owner", None),
        ("Owner", 123),
        ("department", "Development"),
        ("environment", "Production"),
        ("Department", "Unknown Department"),
        ("Environment", "Prod"),
        ("CostCenter", "CC-999"),
        ("Owner", "Unallocated")
    ]
)
def test_invalid_tag_inputs(key, value):

    with pytest.raises(ValueError):

        validate_tag_input(key, value)


def test_tag_whitespace_normalization():

    assert validate_tag_input(
        " Owner ",
        " Development Team "
    ) == (
        "Owner",
        "Development Team"
    )


# =========================================================
# SECTION 4: TAG MANAGEMENT
# =========================================================

def test_create_missing_tag(database):

    result = set_resource_tag(
        "DEV-002",
        "Owner",
        "Development Team",
        db_path=database
    )

    assert result["action"] == "Created"

    resource = get_tagging_resource(
        "DEV-002",
        db_path=database
    )

    assert resource["tags"]["Owner"] == "Development Team"


def test_update_existing_tag(database):

    result = set_resource_tag(
        "DEV-001",
        "Owner",
        "New Development Team",
        db_path=database
    )

    assert result["action"] == "Updated"

    assert result["previous_value"] == "Development Team"


def test_unchanged_tag(database):

    result = set_resource_tag(
        "DEV-001",
        "Owner",
        "Development Team",
        db_path=database
    )

    assert result["action"] == "Unchanged"


def test_delete_existing_tag(database):

    result = delete_resource_tag(
        "DEV-001",
        "Owner",
        db_path=database
    )

    assert result["deleted"] is True

    resource = get_tagging_resource(
        "DEV-001",
        db_path=database
    )

    assert "Owner" not in resource["tags"]


def test_delete_missing_tag(database):

    result = delete_resource_tag(
        "DEV-002",
        "Owner",
        db_path=database
    )

    assert result["deleted"] is False


def test_create_custom_tag(database):

    set_resource_tag(
        "DEV-001",
        "Application",
        "FinOps",
        db_path=database
    )

    resource = get_tagging_resource(
        "DEV-001",
        db_path=database
    )

    assert resource["tags"]["Application"] == "FinOps"


def test_reseeding_preserves_tag_changes(database):

    set_resource_tag(
        "DEV-002",
        "Owner",
        "Development Team",
        db_path=database
    )

    seed_tagging_resources(
        db_path=database
    )

    resource = get_tagging_resource(
        "DEV-002",
        db_path=database
    )

    assert resource["tags"]["Owner"] == "Development Team"


def test_replace_resource_tags(database):

    tags = {
        "Department": "Analytics",
        "Project": "Analytics",
        "Environment": "Production",
        "Owner": "Analytics Team",
        "CostCenter": "CC-300"
    }

    replace_resource_tags(
        "ANA-003",
        tags,
        db_path=database
    )

    resource = get_tagging_resource(
        "ANA-003",
        db_path=database
    )

    assert resource["tags"] == tags


def test_invalid_replacement_preserves_original(database):

    original = get_tagging_resource(
        "DEV-001",
        db_path=database
    )["tags"]

    with pytest.raises(ValueError):

        replace_resource_tags(
            "DEV-001",
            {
                "Owner": "New Team",
                "Environment": "Invalid"
            },
            db_path=database
        )

    current = get_tagging_resource(
        "DEV-001",
        db_path=database
    )["tags"]

    assert current == original


def test_delete_all_resource_tags(database):

    replace_resource_tags(
        "DEV-001",
        {},
        db_path=database
    )

    resource = get_tagging_resource(
        "DEV-001",
        db_path=database
    )

    assert resource["tags"] == {}


# =========================================================
# SECTION 5: TAGGING COMPLIANCE
# =========================================================

@pytest.mark.parametrize(
    "percentage,expected",
    [
        (100, "Fully Compliant"),
        (99, "Healthy"),
        (95, "Healthy"),
        (94.99, "Warning"),
        (80, "Warning"),
        (79.99, "Critical"),
        (50, "Critical"),
        (0, "Critical")
    ]
)
def test_compliance_classification(
    percentage,
    expected
):

    assert classify_tag_compliance(
        percentage
    ) == expected


@pytest.mark.parametrize(
    "percentage",
    [-1, 101, True, "Invalid"]
)
def test_invalid_compliance_percentage(percentage):

    with pytest.raises(ValueError):

        classify_tag_compliance(percentage)


@pytest.mark.parametrize(
    "resource_id,expected",
    [
        ("DEV-001", "Compliant"),
        ("DEV-002", "Partially Tagged"),
        ("E-C-001", "Compliant"),
        ("E-C-002", "Compliant"),
        ("E-C-003", "Compliant"),
        ("E-C-004", "Partially Tagged"),
        ("ANA-001", "Compliant"),
        ("ANA-002", "Invalid Tags"),
        ("ANA-003", "Untagged"),
        ("CUS-001", "Compliant"),
        ("CUS-002", "Invalid Tags"),
        ("CUS-003", "Partially Tagged"),
        ("IT -001", "Compliant"),
        ("IT -002", "Untagged")
    ]
)
def test_resource_compliance_status(
    inventory,
    resource_id,
    expected
):

    resource = next(
        resource
        for resource in inventory["resources"]
        if resource["resource_id"] == resource_id
    )

    result = evaluate_resource_tag_compliance(
        resource
    )

    assert result["status"] == expected


def test_cost_center_mismatch(inventory):

    resource = next(
        resource
        for resource in inventory["resources"]
        if resource["resource_id"] == "ANA-002"
    )

    result = evaluate_resource_tag_compliance(
        resource
    )

    assert result["cost_center_mismatch"] is True
    assert result["expected_cost_center"] == "CC-300"

    assert "CostCenter" in result["invalid_tags"]


def test_missing_owner_detected(inventory):

    resource = next(
        resource
        for resource in inventory["resources"]
        if resource["resource_id"] == "DEV-002"
    )

    result = evaluate_resource_tag_compliance(
        resource
    )

    assert "Owner" in result["missing_tags"]


def test_compliance_report_counts(inventory):

    result = generate_tag_compliance_report(
        inventory=inventory
    )

    assert result["resource_count"] == 14
    assert result["compliant_resource_count"] == 7
    assert result["noncompliant_resource_count"] == 7
    assert result["partially_tagged_resource_count"] == 3
    assert result["invalid_resource_count"] == 2
    assert result["untagged_resource_count"] == 2


def test_compliance_report_assignments(inventory):

    result = generate_tag_compliance_report(
        inventory=inventory
    )

    assert result["required_tag_assignments"] == 70
    assert result["present_tag_assignments"] == 55
    assert result["missing_tag_assignments"] == 15
    assert result["valid_tag_assignments"] == 53
    assert result["invalid_tag_assignments"] == 2


def test_compliance_report_percentages(inventory):

    result = generate_tag_compliance_report(
        inventory=inventory
    )

    assert result["compliance_percentage"] == 50

    assert round(
        result["tag_coverage_percentage"],
        2
    ) == 78.57

    assert round(
        result["valid_tag_coverage_percentage"],
        2
    ) == 75.71


def test_remediation_issue_count(inventory):

    result = generate_tag_compliance_report(
        inventory=inventory
    )

    assert result["remediation_issue_count"] == 17

    assert len(
        result["remediation_summary"]
    ) == 17


def test_compliance_improves_after_tag_creation(database):

    set_resource_tag(
        "DEV-002",
        "Owner",
        "Development Team",
        db_path=database
    )

    result = generate_tag_compliance_report(
        db_path=database
    )

    assert result["compliant_resource_count"] == 8

    assert round(
        result["compliance_percentage"],
        2
    ) == 57.14

    assert result["remediation_issue_count"] == 16


def test_empty_inventory_compliance(inventory):

    inventory["resources"] = []

    result = generate_tag_compliance_report(
        inventory=inventory
    )

    assert result["resource_count"] == 0
    assert result["compliance_percentage"] == 0
    assert result["compliance_classification"] == "No Data"


# =========================================================
# SECTION 6: BILLING DATA
# =========================================================

def test_billing_record_count(billing):

    assert len(billing) == 2520


def test_billing_total_cost(billing):

    assert np.isclose(
        billing["CostUSD"].sum(),
        47081.2012
    )


def test_billing_resource_count(billing):

    assert billing["ResourceId"].nunique() == 14


def test_billing_observation_days(billing):

    assert billing["Date"].nunique() == 180


@pytest.mark.parametrize(
    "column",
    [
        "Date",
        "Service",
        "Region",
        "Department",
        "Project",
        "ResourceId",
        "CostUSD",
        "Source"
    ]
)
def test_missing_billing_column_rejected(
    billing,
    column
):

    invalid = billing.drop(
        columns=[column]
    )

    with pytest.raises(ValueError):

        prepare_tagging_billing_data(invalid)


@pytest.mark.parametrize(
    "cost",
    [-100, np.nan, np.inf, -np.inf, "Invalid"]
)
def test_invalid_billing_cost_rejected(
    billing,
    cost
):

    invalid = billing.iloc[[0]].copy()

    invalid["CostUSD"] = cost

    with pytest.raises(ValueError):

        prepare_tagging_billing_data(invalid)


def test_invalid_billing_date_rejected(billing):

    invalid = billing.iloc[[0]].copy()

    invalid["Date"] = "Invalid Date"

    with pytest.raises(ValueError):

        prepare_tagging_billing_data(invalid)


def test_filter_last_30_days(billing):

    end_date = billing["Date"].max()

    start_date = end_date - pd.Timedelta(days=29)

    result = filter_tagging_billing_data(
        billing,
        start_date=start_date,
        end_date=end_date
    )

    assert len(result) == 420

    assert round(
        result["CostUSD"].sum(),
        2
    ) == 8578.53


def test_filter_service(billing):

    result = filter_tagging_billing_data(
        billing,
        services=["AmazonEC2"]
    )

    assert len(result) == 540

    assert result["Service"].unique().tolist() == [
        "AmazonEC2"
    ]


def test_filter_region(billing):

    result = filter_tagging_billing_data(
        billing,
        regions=["us-west-2"]
    )

    assert len(result) == 900


def test_filter_resource_with_internal_space(billing):

    result = filter_tagging_billing_data(
        billing,
        resource_ids=["IT -001"]
    )

    assert len(result) == 180


def test_empty_service_selection(billing):

    result = filter_tagging_billing_data(
        billing,
        services=[]
    )

    assert result.empty


def test_reversed_date_range_rejected(billing):

    with pytest.raises(ValueError):

        filter_tagging_billing_data(
            billing,
            start_date="2026-11-01",
            end_date="2026-10-01"
        )


# =========================================================
# SECTION 7: BILLING AND TAG INTEGRATION
# =========================================================

def test_integration_preserves_record_count(
    billing,
    integrated
):

    assert len(integrated) == len(billing)


def test_integration_preserves_cost(
    billing,
    integrated
):

    assert np.isclose(
        integrated["CostUSD"].sum(),
        billing["CostUSD"].sum()
    )


def test_all_resources_matched(integrated):

    assert integrated["Inventory Matched"].all()


def test_no_metadata_mismatches(integrated):

    assert not integrated[
        "Inventory Metadata Mismatch"
    ].any()


def test_no_original_attribution_mismatches(integrated):

    assert not integrated[
        "Department Billing Mismatch"
    ].any()

    assert not integrated[
        "Project Billing Mismatch"
    ].any()


def test_fully_allocated_resource_count(integrated):

    result = integrated.loc[
        integrated["Fully Allocated"]
    ]

    assert result["ResourceId"].nunique() == 7


def test_invalid_cost_center_unallocated(integrated):

    result = integrated.loc[
        integrated["ResourceId"] == "ANA-002"
    ]

    assert (
        result["Allocated CostCenter"]
        == "Unallocated"
    ).all()

    assert (
        result["CostCenter Allocation Status"]
        == "Invalid Tag"
    ).all()


def test_missing_owner_unallocated(integrated):

    result = integrated.loc[
        integrated["ResourceId"] == "DEV-002"
    ]

    assert (
        result["Allocated Owner"]
        == "Unallocated"
    ).all()

    assert (
        result["Owner Allocation Status"]
        == "Missing Tag"
    ).all()


def test_unknown_resource_preserves_cost(
    billing,
    inventory
):

    unknown = billing.iloc[[0]].copy()

    unknown["ResourceId"] = "UNKNOWN-001"
    unknown["CostUSD"] = 100

    result = integrate_billing_resource_tags(
        unknown,
        inventory=inventory
    )

    assert result["CostUSD"].sum() == 100

    assert not result["Inventory Matched"].any()

    for dimension in DIMENSIONS:

        assert (
            result[f"Allocated {dimension}"]
            == "Unallocated"
        ).all()


def test_metadata_mismatch_quarantines_allocation(
    billing,
    inventory
):

    invalid = billing.iloc[[0]].copy()

    invalid["Region"] = "invalid-region"

    result = integrate_billing_resource_tags(
        invalid,
        inventory=inventory
    )

    assert result[
        "Inventory Metadata Mismatch"
    ].all()

    for dimension in DIMENSIONS:

        assert (
            result[f"Allocated {dimension}"]
            == "Unallocated"
        ).all()


def test_integration_does_not_modify_input(
    billing,
    inventory
):

    original = billing.copy(deep=True)

    integrate_billing_resource_tags(
        billing,
        inventory=inventory
    )

    pd.testing.assert_frame_equal(
        billing,
        original
    )


# =========================================================
# SECTION 8: COST ALLOCATION
# =========================================================

@pytest.mark.parametrize(
    "dimension",
    DIMENSIONS
)
def test_allocation_breakdown_reconciliation(
    integrated,
    dimension
):

    result = calculate_tag_allocation_breakdown(
        integrated,
        dimension
    )

    assert np.isclose(
        result["Cost (USD)"].sum(),
        integrated["CostUSD"].sum()
    )

    assert np.isclose(
        result["Cost Share (%)"].sum(),
        100
    )


@pytest.mark.parametrize(
    "dimension",
    DIMENSIONS
)
def test_allocation_status_reconciliation(
    integrated,
    dimension
):

    result = calculate_allocation_status_breakdown(
        integrated,
        dimension
    )

    assert len(result) == 5

    assert np.isclose(
        result["Cost (USD)"].sum(),
        integrated["CostUSD"].sum()
    )


@pytest.mark.parametrize(
    "dimension,expected",
    [
        ("Department", 87.90),
        ("Project", 77.09),
        ("Environment", 84.14),
        ("Owner", 69.90),
        ("CostCenter", 66.09)
    ]
)
def test_allocation_coverage_percentages(
    integrated,
    dimension,
    expected
):

    result = calculate_allocation_coverage_summary(
        integrated
    )

    row = result.loc[
        result["Allocation Dimension"] == dimension
    ].iloc[0]

    assert round(
        row["Cost Coverage (%)"],
        2
    ) == expected


@pytest.mark.parametrize(
    "dimension",
    DIMENSIONS
)
def test_daily_allocation_trends(
    integrated,
    dimension
):

    result = calculate_daily_allocation_trends(
        integrated,
        dimension
    )

    assert len(result) == 180

    assert np.isclose(
        result["Total Cost (USD)"].sum(),
        integrated["CostUSD"].sum()
    )

    assert np.allclose(
        result["Allocated Cost (USD)"]
        + result["Unallocated Cost (USD)"],
        result["Total Cost (USD)"]
    )


def test_invalid_allocation_dimension(integrated):

    with pytest.raises(ValueError):

        calculate_tag_allocation_breakdown(
            integrated,
            "InvalidDimension"
        )


def test_cost_weighted_compliance(integrated):

    result = calculate_cost_weighted_compliance(
        integrated
    )

    assert round(
        result["compliant_cost"],
        2
    ) == 25961.77

    assert round(
        result["noncompliant_cost"],
        2
    ) == 21119.43

    assert round(
        result["cost_weighted_compliance_percentage"],
        2
    ) == 55.14


def test_cost_weighted_tag_coverage(integrated):

    result = calculate_cost_weighted_compliance(
        integrated
    )

    assert round(
        result["cost_weighted_tag_coverage_percentage"],
        2
    ) == 77.02


def test_allocation_completeness(integrated):

    result = calculate_cost_weighted_compliance(
        integrated
    )

    total = (
        result["fully_allocated_cost"]
        + result["partially_allocated_cost"]
        + result["completely_unallocated_cost"]
    )

    assert np.isclose(
        total,
        result["total_cost"]
    )


def test_compliance_cost_breakdown(integrated):

    result = calculate_compliance_cost_breakdown(
        integrated
    )

    assert np.isclose(
        result["Cost (USD)"].sum(),
        integrated["CostUSD"].sum()
    )


def test_empty_allocation_data(integrated):

    empty = integrated.iloc[0:0].copy()

    result = calculate_cost_weighted_compliance(
        empty
    )

    assert result["total_cost"] == 0

    assert result["has_billing_data"] is False


def test_zero_cost_allocation_data(integrated):

    data = integrated.copy()

    data["CostUSD"] = 0

    result = calculate_cost_weighted_compliance(
        data
    )

    assert result["total_cost"] == 0

    assert result[
        "cost_weighted_compliance_percentage"
    ] == 0


# =========================================================
# SECTION 9: SHOWBACK AND CHARGEBACK
# =========================================================

def test_department_showback(integrated):

    result = generate_department_showback(
        integrated
    )

    assert len(result) == 6

    assert np.isclose(
        result["Total Cost (USD)"].sum(),
        integrated["CostUSD"].sum()
    )


def test_showback_unallocated_cost(integrated):

    result = generate_department_showback(
        integrated
    )

    row = result.loc[
        result["Department"] == "Unallocated"
    ].iloc[0]

    assert round(
        row["Total Cost (USD)"],
        2
    ) == 5698.64


def test_department_service_breakdown(integrated):

    result = generate_department_service_breakdown(
        integrated
    )

    assert np.isclose(
        result["Cost (USD)"].sum(),
        integrated["CostUSD"].sum()
    )

    for _, group in result.groupby("Department"):

        assert np.isclose(
            group["Department Cost Share (%)"].sum(),
            100
        )


def test_attribution_comparison(integrated):

    result = compare_department_attribution(
        integrated
    )

    assert np.isclose(
        result["Attribution Difference (USD)"].sum(),
        0
    )


def test_direct_chargeback(integrated):

    result = generate_department_chargeback(
        integrated,
        allocation_method="Direct"
    )

    assert result["department_count"] == 5

    assert round(
        result["total_chargeback"],
        2
    ) == 41382.56

    assert round(
        result["remaining_unallocated_cost"],
        2
    ) == 5698.64

    assert result["fully_reconciled"] is True


def test_proportional_chargeback(integrated):

    result = generate_department_chargeback(
        integrated,
        allocation_method="Proportional"
    )

    assert result["remaining_unallocated_cost"] == 0

    assert round(
        result["redistributed_cost"],
        2
    ) == 5698.64

    assert np.isclose(
        result["chargeback_coverage_percentage"],
        100
    )


@pytest.mark.parametrize(
    "method",
    ["Direct", "Proportional"]
)
def test_chargeback_financial_reconciliation(
    integrated,
    method
):

    result = generate_department_chargeback(
        integrated,
        allocation_method=method
    )

    assert np.isclose(
        result["total_chargeback"]
        + result["remaining_unallocated_cost"],
        integrated["CostUSD"].sum()
    )


def test_proportional_redistribution_weights(integrated):

    result = generate_department_chargeback(
        integrated,
        allocation_method="Proportional"
    )

    details = result["chargeback_details"]

    expected = (
        details["Allocation Weight (%)"]
        / 100
        * result["original_unallocated_cost"]
    )

    assert np.allclose(
        details["Redistributed Cost (USD)"],
        expected
    )


def test_no_departments_for_redistribution(integrated):

    data = integrated.loc[
        integrated["Allocated Department"] == "Unallocated"
    ]

    result = generate_department_chargeback(
        data,
        allocation_method="Proportional"
    )

    assert result["department_count"] == 0
    assert result["redistributed_cost"] == 0
    assert result["total_chargeback"] == 0

    assert np.isclose(
        result["remaining_unallocated_cost"],
        data["CostUSD"].sum()
    )


def test_invalid_chargeback_method(integrated):

    with pytest.raises(ValueError):

        generate_department_chargeback(
            integrated,
            allocation_method="InvalidMethod"
        )


@pytest.mark.parametrize(
    "method",
    ["Direct", "Proportional"]
)
def test_empty_chargeback(integrated, method):

    result = generate_department_chargeback(
        integrated.iloc[0:0].copy(),
        allocation_method=method
    )

    assert result["total_cost"] == 0
    assert result["total_chargeback"] == 0
    assert result["fully_reconciled"] is True


def test_zero_cost_chargeback(integrated):

    data = integrated.copy()

    data["CostUSD"] = 0

    result = generate_department_chargeback(
        data,
        allocation_method="Proportional"
    )

    assert result["total_chargeback"] == 0

    assert result[
        "chargeback_coverage_percentage"
    ] == 0


# =========================================================
# SECTION 10: CONSOLIDATED REPORT
# =========================================================

@pytest.mark.parametrize(
    "key,expected",
    [
        ("inventory_resource_count", 14),
        ("compliant_resource_count", 7),
        ("noncompliant_resource_count", 7),
        ("resource_compliance_percentage", 50),
        ("remediation_issue_count", 17),
        ("billing_record_count", 2520),
        ("billing_resource_count", 14),
        ("reporting_days", 180),
        ("observed_billing_days", 180),
        ("compliance_classification", "Critical"),
        ("chargeback_method", "Direct"),
        ("has_billing_data", True)
    ]
)
def test_consolidated_summary(
    report,
    key,
    expected
):

    assert report["summary"][key] == expected


def test_consolidated_total_cost(report):

    assert np.isclose(
        report["summary"]["total_cost"],
        47081.2012
    )


def test_consolidated_financial_integrity(report):

    assert report[
        "financial_integrity_verified"
    ] is True


def test_strongest_allocation_dimension(report):

    assert report["summary"][
        "strongest_allocation_dimension"
    ]["dimension"] == "Department"


def test_weakest_allocation_dimension(report):

    assert report["summary"][
        "weakest_allocation_dimension"
    ]["dimension"] == "CostCenter"


def test_resource_financial_summary(report):

    data = report["resource_financial_summary"]

    assert len(data) == 14

    assert np.isclose(
        data["Historical Cost (USD)"].sum(),
        report["summary"]["total_cost"]
    )


def test_remediation_priority_order(report):

    data = report["remediation_priorities"]

    assert len(data) == 17

    assert data[
        "Historical Cost (USD)"
    ].is_monotonic_decreasing

    assert data.iloc[0]["Resource ID"] == "E-C-004"


def test_report_contains_all_dimensions(report):

    for dimension in DIMENSIONS:

        assert dimension in report["allocation_breakdowns"]

        assert dimension in report[
            "allocation_status_breakdowns"
        ]

        assert dimension in report[
            "daily_allocation_trends"
        ]


def test_report_has_no_inventory_exceptions(report):

    assert report["unmatched_resources"].empty
    assert report["metadata_mismatches"].empty
    assert report["attribution_mismatches"].empty


def test_filtered_report_preserves_inventory_compliance(
    billing,
    inventory
):

    result = generate_tagging_report(
        billing_data=billing,
        inventory=inventory,
        services=["AmazonEC2"]
    )

    assert result["summary"]["billing_record_count"] == 540

    assert result["summary"]["billing_resource_count"] == 3

    assert result["summary"]["inventory_resource_count"] == 14

    assert result["summary"][
        "resource_compliance_percentage"
    ] == 50


def test_filtered_resource_financial_compliance(
    billing,
    inventory
):

    result = generate_tagging_report(
        billing_data=billing,
        inventory=inventory,
        resource_ids=["IT -001"]
    )

    assert np.isclose(
        result["summary"][
            "cost_weighted_compliance_percentage"
        ],
        100
    )

    assert result["summary"][
        "resource_compliance_percentage"
    ] == 50


def test_proportional_report_preserves_compliance(
    billing,
    inventory
):

    result = generate_tagging_report(
        billing_data=billing,
        inventory=inventory,
        allocation_method="Proportional"
    )

    assert np.isclose(
        result["summary"][
            "chargeback_coverage_percentage"
        ],
        100
    )

    assert result["summary"][
        "resource_compliance_percentage"
    ] == 50


def test_report_unknown_resource(
    billing,
    inventory
):

    unknown = billing.iloc[[0]].copy()

    unknown["ResourceId"] = "UNKNOWN-001"
    unknown["CostUSD"] = 100

    extended = pd.concat(
        [billing, unknown],
        ignore_index=True
    )

    result = generate_tagging_report(
        billing_data=extended,
        inventory=inventory
    )

    assert result["summary"]["unknown_resource_cost"] == 100

    assert len(result["unmatched_resources"]) == 1

    assert np.isclose(
        result["summary"]["total_cost"],
        billing["CostUSD"].sum() + 100
    )


def test_report_tag_reassignment(
    billing,
    inventory
):

    resource = next(
        resource
        for resource in inventory["resources"]
        if resource["resource_id"] == "DEV-001"
    )

    resource["tags"]["Department"] = "Analytics"
    resource["tags"]["CostCenter"] = "CC-300"

    result = generate_tagging_report(
        billing_data=billing,
        inventory=inventory
    )

    assert len(
        result["attribution_mismatches"]
    ) == 180

    assert np.isclose(
        result["summary"]["total_cost"],
        billing["CostUSD"].sum()
    )


def test_empty_filtered_report(
    billing,
    inventory
):

    result = generate_tagging_report(
        billing_data=billing,
        inventory=inventory,
        services=["NonexistentService"]
    )

    assert result["summary"]["total_cost"] == 0

    assert result["summary"]["has_billing_data"] is False

    assert result["summary"][
        "resource_compliance_percentage"
    ] == 50

    assert result["financial_integrity_verified"] is True


def test_report_documents_limitations(report):

    warnings = " ".join(
        report["warnings"]
    ).lower()

    assert "synthetic" in warnings
    assert "historical" in warnings
    assert "unallocated" in warnings


def test_persistent_report_reflects_tag_changes(
    database,
    billing
):

    set_resource_tag(
        "DEV-002",
        "Owner",
        "Development Team",
        db_path=database
    )

    result = generate_tagging_report(
        billing_data=billing,
        db_path=database
    )

    assert result["summary"]["compliant_resource_count"] == 8

    assert round(
        result["summary"][
            "resource_compliance_percentage"
        ],
        2
    ) == 57.14

    assert round(
        result["summary"][
            "cost_weighted_compliance_percentage"
        ],
        2
    ) == 62.33

    assert np.isclose(
        result["summary"]["total_cost"],
        billing["CostUSD"].sum()
    )