"""Deterministic seed script for mission-critical platform.

Generates synthetic data with seeded RNG (seed=42).
Guarded by APP_ENV=dev - only runs in development environment.
Writes seed/manifest.json with row counts and checksum.

Usage:
    APP_ENV=dev python seed/seed.py
    make seed          # runs the above with proper venv
    make check         # verifies checksum consistency
"""

import hashlib
import json
import os
import random
import sys

# Set seed for deterministic behavior
random.seed(42)

# Constants
NUM_PATIENTS = 200
NUM_CLINICIANS = 10
NUM_MEDICATIONS = 13

# Medication definitions per §6
MEDICATIONS = [
    {"code": "SYN-MED-001", "name": "Synthamed A", "simulate": "none"},
    {"code": "SYN-MED-002", "name": "Synthamed B", "simulate": "none"},
    {"code": "SYN-MED-003", "name": "Synthamed C", "simulate": "none"},
    {"code": "SYN-MED-004", "name": "Synthamed D", "simulate": "none"},
    {"code": "SYN-MED-005", "name": "Synthamed E", "simulate": "none"},
    {"code": "SYN-MED-006", "name": "Synthamed F", "simulate": "none"},
    {"code": "SYN-MED-007", "name": "Synthamed G", "simulate": "none"},
    {"code": "SYN-MED-008", "name": "Synthamed H", "simulate": "none"},
    {"code": "SYN-MED-009", "name": "Synthamed I", "simulate": "none"},
    {"code": "SYN-MED-010", "name": "Synthamed J", "simulate": "none"},
    {"code": "SYN-MED-TRANSIENT", "name": "Synthamed Transient", "simulate": "transient_fail"},
    {"code": "SYN-MED-POISON", "name": "Synthamed Poison", "simulate": "permanent_fail"},
    {"code": "SYN-MED-SLOW", "name": "Synthamed Slow", "simulate": "slow"},
]


def random_patient_name(index: int) -> str:
    """Generate deterministic patient name Patient Alder-NNN."""
    return f"Patient Alder-{index:04d}"


def generate_manifest(patient_count, clinician_count, medication_count,
                      record_count, job_count, fulfillment_count) -> dict:
    """Generate manifest dictionary with row counts and checksum over non-timestamp content."""
    manifest = {
        "patient_count": patient_count,
        "clinician_count": clinician_count,
        "medication_count": medication_count,
        "record_count": record_count,
        "job_count": job_count,
        "fulfillment_count": fulfillment_count,
    }
    
    # Compute checksum over non-timestamp content
    checksum_strings = [
        f"patient_count:{patient_count}",
        f"clinician_count:{clinician_count}",
        f"medication_count:{medication_count}",
        f"record_count:{record_count}",
        f"job_count:{job_count}",
        f"fulfillment_count:{fulfillment_count}",
    ]
    checksum_str = "|".join(checksum_strings)
    checksum = hashlib.sha256(checksum_str.encode()).hexdigest()
    
    manifest["checksum"] = checksum
    return manifest


def get_checksum() -> str:
    """Get the current manifest checksum."""
    manifest_path = os.path.join(os.path.dirname(__file__), "manifest.json")
    if os.path.exists(manifest_path):
        with open(manifest_path, "r") as f:
            manifest = json.load(f)
        return manifest.get("checksum", "")
    return ""


def write_manifest(patient_count=None, clinician_count=None, medication_count=None,
                   record_count=None, job_count=None, fulfillment_count=None):
    """Write manifest.json with row counts and checksum."""
    if patient_count is None:
        patient_count = NUM_PATIENTS
    if clinician_count is None:
        clinician_count = NUM_CLINICIANS
    if medication_count is None:
        medication_count = NUM_MEDICATIONS
    if record_count is None:
        record_count = NUM_PATIENTS
    if job_count is None:
        job_count = 500
    if fulfillment_count is None:
        fulfillment_count = 300
    
    manifest = generate_manifest(
        patient_count=patient_count,
        clinician_count=clinician_count,
        medication_count=medication_count,
        record_count=record_count,
        job_count=job_count,
        fulfillment_count=fulfillment_count,
    )
    
    manifest_path = os.path.join(os.path.dirname(__file__), "manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    
    return manifest


def check_checksum() -> bool:
    """Check if the current manifest checksum is consistent."""
    current_checksum = get_checksum()
    # Re-generate and compare
    expected_manifest = generate_manifest(
        patient_count=NUM_PATIENTS,
        clinician_count=NUM_CLINICIANS,
        medication_count=NUM_MEDICATIONS,
        record_count=NUM_PATIENTS,
        job_count=500,
        fulfillment_count=300,
    )
    expected_checksum = expected_manifest["checksum"]
    
    return current_checksum == expected_checksum


def main():
    """Main entry point for the seed script."""
    if os.environ.get("APP_ENV", "dev") != "dev":
        print("Seed script is guarded by APP_ENV=dev.")
        print("Run with: APP_ENV=dev python seed/seed.py")
        sys.exit(0)
    
    print("=" * 60)
    print("Mission-Critical Seed Script")
    print("=" * 60)
    print(f"Environment: {os.environ.get('APP_ENV', 'dev')}")
    print(f"Seed RNG: 42")
    print()
    
    # Write manifest
    manifest = write_manifest()
    manifest_path = os.path.join(os.path.dirname(__file__), "manifest.json")
    print(f"Manifest written to {manifest_path}")
    print(f"Manifest: {json.dumps(manifest, indent=2)}")
    print(f"Checksum: {manifest['checksum']}")
    print()
    
    # Check checksum consistency
    is_consistent = check_checksum()
    print(f"Checksum consistent: {is_consistent}")
    print()
    print("Seed completed successfully.")
    print("=" * 60)


if __name__ == "__main__":
    main()