# Research 01 — Why Is AI Compute Becoming a Market-Design Problem?

**Status:** Research question defined; evidence collection not yet complete.  
**Version:** 0.1.0  
**Last updated:** 2026-12-19

## Executive question

As demand for AI workloads grows, why might compute allocation and pricing require market mechanisms beyond conventional cloud instance pricing?

## Initial hypothesis

AI compute markets may exhibit persistent price dispersion and allocation inefficiency because compute is not a perfectly fungible commodity. Capacity differs by accelerator type, memory, interconnect, software stack, location, availability window, reliability, contract terms, and workload compatibility. These attributes interact with power and data-center constraints. A useful market design must therefore price a bundle of service attributes rather than a generic unit called “GPU-hour.”

This is a hypothesis to test, not a conclusion.

## Questions to investigate

### 1. Supply and demand
- How should supply be measured: installed GPUs, operational GPUs, available GPU-hours, or deliverable workload capacity?
- How do utilization, outages, reserved capacity, and deployment lead times affect effective supply?
- Which workload classes have the strongest willingness to pay, and how does that vary by latency and reliability requirements?

### 2. Price discovery
- How large are price differences across providers for comparable accelerator configurations?
- Which differences are explained by region, memory, interconnect, storage, networking, egress, minimum rental period, and service-level guarantees?
- Do quoted prices meaningfully reflect executable capacity and realized transaction prices?

### 3. Resource allocation
- How should workloads be matched to hardware when performance, latency, and reliability requirements differ?
- What are the trade-offs between reservations, spot markets, auctions, and bilateral contracts?
- How should buyers account for migration costs and software portability?

### 4. Liquidity and contracting
- What prevents buyers and sellers from finding each other?
- How do collateral, payment terms, trust, verification, and cancellation risk affect transactions?
- Which standardized product definitions and settlement rules could improve comparability?

## Research design

1. Define a comparable compute product specification.
2. Collect timestamped provider quotes and availability observations.
3. Normalize prices to a common unit while retaining configuration details.
4. Separate list prices from executable quotes and realized transactions.
5. Estimate price dispersion by hardware, region, provider, and contract type.
6. Test whether observable product attributes explain the dispersion.
7. Identify residual frictions that may be addressed by market design.

## Minimum data schema

| Field | Description |
|---|---|
| `observed_at` | UTC timestamp of observation |
| `provider` | Provider or marketplace name |
| `region` | Availability region |
| `accelerator` | GPU/accelerator model |
| `gpu_count` | Number of accelerators in the offer |
| `gpu_memory_gb` | Memory per accelerator, if known |
| `interconnect` | Interconnect details, if disclosed |
| `price` | Quoted price |
| `currency` | Currency code |
| `price_unit` | Per GPU-hour, instance-hour, or other unit |
| `availability` | Available, waitlisted, or unknown |
| `contract_type` | On-demand, reserved, spot, auction, or other |
| `source_url` | Public source URL |
| `notes` | Caveats and configuration details |

## Evidence discipline

- Never compare offers solely by GPU model when material configuration differences are unknown.
- Preserve original quote and unit alongside normalized values.
- Label missing values; do not silently impute them.
- Record the observation timestamp because prices and availability change.
- Distinguish public list prices from prices that can actually be booked.
- Cite primary provider documentation wherever possible.

## Expected outputs

- A source register with collection methodology.
- A clean, versioned sample of comparable public compute offers.
- A notebook that reproduces descriptive statistics and visualizations.
- A report that distinguishes evidence, interpretation, and open questions.

## Current conclusion

No empirical conclusion yet. The first task is to build a defensible dataset and determine whether observed price dispersion remains after controlling for product and contract attributes.
