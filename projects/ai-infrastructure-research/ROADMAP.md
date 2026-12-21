# Research Roadmap — AI Infrastructure Research

**Project:** AI Infrastructure Research  
**Research home:** FLOX / Compute Price Discovery  
**Roadmap version:** 0.1.0  
**Status:** Initial scaffold uploaded; empirical work not yet started.

## North-star question

Can heterogeneous AI compute capacity be measured and priced in a way that is sufficiently comparable, observable, and reliable to support price discovery and eventually market infrastructure?

The first empirical unit is deliberately narrow:

> North American on-demand NVIDIA H100 compute, quoted in USD per GPU-hour, with the full service configuration retained.

Do not attempt to build a universal AI compute index before this first market segment is measurable.

## Research sequence

### Phase 1 — Define the product being priced

**Question:** What exactly is one comparable unit of H100 compute?

Create a canonical product specification that records:

- Accelerator model and generation.
- Number of GPUs per instance.
- GPU memory and interconnect, where disclosed.
- CPU, system RAM, local storage, and network characteristics.
- Region and data-center location, where disclosed.
- On-demand, reserved, spot, or interruptible contract.
- Minimum rental duration, billing granularity, and cancellation terms.
- Availability state and observation timestamp.
- Price, currency, and original billing unit.

**Deliverable:** docs/compute-product-spec.md

**Acceptance criteria:** Two offers must not be called comparable merely because both advertise “H100.” Unknown configuration fields remain explicitly unknown.

### Phase 2 — Build the first provider evidence set

**Question:** What prices and capacity can a buyer actually observe and access?

- Select 10–15 providers or marketplaces with publicly inspectable H100 offers.
- Record the original page/API source and access timestamp.
- Capture price and availability snapshots repeatedly rather than treating one observation as a market price.
- Label each observation as list price, executable quote, or realized transaction.
- Record whether a price is conditional on volume, term, region, account status, or prepayment.
- Keep evidence screenshots or permitted source snapshots where appropriate; respect provider terms and robots/access restrictions.

**Deliverables:**
- docs/provider-coverage.md
- Populated docs/source-register.csv
- Versioned raw quote snapshots under data/raw/ (large or restricted source files stay out of Git).

**Acceptance criteria:** Every recorded price has a source, observation timestamp, unit, geography, and evidence classification. Missing values are not silently filled.

### Phase 3 — Implement the data pipeline

**Question:** Can the evidence be normalized without erasing economically important differences?

Build small, testable modules:

1. Source adapters for individual providers.
2. A canonical quote schema.
3. Unit and currency normalization.
4. Product-configuration validation.
5. Duplicate detection and timestamp handling.
6. Snapshot persistence and provenance tracking.
7. Data-quality reports.

Suggested initial stack: Python, Pydantic, Pandas or Polars, and DuckDB. Keep source adapters independent from analysis code.

**Deliverables:**
- src/ai_compute_research/schemas.py
- src/ai_compute_research/normalization.py
- src/ai_compute_research/storage.py
- tests/
- A reproducible command to rebuild the processed dataset.

**Acceptance criteria:** The same raw input and code revision produce the same normalized output. Original quoted values are preserved alongside normalized values.

### Phase 4 — Measure price dispersion

**Question:** How much price variation remains among offers that are reasonably comparable?

Start with descriptive analysis:

- Number of providers and offers.
- Price distribution by provider and region.
- Median, quartiles, and interquartile range.
- Price dispersion across contract types.
- Availability versus advertised price.
- Repeated-observation price changes.
- Configuration completeness and sample coverage.

Then test explanatory factors only when sample size and coverage support it. Candidate factors include region, instance size, memory/interconnect, contract duration, availability, and service guarantees.

Do not overfit a hedonic pricing model to a small or highly selected sample. Report uncertainty and sample limitations.

**Deliverables:**
- notebooks/01_price_dispersion.ipynb
- research/01-ai-compute-market-design/evidence/price-dispersion.md
- Reproducible charts and summary tables.

### Phase 5 — Separate price from deliverability

**Question:** Does the cheapest advertised offer represent compute a buyer can actually obtain?

Investigate:

- Available versus waitlisted capacity.
- Quote validity and price expiration.
- Reservation lead time.
- Minimum commitment and cancellation.
- Interruptibility and reliability.
- Region and network constraints.
- Whether a provider exposes a real booking path or only a marketing price.

Develop an evidence-based distinction between advertised price, executable price, and realized transaction price. Do not infer transaction prices from public list prices.

**Deliverable:** research/01-ai-compute-market-design/evidence/price-vs-deliverability.md

### Phase 6 — Explain the economics and market-design implications

Only after the data foundation exists, investigate:

- Supply: installed GPU stock versus operational and deliverable GPU-hours.
- Demand: training, inference, fine-tuning, and burst workloads with different willingness to pay.
- Cost stack: accelerator capex, depreciation, power, PUE, utilization, networking, and financing.
- Allocation: reservations, spot capacity, auctions, and bilateral contracts.
- Frictions: trust, verification, payment terms, collateral, cancellation, portability, and settlement.

**Deliverable:** A research report that distinguishes measured findings from proposed mechanisms.

## Engineering architecture

```text
provider sources
      |
      v
source adapters ----> raw evidence snapshots
      |                         |
      v                         v
canonical quote schema -> validation / provenance
      |
      v
normalization
      |
      v
versioned analytical dataset
      |
      +----> descriptive analysis
      +----> price dispersion
      +----> availability / deliverability analysis
      |
      v
research reports and dashboard
```

## Data principles

- Store source values and normalized values separately.
- Store UTC observation and access timestamps.
- Preserve the source URL and evidence type.
- Never collapse instance-hour into GPU-hour without using the actual GPU count.
- Do not compare unlike contract types without labeling the difference.
- Do not treat a provider's list price as a transaction.
- Do not silently impute configuration, availability, or price.
- Track dataset version, code revision, and methodology version for every report.
- Do not commit credentials, private customer data, or large proprietary datasets.

## First 10 engineering/research tasks

1. Write the canonical H100 product specification.
2. Define the quote schema and evidence classification.
3. Build a provider coverage matrix.
4. Populate the source register with primary sources.
5. Capture the first timestamped quote snapshot.
6. Implement schema validation and unit normalization.
7. Add tests for instance-hour to GPU-hour conversion and missing fields.
8. Produce the first price-distribution table.
9. Repeat collection to measure temporal stability.
10. Publish a short evidence report with limitations and next hypotheses.

## Go / no-go gates

- **G0 — Evidence:** sources, timestamps, units, and provenance are trustworthy.
- **G1 — Comparability:** product and contract differences are visible and handled.
- **G2 — Coverage:** the sample is broad enough for the claim being made.
- **G3 — Stability:** findings persist across repeated observations.
- **G4 — Economic interpretation:** conclusions distinguish price, availability, and deliverability.
- **G5 — Product relevance:** findings identify a real buyer/seller decision or market friction.

Passing a gate does not mean the next hypothesis is true; it means the evidence is adequate to test it.

## Out of scope for the first milestone

- Training a foundation model or building an LLM from scratch.
- A universal index spanning every accelerator and geography.
- Token-price benchmarking across all model providers.
- A live trading venue or compute perpetual contract.
- A sophisticated forecasting model before a reliable dataset exists.

These may become relevant later, but they are not prerequisites for the first defensible research result.
