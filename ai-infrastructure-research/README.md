# AI Infrastructure Research

**Open-source research lab · Technology × Economics × Markets**

A reproducible research project studying the technical, economic, and market structure of AI infrastructure.

## Research thesis

AI infrastructure is becoming an economic system, not merely a collection of hardware products. Compute capacity is heterogeneous, geographically constrained, time-sensitive, and exposed to changing utilization, power, networking, and financing costs. Understanding how this capacity is priced, allocated, financed, and traded requires combining systems knowledge with industrial economics and market design.

## Research pillars

1. **AI Compute** — GPU supply, cloud and marketplace pricing, utilization, capacity, and price discovery.
2. **Data Centers** — capex, power availability, utilization, depreciation, networking, and project economics.
3. **Energy** — electricity markets, grid constraints, generation, storage, and marginal power costs.
4. **AI Economics** — training and inference costs, unit economics, model efficiency, and value capture.
5. **Agent Economy** — autonomous procurement, payments, identity, credit, and transaction infrastructure.

## First research question

**Why is AI compute becoming a market-design problem?**

We investigate four linked mechanisms:

- Supply and demand: what is being supplied, where, when, and under which constraints?
- Price discovery: how do heterogeneous providers and workloads produce an observable market price?
- Resource allocation: how should scarce compute be matched to workloads with different latency, reliability, and performance needs?
- Liquidity and contracting: what prevents capacity from being exchanged efficiently, and which market mechanisms could help?

## Repository structure

```text
ai-infrastructure-research/
├── docs/                  # Methodology, glossary, and source register
├── research/              # Research briefs and reports
├── src/ai_infra_research/ # Validated data models and analysis code
├── tests/                 # Automated tests
├── data/raw/              # Original snapshots (not committed)
└── data/processed/        # Derived datasets (not committed)
```

## Quick start

Requires Python 3.11 or later.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest -q
```

## Current implementation

- [x] Define research scope and first question
- [x] Define a comparable compute-offer data model
- [x] Validate units, timestamps, and source fields
- [x] Normalize USD prices to USD per GPU-hour for supported price units
- [x] Add automated tests and CI
- [ ] Build a timestamped provider quote collection pipeline
- [ ] Build a first comparable sample of compute offers
- [ ] Analyze price dispersion and its drivers
- [ ] Publish the first evidence-backed research report

## Research standards

Every substantive claim should be traceable to a source. Separate observed facts, estimates, assumptions, and hypotheses. Record publication dates and access dates. Do not treat provider list prices as realized transaction prices. Document units, geographic coverage, sampling limitations, and missing data. Keep analysis reproducible and avoid committing credentials, private data, or large proprietary datasets.

## License

MIT for code. Research text and datasets are subject to the terms stated in their individual files. Source data remains the property of its respective owners.
