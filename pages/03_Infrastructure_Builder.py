"""Infrastructure configuration management workspace."""

import pandas as pd
import streamlit as st

from services.configuration_service import (
    initialize_database,
    create_configuration,
    list_configurations,
    get_configuration,
    update_configuration,
    delete_configuration,
    add_resource,
    update_resource,
    delete_resource,
    duplicate_configuration,
    SUPPORTED_SERVICES,
)

from services.ui_theme import page_header

st.set_page_config(
    page_title="Cloud FinOps | Infrastructure Builder",
    layout="wide",
)

page_header(
    title="Infrastructure builder",
    description=(
        "Design, configure and manage cloud infrastructure "
        "for cost planning and analysis."
    ),
    section="Infrastructure planning / Infrastructure builder",
)

initialize_database()

SERVICE_NAMES = {
    "AmazonEC2": "Amazon EC2",
    "AmazonS3": "Amazon S3",
    "AWSLambda": "AWS Lambda",
    "AmazonDynamoDB": "Amazon DynamoDB",
    "AmazonRDS": "Amazon RDS",
}


def service_name(service):
    return SERVICE_NAMES.get(service, service)


def notify(message):
    st.session_state["builder_notification"] = message
    st.rerun()


if "builder_notification" in st.session_state:
    st.toast(
        st.session_state.pop("builder_notification"),
        icon=":material/check_circle:",
    )


REGIONS = [
    "us-east-1",
    "us-east-2",
    "us-west-1",
    "us-west-2",
    "eu-west-1",
    "eu-central-1",
    "ap-southeast-1",
]

EC2_TYPES = [
    "t3.micro",
    "m5.large",
    "c5.large",
]

RDS_TYPES = [
    "db.t3.micro",
    "db.t3.small",
    "db.m5.large",
]


def resource_fields(service, prefix, existing=None):
    """
    Render service-specific resource inputs.

    Returns resource_type and parameters.
    """

    existing = existing or {}
    parameters = existing.get("parameters", {})
    current_type = existing.get("resource_type", "")

    if service == "AmazonEC2":
        instance_type = st.selectbox(
            "EC2 Instance Type",
            EC2_TYPES,
            index=(
                EC2_TYPES.index(current_type)
                if current_type in EC2_TYPES
                else 0
            ),
            key=f"{prefix}_ec2_type",
        )

        hours = st.number_input(
            "Hours per Month",
            min_value=0,
            max_value=744,
            value=int(parameters.get("hours_per_month", 730)),
            key=f"{prefix}_ec2_hours",
        )

        operating_system = st.selectbox(
            "Operating System",
            ["Linux", "Windows"],
            index=(
                1 if parameters.get("operating_system") == "Windows"
                else 0
            ),
            key=f"{prefix}_ec2_os",
        )

        return instance_type, {
            "hours_per_month": hours,
            "operating_system": operating_system,
        }

    if service == "AmazonS3":
        storage_class = st.selectbox(
            "Storage Class",
            ["STANDARD", "STANDARD_IA", "GLACIER"],
            index=(
                ["STANDARD", "STANDARD_IA", "GLACIER"].index(current_type)
                if current_type in ["STANDARD", "STANDARD_IA", "GLACIER"]
                else 0
            ),
            key=f"{prefix}_s3_class",
        )

        storage_gb = st.number_input(
            "Storage per Resource (GB)",
            min_value=0.0,
            value=float(parameters.get("storage_gb", 100.0)),
            step=10.0,
            key=f"{prefix}_s3_storage",
        )

        requests = st.number_input(
            "Monthly Requests per Resource",
            min_value=0,
            value=int(parameters.get("monthly_requests", 10000)),
            step=1000,
            key=f"{prefix}_s3_requests",
        )

        return storage_class, {
            "storage_gb": storage_gb,
            "monthly_requests": requests,
        }

    if service == "AWSLambda":
        runtime = st.selectbox(
            "Lambda Runtime",
            ["python3.12", "nodejs20.x", "java21"],
            index=(
                ["python3.12", "nodejs20.x", "java21"].index(current_type)
                if current_type in ["python3.12", "nodejs20.x", "java21"]
                else 0
            ),
            key=f"{prefix}_lambda_runtime",
        )

        invocations = st.number_input(
            "Monthly Invocations per Function",
            min_value=0,
            value=int(parameters.get("monthly_invocations", 100000)),
            step=10000,
            key=f"{prefix}_lambda_invocations",
        )

        memory = st.selectbox(
            "Memory (MB)",
            [128, 256, 512, 1024, 2048],
            index=(
                [128, 256, 512, 1024, 2048].index(
                    parameters.get("memory_mb", 512)
                )
                if parameters.get("memory_mb", 512)
                in [128, 256, 512, 1024, 2048]
                else 2
            ),
            key=f"{prefix}_lambda_memory",
        )

        duration = st.number_input(
            "Average Execution Duration (ms)",
            min_value=1,
            value=int(parameters.get("duration_ms", 200)),
            key=f"{prefix}_lambda_duration",
        )

        return runtime, {
            "monthly_invocations": invocations,
            "memory_mb": memory,
            "duration_ms": duration,
        }

    if service == "AmazonDynamoDB":
        billing_mode = st.selectbox(
            "Billing Mode",
            ["PAY_PER_REQUEST", "PROVISIONED"],
            index=(
                1 if current_type == "PROVISIONED"
                else 0
            ),
            key=f"{prefix}_dynamodb_mode",
        )

        storage_gb = st.number_input(
            "Table Storage (GB)",
            min_value=0.0,
            value=float(parameters.get("storage_gb", 20.0)),
            key=f"{prefix}_dynamodb_storage",
        )

        reads = st.number_input(
            "Monthly Read Requests",
            min_value=0,
            value=int(parameters.get("monthly_reads", 100000)),
            key=f"{prefix}_dynamodb_reads",
        )

        writes = st.number_input(
            "Monthly Write Requests",
            min_value=0,
            value=int(parameters.get("monthly_writes", 50000)),
            key=f"{prefix}_dynamodb_writes",
        )

        st.caption(
            "Read and write values represent request counts. "
            "Provisioned capacity units will require separate "
            "assumptions in the cost estimator."
        )

        return billing_mode, {
            "storage_gb": storage_gb,
            "monthly_reads": reads,
            "monthly_writes": writes,
        }

    if service == "AmazonRDS":
        instance_type = st.selectbox(
            "RDS Instance Type",
            RDS_TYPES,
            index=(
                RDS_TYPES.index(current_type)
                if current_type in RDS_TYPES
                else 0
            ),
            key=f"{prefix}_rds_type",
        )

        hours = st.number_input(
            "Hours per Month",
            min_value=0,
            max_value=744,
            value=int(parameters.get("hours_per_month", 730)),
            key=f"{prefix}_rds_hours",
        )

        storage_gb = st.number_input(
            "Allocated Storage (GB)",
            min_value=0.0,
            value=float(parameters.get("storage_gb", 100.0)),
            key=f"{prefix}_rds_storage",
        )

        engine = st.selectbox(
            "Database Engine",
            ["PostgreSQL", "MySQL"],
            index=(
                1 if parameters.get("engine") == "MySQL"
                else 0
            ),
            key=f"{prefix}_rds_engine",
        )

        return instance_type, {
            "hours_per_month": hours,
            "storage_gb": storage_gb,
            "engine": engine,
        }

    return "Unknown", {}



