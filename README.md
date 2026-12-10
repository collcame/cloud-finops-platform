# Intelligent Cloud FinOps Platform

A comprehensive cloud financial management and infrastructure optimization platform built with Python, Streamlit and the Floci AWS emulator.

The platform combines cloud pricing discovery, financial analytics, infrastructure planning, workload simulation, budget management and risk-aware optimization within a unified interactive dashboard.

## Project Information

| Field | Details |
|---|---|
| Developer | Cameron Collins |
| Institution | Sheridan College |
| Course | Cloud Economics |
| Academic Term | Fall 2026 |
| Cloud Provider | Amazon Web Services (AWS) |
| Cloud Emulator | Floci |
| Functional Modules | 13 |
| Automated Tests Passed | 1,427 |
| Current Release | v1.1.0 |
| Dashboard Pages | 14 |
| Automated Dashboard Smoke Tests | 14/14 Passed |
| Deployment Status | Operational |
| Development Status | Feature Complete |

## Business Objectives

The platform is designed to help organizations:

- Understand historical and projected cloud expenditure.
- Estimate infrastructure costs before deployment.
- Compare alternative cloud pricing models.
- Evaluate infrastructure requirements under changing workload demand.
- Identify underutilized and overutilized resources.
- Monitor departmental budgets and forecast expenditure.
- Improve resource tagging and financial accountability.
- Optimize scaling, storage lifecycle and backup strategies.
- Generate actionable cost optimization recommendations.
- Communicate financial results through interactive dashboards and downloadable reports.

The primary demonstration scenario represents an organization experiencing increasing cloud costs, with a monthly budget of $5,000 USD and a required cost reduction of at least 15%.

## Demonstration Results

The integrated optimization engine evaluates infrastructure changes according to financial benefit, implementation risk and modeled operational requirements.

The following results represent the demonstration scenario using a maximum implementation risk of Medium.

| Financial Metric | Result |
|---|---:|
| Monthly Cloud Budget | $5,000.00 |
| Baseline Monthly Cost | $5,290.53 |
| Optimized Monthly Cost | $3,520.55 |
| Monthly Savings | $1,769.98 |
| Annual Recurring Savings | $21,239.77 |
| One-Time Implementation Costs | $115.00 |
| First-Year Net Savings | $21,124.77 |
| Cost Reduction | 33.46% |
| Required Cost Reduction | 15.00% |
| Remaining Monthly Budget | $1,479.45 |
| Selected Optimization Recommendations | 7 |

The modeled optimization scenario exceeds the required cost reduction and brings projected expenditure below the monthly budget.

These figures are demonstration estimates rather than actual production AWS expenditure or guaranteed savings.

## Functional Modules

| Module | Name | Capabilities |
|---:|---|---|
| 01 | Cloud Service Pricing Explorer | AWS-compatible pricing discovery, service comparison and resource pricing |
| 02 | Cloud Cost Explorer | Historical expenditure, regional analysis, departmental analysis and period comparisons |
| 03 | Infrastructure Configuration Builder | Persistent infrastructure configurations and resource management |
| 04 | Infrastructure Cost Estimator | Hourly, daily, monthly and annual infrastructure cost estimates |
| 05 | Pricing Model Comparison | On-Demand, Reserved Instances, Savings Plans and Spot comparisons |
| 06 | Cloud Workload Simulator | Normal, peak, seasonal and spike workload simulations |
| 07 | Intelligent Cost Optimization Engine | Prioritized recommendations, risk filtering and savings aggregation |
| 08 | Cost Reporting and Visualization | Financial dashboards, management reports, PDF and CSV exports |
| 09 | Cloud Budget Management | Departmental budgets, spending alerts and expenditure forecasting |
| 10 | Resource Utilization and Rightsizing | CPU and memory analysis, utilization classification and rightsizing |
| 11 | Cost Allocation and Tagging | Tagging compliance, cost allocation, showback and chargeback |
| 12 | Scaling Cost Analysis | Fixed capacity, reactive scaling and scheduled scaling comparisons |
| 13 | Storage Lifecycle and Backup Optimization | Storage tiering, lifecycle policies, backup retention and recovery constraints |

All 13 modules are accessible through the Streamlit homepage and navigation sidebar.

## Key Features

### Financial Intelligence

- AWS-compatible pricing retrieval through Floci.
- Historical cost analysis using emulator and synthetic billing data.
- Service, region, department and project-level financial analysis.
- Spending trends and reporting-period comparisons.
- Downloadable financial reports.

