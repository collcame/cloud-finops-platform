import copy

import pytest

from services.storage_service import (
    load_storage_assumptions,
    load_storage_resources,
    validate_storage_inventory,
    validate_storage_resource,
    validate_backup_resource,
    summarize_storage_inventory,
    calculate_billable_storage,
    calculate_storage_class_cost,
    calculate_transition_cost,
    calculate_early_deletion_cost,
    generate_current_storage_report,
    get_lifecycle_policies,
    validate_lifecycle_policy,
    determine_lifecycle_target,
    allocate_storage_cohorts,
    simulate_storage_lifecycle,
    compare_storage_lifecycle_policies,
    generate_storage_lifecycle_report,
    calculate_incremental_backup_storage,
    calculate_backup_storage_distribution,
    calculate_backup_cost,
    evaluate_backup_recovery_requirements,
    calculate_current_backup_cost,
    generate_current_backup_report,
    generate_backup_policy_candidates,
    evaluate_backup_policy,
    compare_backup_policies,
    generate_backup_optimization_report,
    generate_storage_optimization_report
)


# ---------------------------------------------------------
# Fixtures
# ---------------------------------------------------------

@pytest.fixture(scope="module")
def assumptions():
    return load_storage_assumptions()


@pytest.fixture(scope="module")
def inventory():
    return load_storage_resources()


@pytest.fixture
def storage_resources(inventory):
    return {
        resource["resource_id"]: copy.deepcopy(resource)
        for resource in inventory["storage_resources"]
    }


@pytest.fixture
def backup_resources(inventory):
    return {
        resource["resource_id"]: copy.deepcopy(resource)
        for resource in inventory["backup_resources"]
    }


@pytest.fixture(scope="module")
def lifecycle_report():
    return generate_storage_lifecycle_report()


@pytest.fixture(scope="module")
def backup_report():
    return generate_backup_optimization_report()


@pytest.fixture(scope="module")
def consolidated_report():
    return generate_storage_optimization_report()


# ---------------------------------------------------------
# Assumptions and Inventory
# ---------------------------------------------------------

def test_assumptions_currency(assumptions):
    assert assumptions["currency"] == "USD"


def test_assumptions_pricing_disclosure(assumptions):
    assert assumptions["verified_live_pricing"] is False


def test_storage_class_count(assumptions):
    assert len(assumptions["storage_classes"]) == 5


@pytest.mark.parametrize(
    "storage_class,expected_rate",
    [
        ("STANDARD", 0.023),
        ("STANDARD_IA", 0.0125),
        ("GLACIER_IR", 0.004),
        ("GLACIER", 0.0036),
        ("DEEP_ARCHIVE", 0.00099)
    ]
)
def test_storage_class_rates(
    assumptions,
    storage_class,
    expected_rate
):
    assert assumptions["storage_classes"][
        storage_class
    ]["storage_per_gb_month"] == pytest.approx(
        expected_rate
    )


def test_inventory_valid(inventory):
    validate_storage_inventory(inventory)


def test_inventory_resource_counts(inventory):
    assert len(inventory["storage_resources"]) == 6
    assert len(inventory["backup_resources"]) == 5


@pytest.mark.parametrize(
    "key,expected",
    [
        ("storage_resource_count", 6),
        ("backup_resource_count", 5),
        ("total_resource_count", 11),
        ("total_storage_gb", 76500),
        ("total_object_count", 165890000),
        ("total_monthly_retrieval_gb", 16980),
        ("total_protected_data_gb", 7800),
        ("total_monthly_restore_gb", 280),
        ("immediate_access_resource_count", 3),
        ("cold_storage_allowed_backup_count", 1),
        ("department_count", 5),
        ("region_count", 1)
    ]
)
def test_inventory_summary(inventory, key, expected):
    summary = summarize_storage_inventory(inventory)
    assert summary[key] == pytest.approx(expected)


def test_duplicate_resource_ids(inventory):
    invalid = copy.deepcopy(inventory)

    invalid["storage_resources"].append(
        copy.deepcopy(invalid["storage_resources"][0])
    )

    with pytest.raises(ValueError):
        validate_storage_inventory(invalid)


@pytest.mark.parametrize(
    "field,value",
    [
        ("storage_gb", -1),
        ("object_count", -1),
        ("monthly_retrieval_gb", -1),
        ("required_retention_days", 0),
        ("storage_class", "INVALID"),
        ("immediate_access_required", "yes"),
        ("resource_id", ""),
        ("storage_gb", float("inf")),
        ("storage_gb", float("nan")),
        ("object_count", 1.5),
        ("storage_gb", True)
    ]
)
def test_invalid_storage_resources(
    storage_resources,
    field,
    value
):
    resource = storage_resources["s3-production-001"]
    resource[field] = value

    with pytest.raises(ValueError):
        validate_storage_resource(resource)


