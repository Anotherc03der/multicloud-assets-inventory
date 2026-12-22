# Architecture

The tool uses a single collection pipeline with provider-specific collectors, a normalization layer, and output writers. The package is modular: collectors isolate provider APIs, `pipeline.py` orchestrates execution, and `outputs/` owns HTML, machine-readable, and workbook writers.

```mermaid
flowchart LR
    CFG["YAML or JSON config"] --> LOAD["Configuration loader"]
    OCI["OCI SDK list/get calls"] --> COLLECT["Provider collectors"]
    GCP["Google Cloud REST list calls"] --> COLLECT
    EXT["dnsx, httpx, and analyst rows"] --> COLLECT
    LOAD --> COLLECT
    COLLECT --> NORMALIZE["Normalize, deduplicate, and attribute"]
    NORMALIZE --> WRITERS["Output writers"]
    WRITERS --> HTML["Standalone HTML report"]
    WRITERS --> XLSX["Excel workbook"]
    WRITERS --> CSV["CSV feeds"]
    WRITERS --> JSONL["JSONL events"]
    WRITERS --> META["Run JSON and manifest"]
```

| Stage | Responsibility |
|---|---|
| Configuration | Loads YAML or JSON from an explicit path, environment variable, working directory, or project root |
| OCI collector | Enumerates compartments and subscribed regions using read-only OCI SDK calls |
| GCP collector | Uses a service-account access token for authenticated read-only REST calls |
| External collector | Parses dnsx and httpx exports, applies suffix filters, provider rules, kind rules, and analyst findings |
| Workbook builder | Produces cover, dashboard, cloud inventories, external surface, vendor attribution, and data dictionary sheets |
| Export writer | Produces a standalone HTML report, normalized CSV, JSONL, run metadata, and checksum manifests |

Provider SDK imports are lazy. A user can run offline or collect one provider without installing the other provider SDK.

The design keeps environment-specific naming, ownership statements, provider attribution rules, severity decisions, and recon input paths in configuration rather than source code.

## Module boundary

| Module | Notes |
|---|---|
| `mcai.cli` | Argument parsing and command entry |
| `mcai.config` | YAML/JSON loading, config discovery, path resolution |
| `mcai.collectors.oci` | OCI compartment, region, network, compute, storage, database, Kubernetes, and DNS reads |
| `mcai.collectors.gcp` | Google Cloud REST reads using short-lived access tokens |
| `mcai.collectors.external` | File-based recon normalization and analyst attribution |
| `mcai.exposure` | Public exposure and enrichment helpers |
| `mcai.pipeline` | Offline fixture loading, live collection orchestration, report assembly |
| `mcai.outputs` | Standalone HTML report, machine-readable exports, and styled workbook rendering |

`src/mcai/cloud_asset_inventory.py` re-exports the implementation for compatibility with existing imports. New integrations should depend on the focused modules rather than that compatibility module.