### Infrastructure Planning

- Persistent infrastructure configuration management.
- Resource-level cost estimation.
- Multiple cloud pricing model comparisons.
- Workload demand and capacity simulation.
- Configurable infrastructure assumptions.

### Financial Governance

- Departmental and organization-wide budget management.
- Budget utilization and expenditure forecasting.
- Threshold-based budget alerts.
- Resource tagging and compliance analysis.
- Direct and proportional cost allocation.
- Departmental showback and chargeback.

### Infrastructure Optimization

- Resource rightsizing.
- Commitment-based pricing recommendations.
- Spot instance suitability analysis.
- Serverless memory optimization.
- Fixed, reactive and scheduled scaling comparisons.
- Storage lifecycle optimization.
- Backup retention and recovery analysis.
- Risk-aware recommendation selection.
- Conflict-aware savings aggregation.

## Technical Architecture

```mermaid
flowchart TD
    U[User] --> UI[Streamlit Dashboard]
    UI --> S[Python Service Layer]
    S --> F[Boto3 Integration]
    F --> E[Floci AWS Emulator]
    S --> DB[(SQLite Database)]
    S --> D[CSV and JSON Datasets]
    S --> A[Financial and Optimization Models]
    A --> R[PDF and CSV Reporting]
    R --> UI
```

The application separates presentation, business logic, cloud integration, persistence and reporting into dedicated components.

| Layer | Technology |
|---|---|
| Presentation | Streamlit, Plotly |
| Business Logic | Python |
| Cloud Integration | Boto3, Floci |
| Data Processing | Pandas, NumPy |
| Data Validation | Pydantic and application validation |
| Persistence | SQLite, CSV, JSON |
| Reporting | ReportLab, Pandas |
| Automated Testing | Pytest |
| Cloud Emulation | Docker |
| Version Control | Git, GitHub |

## User Interface Architecture

Version 1.1.0 introduces a comprehensive redesign of the
homepage and all 13 functional modules.

The redesigned interface emphasizes financial clarity,
consistent navigation and progressive disclosure of
configuration options and analytical results.

### Interface Design

- Centralized navigation organized by functional category.
- Consistent page headings and section hierarchy.
- Reusable financial metric cards.
- Restrained financial dashboard color palette.
- Consistent Plotly chart styling.
- Tab-based organization of analytical results.
- Collapsible configuration panels.
- Reduced visual clutter and unnecessary scrolling.
- Accessible methodology, assumptions and export controls.

### Presentation Components

| Component | Responsibility |
|---|---|
| app.py | Application entry point and centralized navigation |
| overview.py | Executive financial overview and homepage |
| services/ui_theme.py | Shared styling and visualization helpers |
| .streamlit/config.toml | Streamlit theme configuration |
| pages/ | Individual functional module interfaces |

The redesign retains the existing financial models,
service-layer functionality, persistence mechanisms and
AWS-compatible emulator integration.

All 1,427 regression tests and all 14 dashboard smoke
tests passed following the redesign.

## Repository Structure

```text
cloud-finops-platform/
|
|-- app.py
|-- overview.py
|-- Dockerfile
|-- docker-compose.yml
|-- docker-compose.preview.yml
|-- .dockerignore
|-- requirements.txt
|-- .env.example
|-- .gitignore
|
|-- .streamlit/
|   |-- config.toml
|
|-- pages/
|   |-- 01_Pricing_Explorer.py
|   |-- 02_Cost_Explorer.py
|   |-- 03_Infrastructure_Builder.py
|   |-- 04_Cost_Estimator.py
|   |-- 05_Pricing_Model_Comparison.py
|   |-- 06_Workload_Simulator.py
|   |-- 07_Cost_Optimization.py
|   |-- 08_Cost_Reporting.py
|   |-- 09_Budget_Management.py
|   |-- 10_Resource_Utilization.py
|   |-- 11_Cost_Allocation.py
|   |-- 12_Scaling_Cost_Analysis.py
|   |-- 13_Storage_Optimization.py
|
|-- services/
|   |-- ui_theme.py
|   |-- floci_client.py
|   |-- pricing_service.py
|   |-- cost_service.py
|   |-- configuration_service.py
|   |-- estimation_service.py
|   |-- pricing_model_service.py
|   |-- workload_service.py
|   |-- optimization_service.py
|   |-- optimization_engine.py
|   |-- reporting_service.py
|   |-- pdf_report_service.py
|   |-- budget_service.py
|   |-- utilization_service.py
|   |-- tagging_service.py
|   |-- scaling_service.py
|   |-- storage_service.py
|
|-- data/
|   |-- pricing/
|   |-- sample_billing.csv
|   |-- sample_utilization.csv
|   |-- JSON assumptions and resource datasets
|
|-- scripts/
|   |-- generate_billing_data.py
|   |-- generate_utilization_data.py
|   |-- seed_configurations.py
|   |-- seed_budgets.py
|   |-- seed_floci_budgets.py
|   |-- seed_floci_resources.py
|
|-- tests/
|   |-- 14 automated test files
|
|-- docs/
|   |-- FLOCI_COMPATIBILITY.md
|
|-- reports/
|   |-- Cloud_FinOps_Management_Report_FINAL.pdf
|
|-- screenshots/
|   |-- 14 dashboard screenshots
|
|-- README.md
```

