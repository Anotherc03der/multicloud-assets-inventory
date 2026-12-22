# Provider setup

## Oracle Cloud Infrastructure

Create an OCI CLI profile for each tenancy. The configured API user needs read access to compute, virtual networking, load balancing, object storage, container engine, database, file storage, bastion, identity, and DNS services.

```yaml
oci:
  profiles: [OCI_PROD]
```

The collector reads the profile from `~/.oci/config`. No key material is stored in the project configuration.

## Google Cloud

Create a service account with a read-only role such as `roles/viewer`, enable the required APIs, and place the JSON key outside the repository. Reference the key path in the ignored runtime configuration.

```yaml
gcp:
  projects:
    - project_id: example-project
      sa_key: "~/.config/gcloud/example-service-account.json"
      run_regions: [us-central1]
```

The collector uses the key only to mint an access token during the run.

## External recon inputs

The external collector accepts generic `dnsx` and `httpx` text exports. Hostnames are filtered by configured suffixes before they enter the report. Analyst findings and hand-maintained rows remain explicit configuration input.