@pytest.mark.parametrize(
    "field,value",
    [
        ("protected_data_gb", -1),
        ("daily_change_percentage", -1),
        ("daily_change_percentage", 101),
        ("current_retention_days", 0),
        ("required_retention_days", 0),
        ("current_backup_interval_hours", 0),
        ("current_backup_interval_hours", 25),
        ("required_rpo_hours", 0),
        ("required_rto_hours", 0),
        ("monthly_restore_gb", -1),
        ("cold_storage_allowed", "yes"),
        ("protected_resource_type", "INVALID"),
        ("current_cold_transition_days", 180)
    ]
)
def test_invalid_backup_resources(
    backup_resources,
    field,
    value
):
    resource = backup_resources[
        "backup-production-001"
    ]

    resource[field] = value

    with pytest.raises(ValueError):
        validate_backup_resource(resource)


def test_invalid_age_distribution(storage_resources):
    resource = storage_resources["s3-production-001"]

    resource["object_age_distribution"][0][
        "storage_percentage"
    ] = 10

    with pytest.raises(ValueError):
        validate_storage_resource(resource)


# ---------------------------------------------------------
# Storage Billing Calculations
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "storage_gb,objects,minimum_kb,expected",
    [
        (1000, 100000, 0, 1000),
        (1000, 100000, 128, 1000),
        (8000, 160000000, 128, 19531.25),
        (0, 0, 128, 0)
    ]
)
def test_billable_storage(
    storage_gb,
    objects,
    minimum_kb,
    expected
):
    result = calculate_billable_storage(
        storage_gb,
        objects,
        minimum_kb
    )

    assert result[
        "billable_storage_gb"
    ] == pytest.approx(expected)


def test_small_object_billing_overhead():
    result = calculate_billable_storage(
        8000,
        160000000,
        128
    )

    assert result["minimum_size_charge_applied"]

    assert result[
        "additional_billable_gb"
    ] == pytest.approx(11531.25)


@pytest.mark.parametrize(
    "storage_class,expected",
    [
        ("STANDARD", 23),
        ("STANDARD_IA", 13.50),
        ("GLACIER_IR", 7),
        ("GLACIER", 4.60),
        ("DEEP_ARCHIVE", 2.99)
    ]
)
def test_storage_class_cost(
    storage_class,
    expected
):
    result = calculate_storage_class_cost(
        storage_gb=1000,
        object_count=10000,
        monthly_retrieval_gb=100,
        storage_class=storage_class
    )

    assert result[
        "monthly_total_cost"
    ] == pytest.approx(expected)


@pytest.mark.parametrize(
    "storage_class,expected",
    [
        ("STANDARD_IA", 10),
        ("GLACIER_IR", 20),
        ("GLACIER", 30),
        ("DEEP_ARCHIVE", 50)
    ]
)
def test_transition_cost(
    storage_class,
    expected
):
    result = calculate_transition_cost(
        object_count=1000000,
        target_storage_class=storage_class
    )

    assert result[
        "transition_cost"
    ] == pytest.approx(expected)


@pytest.mark.parametrize(
    "storage_class,days,expected",
    [
        ("STANDARD_IA", 10, 12.5 * 20 / 30),
        ("STANDARD_IA", 30, 0),
        ("GLACIER", 30, 7.2),
        ("GLACIER", 90, 0),
        ("DEEP_ARCHIVE", 180, 0),
        ("STANDARD", 0, 0)
    ]
)
def test_early_deletion_cost(
    storage_class,
    days,
    expected
):
    result = calculate_early_deletion_cost(
        storage_gb=1000,
        object_count=10000,
        storage_class=storage_class,
        days_in_storage_class=days
    )

    assert result[
        "early_deletion_cost"
    ] == pytest.approx(expected)


def test_current_storage_report():
    report = generate_current_storage_report()

    assert report["resource_count"] == 6

    assert report[
        "monthly_total_cost"
    ] == pytest.approx(1759.50)

    assert report[
        "annual_total_cost"
    ] == pytest.approx(21114)


def test_empty_storage_cost():
    result = calculate_storage_class_cost(
        storage_gb=0,
        object_count=0,
        monthly_retrieval_gb=0,
        storage_class="STANDARD"
    )

    assert result["monthly_total_cost"] == 0


# ---------------------------------------------------------
# Storage Lifecycle Policies
# ---------------------------------------------------------