Local SQLite databases, virtual environments and dynamically
generated reports are runtime artifacts rather than required
source files. The finalized academic management report is
included separately as project documentation.

## Installation and Setup

### Prerequisites

- Python 3.12
- Git
- Docker with a running Docker engine
- Internet access for initial dependency and container image downloads

The original development environment uses Python 3.12.6 on Windows with Docker Desktop.

### 1. Clone the Repository

```bash
git clone https://github.com/collcame/cloud-finops-platform.git
cd cloud-finops-platform
```

### 2. Create a Python Virtual Environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Start the Floci AWS Emulator

The platform was developed using the following Floci container image:

```text
floci/floci:latest-compat
```

For a new local installation:

```bash
docker pull floci/floci:latest-compat
docker run -d --name floci -p 127.0.0.1:4566:4566 floci/floci:latest-compat
```

If the container already exists, start it instead:

```bash
docker start floci
```

Verify the container status:

```bash
docker ps
```

Wait until the emulator is ready before running the initialization scripts.

The default local emulator endpoint is:

```text
http://localhost:4566
```

The latest-compat image tag is mutable. Future emulator versions may behave differently from the development environment.

### 5. Configure Environment Variables

The application loads environment variables through python-dotenv.

Create a local `.env` file with the following configuration:

```dotenv
FLOCI_ENDPOINT=http://localhost:4566
AWS_DEFAULT_REGION=us-east-1
AWS_ACCESS_KEY_ID=test
AWS_SECRET_ACCESS_KEY=test
```

These are local emulator credentials and must not be replaced with production AWS credentials.

The application also provides equivalent defaults in `services/floci_client.py`.

### 6. Verify Floci Connectivity

```bash
python -m pytest tests/test_floci_connection.py -v
```

The pricing integration is expected to discover the supported Amazon EC2, Amazon S3 and AWS Lambda pricing services.

### 7. Initialize Demonstration Data

The repository includes the synthetic billing, utilization and resource datasets required by the analytical modules.

Initialize the local infrastructure configurations and departmental budgets:

```bash
python -m scripts.seed_configurations
python -m scripts.seed_budgets
```

Provision the native Floci demonstration budgets and tagged EC2 resource:

```bash
python -m scripts.seed_floci_budgets
python -m scripts.seed_floci_resources
```

The seeding scripts are designed to avoid creating duplicate demonstration records during repeated execution.

The native resource provisioning script preserves existing resource tags rather than overwriting them.

Resource tagging demonstration data is initialized through the application's tagging functionality.

### 8. Launch the Application

```bash
python -m streamlit run app.py
```

Open the dashboard in a web browser:

```text
http://localhost:8501
```

Use the homepage or sidebar to navigate between the 13 functional modules.

## Suggested Demonstration Workflow

1. Open the homepage and review the executive financial summary.
2. Explore cloud service pricing through Module 01.
3. Analyze historical expenditure through Module 02.
4. Create an infrastructure configuration through Module 03.
5. Estimate infrastructure costs through Module 04.
6. Compare pricing strategies through Module 05.
7. Simulate workload demand through Module 06.
8. Evaluate optimization recommendations through Module 07.
9. Review financial reports through Module 08.
10. Monitor departmental budgets through Module 09.
11. Analyze resource utilization through Module 10.
12. Review tagging compliance and cost allocation through Module 11.
13. Compare scaling strategies through Module 12.
14. Evaluate storage and backup optimization through Module 13.

The integrated optimization scenario can be demonstrated using the Medium implementation risk setting.

## Data Sources

The platform distinguishes three primary categories of financial and operational data.

### Floci AWS Emulator

