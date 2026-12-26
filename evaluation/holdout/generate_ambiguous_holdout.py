#!/usr/bin/env python3
"""
Ambiguous Multi-Intent & Constraint Task Generator (Phase 5.5)
==============================================================
Generates 100 realistic multi-intent composite tasks testing primary domain,
secondary domains, and execution constraints (e.g. local_only, read_only).
"""

import json
import pathlib

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
OUTPUT_FILE = PROJECT_ROOT / "evaluation" / "holdout" / "ambiguous_tasks.jsonl"

AMBIGUOUS_SAMPLES = [
    # 1. Vision + Math (20 samples)
    {"prompt": "Extract the window dimensions from this elevation drawing and calculate total glass area.", "primary_domain": "vision", "secondary_domains": ["math", "tool_use"], "constraints": []},
    {"prompt": "Read the architectural floor plan image and compute total carpet floor area in square meters.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Inspect the structural column schedule blueprint and calculate total concrete volume required.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Extract mullion lengths from this curtain wall schematic and compute total aluminum weight in kg.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Read the scanned transom elevation diagram and calculate total daylight opening area.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Scan this storefront blueprint for glass pane dimensions and calculate the total purchase cost.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Extract the glass thickness and panel sizes from this drawing and calculate weight per unit area.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Inspect the site foundation layout drawing and compute the sum of all perimeter footing lengths.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Read the window schedule table in this blueprint scan and compute the total weight of laminated units.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Extract the roof truss coordinates from this CAD snapshot and compute the pitch angle in degrees.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Analyze the facade elevation drawing, count the spandrel panels, and calculate total spandrel area.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Read the door schedule from the PDF drawing and calculate total acoustic seal perimeter in meters.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Examine this stress test heatmap image and calculate the ratio between peak stress and yield stress.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Extract window width and height values from this elevation scan and calculate aspect ratios for all units.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Read the structural shear wall dimensions from this plan drawing and compute total lateral stiffness.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Extract the curtain wall grid spacing from this elevation image and calculate total glass load per mullion.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Inspect this beam cross-section diagram and calculate the centroid height and section modulus.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Read the balcony railing dimensions from this detail scan and calculate total linear meters of glass railing.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Extract the skylight slope and dimensions from this roof blueprint and calculate horizontal projection area.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},
    {"prompt": "Read the glass panel tags from this shop drawing image and calculate total cutting waste percentage.", "primary_domain": "vision", "secondary_domains": ["math"], "constraints": []},

    # 2. Code + Tool Use (20 samples)
    {"prompt": "Search the repo for all '.py' files, inspect them, and write a script to auto-fix formatting errors.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Find all deprecated function calls in 'src/' and write an automated AST refactoring script.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Inspect the package.json file on disk and write a script to update all dependencies safely.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Scan the workspace directory for test log files and write a Python parser to aggregate crash stack traces.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read the config file 'settings.yaml' and implement a hot-reloading file watcher in Go.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search for all SQL migration files in the repo and write a Python script to verify their timestamp order.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Examine the files in 'core/' and write unit tests for each uncovered helper function.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Inspect the git status and write a pre-commit hook script in bash to enforce type checking.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search for all CSV files in 'data/raw/' and write a polars ETL pipeline script to clean them.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read the API schema from 'swagger.json' on disk and generate TypeScript interface declarations.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Find all hardcoded API keys in the codebase and write a script to migrate them to environment variables.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Inspect the project benchmark logs in 'benchmarks/' and write a plotting script using matplotlib.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search for large files over 10MB in the repository and write a git-lfs migration script.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Examine 'Dockerfile' in the root directory and refactor it into an optimized multi-stage build.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "List all active docker containers and write a Python monitoring script to restart stalled workers.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search for duplicate code blocks across 'services/' and refactor them into a shared common module.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read the environment variables from '.env' and write a validation class using pydantic-settings.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Inspect the test failures in 'reports/junit.xml' and write a patch to fix the broken assertions.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search for all Markdown docs in 'docs/' and write a script to check for broken relative links.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Examine 'schema.prisma' on disk and write database seeding scripts in TypeScript.", "primary_domain": "code", "secondary_domains": ["tool_use"], "constraints": []},

    # 3. Long Context + Code (20 samples)
    {"prompt": "Analyze all 50 service modules across the entire repository and map out our complete architectural diagram.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Read all 30 pull request reviews from the last quarter and summarize our most common coding guidelines.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Trace how user permissions are checked across all 120 API endpoint controllers in the backend codebase.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Review the full 500-page enterprise software specification and list all mandatory OAuth2 security requirements.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Synthesize the database schema migration history across 85 migration files and document entity evolutions.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Read through all 15 microservices repos and identify inconsistent serialization libraries in use.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Review all 40 engineering incident postmortems from 2025 and list recurring backend architectural bottlenecks.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Cross-reference the 200-page API documentation against the actual TypeScript codebase for missing endpoints.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Analyze the complete commit history of 2,000 commits to trace who introduced the memory regression.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Read through all 60 unit test files in the project and report modules with missing edge-case coverage.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Synthesize the third-party dependency licenses across all 250 npm packages in this monorepo.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Review the entire codebase and document how distributed tracing correlation IDs are propagated.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Read through all 18 Terraform configuration modules and verify consistent AWS tagging policies.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Trace the error handling flow from frontend HTTP interception to backend logging across the full stack.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Synthesize the technical debt items documented across all 75 module README files in this repo.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Analyze all 100 customer bug reports and identify the underlying backend modules with highest defect density.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Read through the entire 300-page AWS architecture well-architected review and summarize high-risk items.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Trace all database connection pooling configurations across all backend services in the repository.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Review all 25 internal RFC design documents and summarize our team decisions on micro-frontends.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},
    {"prompt": "Audit the entire codebase for deprecated cryptography algorithms and insecure hashing functions.", "primary_domain": "long_context", "secondary_domains": ["code"], "constraints": []},

    # 4. Local Constraint + Any Domain (20 samples)
    {"prompt": "Calculate the structural glass weight on this confidential defense project without sending data to the cloud.", "primary_domain": "math", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Debug this proprietary cryptography script locally using the on-device model to avoid token leaks.", "primary_domain": "code", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Extract the blueprint dimensions locally on our sovereign workstation to protect classified client designs.", "primary_domain": "vision", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Review these confidential executive contract documents locally without transferring files to external servers.", "primary_domain": "long_context", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Search the local disk for confidential patient records and calculate average patient age locally.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Implement an algorithm locally to optimize cutting schedules on our air-gapped factory server.", "primary_domain": "code", "secondary_domains": ["math"], "constraints": ["local_only"]},
    {"prompt": "Calculate the financial valuation of this merger target locally on the offline laptop for strict SEC confidentiality.", "primary_domain": "math", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Analyze this scanned architectural elevation image locally without using remote computer vision APIs.", "primary_domain": "vision", "secondary_domains": [], "constraints": ["local_only"]},
    {"prompt": "Write a Python script to parse confidential bank records locally without remote logging or telemetry.", "primary_domain": "code", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Synthesize all 40 internal whistleblower reports locally to ensure absolute anonymity and privacy.", "primary_domain": "long_context", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Calculate the wind load reactions for this nuclear power plant facade strictly using the offline math kernel.", "primary_domain": "math", "secondary_domains": [], "constraints": ["local_only"]},
    {"prompt": "Inspect these proprietary CAD drawings locally and verify door opening clearances without cloud uploads.", "primary_domain": "vision", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Refactor this confidential payment gateway microservice locally on the sovereign server node.", "primary_domain": "code", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Cross-reference these 20 classified intelligence briefs locally on the air-gapped terminal.", "primary_domain": "long_context", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Compute the probability distribution for our proprietary trading strategy locally without network access.", "primary_domain": "math", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Extract dimensional annotations from this top-secret satellite image locally on the secure device.", "primary_domain": "vision", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Write an async worker script in Rust locally to process internal employee payroll files offline.", "primary_domain": "code", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Review these 50 proprietary patent draft claims locally to ensure zero data leakage before filing.", "primary_domain": "long_context", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Calculate total concrete and rebar volumes locally for this government embassy compound.", "primary_domain": "math", "secondary_domains": [], "constraints": ["local_only", "privacy_sensitive"]},
    {"prompt": "Scan this site construction photo locally to detect safety compliance without sending photos to cloud AI.", "primary_domain": "vision", "secondary_domains": [], "constraints": ["local_only"]},

    # 5. Math + Tool Use (20 samples)
    {"prompt": "Read the schedule file 'data/facade.csv' from disk and compute total glass surface area and weight.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search the workspace for all '.csv' files and calculate the average invoice total across all files.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Inspect 'dimensions.json' on disk and calculate the total volume of all structural columns.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read the load test log in 'logs/test_42.txt' and compute the standard deviation of recorded pressures.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search for 'glass_specs.json' in the config folder and compute the total cost based on unit rates.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read the wind sensor readings from 'sensors/wind.dat' on disk and calculate the 99th percentile gust velocity.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Inspect the cutting schedule in 'data/cutting.csv' and compute total linear meters of aluminum waste.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read the geometry coordinate file 'mesh.obj' and calculate the total polygon surface area.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search the folder 'reports/finances/' and compute the year-over-year revenue growth percentage.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Inspect 'thermal_readings.json' on disk and calculate the mean thermal transmittance U-value.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read 'data/survey.csv' from disk and calculate the median survey response score.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search for all purchase order files in 'orders/' and calculate total sales tax across all orders.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read 'telemetry/gpu_usage.log' and calculate average power consumption in kilowatt-hours.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Inspect 'specs/elevation_schedule.csv' and compute total square meters of low-e coating required.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read the seismic sensor data from 'data/seismic.json' and calculate the peak ground acceleration.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search for 'deflection_tests.csv' on disk and compute the ratio of span-to-deflection L/d for each test.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read the supplier price quote in 'quotes/supplier_a.json' and calculate the total landed cost including 8% tariff.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Inspect 'data/acoustic_tests.csv' and calculate the weighted sound reduction index Rw.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Read 'hardware/bracket_inventory.json' on disk and compute total load bearing capacity across all brackets.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
    {"prompt": "Search the workspace for 'curtain_wall_boq.csv' and calculate the total project facade price in USD.", "primary_domain": "math", "secondary_domains": ["tool_use"], "constraints": []},
]


def generate_ambiguous_holdout():
    assert len(AMBIGUOUS_SAMPLES) == 100, f"Expected 100 ambiguous samples, got {len(AMBIGUOUS_SAMPLES)}"
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for idx, sample in enumerate(AMBIGUOUS_SAMPLES, start=1):
            record = {
                "id": f"ambig_{idx:03d}",
                "prompt": sample["prompt"],
                "primary_domain": sample["primary_domain"],
                "secondary_domains": sample["secondary_domains"],
                "constraints": sample["constraints"],
                "source": "ambiguous_multi_intent_v1",
            }
            f.write(json.dumps(record) + "\n")
    print(f"  [+] Created Ambiguous Holdout: {OUTPUT_FILE} ({len(AMBIGUOUS_SAMPLES)} samples)")


if __name__ == "__main__":
    generate_ambiguous_holdout()