def test_lifecycle_policy_count():
    assert len(get_lifecycle_policies()) == 5


@pytest.mark.parametrize(
    "age,expected",
    [
        (0, "STANDARD"),
        (29, "STANDARD"),
        (30, "STANDARD_IA"),
        (89, "STANDARD_IA"),
        (90, "GLACIER"),
        (179, "GLACIER"),
        (180, "DEEP_ARCHIVE"),
        (365, "DEEP_ARCHIVE")
    ]
)
def test_lifecycle_target(age, expected):
    policies = get_lifecycle_policies()

    result = determine_lifecycle_target(
        age,
        policies["Multi-Tier Lifecycle"]
    )

    assert result["storage_class"] == expected


@pytest.mark.parametrize(
    "policy",
    [
        [
            {
                "minimum_age_days": -1,
                "storage_class": "STANDARD_IA"
            }
        ],
        [
            {
                "minimum_age_days": 30,
                "storage_class": "INVALID"
            }
        ],
        [
            {
                "minimum_age_days": 30,
                "storage_class": "STANDARD_IA"
            },
            {
                "minimum_age_days": 30,
                "storage_class": "GLACIER"
            }
        ],
        [
            {
                "minimum_age_days": 90,
                "storage_class": "GLACIER"
            },
            {
                "minimum_age_days": 30,
                "storage_class": "STANDARD_IA"
            }
        ]
    ]
)
def test_invalid_lifecycle_policy(policy):
    with pytest.raises(ValueError):
        validate_lifecycle_policy(policy)


@pytest.mark.parametrize(
    "resource_id",
    [
        "s3-production-001",
        "s3-archive-001",
        "s3-media-001",
        "s3-analytics-001",
        "s3-development-001",
        "s3-logs-001"
    ]
)
def test_cohort_allocation(
    storage_resources,
    resource_id
):
    resource = storage_resources[resource_id]

    cohorts = allocate_storage_cohorts(resource)

    for field in [
        "storage_gb",
        "object_count",
        "monthly_retrieval_gb"
    ]:

        assert sum(
            cohort[field]
            for cohort in cohorts
        ) == pytest.approx(resource[field])


@pytest.mark.parametrize(
    "resource_id,expected_policy,expected_cost",
    [
        (
            "s3-production-001",
            "Infrequent Access",
            325.50
        ),
        (
            "s3-archive-001",
            "Multi-Tier Lifecycle",
            129.745
        ),
        (
            "s3-media-001",
            "Current Storage",
            115
        ),
        (
            "s3-analytics-001",
            "Multi-Tier Lifecycle",
            102.684
        ),
        (
            "s3-development-001",
            "Current Storage",
            34.50
        ),
        (
            "s3-logs-001",
            "Current Storage",
            184
        )
    ]
)
def test_automatic_lifecycle_selection(
    storage_resources,
    resource_id,
    expected_policy,
    expected_cost
):
    comparison = compare_storage_lifecycle_policies(
        storage_resources[resource_id]
    )

    selected = comparison["selected_policy"]

    assert selected["policy_name"] == expected_policy

    assert selected[
        "proposed_monthly_cost"
    ] == pytest.approx(expected_cost)

    assert selected["access_compliant"]

    assert selected["monthly_savings"] >= 0

    assert comparison["comparison"]["Selected"].sum() == 1


def test_immediate_access_protection(storage_resources):
    result = simulate_storage_lifecycle(
        storage_resources["s3-media-001"],
        policy_name="Archive"
    )

    assert result["rejected_cohort_count"] == 1
    assert result["transitioned_cohort_count"] == 0
    assert result["access_compliant"]
    assert not result["recommended"]


def test_retrieval_cost_protection(storage_resources):
    result = simulate_storage_lifecycle(
        storage_resources["s3-media-001"],
        policy_name="Infrequent Access"
    )

    assert result[
        "monthly_savings"
    ] == pytest.approx(-63)

    assert not result["recommended"]


def test_minimum_duration_protection(storage_resources):
    result = simulate_storage_lifecycle(
        storage_resources["s3-development-001"],
        policy_name="Infrequent Access"
    )

    assert result["transitioned_cohort_count"] == 0
    assert result["rejected_cohort_count"] == 1
    assert not result["recommended"]


def test_small_object_policy_rejection(storage_resources):
    result = simulate_storage_lifecycle(
        storage_resources["s3-logs-001"],
        policy_name="Infrequent Access"
    )

    assert result["proposed_monthly_cost"] > 184

    assert result[
        "transition_cost"
    ] == pytest.approx(1440)

    assert not result["recommended"]