Floci provides locally accessible AWS-compatible APIs for supported cloud operations.

The application retrieves available pricing and billing information through Boto3.

Native emulator resources and budgets can also be provisioned using the included initialization scripts.

### Synthetic Demonstration Data

Synthetic datasets support reproducible financial and operational analysis without requiring production AWS resources.

| Dataset | Scope |
|---|---|
| Historical Billing | 2,520 records across 180 days |
| Billing Departments | 5 departments |
| Billing Resources | 14 resources |
| Billing Regions | 2 regions |
| Resource Utilization | 5,760 hourly observations |
| Utilization Resource Groups | 8 groups representing 64 instances |
| Workload Scenarios | Normal, Peak, Seasonal and Spike |
| Storage Resources | 6 storage resource groups |
| Backup Resources | 5 backup resource groups |

Synthetic observations do not represent measurements collected from a production environment.

### Illustrative Pricing Assumptions

Documented JSON configuration files provide illustrative pricing rates, discounts and operational assumptions for cost components that are unavailable through the emulator.

These assumptions support reproducible analysis and should not be interpreted as current AWS price quotations.

## Floci Compatibility

The following AWS-compatible operations were verified during development.

| Service | Operation | Verification |
|---|---|---|
| Pricing | DescribeServices | Successful |
| Pricing | GetProducts | Successful |
| Cost Explorer | GetCostAndUsage | Successful |
| Budgets | DescribeBudgets | Successful |
| Budgets | CreateBudget | Successful |
| Budgets | DescribeBudget | Successful |
| Budgets | DeleteBudget | Successful |
| EC2 | RunInstances | Successful |
| EC2 | DescribeInstances | Successful |
| EC2 | CreateTags | Successful |
| EC2 | DescribeTags | Successful |

The native budget initialization provisions five departmental budgets with a combined monthly allocation of $7,000.

The native EC2 demonstration resource contains the following tags:

- Name
- Department
- Project
- Environment
- Owner
- CostCenter

Native budget creation, budget retrieval, resource provisioning and resource tagging have been verified.

Automatic tag-based billing attribution, native budget spending updates and notification delivery have not been verified.

The analytical budget and tagging modules therefore use separate SQLite-backed governance functionality and synthetic billing data.

## Pricing and Financial Assumptions

- Financial values are expressed in USD.
- The default pricing region is us-east-1.
- Monthly infrastructure estimates generally use 730 operating hours where applicable.
- Workload and utilization simulations use documented observation periods.
- Reserved Instance, Savings Plan and Spot discounts are illustrative.
- Annual recurring savings exclude one-time implementation costs.
- First-year net savings account for modeled implementation costs.
- Taxes, support plans and other unmodeled charges are excluded unless explicitly included in a scenario.
- Production pricing and operational constraints must be validated before implementing recommendations.

The platform contains multiple independent demonstration datasets.

Savings calculated by separate modules must not be added together without reconciling resource overlap, pricing assumptions and scenario differences.

## Automated Testing

The platform includes automated tests covering all 13 functional modules and the cloud integration layer.

Test coverage includes:

- Pricing retrieval and parsing.
- Historical billing analysis.
- Infrastructure configuration persistence.
- Cost estimation.
- Pricing model calculations.
- Workload simulation.
- Optimization recommendation generation.
- Financial reporting and PDF generation.
- Budget management.
- Resource utilization analysis.
- Resource tagging and cost allocation.
- Scaling simulations.
- Storage lifecycle and backup optimization.
- Input validation and edge cases.

Run the complete regression suite:

```bash
python -m pytest -q
```

### Latest Verified Regression Results

| Metric | Result |
|---|---:|
| Test Date | December 10, 2026 |
| Passed | 1,427 |
| Failed | 0 |
| Warnings | 2 |
| Execution Time | 29.50 seconds |

The two warnings occurred during invalid-date and invalid-timestamp validation tests and did not cause test failures.

Floci must be available for the emulator integration tests.

These results were obtained from the final rebuilt v1.1.0
preview Docker image before its promotion to the production
release image.

The regression suite completed successfully with the
dedicated preview Floci emulator available.

### Dashboard Smoke Testing

Streamlit AppTest was used to initialize the application
through its main entry point and navigate to every
registered functional module.

| Metric | Result |
|---|---:|
| Homepage Tests | 1/1 Passed |
| Functional Module Tests | 13/13 Passed |
| Total Dashboard Pages | 14 |
| Successful Page Loads | 14 |
| Failed Page Loads | 0 |
| Pass Rate | 100% |

