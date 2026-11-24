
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


st.set_page_config(
    page_title="Infrastructure Configuration Builder",
    page_icon="🏗️",
    layout="wide",
)

st.title("🏗️ Infrastructure Configuration Builder")
st.write(
    "Create, edit, duplicate, and manage hypothetical "
    "AWS infrastructure configurations."
)

initialize_database()


# --------------------------------------------------
# Resource Input Forms
# --------------------------------------------------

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
# Create Configuration
# --------------------------------------------------

st.subheader("Create New Configuration")

with st.form("create_configuration_form"):
    new_name = st.text_input(
        "Configuration Name",
        placeholder="Production Web Application",
    )

    new_description = st.text_area(
        "Description",
        placeholder="Infrastructure for a production application",
    )

    create_submitted = st.form_submit_button(
        "Create Configuration",
        type="primary",
    )

    if create_submitted:
        try:
            config_id = create_configuration(
                new_name,
                new_description,
            )

            st.session_state["selected_configuration_id"] = config_id
            st.success("Configuration created successfully.")
            st.rerun()

        except ValueError as error:
            st.error(str(error))


# --------------------------------------------------
# Saved Configurations
# --------------------------------------------------

st.divider()
st.subheader("Saved Configurations")

configurations = list_configurations()

if not configurations:
    st.info(
        "No configurations saved yet. "
        "Create your first configuration above."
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
    st.session_state["selected_configuration_id"] = configuration_ids[0]

selected_id = st.selectbox(
    "Select Configuration",
    configuration_ids,
    format_func=lambda config_id: (
        f"{config_lookup[config_id]['name']} "
        f"(ID: {config_id})"
    ),
    key="selected_configuration_id",
)

configuration = get_configuration(selected_id)

if configuration is None:
    st.error("Configuration could not be loaded.")
    st.stop()

st.caption(
    f"Created: {configuration['created_at']} | "
    f"Last Updated: {configuration['updated_at']}"
)


# --------------------------------------------------
# Configuration Management
# --------------------------------------------------

with st.expander("Edit Configuration Details"):
    with st.form(f"edit_configuration_{selected_id}"):
        edit_name = st.text_input(
            "Name",
            value=configuration["name"],
        )

        edit_description = st.text_area(
            "Description",
            value=configuration["description"],
        )

        if st.form_submit_button("Save Changes"):
            try:
                update_configuration(
                    selected_id,
                    edit_name,
                    edit_description,
                )

                st.success("Configuration updated.")
                st.rerun()

            except ValueError as error:
                st.error(str(error))


action_col1, action_col2 = st.columns(2)

with action_col1:
    if st.button(
        "Duplicate Configuration",
        use_container_width=True,
    ):
        new_id = duplicate_configuration(selected_id)

        st.session_state["pending_configuration_id"] = new_id

        st.rerun()

with action_col2:
    with st.popover(
        "Delete Configuration",
        use_container_width=True,
    ):
        st.warning(
            "This will permanently delete the configuration "
            "and all its resources."
        )

        if st.button(
            "Confirm Delete",
            type="primary",
        ):
            delete_configuration(selected_id)

            st.session_state["pending_configuration_id"] = None

            st.rerun()


# --------------------------------------------------
# Existing Resources
# --------------------------------------------------

st.divider()
st.subheader("Configured Resources")

resources = configuration["resources"]

if resources:
    resource_rows = []

    for resource in resources:
        resource_rows.append({
            "Resource ID": resource["id"],
            "Service": resource["service"],
            "Region": resource["region"],
            "Resource Type": resource["resource_type"],
            "Quantity": resource["quantity"],
            "Parameters": str(resource["parameters"]),
        })

    st.dataframe(
        pd.DataFrame(resource_rows),
        use_container_width=True,
        hide_index=True,
    )

    st.metric(
        "Total Resource Units",
        sum(resource["quantity"] for resource in resources),
    )

else:
    st.info(
        "This configuration has no resources. "
        "Add one below."
    )



# --------------------------------------------------
# Add Resource
# --------------------------------------------------

st.divider()
st.subheader("Add Cloud Resource")

# Service selector must remain outside the form
# so changing the service immediately reruns the page.

service = st.selectbox(
    "AWS Service",
    sorted(SUPPORTED_SERVICES),
    index=sorted(SUPPORTED_SERVICES).index("AmazonEC2"),
    key=f"add_service_{selected_id}",
)

with st.form(f"add_resource_form_{selected_id}_{service}"):

    region = st.selectbox(
        "AWS Region",
        REGIONS,
        key=f"add_region_{selected_id}_{service}",
    )

    quantity = st.number_input(
        "Resource Quantity",
        min_value=1,
        value=1,
        step=1,
        key=f"add_quantity_{selected_id}_{service}",
    )

    st.markdown("#### Service Configuration")

    resource_type, parameters = resource_fields(
        service,
        prefix=f"add_{selected_id}_{service}",
    )

    submitted = st.form_submit_button(
        "Add Resource",
        type="primary",
    )

    if submitted:
        try:
            add_resource(
                configuration_id=selected_id,
                service=service,
                region=region,
                resource_type=resource_type,
                quantity=quantity,
                parameters=parameters,
            )

            st.success("Resource added successfully.")
            st.rerun()

        except ValueError as error:
            st.error(str(error))


# --------------------------------------------------
# Edit or Delete Resources
# --------------------------------------------------

if resources:
    st.divider()
    st.subheader("Manage Existing Resources")

    resource_lookup = {
        resource["id"]: resource
        for resource in resources
    }

    selected_resource_id = st.selectbox(
        "Select Resource",
        list(resource_lookup),
        format_func=lambda resource_id: (
            f"#{resource_id} - "
            f"{resource_lookup[resource_id]['service']} - "
            f"{resource_lookup[resource_id]['resource_type']}"
        ),
        key=f"manage_resource_{selected_id}",
    )

    selected_resource = resource_lookup[selected_resource_id]

    # Service selector outside the form
    edit_service = st.selectbox(
        "AWS Service",
        sorted(SUPPORTED_SERVICES),
        index=sorted(SUPPORTED_SERVICES).index(
            selected_resource["service"]
        ),
        key=f"edit_service_{selected_resource_id}",
    )

    with st.form(
        f"edit_resource_form_{selected_resource_id}_{edit_service}"
    ):

        edit_region = st.selectbox(
            "AWS Region",
            REGIONS,
            index=(
                REGIONS.index(selected_resource["region"])
                if selected_resource["region"] in REGIONS
                else 0
            ),
            key=f"edit_region_{selected_resource_id}",
        )

        edit_quantity = st.number_input(
            "Resource Quantity",
            min_value=1,
            value=selected_resource["quantity"],
            step=1,
            key=f"edit_quantity_{selected_resource_id}",
        )

        st.markdown("#### Resource Configuration")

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

        if st.form_submit_button("Save Resource Changes"):
            try:
                update_resource(
                    resource_id=selected_resource_id,
                    service=edit_service,
                    region=edit_region,
                    resource_type=edit_type,
                    quantity=edit_quantity,
                    parameters=edit_parameters,
                )

                st.success("Resource updated.")
                st.rerun()

            except ValueError as error:
                st.error(str(error))

    with st.popover("Delete Selected Resource"):
        st.warning(
            "Are you sure you want to delete this resource?"
        )

        if st.button(
            "Confirm Resource Deletion",
            key=f"delete_resource_{selected_resource_id}",
        ):
            delete_resource(selected_resource_id)
            st.rerun()


# --------------------------------------------------
# Configuration Summary
# --------------------------------------------------

st.divider()
st.subheader("Configuration Summary")

st.write(
    f"**Configuration:** {configuration['name']}"
)

st.write(
    f"**Description:** "
    f"{configuration['description'] or 'None'}"
)

st.write(
    f"**Resource Entries:** {len(resources)}"
)

st.write(
    f"**Total Resource Units:** "
    f"{sum(resource['quantity'] for resource in resources)}"
)

st.caption(
    "Configurations represent hypothetical infrastructure. "
    "No AWS resources are deployed or billed by this module. "
    "Cost estimation will be implemented in Module 4."
)