# --------------------------------------------------
# Configuration workspace
# --------------------------------------------------

configurations = list_configurations()

with st.container(border=True):

    st.subheader("Infrastructure workspace")
    st.caption(
        "Select an existing configuration or create "
        "a new infrastructure plan."
    )

    selector_col, create_col = st.columns([3, 1])

    with create_col:
        with st.popover(
            "New configuration",
            icon=":material/add:",
            width="stretch",
        ):
            with st.form("create_configuration_form"):
                new_name = st.text_input(
                    "Configuration name",
                    placeholder="Production Web Application",
                )

                new_description = st.text_area(
                    "Description",
                    placeholder="Describe the infrastructure plan",
                )

                if st.form_submit_button(
                    "Create configuration",
                    type="primary",
                    width="stretch",
                ):
                    try:
                        config_id = create_configuration(
                            new_name,
                            new_description,
                        )

                        st.session_state[
                            "pending_configuration_id"
                        ] = config_id

                        notify("Configuration created.")

                    except ValueError as error:
                        st.error(str(error))

    if not configurations:
        with selector_col:
            st.info(
                "No saved configurations. "
                "Create a configuration to begin."
            )
        st.stop()

    config_lookup = {
        config["id"]: config
        for config in configurations
    }

    configuration_ids = list(config_lookup)

    if "pending_configuration_id" in st.session_state:
        st.session_state["selected_configuration_id"] = (
            st.session_state.pop("pending_configuration_id")
        )

    if (
        st.session_state.get("selected_configuration_id")
        not in configuration_ids
    ):
        st.session_state["selected_configuration_id"] = (
            configuration_ids[0]
        )

    with selector_col:
        selected_id = st.selectbox(
            "Saved configuration",
            configuration_ids,
            format_func=lambda config_id: (
                config_lookup[config_id]["name"]
            ),
            key="selected_configuration_id",
        )

    configuration = get_configuration(selected_id)

    if configuration is None:
        st.error("Configuration could not be loaded.")
        st.stop()

    st.markdown(
        configuration["description"]
        or "No description provided."
    )

    st.caption(
        f"Configuration #{selected_id} · "
        f"Last updated: {configuration['updated_at']}"
    )

    edit_col, duplicate_col, delete_col = st.columns(3)

    with edit_col:
        with st.popover(
            "Edit details",
            icon=":material/edit:",
            width="stretch",
        ):
            with st.form(f"edit_configuration_{selected_id}"):
                edit_name = st.text_input(
                    "Name",
                    value=configuration["name"],
                )

                edit_description = st.text_area(
                    "Description",
                    value=configuration["description"],
                )

                if st.form_submit_button(
                    "Save changes",
                    type="primary",
                    width="stretch",
                ):
                    try:
                        update_configuration(
                            selected_id,
                            edit_name,
                            edit_description,
                        )

                        notify("Configuration updated.")

                    except ValueError as error:
                        st.error(str(error))

    with duplicate_col:
        if st.button(
            "Duplicate",
            icon=":material/content_copy:",
            width="stretch",
        ):
            new_id = duplicate_configuration(selected_id)

            st.session_state[
                "pending_configuration_id"
            ] = new_id

            notify("Configuration duplicated.")

    with delete_col:
        with st.popover(
            "Delete",
            icon=":material/delete:",
            width="stretch",
        ):
            st.warning(
                "This permanently deletes the configuration "
                "and all its resources."
            )

            if st.button(
                "Confirm deletion",
                key=f"delete_configuration_{selected_id}",
                type="primary",
                width="stretch",
            ):
                delete_configuration(selected_id)

                st.session_state[
                    "pending_configuration_id"
                ] = None

                notify("Configuration deleted.")


