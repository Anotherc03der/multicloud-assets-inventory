"""Google Cloud inventory collector."""

import json
import os
import re
import time
import urllib.error
import urllib.request


def collect_gcp(cfg):
    """Enumerate GCP resources for each configured project via REST."""
    rows, errors = [], []
    import google.auth.transport.requests
    import google.oauth2.service_account as gsa

    for proj in cfg.get("projects", []):
        key = os.path.expanduser(proj["sa_key"])
        pid = proj["project_id"]
        try:
            cred = gsa.Credentials.from_service_account_file(
                key, scopes=["https://www.googleapis.com/auth/cloud-platform"])
            cred.refresh(google.auth.transport.requests.Request())
        except Exception as e:
            errors.append(f"{pid}: credential load failed ({type(e).__name__})")
            continue
        tok = cred.token

        def api(url, token=tok):
            for attempt in (1, 2):
                req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
                try:
                    return json.loads(urllib.request.urlopen(req, timeout=30).read())
                except urllib.error.HTTPError as e:
                    if e.code < 500 or attempt == 2:
                        return {"__err__": e.code}
                    time.sleep(1.5)
                except Exception as e:
                    if attempt == 2:
                        return {"__err__": str(e)[:120]}
                    time.sleep(1.5)

        def put(rtype, name, region, status, ips, extra, project_id=pid):
            rows.append({"cloud": "GCP", "tenancy": project_id, "type": rtype, "name": name,
                         "region": region, "status": status, "ips": ips, "extra": extra})

        r = api(f"https://compute.googleapis.com/compute/v1/projects/{pid}/aggregated/instances?maxResults=500")
        if isinstance(r, dict) and "__err__" not in r:
            for zone, z in r.get("items", {}).items():
                zone_name = zone.split("/")[-1]
                region_name = re.sub(r"-[a-z]$", "", zone_name)
                for i in z.get("instances", []):
                    ips = []
                    for ni in i.get("networkInterfaces", []):
                        for ac in ni.get("accessConfigs", []):
                            if ac.get("natIP"):
                                ips.append(ac["natIP"])
                        if ni.get("networkIP"):
                            ips.append(ni["networkIP"])
                    put("Compute instance", i.get("name"), region_name, i.get("status"),
                        ",".join(ips), "zone={} {}".format(zone_name, i.get("machineType", "").split("/")[-1]))
        elif isinstance(r, dict) and r.get("__err__"):
            errors.append(f"{pid}: instances ({r['__err__']})")

        r = api(f"https://compute.googleapis.com/compute/v1/projects/{pid}/aggregated/forwardingRules?maxResults=500")
        if isinstance(r, dict) and "items" in r:
            for reg, rv in r["items"].items():
                for f in rv.get("forwardingRules", []):
                    target = (f.get("backendService") or f.get("target") or "").split("/")[-1]
                    put("Load balancer (forwarding rule)", f.get("name"), reg.split("/")[-1],
                        f.get("IPProtocol", ""), f.get("IPAddress", ""),
                        "{} -> {}".format(f.get("portRange") or ",".join(f.get("ports", []) or []), target))
        r = api(f"https://compute.googleapis.com/compute/v1/projects/{pid}/global/backendServices?maxResults=200")
        for b in (r.get("items", []) if isinstance(r, dict) else []):
            put("Backend service", b.get("name"), "global", b.get("loadBalancingScheme", ""),
                "", "protocol={} backends={}".format(b.get("protocol", ""), len(b.get("backends", []))))

        r = api(f"https://compute.googleapis.com/compute/v1/projects/{pid}/global/networks?maxResults=200")
        for n in (r.get("items", []) if isinstance(r, dict) else []):
            put("VPC network", n.get("name"), "global", "N/A", "",
                "mode=%s" % ("auto" if n.get("autoCreateSubnetworks") else "custom"))
        r = api(f"https://compute.googleapis.com/compute/v1/projects/{pid}/global/firewalls?maxResults=200")
        for f in (r.get("items", []) if isinstance(r, dict) else []):
            allow = []
            for pr in f.get("allowed", []) or []:
                allow.append(pr.get("IPProtocol", "?") + (":" + ",".join(pr.get("ports", [])[:3]) if pr.get("ports") else ""))
            put("Firewall rule", f.get("name"), "global", f.get("direction", ""), "",
                "{} -> {}".format("+".join(allow)[:80], ",".join((f.get("sourceRanges") or [])[:3])))

        r = api(f"https://compute.googleapis.com/compute/v1/projects/{pid}/aggregated/subnetworks?maxResults=500")
        if isinstance(r, dict) and "items" in r:
            for reg, rv in r["items"].items():
                for s in rv.get("subnetworks", []):
                    put("Subnetwork", s.get("name"), reg.split("/")[-1], s.get("ipCidrRange", ""),
                        "", "purpose={}".format(s.get("purpose", "")))

        r = api(f"https://container.googleapis.com/v1/projects/{pid}/locations/-/clusters")
        for k in (r.get("clusters", []) if isinstance(r, dict) else []):
            put("GKE cluster", k.get("name"), k.get("location", ""), k.get("status", ""),
                k.get("endpoint", ""), "nodes={}".format(k.get("currentNodeCount", "")))
            loc = k.get("location", "")
            np_url = (f"https://container.googleapis.com/v1/projects/{pid}/locations/{loc}"
                      f"/clusters/{k.get('name')}/nodePools")
            nr = api(np_url)
            for np_ in (nr.get("nodePools", []) if isinstance(nr, dict) else []):
                cfg_ = np_.get("config", {})
                put("GKE node pool", "{}/{}".format(k.get("name"), np_.get("name")), loc,
                    np_.get("status", ""), "",
                    "nodes={} machine={}".format(cfg_.get("initialNodeCount", ""),
                                             cfg_.get("machineType", "").split("/")[-1]))

        r = api(f"https://sqladmin.googleapis.com/v1/projects/{pid}/instances")
        for s in (r.get("items", []) if isinstance(r, dict) else []):
            ips = ",".join(a.get("ipAddress", "") for a in s.get("ipAddresses", []) if a.get("ipAddress"))
            put("Cloud SQL instance", s.get("name"), s.get("region", ""), s.get("state", ""),
                ips, "{} {}".format(s.get("databaseVersion", ""), s.get("settings", {}).get("tier", "")))

        for region in proj.get("run_regions", []):
            r = api(f"https://run.googleapis.com/v2/projects/{pid}/locations/{region}/services")
            for s in (r.get("services", []) if isinstance(r, dict) else []):
                put("Cloud Run service", s.get("name", "").split("/")[-1], region,
                    s.get("terminalCondition", {}).get("state", ""), "", "uri={}".format(s.get("uri", "")))

        r = api(f"https://dns.googleapis.com/dns/v1/projects/{pid}/managedZones")
        zones = r.get("managedZones", []) if isinstance(r, dict) else []
        for z in zones:
            put("Cloud DNS zone", z.get("dnsName"), "global", z.get("visibility", ""),
                "", "id={}".format(z.get("id", "")))
            rr = api(f"https://dns.googleapis.com/dns/v1/projects/{pid}/managedZones/{z['id']}/rrsets?maxResults=200")
            for rec in (rr.get("rrsets", []) if isinstance(rr, dict) else []):
                if rec.get("type") in ("A", "AAAA", "CNAME"):
                    vals = rec.get("rrdatas", [])
                    ips = ",".join(v for v in vals if re.match(r"^[0-9.:a-fA-F]+$", v.strip()))
                    put("DNS record", rec.get("name"), z.get("dnsName", ""), rec.get("type", ""),
                        ips, ",".join(vals[:2])[:120])

        r = api(f"https://storage.googleapis.com/storage/v1/b?project={pid}&maxResults=200")
        for b in (r.get("items", []) if isinstance(r, dict) else []):
            pap = b.get("iamConfiguration", {}).get("publicAccessPrevention")
            put("Storage bucket", b.get("name"), b.get("location", ""),
                "pap-enforced" if pap == "enforced" else "review",
                "", "class={}".format(b.get("storageClass", "")))

        r = api(f"https://iam.googleapis.com/v1/projects/{pid}/serviceAccounts")
        for s in (r.get("accounts", []) if isinstance(r, dict) else []):
            put("Service account", s.get("email", "").split("@")[0], "global",
                "disabled" if s.get("disabled") else "active", "", s.get("displayName", "") or "")

        for url, _region_label in (
            (f"https://compute.googleapis.com/compute/v1/projects/{pid}/aggregated/addresses?maxResults=200", "agg"),
        ):
            r = api(url)
            if isinstance(r, dict) and "items" in r:
                for reg, rv in r["items"].items():
                    for a in rv.get("addresses", []):
                        put("Reserved IP", a.get("name"), reg.split("/")[-1], a.get("status", ""),
                            a.get("address", ""), a.get("purpose", ""))
    return rows, errors