def test_production_transition_financials(
    storage_resources
):
    result = simulate_storage_lifecycle(
        storage_resources["s3-production-001"],
        policy_name="Infrequent Access"
    )

    assert result[
        "monthly_savings"
    ] == pytest.approx(134.50)

    assert result[
        "transition_cost"
    ] == pytest.approx(13)

    assert result[
        "first_year_net_savings"
    ] == pytest.approx(1601)

    assert result[
        "payback_months"
    ] == pytest.approx(13 / 134.50)


def test_analytics_multitier_policy(storage_resources):
    result = simulate_storage_lifecycle(
        storage_resources["s3-analytics-001"],
        policy_name="Multi-Tier Lifecycle"
    )

    assert [
        cohort["applied_storage_class"]
        for cohort in result["cohort_details"]
    ] == [
        "STANDARD",
        "STANDARD_IA",
        "GLACIER",
        "DEEP_ARCHIVE"
    ]

    assert result[
        "transition_cost"
    ] == pytest.approx(6.24)

    assert result["recommended"]


def test_invalid_policy_name(storage_resources):
    with pytest.raises(ValueError):
        simulate_storage_lifecycle(
            storage_resources["s3-production-001"],
            policy_name="INVALID"
        )


def test_empty_lifecycle_resource(storage_resources):
    resource = storage_resources["s3-production-001"]

    resource["storage_gb"] = 0
    resource["object_count"] = 0
    resource["monthly_retrieval_gb"] = 0

    comparison = compare_storage_lifecycle_policies(
        resource
    )

    assert comparison[
        "selected_policy"
    ]["policy_name"] == "Current Storage"

    assert comparison[
        "selected_policy"
    ]["monthly_savings"] == 0


# ---------------------------------------------------------
# Incremental Backup Storage
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "protected,change,retention,expected",
    [
        (2000, 5, 180, 19900),
        (500, 10, 90, 4950),
        (3000, 1, 365, 13920),
        (1500, 3, 180, 9555),
        (800, 8, 30, 2656),
        (1000, 0, 365, 1000),
        (1000, 5, 1, 1000),
        (0, 5, 90, 0)
    ]
)
def test_incremental_backup_storage(
    protected,
    change,
    retention,
    expected
):
    result = calculate_incremental_backup_storage(
        protected,
        change,
        retention
    )

    assert result[
        "total_backup_storage_gb"
    ] == pytest.approx(expected)


@pytest.mark.parametrize(
    "interval,expected_points",
    [
        (1, 2160),
        (6, 360),
        (12, 180),
        (24, 90)
    ]
)
def test_backup_frequency(
    interval,
    expected_points
):
    result = calculate_incremental_backup_storage(
        protected_data_gb=500,
        daily_change_percentage=10,
        retention_days=90,
        backup_interval_hours=interval
    )

    assert result[
        "estimated_recovery_points"
    ] == expected_points

    assert result[
        "total_backup_storage_gb"
    ] == pytest.approx(4950)


@pytest.mark.parametrize(
    "field,value",
    [
        ("protected_data_gb", -1),
        ("daily_change_percentage", -1),
        ("daily_change_percentage", 101),
        ("retention_days", 0),
        ("retention_days", 1.5),
        ("backup_interval_hours", 0),
        ("backup_interval_hours", 25),
        ("protected_data_gb", float("nan")),
        ("protected_data_gb", float("inf")),
        ("protected_data_gb", True)
    ]
)
def test_invalid_incremental_inputs(field, value):
    parameters = {
        "protected_data_gb": 1000,
        "daily_change_percentage": 5,
        "retention_days": 90,
        "backup_interval_hours": 24
    }

    parameters[field] = value

    with pytest.raises(ValueError):
        calculate_incremental_backup_storage(
            **parameters
        )


def test_warm_cold_distribution():
    result = calculate_backup_storage_distribution(
        protected_data_gb=3000,
        daily_change_percentage=1,
        retention_days=365,
        cold_transition_days=30
    )

    assert result[
        "warm_storage_gb"
    ] == pytest.approx(3870)

    assert result[
        "cold_storage_gb"
    ] == pytest.approx(10050)

    assert result[
        "total_backup_storage_gb"
    ] == pytest.approx(13920)

    assert result["minimum_cold_duration_satisfied"]


@pytest.mark.parametrize(
    "transition,expected",
    [
        (30, True),
        (275, True),
        (276, False),
        (300, False)
    ]
)
def test_minimum_cold_duration(
    transition,
    expected
):
    result = calculate_backup_storage_distribution(
        protected_data_gb=3000,
        daily_change_percentage=1,
        retention_days=365,
        cold_transition_days=transition
    )

    assert result[
        "minimum_cold_duration_satisfied"
    ] == expected