The smoke tests verify successful page initialization and
navigation without application exceptions.

They do not constitute exhaustive browser-based testing
of every form, filter, export or mutable workflow.

## Reporting

The reporting module supports:

- Executive financial summaries.
- Historical expenditure reports.
- Infrastructure cost estimates.
- Optimization recommendation reports.
- Interactive financial visualizations.
- Downloadable CSV datasets.
- PDF management reports.

Reports distinguish historical billing, infrastructure estimates and optimization scenarios to prevent misleading aggregation.

## Security and Operational Considerations

- The application is designed for local AWS emulation and academic demonstration.
- Production AWS credentials are not required.
- Local environment files and runtime databases should not be committed to version control.
- The emulator should not be exposed directly to the public internet.
- The Streamlit application contains mutable infrastructure, budget and tagging functionality.
- Public deployment requires appropriate access controls.
- Production use requires additional security, availability and operational validation.

## Limitations

- Floci implements a subset of AWS-compatible behavior.
- Emulator pricing and billing do not necessarily match production AWS behavior.
- Synthetic datasets are used where representative production measurements are unavailable.
- Pricing assumptions may differ from current AWS prices.
- Optimization recommendations are based on modeled resource behavior and operational constraints.
- Forecasts are illustrative and do not guarantee future expenditure.
- Native budget notifications and automatic tag-based billing attribution have not been verified.
- Resource tags are applied to historical synthetic expenditure without maintaining a complete historical tag-change record.
- SQLite persistence is intended for a local demonstration rather than a distributed multi-tenant production deployment.
- Actual savings, performance and availability require production validation.

## Development Approach

The platform was developed incrementally through individual implementation milestones.

Each functional module was implemented, tested and committed to GitHub before proceeding to the next module.

The final integration includes a unified homepage, regional financial analysis, native Floci budget provisioning and native EC2 resource tagging.

## Author

**Cameron Collins**

Bachelor of Computer Science Student
Sheridan College

- GitHub: https://github.com/collcame
- Portfolio: https://collcame.github.io/portfolio/
- LinkedIn: https://www.linkedin.com/in/cameroncollins7/

## Academic Context

Developed as the Fall 2026 Cloud Economics term project at Sheridan College.

The project demonstrates practical applications of cloud financial management, infrastructure optimization, financial governance, software engineering and AWS-compatible cloud emulation.

## Docker Deployment (Recommended)

The platform supports an isolated Docker Compose deployment containing
the Streamlit application and a dedicated Floci AWS emulator.

### Prerequisites

- Docker Engine or Docker Desktop
- Docker Compose v2
- Git

A separate Python installation is not required.

### Build and Start

```bash
docker compose build finops
docker compose up -d --wait
docker compose ps
```

### Initialize Demonstration Resources

```bash
docker compose exec finops python -m scripts.seed_configurations
docker compose exec finops python -m scripts.seed_budgets
docker compose exec finops python -m scripts.seed_floci_budgets
docker compose exec finops python -m scripts.seed_floci_resources
```

The initialization scripts can be executed repeatedly without creating
duplicate demonstration configurations, budgets or EC2 resources.

### Access the Dashboard

Open the following address:

```text
http://localhost:8505
```

The dashboard is bound to localhost by default.

The FINOPS_PORT environment variable can be used to override the
default host port of 8505.

### Run Automated Tests

```bash
docker compose exec finops python -m pytest -q
```

### Stop the Deployment

```bash
docker compose down
```

### Restart the Deployment

```bash
docker compose up -d --wait
```

Persistent volumes retain application and emulator state across
container removal and recreation.

Do not use `docker compose down -v` unless intentionally deleting
all deployment volumes and their stored data.

### Deployment Configuration

| Component | Configuration |
|---|---|
| Application Image | cloud-finops-platform:1.1.0 |
| Python Runtime | Python 3.12 Slim |
| Streamlit Version | 1.67.0 |
| Floci Version | 2.1.0 |
| Floci Image | Digest-pinned |
| Application Host Port | 8505 |
| Application Internal Port | 8501 |
| Floci Internal Port | 4566 |
| Application User | Unprivileged, UID 10001 |
| Restart Policy | unless-stopped |
| Health Checks | Enabled for both containers |
| Docker Socket Access | Disabled |
| Floci Storage Mode | Persistent |

### Persistent Storage

| Docker Volume | Container Path | Purpose |
|---|---|---|
| finops-data | /app/data | SQLite databases and demonstration datasets |
| finops-reports | /app/reports | Generated reports |
| floci-data | /app/data | Native emulator resource state |