# --------------------------------------------------
# Infrastructure overview
# --------------------------------------------------

resources = configuration["resources"]

total_units = sum(
    resource["quantity"]
    for resource in resources
)

unique_services = len({
    resource["service"]
    for resource in resources
})

unique_regions = len({
    resource["region"]
    for resource in resources
})

a, b, c, d = st.columns(4)

a.metric("Resource entries", len(resources))
b.metric("Total resource units", total_units)
c.metric("Cloud services", unique_services)
d.metric("AWS regions", unique_regions)


# --------------------------------------------------
# Resource management tabs
# --------------------------------------------------

inventory_tab, add_tab, manage_tab = st.tabs([
    "Resource inventory",
    "Add resource",
    "Manage resources",
])


# --------------------------------------------------
# Resource inventory
# --------------------------------------------------

with inventory_tab:

    with st.container(border=True):

        st.subheader("Resource inventory")

        st.caption(
            "Infrastructure components included in "
            "the selected configuration."
        )

        if resources:

            resource_rows = []

            for resource in resources:
                resource_rows.append({
                    "ID": resource["id"],
                    "Service": service_name(resource["service"]),
                    "Region": resource["region"],
                    "Resource type": resource["resource_type"],
                    "Quantity": resource["quantity"],
                    "Parameters": " · ".join(
                        f"{key.replace('_', ' ').title()}: {value}"
                        for key, value
                        in resource["parameters"].items()
                    ),
                })

            st.dataframe(
                pd.DataFrame(resource_rows),
                width="stretch",
                hide_index=True,
            )

        else:
            st.info(
                "This configuration has no resources. "
                "Use the Add resource tab to get started."
            )

    if resources:

        left, right = st.columns(2)

        with left:
            with st.container(border=True):

                st.subheader("Service distribution")

                service_summary = (
                    pd.DataFrame(resource_rows)
                    .groupby("Service")["Quantity"]
                    .sum()
                    .sort_values(ascending=False)
                )

                st.bar_chart(
                    service_summary,
                    color="#4774B6",
                )

        with right:
            with st.container(border=True):

                st.subheader("Regional distribution")

                region_summary = (
                    pd.DataFrame(resource_rows)
                    .groupby("Region")["Quantity"]
                    .sum()
                    .reset_index()
                )

                st.dataframe(
                    region_summary,
                    hide_index=True,
                    width="stretch",
                    column_config={
                        "Region": "AWS region",
                        "Quantity": "Resource units",
                    },
                )


# --------------------------------------------------
# Add cloud resource
# --------------------------------------------------

