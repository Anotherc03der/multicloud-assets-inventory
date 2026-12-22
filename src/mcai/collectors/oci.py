"""Oracle Cloud Infrastructure inventory collector."""

def collect_oci(cfg):
    """Enumerate OCI resources for each configured CLI profile.

    Uses per-compartment list calls because the Python SDK does not expose
    compartment_id_in_subtree on compute; regions are restricted to the
    tenancy's region subscriptions (unsubscribed regions answer 401).
    """
    rows, errors = [], []
    from concurrent.futures import ThreadPoolExecutor

    import oci

    def scan_cell(base_cfg, prof, cnames, region, comp):
        local, errs = [], []
        c = dict(base_cfg)
        c["region"] = region
        comp_name = cnames.get(comp, "?")[:40]

        def put(rtype, name, status, ips, extra):
            local.append({"cloud": "OCI", "tenancy": prof, "type": rtype, "name": name,
                          "region": region, "status": status, "ips": ips, "extra": extra,
                          "comp": comp_name})

        try:
            cc = oci.core.ComputeClient(c)
            inst_ips = {}
            try:
                vn = oci.core.VirtualNetworkClient(c)
                for va in cc.list_vnic_attachments(compartment_id=comp).data:
                    iid = getattr(va, "instance_id", None)
                    vid = getattr(va, "vnic_id", None)
                    if not (iid and vid):
                        continue
                    try:
                        v = vn.get_vnic(vid).data
                        ips = [x for x in (getattr(v, "public_ip", None), getattr(v, "private_ip", None)) if x]
                        inst_ips.setdefault(iid, []).extend(ips)
                    except Exception:
                        pass
            except Exception:
                pass
            for i in cc.list_instances(compartment_id=comp).data:
                ips = inst_ips.get(i.id, [])
                put("Compute instance", i.display_name, i.lifecycle_state,
                    ",".join(dict.fromkeys(ips)), str(i.shape))
        except Exception as e:
            errs.append(f"compute/{region}: {type(e).__name__}")
        try:
            net = oci.core.VirtualNetworkClient(c)
            for v in net.list_vcns(compartment_id=comp).data:
                put("VCN", v.display_name, v.lifecycle_state, "", "cidr=" + ",".join(getattr(v, "cidr_blocks", []) or []))
            try:
                for p in net.list_public_ips(compartment_id=comp, scope="REGION").data:
                    put("Reserved public IP", getattr(p, "display_name", "") or "", p.lifecycle_state,
                        p.ip_address, "assigned=" + str(getattr(p, "assigned_entity_id", None) is not None))
            except Exception as e:
                errs.append(f"public_ips/{region}: {type(e).__name__}")
        except Exception as e:
            errs.append(f"vcn/{region}: {type(e).__name__}")
        try:
            for lb in oci.load_balancer.LoadBalancerClient(c).list_load_balancers(compartment_id=comp).data:
                exposure = "internal" if getattr(lb, "is_private", False) else "internet-facing"
                put("Load balancer", lb.display_name, getattr(lb, "lifecycle_state", ""),
                    ",".join(x.ip_address for x in (lb.ip_addresses or [])),
                    "{}, {} shape".format(exposure, getattr(lb, "shape_name", "")))
        except Exception as e:
            errs.append(f"lb/{region}: {type(e).__name__}")
        try:
            oc = oci.object_storage.ObjectStorageClient(c)
            ns = oc.get_namespace().data
            for b in oc.list_buckets(namespace_name=ns, compartment_id=comp, limit=500).data:
                tier = getattr(b, "storage_tier", None) or "standard"
                pub = getattr(b, "public_access_type", None) or "private"
                put("Object storage bucket", b.name, "ACTIVE", "", f"tier={tier.lower()} public={pub}")
        except Exception as e:
            errs.append(f"buckets/{region}: {type(e).__name__}")
        try:
            net = oci.core.VirtualNetworkClient(c)
            for s in net.list_subnets(compartment_id=comp).data:
                put("Subnet", s.display_name, s.lifecycle_state, "",
                    "cidr={} dhcp={}".format(getattr(s, "cidr_block", ""), getattr(s, "dhcp_options_id", "") is not None))
            for n in net.list_network_security_groups(compartment_id=comp).data:
                put("Network security group", n.display_name, n.lifecycle_state, "",
                    f"egress_rules={len(getattr(n, 'egress_security_rules', None) or [])}")
        except Exception as e:
            errs.append(f"subnets/{region}: {type(e).__name__}")
        try:
            ce = oci.container_engine.ContainerEngineClient(c)
            for k in ce.list_clusters(compartment_id=comp).data:
                put("OKE cluster", k.name, k.lifecycle_state, "", "k8s={}".format(getattr(k, "kubernetes_version", "")))
                try:
                    for np_ in ce.list_node_pools(compartment_id=comp, cluster_id=k.id).data:
                        nodes = getattr(np_, "node_config_details", None)
                        size = getattr(nodes, "size", "") if nodes else ""
                        shape = getattr(getattr(nodes, "node_shape", ""), "value", "") if nodes else ""
                        put("OKE node pool", f"{k.name}/{np_.name}", getattr(np_, "lifecycle_state", ""),
                            "", f"nodes={size} shape={shape}")
                except Exception as e:
                    errs.append(f"oke_nodes/{region}: {type(e).__name__}")
        except Exception as e:
            errs.append(f"oke/{region}: {type(e).__name__}")
        try:
            db = oci.database.DatabaseClient(c)
            for a in db.list_autonomous_databases(compartment_id=comp).data:
                put("Autonomous DB", a.display_name, a.lifecycle_state, "",
                    f"{a.db_workload} cpu={a.cpu_core_count}")
            for d in db.list_db_systems(compartment_id=comp).data:
                put("DB system", d.display_name, d.lifecycle_state, "", "shape={}".format(getattr(d, "shape", "")))
        except Exception as e:
            errs.append(f"db/{region}: {type(e).__name__}")
        try:
            fs = oci.file_storage.FileStorageClient(c)
            for ad in oci.identity.IdentityClient(c).list_availability_domains(comp).data:
                for f in fs.list_file_systems(compartment_id=comp, availability_domain=ad.name).data:
                    put("File storage", getattr(f, "display_name", None) or getattr(f, "name", ""),
                        getattr(f, "lifecycle_state", ""), "",
                        "metered=%sG" % ((getattr(f, "metered_bytes", None) or 0) // 2**30))
        except Exception as e:
            errs.append(f"filestorage/{region}: {type(e).__name__}")
        try:
            bs = oci.bastion.BastionClient(c)
            for b in bs.list_bastions(compartment_id=comp).data:
                put("Bastion", getattr(b, "display_name", "") or getattr(b, "name", ""),
                    getattr(b, "lifecycle_state", ""), "", "target={}".format(getattr(b, "target_subnet_id", "")[-12:]))
        except Exception as e:
            errs.append(f"bastion/{region}: {type(e).__name__}")
        try:
            for z in oci.dns.DnsClient(c).list_zones(compartment_id=comp).data:
                put("DNS zone", getattr(z, "name", "") or "", getattr(z, "lifecycle_state", ""),
                    "", "scope={}".format(getattr(z, "scope", "")))
        except Exception as e:
            errs.append(f"dns/{region}: {type(e).__name__}")
        return local, errs

    for prof in cfg.get("profiles", []):
        try:
            base = oci.config.from_file(profile_name=prof)
        except Exception as e:
            errors.append(f"{prof}: profile load failed ({type(e).__name__})")
            continue
        tenancy = base["tenancy"]
        cnames, comp_ids = {tenancy: "root"}, [tenancy]
        regions = []
        try:
            iam = oci.identity.IdentityClient(base)
            comps = iam.list_compartments(tenancy, compartment_id_in_subtree=True).data
            cnames.update({c.id: c.name for c in comps})
            comp_ids += [c.id for c in comps]
            subs = iam.list_region_subscriptions(tenancy).data
            regions = [s.region_name for s in subs if getattr(s, "status", "READY") == "READY"]
        except Exception as e:
            errors.append(f"{prof}: compartment/region lookup failed ({type(e).__name__})")
        if not regions:
            regions = [base.get("region", "")]
        tasks = [(r, comp) for r in regions for comp in comp_ids]
        with ThreadPoolExecutor(max_workers=16) as ex:
            futs = [ex.submit(scan_cell, base, prof, cnames, r, comp) for r, comp in tasks]
            for f in futs:
                local, errs = f.result()
                rows.extend(local)
                errors.extend(errs)
    return rows, errors