Floci persistence is explicitly enabled using:

```dotenv
FLOCI_STORAGE_MODE=persistent
FLOCI_STORAGE_PERSISTENT_PATH=/app/data
FLOCI_STORAGE_PRUNE_VOLUMES_ON_DELETE=false
```

Existing application data volumes retain their initial dataset files.
Future dataset updates may require an explicit migration procedure.

### Cross-Platform Validation

The platform was successfully tested in both its original Windows
development environment and a Linux Docker container.

| Metric | Windows | Linux Docker |
|---|---:|---:|
| Tests Passed | 1427 | 1427 |
| Test Failures | 0 | 0 |
| Warnings | 2 | 2 |
| Execution Time | 46.49 seconds | 46.48 seconds |
| Pass Rate | 100% | 100% |

Additional Docker deployment validation confirmed:

- Successful Linux image construction.
- Healthy application and emulator containers.
- Successful initialization of demonstration infrastructure.
- Successful creation of five local departmental budgets.
- Successful creation of five native Floci budgets.
- Successful native EC2 resource provisioning and tagging.
- Successful browser-based dashboard verification.
- Successful persistence across container removal and recreation.
- Preservation of native EC2 instance identity and resource tags.
- Duplicate prevention during repeated initialization.

### Deployment Security and Limitations

The Floci emulator is accessible through the dedicated Docker network
and does not publish its API port to the host.

The application runs as an unprivileged user.

The Docker socket is intentionally not mounted into Floci.
Consequently, EC2 instances are emulated as metadata rather than
actual running workload containers. SSH, UserData and SSM command
execution are not available in this configuration.

This is sufficient for the financial analysis, resource provisioning
and tagging requirements of the platform.

Native budget spending attribution and notification delivery remain
unverified.

The direct Python dependencies and Floci image are pinned.
Transitive Python dependencies and the Python base image are not
fully locked.

The deployment has been successfully validated using Docker Desktop
and an independent Linux home server environment.

## Isolated UI Preview Environment

The repository includes a separate Docker Compose override
for developing and validating interface changes without
interrupting the primary deployment.

| Component | Primary Deployment | Preview Deployment |
|---|---|---|
| Compose Project | cloud-finops-platform | cloud-finops-preview |
| Application Image | cloud-finops-platform:1.1.0 | cloud-finops-platform:ui-preview |
| Host Port | 8505 | 8507 |
| Application Data | Dedicated volumes | Separate dedicated volumes |
| Floci State | Dedicated volume | Separate dedicated volume |
| Docker Network | Dedicated network | Separate dedicated network |

### Start the Preview Environment

```bash
FINOPS_PORT=8507 docker compose \
    -p cloud-finops-preview \
    -f docker-compose.yml \
    -f docker-compose.preview.yml \
    up -d --build --wait
```

The preview dashboard is available at:

http://localhost:8507

Preview data is independent of production data.
Initialize demonstration resources in the preview project
when required.

### Stop the Preview Environment

```bash
docker compose \
    -p cloud-finops-preview \
    -f docker-compose.yml \
    -f docker-compose.preview.yml \
    down
```

The preview override assigns a dedicated application image
tag and disables automatic container restart.

Always include both Compose files when building or running
the preview environment to preserve image isolation.

## Home Server and Remote Deployment

The Cloud FinOps Platform is deployed on a self-hosted Linux virtual
machine and is accessible through a secure public HTTPS endpoint.

**Live Demonstration:** https://finops.cosecant.info

Access is password-protected. Authorized demonstration credentials
are provided separately and are not stored in this repository.

### Hosting Infrastructure

| Component | Configuration |
|---|---|
| Physical Server | Dell Precision 3460 SFF |
| Processor | Intel Core i7-13700 |
| Physical Memory | 16 GB DDR5 |
| Hypervisor | Proxmox VE |
| Guest Operating System | Ubuntu Linux |
| Guest Memory | Approximately 7.2 GiB |
| Container Runtime | Docker Engine |
| Container Orchestration | Docker Compose |
| Public Gateway | IONOS VPS |
| Reverse Proxy | Nginx |
| Private Networking | Tailscale |
| HTTPS Certificate | Let's Encrypt |
| Certificate Management | Certbot |
| Access Control | HTTPS Basic Authentication |
| Public Endpoint | https://finops.cosecant.info |

### Remote Deployment Architecture