@pytest.mark.parametrize(
    "transition",
    [0, -1, 365, 400]
)
def test_invalid_cold_transition(transition):
    with pytest.raises(ValueError):
        calculate_backup_storage_distribution(
            protected_data_gb=3000,
            daily_change_percentage=1,
            retention_days=365,
            cold_transition_days=transition
        )


# ---------------------------------------------------------
# Backup Cost Calculations
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "resource_id,expected_cost",
    [
        ("backup-production-001", 997),
        ("backup-development-001", 248.50),
        ("backup-compliance-001", 696.40),
        ("backup-analytics-001", 478.35),
        ("backup-critical-001", 134.40)
    ]
)
def test_current_backup_cost(
    backup_resources,
    resource_id,
    expected_cost
):
    result = calculate_current_backup_cost(
        backup_resources[resource_id]
    )

    assert result[
        "monthly_total_cost"
    ] == pytest.approx(expected_cost)

    assert result["recovery_requirements_satisfied"]


def test_cold_backup_cost():
    result = calculate_backup_cost(
        protected_data_gb=3000,
        daily_change_percentage=1,
        retention_days=365,
        cold_transition_days=30,
        monthly_restore_gb=20
    )

    expected = 294.40 + 20 * 10050 / 13920 * 0.01

    assert result[
        "monthly_total_cost"
    ] == pytest.approx(expected)


def test_explicit_restore_distribution():
    result = calculate_backup_cost(
        protected_data_gb=3000,
        daily_change_percentage=1,
        retention_days=365,
        cold_transition_days=30,
        monthly_restore_gb=100,
        cold_restore_percentage=25
    )

    assert result["warm_restore_gb"] == 75
    assert result["cold_restore_gb"] == 25

    assert result[
        "monthly_restore_cost"
    ] == pytest.approx(2.25)


@pytest.mark.parametrize(
    "percentage",
    [-1, 101]
)
def test_invalid_restore_percentage(percentage):
    with pytest.raises(ValueError):
        calculate_backup_cost(
            protected_data_gb=3000,
            daily_change_percentage=1,
            retention_days=365,
            cold_transition_days=30,
            monthly_restore_gb=100,
            cold_restore_percentage=percentage
        )


def test_cold_restore_without_cold_storage():
    with pytest.raises(ValueError):
        calculate_backup_cost(
            protected_data_gb=1000,
            daily_change_percentage=5,
            retention_days=90,
            monthly_restore_gb=100,
            cold_restore_percentage=50
        )


def test_restore_without_protected_data():
    with pytest.raises(ValueError):
        calculate_backup_cost(
            protected_data_gb=0,
            daily_change_percentage=5,
            retention_days=90,
            monthly_restore_gb=100
        )


def test_current_backup_report():
    report = generate_current_backup_report()

    assert report["resource_count"] == 5

    assert report[
        "total_backup_storage_gb"
    ] == pytest.approx(50981)

    assert report[
        "monthly_total_cost"
    ] == pytest.approx(2554.65)

    assert report[
        "annual_total_cost"
    ] == pytest.approx(30655.80)

    assert report[
        "recovery_compliance_percentage"
    ] == 100


# ---------------------------------------------------------
# Backup Recovery Requirements
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "retention,interval,expected",
    [
        (30, 6, False),
        (90, 6, True),
        (180, 6, True),
        (90, 24, False),
        (90, 1, True)
    ]
)
def test_production_recovery_requirements(
    backup_resources,
    retention,
    interval,
    expected
):
    result = evaluate_backup_recovery_requirements(
        backup_resources["backup-production-001"],
        retention_days=retention,
        backup_interval_hours=interval
    )

    assert result[
        "recovery_requirements_satisfied"
    ] == expected


def test_unauthorized_cold_backup(backup_resources):
    result = evaluate_backup_recovery_requirements(
        backup_resources["backup-production-001"],
        retention_days=180,
        backup_interval_hours=6,
        cold_transition_days=30
    )

    assert not result["cold_storage_compliant"]
    assert not result["rto_compliant"]
    assert not result["recovery_requirements_satisfied"]


@pytest.mark.parametrize(
    "rto,expected",
    [
        (12, False),
        (23, False),
        (24, True),
        (48, True)
    ]
)
def test_cold_backup_rto(
    backup_resources,
    rto,
    expected
):
    resource = backup_resources[
        "backup-compliance-001"
    ]

    resource["required_rto_hours"] = rto

    result = evaluate_backup_recovery_requirements(
        resource,
        retention_days=365,
        backup_interval_hours=24,
        cold_transition_days=30
    )

    assert result["rto_compliant"] == expected

    assert result[
        "recovery_requirements_satisfied"
    ] == expected