with add_tab:

    with st.container(border=True):

        st.subheader("Add cloud resource")

        st.caption(
            "Choose a cloud service and define its "
            "capacity, usage and deployment region."
        )

        service = st.selectbox(
            "Cloud service",
            sorted(SUPPORTED_SERVICES),
            index=sorted(SUPPORTED_SERVICES).index(
                "AmazonEC2"
            ),
            format_func=service_name,
            key=f"add_service_{selected_id}",
        )

        with st.form(
            f"add_resource_form_{selected_id}_{service}"
        ):

            region_col, quantity_col = st.columns(2)

            with region_col:
                region = st.selectbox(
                    "AWS region",
                    REGIONS,
                    key=f"add_region_{selected_id}_{service}",
                )

            with quantity_col:
                quantity = st.number_input(
                    "Resource quantity",
                    min_value=1,
                    value=1,
                    step=1,
                    key=f"add_quantity_{selected_id}_{service}",
                )

            st.markdown("**Service configuration**")

            resource_type, parameters = resource_fields(
                service,
                prefix=f"add_{selected_id}_{service}",
            )

            if st.form_submit_button(
                "Add resource",
                type="primary",
                icon=":material/add:",
            ):
                try:
                    add_resource(
                        configuration_id=selected_id,
                        service=service,
                        region=region,
                        resource_type=resource_type,
                        quantity=quantity,
                        parameters=parameters,
                    )

                    notify("Resource added successfully.")

                except ValueError as error:
                    st.error(str(error))


# --------------------------------------------------
# Manage existing resources
# --------------------------------------------------

with manage_tab:

    with st.container(border=True):

        st.subheader("Manage resources")

        st.caption(
            "Modify resource specifications or remove "
            "components from the configuration."
        )

        if not resources:

            st.info("No resources are available to manage.")

        else:

            resource_lookup = {
                resource["id"]: resource
                for resource in resources
            }

            selected_resource_id = st.selectbox(
                "Select resource",
                list(resource_lookup),
                format_func=lambda resource_id: (
                    f"#{resource_id} · "
                    f"{service_name(resource_lookup[resource_id]['service'])} · "
                    f"{resource_lookup[resource_id]['resource_type']}"
                ),
                key=f"manage_resource_{selected_id}",
            )

            selected_resource = resource_lookup[
                selected_resource_id
            ]

            edit_service = st.selectbox(
                "Cloud service",
                sorted(SUPPORTED_SERVICES),
                index=sorted(SUPPORTED_SERVICES).index(
                    selected_resource["service"]
                ),
                format_func=service_name,
                key=f"edit_service_{selected_resource_id}",
            )

            with st.form(
                f"edit_resource_form_"
                f"{selected_resource_id}_{edit_service}"
            ):

                region_col, quantity_col = st.columns(2)

                with region_col:
                    edit_region = st.selectbox(
                        "AWS region",
                        REGIONS,
                        index=(
                            REGIONS.index(
                                selected_resource["region"]
                            )
                            if selected_resource["region"]
                            in REGIONS
                            else 0
                        ),
                        key=f"edit_region_{selected_resource_id}",
                    )

                with quantity_col:
                    edit_quantity = st.number_input(
                        "Resource quantity",
                        min_value=1,
                        value=selected_resource["quantity"],
                        step=1,
                        key=f"edit_quantity_{selected_resource_id}",
                    )

                st.markdown("**Service configuration**")

                edit_type, edit_parameters = resource_fields(
                    edit_service,
                    prefix=(
                        f"edit_{selected_resource_id}_{edit_service}"
                    ),
                    existing=(
                        selected_resource
                        if edit_service == selected_resource["service"]
                        else None
                    ),
                )

                if st.form_submit_button(
                    "Save resource changes",
                    type="primary",
                    icon=":material/save:",
                ):
                    try:
                        update_resource(
                            resource_id=selected_resource_id,
                            service=edit_service,
                            region=edit_region,
                            resource_type=edit_type,
                            quantity=edit_quantity,
                            parameters=edit_parameters,
                        )

                        notify("Resource updated.")

                    except ValueError as error:
                        st.error(str(error))

            with st.popover(
                "Delete resource",
                icon=":material/delete:",
            ):
                st.warning(
                    "This permanently removes the selected "
                    "resource from the configuration."
                )

                if st.button(
                    "Confirm resource deletion",
                    key=f"delete_resource_{selected_resource_id}",
                    type="primary",
                ):
                    delete_resource(selected_resource_id)
                    notify("Resource deleted.")


# --------------------------------------------------
# Configuration metadata
# --------------------------------------------------

with st.expander("Configuration details"):

    st.write(f"**Name:** {configuration['name']}")

    st.write(
        f"**Description:** "
        f"{configuration['description'] or 'None'}"
    )

    st.write(f"**Created:** {configuration['created_at']}")

    st.write(f"**Updated:** {configuration['updated_at']}")

    st.write(f"**Resource entries:** {len(resources)}")

    st.write(f"**Total resource units:** {total_units}")

st.caption(
    "Configurations represent hypothetical infrastructure "
    "stored locally in SQLite. No AWS resources are "
    "deployed or billed by this module. Use the Cost "
    "Estimator to calculate projected expenditure."
)