Authorized User → HTTPS → Nginx Gateway → Tailscale →
Ubuntu Virtual Machine → Docker Compose → Streamlit and Floci.

The public gateway terminates HTTPS connections, enforces
authentication and forwards authorized requests through an encrypted
Tailscale connection to the home server.

The Streamlit application remains bound to the host loopback
interface. The Floci API is accessible only through the application
Docker network and is not exposed through the public gateway.

### Remote Deployment Security

- HTTPS encryption using a Let's Encrypt certificate.
- Automatic HTTP-to-HTTPS redirection.
- Password-protected access to all application routes.
- Restricted Tailscale connectivity using explicit access grants.
- No direct public exposure of the home server application port.
- No public exposure of the Floci emulator API.
- Unprivileged application container.
- No Docker socket mounted into the emulator.
- Authentication credentials are not forwarded to the application.
- WebSocket support for interactive Streamlit sessions.
- Private, no-store HTTP cache policy.
- Dedicated reverse proxy access and error logs.
- Automated certificate renewal through Certbot.
- Certificate deployment hook validates and reloads Nginx.
- Existing infrastructure services remain operational.

### Original v1.0.0 Cross-Environment Regression Results

| Metric | Windows Native | Docker Desktop | Home Server Docker |
|---|---:|---:|---:|
| Tests Passed | 1427 | 1427 | 1427 |
| Test Failures | 0 | 0 | 0 |
| Warnings | 2 | 2 | 2 |
| Execution Time | 46.49 s | 46.48 s | 29.90 s |
| Pass Rate | 100% | 100% | 100% |

The two warnings concern date parsing during invalid-input
validation tests. They do not represent failed tests.

Execution times are observed results rather than a controlled
hardware performance benchmark.

### Original v1.0.0 Home Server Resource Consumption

| Component | Memory Usage | CPU Usage |
|---|---:|---:|
| FinOps Application | 69.99 MiB | 0.16% |
| Floci Emulator | 48.18 MiB | 0.03% |
| Combined | 118.17 MiB | 0.19% |

Combined container memory consumption represented approximately
1.6% of the guest virtual machine's memory.

These measurements represent a point-in-time resource snapshot,
not sustained load testing or peak resource requirements.

### Original v1.0.0 Home Server Deployment Validation

The following checks were completed successfully:

- Docker image construction.
- Application and emulator container health checks.
- Demonstration infrastructure initialization.
- Local departmental budget initialization.
- Native Floci budget provisioning.
- Native EC2 resource provisioning and tagging.
- Complete automated regression suite.
- Persistence across container removal and recreation.
- Preservation of native EC2 instance identity and resource tags.
- Duplicate prevention during repeated initialization.
- Private network connectivity.
- Public DNS resolution.
- Valid HTTPS certificate.
- Unauthorized request rejection with HTTP 401.
- HTTP-to-HTTPS redirection with HTTP 301.
- Authenticated browser access.
- Remote access to all 13 application modules.
- Interactive dashboard navigation and filtering.
- Remote Floci pricing retrieval.
- Remote optimization analysis.
- Downloadable PDF report generation.
- Successful simulated certificate renewal.
- Successful certificate deployment hook validation.

### Final Business Scenario Results

The integrated optimization engine was validated using the
Medium implementation risk scenario.

| Metric | Result |
|---|---:|
| Monthly Budget | $5,000.00 |
| Baseline Monthly Cost | $5,290.53 |
| Optimized Monthly Cost | $3,520.55 |
| Estimated Monthly Savings | $1,769.98 |
| Estimated Annual Recurring Savings | $21,239.77 |
| Estimated First-Year Net Savings | $21,124.77 |
| Estimated Cost Reduction | 33.46% |
| Required Cost Reduction | 15.00% |
| Remaining Monthly Budget | $1,479.45 |
| Selected Recommendations | 7 |
| Cost Reduction Target | Achieved |
| Monthly Budget Target | Achieved |

All financial amounts are expressed in USD.

These results represent modeled financial outcomes based on
emulator pricing, demonstration datasets and documented assumptions.
They do not represent realized production savings or guarantee
production workload performance.

### Deployment Status

The platform has completed development, automated testing,
containerization, persistent storage validation and authenticated
remote deployment.

Version 1.1.0 is operational at the authenticated public
demonstration endpoint.

All 13 application modules remain implemented and operational.

The live demonstration environment is intended for authorized
academic evaluation. It is not a multi-tenant production service.

## Release History

### v1.1.0 - Dashboard Redesign