def test_critical_backup_frequency(backup_resources):
    result = evaluate_backup_recovery_requirements(
        backup_resources["backup-critical-001"],
        retention_days=30,
        backup_interval_hours=6
    )

    assert not result["rpo_compliant"]


def test_recovery_requires_production_validation(
    backup_resources
):
    result = evaluate_backup_recovery_requirements(
        backup_resources["backup-production-001"],
        retention_days=90,
        backup_interval_hours=6
    )

    assert result["production_restore_test_required"]


# ---------------------------------------------------------
# Backup Policy Optimization
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "resource_id,expected_policy,expected_cost",
    [
        (
            "backup-production-001",
            "Retention Optimization",
            547
        ),
        (
            "backup-development-001",
            "Retention Optimization",
            58.50
        ),
        (
            "backup-compliance-001",
            "Cold Storage Optimization",
            294.40 + 20 * 10050 / 13920 * 0.01
        ),
        (
            "backup-analytics-001",
            "Retention Optimization",
            208.35
        ),
        (
            "backup-critical-001",
            "Current Policy",
            134.40
        )
    ]
)
def test_automatic_backup_selection(
    backup_resources,
    resource_id,
    expected_policy,
    expected_cost
):
    comparison = compare_backup_policies(
        backup_resources[resource_id]
    )

    selected = comparison["selected_policy"]

    assert selected["policy_name"] == expected_policy

    assert selected[
        "proposed_monthly_cost"
    ] == pytest.approx(expected_cost)

    assert selected["proposed_recovery_compliant"]

    assert comparison["comparison"]["Selected"].sum() == 1


def test_backup_candidate_generation(backup_resources):
    for resource in backup_resources.values():

        candidates = generate_backup_policy_candidates(
            resource
        )

        assert len(candidates) == 5

        assert len({
            policy["policy_name"]
            for policy in candidates
        }) == 5


def test_backup_policy_tie_breaker(backup_resources):
    comparison = compare_backup_policies(
        backup_resources["backup-production-001"]
    )

    results = {
        result["policy_name"]: result
        for result in comparison["policy_results"]
    }

    retention = results["Retention Optimization"]
    combined = results["Combined Optimization"]

    assert retention["monthly_savings"] == pytest.approx(
        combined["monthly_savings"]
    )

    assert retention["change_count"] == combined["change_count"]

    assert comparison[
        "selected_policy"
    ]["policy_name"] == "Retention Optimization"


def test_frequency_only_not_recommended(
    backup_resources
):
    comparison = compare_backup_policies(
        backup_resources["backup-development-001"]
    )

    result = next(
        result
        for result in comparison["policy_results"]
        if result["policy_name"] == "Frequency Optimization"
    )

    assert result["configuration_changed"]
    assert result["proposed_recovery_compliant"]
    assert result["monthly_savings"] == 0
    assert not result["recommended"]


def test_backup_compliance_remediation(
    backup_resources
):
    resource = backup_resources[
        "backup-production-001"
    ]

    resource["current_retention_days"] = 30
    resource["current_backup_interval_hours"] = 24

    comparison = compare_backup_policies(resource)

    selected = comparison["selected_policy"]

    assert comparison[
        "selection_status"
    ] == "Compliance Remediation"

    assert selected["compliance_remediation"]
    assert not selected["current_recovery_compliant"]
    assert selected["proposed_recovery_compliant"]

    assert selected[
        "monthly_savings"
    ] == pytest.approx(-300)


def test_strict_rto_prevents_cold_optimization(
    backup_resources
):
    resource = backup_resources[
        "backup-compliance-001"
    ]

    resource["required_rto_hours"] = 12

    comparison = compare_backup_policies(resource)

    selected = comparison["selected_policy"]

    assert selected["policy_name"] == "Current Policy"

    assert selected[
        "proposed_cold_transition_days"
    ] is None


@pytest.mark.parametrize(
    "retention,interval,transition",
    [
        (30, 6, None),
        (90, 24, None),
        (180, 6, 30)
    ]
)
def test_noncompliant_backup_policy_rejected(
    backup_resources,
    retention,
    interval,
    transition
):
    policy = {
        "policy_name": "Test Policy",
        "retention_days": retention,
        "backup_interval_hours": interval,
        "cold_transition_days": transition
    }

    result = evaluate_backup_policy(
        backup_resources["backup-production-001"],
        policy
    )

    assert not result["recommended"]
    assert not result["proposed_recovery_compliant"]
    assert result["recommendation_reasons"]


