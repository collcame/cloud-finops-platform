import json
from pathlib import Path

import numpy as np
import pandas as pd


ASSUMPTIONS_PATH = Path("data/utilization_assumptions.json")
RESOURCES_PATH = Path("data/utilization_resources.json")
OUTPUT_PATH = Path("data/sample_utilization.csv")

RANDOM_SEED = 42


def load_json(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def generate_utilization_data(
    observation_days=None,
    random_seed=RANDOM_SEED,
    end_date=None
):
    assumptions = load_json(ASSUMPTIONS_PATH)
    inventory = load_json(RESOURCES_PATH)

    if observation_days is None:
        observation_days = assumptions["default_observation_days"]

    if (
        isinstance(observation_days, bool)
        or not isinstance(observation_days, int)
        or observation_days <= 0
    ):
        raise ValueError("Observation days must be a positive integer.")

    interval_minutes = assumptions["sampling_interval_minutes"]

    samples_per_day = 1440 // interval_minutes
    total_samples = observation_days * samples_per_day

    if end_date is None:
        end_date = pd.Timestamp.now(tz="UTC").normalize()
    else:
        end_date = pd.to_datetime(end_date, utc=True).normalize()

    timestamps = pd.date_range(
        end=end_date - pd.Timedelta(minutes=interval_minutes),
        periods=total_samples,
        freq=f"{interval_minutes}min"
    )

    rng = np.random.default_rng(random_seed)

    records = []

    for resource in inventory["resources"]:

        instance_type = resource["instance_type"]

        specification = assumptions["instance_catalog"][instance_type]

        for timestamp in timestamps:

            # Simulate recurring daily workload patterns.
            hour = (
                timestamp.hour
                + timestamp.minute / 60
            )

            daily_pattern = np.sin(
                2 * np.pi * (hour - 9) / 24
            )

            # Simulate lower weekend demand.
            weekend = timestamp.day_of_week >= 5

            weekend_factor = 0.85 if weekend else 1.0

            cpu = (
                resource["baseline_cpu_percentage"]
                * weekend_factor
                + daily_pattern
                * resource["cpu_variability"]
                * 0.6
                + rng.normal(
                    0,
                    resource["cpu_variability"] * 0.5
                )
            )

            memory = (
                resource["baseline_memory_percentage"]
                + daily_pattern
                * resource["memory_variability"]
                * 0.4
                + rng.normal(
                    0,
                    resource["memory_variability"] * 0.5
                )
            )

            profile = resource["workload_profile"]

            # Simulate occasional web traffic spikes.
            if profile == "variable":
                if rng.random() < 0.08:
                    cpu += rng.uniform(15, 30)
                    memory += rng.uniform(5, 12)

            # Simulate intensive analytics processing.
            elif profile == "cpu_intensive":
                if rng.random() < 0.10:
                    cpu += rng.uniform(10, 20)

            # Simulate additional memory pressure.
            elif profile == "memory_intensive":
                if rng.random() < 0.10:
                    memory += rng.uniform(5, 10)

            # Keep utilization within physical percentage limits.
            cpu = float(np.clip(cpu, 0, 100))
            memory = float(np.clip(memory, 0, 100))

            used_vcpu = (
                specification["vcpu"] * cpu / 100
            )

            used_memory_gb = (
                specification["memory_gb"] * memory / 100
            )

            records.append({
                "Timestamp": timestamp.isoformat(),
                "ResourceId": resource["resource_id"],
                "ResourceName": resource["resource_name"],
                "Service": "AmazonEC2",
                "Department": resource["department"],
                "Project": resource["project"],
                "Environment": resource["environment"],
                "Region": resource["region"],
                "InstanceType": instance_type,
                "OperatingSystem": resource["operating_system"],
                "Quantity": resource["quantity"],
                "vCPU": specification["vcpu"],
                "MemoryGB": specification["memory_gb"],
                "CPUUtilizationPct": round(cpu, 4),
                "MemoryUtilizationPct": round(memory, 4),
                "UsedVCPU": round(used_vcpu, 6),
                "UsedMemoryGB": round(used_memory_gb, 6),
                "WorkloadProfile": profile,
                "Source": assumptions["telemetry_source"]
            })

    return pd.DataFrame(records)


def main():

    print("=" * 65)
    print("CLOUD FINOPS - SYNTHETIC UTILIZATION DATA GENERATOR")
    print("=" * 65)

    data = generate_utilization_data()

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    data.to_csv(
        OUTPUT_PATH,
        index=False
    )

    print(f"\nOutput file: {OUTPUT_PATH}")
    print(f"Total telemetry records: {len(data):,}")
    print(f"Resource groups: {data['ResourceId'].nunique()}")
    print(f"Unique timestamps: {data['Timestamp'].nunique()}")

    total_instances = (
        data.drop_duplicates("ResourceId")["Quantity"].sum()
    )

    print(f"Total represented instances: {total_instances}")

    print(f"\nStart: {data['Timestamp'].min()}")
    print(f"End:   {data['Timestamp'].max()}")

    summary = (
        data.groupby("ResourceName")
        .agg(
            Samples=("CPUUtilizationPct", "count"),
            AverageCPU=("CPUUtilizationPct", "mean"),
            PeakCPU=("CPUUtilizationPct", "max"),
            AverageMemory=("MemoryUtilizationPct", "mean"),
            PeakMemory=("MemoryUtilizationPct", "max")
        )
        .round(2)
        .reset_index()
    )

    print("\nResource utilization summary:\n")

    print(summary.to_string(index=False))

    print("\nSynthetic utilization data generated successfully.")


if __name__ == "__main__":
    main()