Deployed December 10, 2026.

This release introduces the redesigned presentation layer
while retaining all 13 functional modules and the existing
financial analysis capabilities.

#### Release Validation

| Metric | Result |
|---|---:|
| Regression Tests Passed | 1,427 |
| Regression Test Failures | 0 |
| Regression Warnings | 2 |
| Regression Execution Time | 29.50 seconds |
| Dashboard Smoke Tests Passed | 14/14 |
| Production Browser Checks Passed | 6/6 |
| Healthy FinOps Containers After Deployment | 4/4 |

The two regression warnings are associated with intentional
invalid-date and invalid-timestamp validation tests.

#### Production Upgrade

The redesigned preview image was promoted to the v1.1.0
release tag after automated validation.

The production application container was replaced using
the validated image without rebuilding or pulling it
during deployment.

The deployment operation completed in approximately
6.4 seconds.

The following components were preserved:

- Existing production application data volume.
- Existing production reports volume.
- Existing Floci container and emulator state.
- Existing public HTTPS endpoint.
- Existing reverse proxy and private network configuration.
- Existing demonstration access credentials.

The production application health endpoint returned
a successful response after deployment.

#### Production Browser Verification

The following six checks were confirmed successfully:

- Redesigned homepage loads.
- Grouped sidebar navigation appears.
- All 13 functional modules are accessible.
- Executive financial summary displays correctly.
- Previously saved infrastructure configuration remains accessible.
- Existing budgets remain accessible.

#### Backup and Rollback

Before deployment, the production application data and
reports directories were backed up outside the repository.

The SQLite database was backed up using SQLite's online
backup API and passed an integrity check.

The original v1.0.0 Git release remains available.
A rollback Docker image was reconstructed from the
v1.0.0 source and passed all 1,427 regression tests.

The reconstructed image is functionally validated but
is not asserted to be byte-identical to the original
production image.

The application backup has not undergone a complete
restoration test. The separate Floci volume was not
included because the emulator was not replaced.

#### Validation Scope

The automated regression suite, dashboard smoke tests
and production browser checks were completed successfully.

Comprehensive post-redesign interactive testing of every
form, filter, export and mutable workflow remains outside
the completed validation scope.

### v1.0.0 - Initial Complete Release

Released December 10, 2026.

The initial release includes:

- All 13 functional modules.
- Integrated executive financial summary.
- AWS-compatible Floci integration.
- Persistent application and emulator storage.
- Automated regression suite.
- Docker deployment.
- Authenticated remote demonstration environment.
- Final academic management report.
- Original dashboard screenshots.

The original release remains available through the
v1.0.0 Git tag.

## Dashboard Screenshots

The following screenshots document the redesigned
v1.1.0 production dashboard.

### Executive Overview

![Executive Overview](screenshots/00_homepage.png)

### Functional Modules

| Module | Screenshot |
|---|---|
| 01 - Cloud Service Pricing Explorer | [View screenshot](screenshots/01_pricing_explorer.png) |
| 02 - Cloud Cost Explorer | [View screenshot](screenshots/02_cost_explorer.png) |
| 03 - Infrastructure Configuration Builder | [View screenshot](screenshots/03_infrastructure_builder.png) |
| 04 - Infrastructure Cost Estimator | [View screenshot](screenshots/04_cost_estimator.png) |
| 05 - Pricing Model Comparison | [View screenshot](screenshots/05_pricing_model_comparison.png) |
| 06 - Cloud Workload Simulator | [View screenshot](screenshots/06_workload_simulator.png) |
| 07 - Intelligent Cost Optimization | [View screenshot](screenshots/07_cost_optimization.png) |
| 08 - Cost Reporting | [View screenshot](screenshots/08_cost_reporting.png) |
| 09 - Budget Management | [View screenshot](screenshots/09_budget_management.png) |
| 10 - Resource Utilization | [View screenshot](screenshots/10_resource_utilization.png) |
| 11 - Cost Allocation and Tagging | [View screenshot](screenshots/11_cost_allocation.png) |
| 12 - Scaling Cost Analysis | [View screenshot](screenshots/12_scaling_cost_analysis.png) |
| 13 - Storage and Backup Optimization | [View screenshot](screenshots/13_storage_optimization.png) |

### Optimization Dashboard

![Optimization Dashboard](screenshots/07_cost_optimization.png)

### Cost Reporting Dashboard

![Cost Reporting Dashboard](screenshots/08_cost_reporting.png)

All 14 screenshots are available in the screenshots directory.