# ---------------------------------------------------------
# Consolidated Lifecycle Report
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "key,expected",
    [
        ("resource_count", 6),
        ("candidate_policy_count", 30),
        ("optimized_resource_count", 3),
        ("unchanged_resource_count", 3),
        ("total_storage_gb", 76500),
        ("transitioned_storage_gb", 48100),
        ("current_monthly_cost", 1759.50),
        ("optimized_monthly_cost", 891.429),
        ("monthly_savings", 868.071),
        ("annual_savings", 10416.852),
        ("transition_cost", 146.74),
        ("first_year_net_savings", 10270.112),
        ("access_compliance_percentage", 100)
    ]
)
def test_lifecycle_report_metrics(
    lifecycle_report,
    key,
    expected
):
    assert lifecycle_report[key] == pytest.approx(expected)


def test_lifecycle_report_integrity(lifecycle_report):
    assert lifecycle_report["financial_integrity_verified"]

    assert len(lifecycle_report["selected_policies"]) == 6

    assert len(lifecycle_report["policy_comparison"]) == 30

    assert len(lifecycle_report["cohort_results"]) == 16


# ---------------------------------------------------------
# Consolidated Backup Optimization Report
# ---------------------------------------------------------

EXPECTED_BACKUP_COST = (
    547
    + 58.50
    + 294.40
    + 20 * 10050 / 13920 * 0.01
    + 208.35
    + 134.40
)

EXPECTED_BACKUP_SAVINGS = (
    2554.65 - EXPECTED_BACKUP_COST
)


@pytest.mark.parametrize(
    "key,expected",
    [
        ("resource_count", 5),
        ("candidate_policy_count", 25),
        ("optimized_resource_count", 4),
        ("unchanged_resource_count", 1),
        ("remediation_resource_count", 0),
        ("manual_remediation_count", 0),
        ("current_monthly_cost", 2554.65),
        ("optimized_monthly_cost", EXPECTED_BACKUP_COST),
        ("monthly_savings", EXPECTED_BACKUP_SAVINGS),
        ("annual_savings", EXPECTED_BACKUP_SAVINGS * 12),
        ("current_backup_storage_gb", 50981),
        ("optimized_backup_storage_gb", 32781),
        ("storage_reduction_gb", 18200),
        ("optimized_warm_storage_gb", 22731),
        ("optimized_cold_storage_gb", 10050),
        ("current_recovery_points", 2525),
        ("optimized_recovery_points", 1621),
        ("current_compliance_percentage", 100),
        ("optimized_compliance_percentage", 100)
    ]
)
def test_backup_report_metrics(
    backup_report,
    key,
    expected
):
    assert backup_report[key] == pytest.approx(expected)


def test_backup_report_integrity(backup_report):
    assert backup_report["financial_integrity_verified"]

    assert len(backup_report["selected_policies"]) == 5

    assert len(backup_report["policy_comparison"]) == 25

    assert backup_report[
        "policy_comparison"
    ]["Selected"].sum() == 5


# ---------------------------------------------------------
# Combined Storage and Backup Report
# ---------------------------------------------------------

EXPECTED_CURRENT_COST = 4314.15

EXPECTED_OPTIMIZED_COST = (
    891.429 + EXPECTED_BACKUP_COST
)

EXPECTED_MONTHLY_SAVINGS = (
    EXPECTED_CURRENT_COST - EXPECTED_OPTIMIZED_COST
)

EXPECTED_ANNUAL_SAVINGS = (
    EXPECTED_MONTHLY_SAVINGS * 12
)

EXPECTED_FIRST_YEAR_SAVINGS = (
    EXPECTED_ANNUAL_SAVINGS - 146.74
)


@pytest.mark.parametrize(
    "key,expected",
    [
        ("total_resource_count", 11),
        ("storage_resource_count", 6),
        ("backup_resource_count", 5),
        ("candidate_policy_count", 55),
        ("optimized_resource_count", 7),
        ("unchanged_resource_count", 4),
        ("remediation_resource_count", 0),
        ("manual_remediation_count", 0),
        ("current_monthly_cost", EXPECTED_CURRENT_COST),
        ("optimized_monthly_cost", EXPECTED_OPTIMIZED_COST),
        ("monthly_savings", EXPECTED_MONTHLY_SAVINGS),
        ("annual_savings", EXPECTED_ANNUAL_SAVINGS),
        ("current_annual_cost", 51769.80),
        ("optimized_annual_cost", EXPECTED_OPTIMIZED_COST * 12),
        ("transition_cost", 146.74),
        ("first_year_net_savings", EXPECTED_FIRST_YEAR_SAVINGS),
        (
            "first_year_proposed_cost",
            EXPECTED_OPTIMIZED_COST * 12 + 146.74
        ),
        ("storage_transitioned_gb", 48100),
        ("backup_storage_reduction_gb", 18200),
        ("optimized_cold_backup_storage_gb", 10050),
        ("storage_access_compliance_percentage", 100),
        ("backup_recovery_compliance_percentage", 100),
        ("compliant_resource_count", 11)
    ]
)
def test_consolidated_report_metrics(
    consolidated_report,
    key,
    expected
):
    assert consolidated_report[key] == pytest.approx(expected)


@pytest.mark.parametrize(
    "table_name",
    [
        "component_summary",
        "department_summary",
        "recommendations"
    ]
)
@pytest.mark.parametrize(
    "column,report_key",
    [
        ("Current Monthly Cost (USD)", "current_monthly_cost"),
        ("Optimized Monthly Cost (USD)", "optimized_monthly_cost"),
        ("Monthly Savings (USD)", "monthly_savings"),
        ("Annual Savings (USD)", "annual_savings"),
        ("First-Year Net Savings (USD)", "first_year_net_savings")
    ]
)
def test_financial_reconciliation(
    consolidated_report,
    table_name,
    column,
    report_key
):
    assert consolidated_report[
        table_name
    ][column].sum() == pytest.approx(
        consolidated_report[report_key]
    )


def test_recommendation_counts(consolidated_report):
    assert len(consolidated_report["recommendations"]) == 11

    assert len(
        consolidated_report["selected_recommendations"]
    ) == 7


def test_recommendation_uniqueness(consolidated_report):
    assert consolidated_report[
        "recommendations"
    ]["Resource ID"].is_unique


def test_recommendation_order(consolidated_report):
    assert consolidated_report[
        "recommendations"
    ]["Monthly Savings (USD)"].is_monotonic_decreasing


def test_selected_recommendation_savings(
    consolidated_report
):
    selected = consolidated_report[
        "selected_recommendations"
    ]

    assert (selected["Monthly Savings (USD)"] > 0).all()

    assert selected[
        "Monthly Savings (USD)"
    ].sum() == pytest.approx(
        consolidated_report["monthly_savings"]
    )


def test_consolidated_operational_requirements(
    consolidated_report
):
    assert consolidated_report["requirements_satisfied"]

    assert consolidated_report[
        "production_validation_required"
    ]

    assert consolidated_report[
        "selected_recommendations"
    ]["Requirements Satisfied"].all()


def test_consolidated_financial_integrity(
    consolidated_report
):
    assert consolidated_report["financial_integrity_verified"]


@pytest.mark.parametrize(
    "keyword",
    [
        "synthetic",
        "overlapping",
        "steady-state",
        "migration"
    ]
)
def test_limitation_disclosures(
    consolidated_report,
    keyword
):
    assert any(
        keyword in warning.lower()
        for warning in consolidated_report["warnings"]
    )


def test_department_count(consolidated_report):
    assert len(consolidated_report["department_summary"]) == 5


def test_component_count(consolidated_report):
    assert len(consolidated_report["component_summary"]) == 2


# ---------------------------------------------------------
# Empty Inventory Edge Cases
# ---------------------------------------------------------

def test_empty_lifecycle_inventory(inventory):
    empty = copy.deepcopy(inventory)
    empty["storage_resources"] = []

    report = generate_storage_lifecycle_report(
        inventory=empty
    )

    assert report["resource_count"] == 0
    assert report["monthly_savings"] == 0
    assert report["financial_integrity_verified"]


def test_empty_backup_inventory(inventory):
    empty = copy.deepcopy(inventory)
    empty["backup_resources"] = []

    report = generate_backup_optimization_report(
        inventory=empty
    )

    assert report["resource_count"] == 0
    assert report["monthly_savings"] == 0
    assert report["financial_integrity_verified"]


def test_empty_consolidated_inventory(inventory):
    empty = copy.deepcopy(inventory)

    empty["storage_resources"] = []
    empty["backup_resources"] = []

    report = generate_storage_optimization_report(
        inventory=empty
    )

    assert report["total_resource_count"] == 0
    assert report["current_monthly_cost"] == 0
    assert report["optimized_monthly_cost"] == 0
    assert report["monthly_savings"] == 0
    assert report["financial_integrity_verified"]