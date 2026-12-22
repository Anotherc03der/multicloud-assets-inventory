"""Standalone HTML inventory report."""

import datetime
import html
import os
import re
from collections import Counter, defaultdict

from ..exposure import row_public_ips
from ..version import VERSION

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}
SEVERITY_COLORS = {
    "CRITICAL": "#e5484d",
    "HIGH": "#f76b15",
    "MEDIUM": "#d9a441",
    "LOW": "#63a98c",
    "INFO": "#8496a9",
}
CLOUD_COLORS = {"OCI": "#e8793a", "GCP": "#6b93b8"}
TENANCY_PALETTE = ["#e8793a", "#6b93b8", "#63a98c", "#c9809e", "#d9a441", "#8496a9"]


def tenancy_color_map(cloud_keys):
    """Assign each cloud scope a distinct deterministic edge color."""
    mapping = {}
    for index, key in enumerate(sorted(cloud_keys)):
        mapping[key] = TENANCY_PALETTE[index % len(TENANCY_PALETTE)]
    return mapping


def slug(value):
    return re.sub(r"[^a-z0-9]+", "-", str(value or "").lower()).strip("-") or "asset"


def esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def split_ips(value):
    return [part.strip() for part in re.split(r"[,;\s]+", str(value or "")) if part.strip()]


def truncate(value, length=42):
    value = str(value or "")
    if len(value) <= length:
        return value
    cut = value[: length - 1]
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut + " …"


def counter_bars(counter, total, color="#d9a441", limit=8, label_width=180):
    rows = []
    for label, count in counter.most_common(limit):
        width = max(3, round((count / max(total, 1)) * 100, 1))
        rows.append(
            "<div class='metric-row'>"
            f"<div class='metric-label' title='{esc(label)}'>{esc(truncate(label, 30))}</div>"
            "<div class='metric-track'>"
            f"<span style='width:{width}%;background:{color}'></span>"
            "</div>"
            f"<div class='metric-value'>{count}</div>"
            "</div>"
        )
    return "\n".join(rows) or "<p class='empty'>No records collected.</p>"


def severity_bars(external_rows):
    counts = Counter(str(row.get("severity") or "INFO").upper() for row in external_rows)
    rows = []
    total = max(len(external_rows), 1)
    for severity in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"):
        count = counts.get(severity, 0)
        width = max(3 if count else 0, round((count / total) * 100, 1))
        rows.append(
            "<div class='metric-row severity-row'>"
            f"<div class='metric-label'><span class='dot' style='background:{SEVERITY_COLORS[severity]}'></span>{severity}</div>"
            "<div class='metric-track'>"
            f"<span style='width:{width}%;background:{SEVERITY_COLORS[severity]}'></span>"
            "</div>"
            f"<div class='metric-value'>{count}</div>"
            "</div>"
        )
    return "\n".join(rows)


def donut_svg(external_rows):
    counts = Counter(str(row.get("severity") or "INFO").upper() for row in external_rows)
    total = max(sum(counts.values()), 1)
    radius = 54
    circumference = 2 * 3.141592653589793 * radius
    offset = 0.0
    segments = []
    for severity in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"):
        count = counts.get(severity, 0)
        if not count:
            continue
        length = circumference * count / total
        segments.append(
            f"<circle cx='70' cy='70' r='{radius}' fill='none' stroke='{SEVERITY_COLORS[severity]}' "
            f"stroke-width='18' stroke-dasharray='{length:.2f} {circumference - length:.2f}' "
            f"stroke-dashoffset='{-offset:.2f}' transform='rotate(-90 70 70)'/>"
        )
        offset += length
    actionable = sum(counts.get(key, 0) for key in ("CRITICAL", "HIGH", "MEDIUM"))
    return (
        "<svg class='donut' viewBox='0 0 140 140' role='img' aria-label='Exposure severity distribution'>"
        "<circle cx='70' cy='70' r='54' fill='none' stroke='#24324a' stroke-width='18'/>"
        + "".join(segments)
        + f"<text x='70' y='66' text-anchor='middle' class='donut-number'>{actionable}</text>"
        "<text x='70' y='88' text-anchor='middle' class='donut-label'>actionable</text>"
        "</svg>"
    )


def row_ip_set(row):
    return set(split_ips(row.get("ips")))


def topology_links(internal_rows, external_rows):
    cloud_ip_map = defaultdict(set)
    cloud_counts = Counter()
    for row in internal_rows:
        cloud_key = (str(row.get("cloud") or "Cloud"), str(row.get("tenancy") or "unknown tenancy"))
        cloud_counts[cloud_key] += 1
        for ip in row_ip_set(row):
            cloud_ip_map[ip].add(cloud_key)

    ordered_external = sorted(
        external_rows,
        key=lambda row: (
            SEVERITY_ORDER.get(str(row.get("severity") or "INFO").upper(), 9),
            str(row.get("asset") or ""),
        ),
    )
    return cloud_counts, cloud_ip_map, ordered_external


def node_text_lines(x, y, title, subtitle, title_class="node-title", subtitle_class="node-subtitle"):
    return (
        f"<text x='{x}' y='{y}' class='{title_class}'>{esc(truncate(title, 46))}</text>"
        f"<text x='{x}' y='{y + 18}' class='{subtitle_class}'>{esc(truncate(subtitle, 72))}</text>"
    )


def group_rows_by_ip(ordered_external):
    """Group consecutive same-IP rows so each public address renders once."""
    groups = []
    for row in ordered_external:
        ips = split_ips(row.get("ip"))
        primary_ip = ips[0] if ips else ""
        if groups and primary_ip and groups[-1][0] == primary_ip:
            groups[-1][1].append(row)
        else:
            groups.append((primary_ip, [row]))
    return groups


def topology_svg(internal_rows, external_rows):
    """Render a deterministic internal-to-external correlation atlas.

    Layout contract: every external asset row sits at a fixed vertical pitch;
    each unique public IP renders as one box vertically centered on the span
    of the rows that resolve to it, so rows sharing an address fan out from a
    single aligned node instead of duplicating boxes or floating mid-column.
    """
    width = 1200
    row_height = 44
    first_row_y = 74
    height = max(360, 132 + row_height * max(len(external_rows), 1))
    cloud_counts, cloud_ip_map, ordered_external = topology_links(internal_rows, external_rows)
    cloud_keys = sorted(cloud_counts)
    if not cloud_keys:
        cloud_keys = [("Cloud", "no internal inventory")]
    tenancy_colors = tenancy_color_map(cloud_keys)

    # Sort by severity, then IP, then asset: rows sharing an address cluster
    # adjacently inside each severity band, which the grouping step relies on.
    ordered_external = sorted(
        ordered_external,
        key=lambda row: (
            SEVERITY_ORDER.get(str(row.get("severity") or "INFO").upper(), 9),
            split_ips(row.get("ip"))[0] if split_ips(row.get("ip")) else "~",
            str(row.get("asset") or ""),
        ),
    )

    row_positions = []
    groups = []
    index = 0
    for ip, rows in group_rows_by_ip(ordered_external):
        ys = []
        for row in rows:
            y = first_row_y + index * row_height
            row_positions.append((row, y, ip))
            ys.append(y)
            index += 1
        center = sum([ys[0], ys[-1]]) / 2
        span = ys[-1] - ys[0]
        box_height = max(34, span + 38) if len(rows) > 1 else 34
        groups.append({"ip": ip, "rows": rows, "ys": ys, "center": center, "box_height": box_height})

    # Cloud cards stack at the top of the atlas in deterministic order:
    # clouds whose first correlated address appears earliest come first,
    # clouds with no correlation sink to the bottom of the stack.
    first_link = {}
    for key in cloud_keys:
        centers = [g["center"] for g in groups if g["ip"] and key in cloud_ip_map.get(g["ip"], set())]
        first_link[key] = min(centers) if centers else float("inf")
    cloud_y = {}
    for index, key in enumerate(sorted(cloud_keys, key=lambda k: (first_link[k], k))):
        cloud_y[key] = 92.0 + index * 74.0

    edges = []
    nodes = []
    labels = []

    for key in cloud_keys:
        y = cloud_y[key]
        cloud, tenancy = key
        color = tenancy_colors.get(key, "#8496a9")
        count = cloud_counts.get(key, 0)
        nodes.append(
            f"<g><rect x='36' y='{y - 29:.1f}' width='208' height='58' rx='14' class='cloud-node' "
            f"style='stroke:{color}'/>"
            f"<circle cx='58' cy='{y + 1:.1f}' r='7' fill='{color}'/>"
            + node_text_lines(76, y - 5, f"{cloud} · {tenancy}", f"{count} inventoried resources")
            + "</g>"
        )

    edge_index = 0
    for group in groups:
        ip = group["ip"]
        center = group["center"]
        linked_clouds = cloud_ip_map.get(ip, set()) if ip else set()
        linked = bool(linked_clouds)
        if ip:
            nodes.append(
                f"<g><rect x='410' y='{center - group['box_height'] / 2:.1f}' width='190' "
                f"height='{group['box_height']:.1f}' rx='12' "
                f"class='{'ip-node' if linked else 'ip-node-unlinked'}'/>"
                f"<text x='505' y='{center + 5:.1f}' text-anchor='middle' class='ip-text'>{esc(ip)}</text></g>"
            )
            for cloud_key in sorted(linked_clouds):
                start_y = cloud_y.get(cloud_key, first_row_y)
                edge_color = tenancy_colors.get(cloud_key, "#8496a9")
                lane = 290 + (edge_index % 6) * 16
                edge_index += 1
                edges.append(
                    f"<path d='M244 {start_y:.1f} C {lane} {start_y:.1f}, {lane + 36} {center:.1f}, 410 {center:.1f}' "
                    f"class='edge internal-edge' style='stroke:{edge_color}'/>"
                )
        else:
            nodes.append(
                f"<g><rect x='410' y='{center - 20:.1f}' width='190' height='40' rx='12' class='unlinked-node'/>"
                f"<text x='505' y='{center + 5:.1f}' text-anchor='middle' class='ip-text'>no resolved IP</text></g>"
            )

        edge_class = "external-edge" if linked else "unlinked-edge"
        for row, row_y in zip(group["rows"], group["ys"], strict=False):
            severity = str(row.get("severity") or "INFO").upper()
            color = SEVERITY_COLORS.get(severity, SEVERITY_COLORS["INFO"])
            if abs(center - row_y) < 1:
                d = f"M600 {row_y:.1f} L760 {row_y:.1f}"
            else:
                # Rows inside a shared-IP group connect horizontally from the
                # spanning box edge; only rows outside the box span curve.
                d = (
                    f"M600 {row_y:.1f} C 660 {row_y:.1f}, 712 {row_y:.1f}, 760 {row_y:.1f}"
                    if row_y < center - group["box_height"] / 2 or row_y > center + group["box_height"] / 2
                    else f"M600 {row_y:.1f} L760 {row_y:.1f}"
                )
            edges.append(
                f"<path d='{d}' class='edge {edge_class}' style='stroke:{color}'/>"
            )

    for row, y, _ip in row_positions:
        severity = str(row.get("severity") or "INFO").upper()
        color = SEVERITY_COLORS.get(severity, SEVERITY_COLORS["INFO"])
        asset = str(row.get("asset") or "unknown asset")
        provider = str(row.get("provider") or "unknown provider")
        kind = str(row.get("kind") or "external asset")
        nodes.append(
            f"<a href='#row-{esc(slug(asset))}' class='atlas-link'>"
            f"<g><rect x='760' y='{y - 19:.1f}' width='404' height='40' rx='11' class='asset-node' "
            f"style='stroke:{color}'/>"
            f"<circle cx='782' cy='{y + 1:.1f}' r='7' fill='{color}'/>"
            + node_text_lines(800, y - 4, asset, f"{severity} · {kind} · {provider}")
            + "</g></a>"
        )

    legend_y = height - 16
    swatches = []
    sx = 36
    for key in sorted(cloud_keys):
        color = tenancy_colors.get(key, "#8496a9")
        label = f"{key[0]} · {key[1]}"
        swatches.append(
            f"<rect x='{sx}' y='{legend_y - 9}' width='9' height='9' fill='{color}'/>"
            f"<text x='{sx + 14}' y='{legend_y}'>{esc(truncate(label, 26))}</text>"
        )
        sx += 14 + len(truncate(label, 26)) * 6.4 + 26
    labels.append(
        "<g class='legend'>"
        "<text x='36' y='34'>INTERNAL CONTROL PLANE</text>"
        "<text x='410' y='34'>PUBLIC ADDRESS</text>"
        "<text x='760' y='34'>EXTERNAL SERVICE</text>"
        + "".join(swatches)
        + f"<text x='{sx + 12}' y='{legend_y}'>solid = correlated · dashed = needs ownership validation</text>"
        "</g>"
    )

    inner = "".join(edges) + "".join(nodes) + "".join(labels)
    full = (
        f"<svg class='atlas-svg' viewBox='0 0 {width} {height}' role='img' "
        "aria-label='Internal cloud resources correlated with external exposure'>"
        + inner
        + "</svg>"
    )

    # Print slices: the same vector content reframed through shifted viewBox
    # windows, so each 16:9 slide page carries a readable segment of the atlas
    # instead of one illegibly scaled strip.
    rows_per_slice = 11
    slices = []
    if row_positions:
        total_rows = len(row_positions)
        for start_row in range(0, total_rows, rows_per_slice):
            y0 = first_row_y + start_row * row_height - 48
            slice_height = rows_per_slice * row_height + 78
            y0 = max(0.0, y0)
            if y0 + slice_height > height:
                slice_height = height - y0
            slices.append(
                f"<svg class='atlas-svg atlas-slice' viewBox='0 {y0:.1f} {width} {slice_height:.1f}' "
                "role='img' aria-label='Correlation atlas segment'>"
                + inner
                + "</svg>"
            )
    return full, slices


def internal_correlation(index, row):
    """Resolve an external row's public IPs to the internal resources terminating them."""
    hits = []
    seen = set()
    for ip in split_ips(row.get("ip")):
        for internal in index.get(ip, []):
            name = str(internal.get("name") or "resource")
            if name in seen:
                continue
            seen.add(name)
            private = [x for x in split_ips(internal.get("ips")) if x != ip]
            label = str(internal.get("type") or "resource")
            detail = f"{name} ({label})"
            if private:
                detail += f" — {', '.join(private[:2])}"
            hits.append(detail)
        if len(hits) >= 2:
            break
    return "; ".join(hits[:2]) or "—"


def external_table(external_rows, internal_index=None):
    rows = []
    for row in sorted(
        external_rows,
        key=lambda item: (
            SEVERITY_ORDER.get(str(item.get("severity") or "INFO").upper(), 9),
            str(item.get("asset") or ""),
        ),
    ):
        severity = str(row.get("severity") or "INFO").upper()
        color = SEVERITY_COLORS.get(severity, SEVERITY_COLORS["INFO"])
        row_id = slug(row.get("asset"))
        rows.append(
            f"<tr id='row-{esc(row_id)}'>"
            f"<td><span class='severity-pill' style='--sev:{color}'>{esc(severity)}</span></td>"
            f"<td class='asset-cell'>{esc(row.get('asset'))}</td>"
            f"<td class='mono'>{esc(row.get('ip'))}</td>"
            f"<td>{esc(row.get('kind'))}</td>"
            f"<td>{esc(row.get('provider'))}</td>"
            f"<td>{esc(row.get('ownership'))}</td>"
            f"<td class='status-cell'>{esc(row.get('status') or '—')}</td>"
            f"<td class='corr-cell'>{esc(internal_correlation(internal_index or {}, row))}</td>"
            f"<td class='note-cell'>{esc(row.get('exposure') or row.get('internal') or '—')}</td>"
            "</tr>"
        )
    return "\n".join(rows) or "<tr><td colspan='9'>No external assets collected.</td></tr>"


def cloud_inventory_table(internal_rows):
    grouped = defaultdict(Counter)
    public_counts = Counter()
    for row in internal_rows:
        key = (str(row.get("cloud") or "Cloud"), str(row.get("tenancy") or "unknown"))
        grouped[key][str(row.get("type") or "Resource")] += 1
        if row_public_ips(row):
            public_counts[key] += 1
    rows = []
    for key in sorted(grouped):
        count = sum(grouped[key].values())
        types = ", ".join(f"{name} ×{number}" for name, number in grouped[key].most_common(3))
        row_id = slug(row.get("asset"))
        rows.append(
            f"<tr id='row-{esc(row_id)}'>"
            f"<td><span class='cloud-chip'>{esc(key[0])}</span></td>"
            f"<td>{esc(key[1])}</td>"
            f"<td>{count}</td>"
            f"<td>{public_counts.get(key, 0)}</td>"
            f"<td>{esc(types)}</td>"
            "</tr>"
        )
    return "\n".join(rows) or "<tr><td colspan='5'>No internal resources collected.</td></tr>"


def build_html_report(cfg, internal_rows, external_rows, errors=None, offline=False):
    errors = errors or []
    total_internal = len(internal_rows)
    total_external = len(external_rows)
    public_internal = sum(1 for row in internal_rows if row_public_ips(row))
    actionable = sum(
        1
        for row in external_rows
        if str(row.get("severity") or "").upper() in {"CRITICAL", "HIGH", "MEDIUM"}
    )
    linked = 0
    internal_ip_index = set()
    internal_index = defaultdict(list)
    for row in internal_rows:
        ips = row_ip_set(row)
        internal_ip_index.update(ips)
        for ip in ips:
            internal_index[ip].append(row)
    for row in external_rows:
        if internal_ip_index.intersection(split_ips(row.get("ip"))):
            linked += 1

    generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    client = cfg.get("client_name") or "Multi-cloud estate"
    title = cfg.get("workbook_title") or "Cloud and External Asset Inventory"
    classification = cfg.get("classification") or "Internal"
    prepared_by = cfg.get("prepared_by") or "Security team"
    mode = "offline fixture" if offline else "live collection"
    resource_types = Counter(str(row.get("type") or "Resource") for row in internal_rows)
    ownership = Counter(str(row.get("ownership") or "Unclassified") for row in external_rows)
    providers = Counter(str(row.get("cloud") or "Cloud") for row in internal_rows)

    kpis = [
        ("Total assets", total_internal + total_external, "normalized inventory records", "#d9a441"),
        ("Internal resources", total_internal, "across configured cloud scopes", "#8496a9"),
        ("External assets", total_external, "public hostnames and services", "#e8793a"),
        ("Public cloud endpoints", public_internal, "internal rows with public IPs", "#e5484d"),
        ("Correlated exposures", linked, "external assets linked to cloud inventory", "#63a98c"),
    ]
    kpi_html = "\n".join(
        "<article class='kpi-card'>"
        f"<span class='kpi-rule' style='background:{color}'></span>"
        f"<div class='kpi-label'>{esc(label)}</div>"
        f"<div class='kpi-number'>{value}</div>"
        f"<div class='kpi-note'>{esc(note)}</div>"
        "</article>"
        for label, value, note, color in kpis
    )

    insights = list(cfg.get("insights") or [])
    derived = []
    severity_counts = Counter(str(row.get("severity") or "INFO").upper() for row in external_rows)
    crit_high = severity_counts.get("CRITICAL", 0) + severity_counts.get("HIGH", 0)
    if crit_high:
        derived.append(f"{crit_high} external assets carry critical or high severity and warrant first-pass remediation review.")
    vendor_count = ownership.get("Vendor-hosted", 0)
    if vendor_count:
        derived.append(f"{vendor_count} external assets are vendor-hosted; inventory correlation cannot reach them through client cloud scopes, so ownership and contractual flow-down decide their assurance.")
    outside = ownership.get("Outside governance", 0)
    if outside:
        derived.append(f"{outside} external assets resolve outside governed cloud organizations and need explicit ownership validation.")
    unlinked = total_external - linked
    if total_external:
        derived.append(f"{linked} of {total_external} external assets correlate to inventoried cloud resources; the remaining {unlinked} require manual ownership validation before scoping remediation.")
    if not insights:
        insights = derived
    atlas_full, atlas_slices = topology_svg(internal_rows, external_rows)
    atlas_print_html = "".join(f"<div class='print-slice'>{slc}</div>" for slc in atlas_slices)
    methodology = list(cfg.get("methodology") or [])
    scopes = []
    for profile in (cfg.get("oci") or {}).get("profiles", []) or []:
        scopes.append(f"OCI tenancy profile {profile}")
    for proj in (cfg.get("gcp") or {}).get("projects", []) or []:
        scopes.append(f"GCP project {proj.get('project_id')}")
    if scopes:
        methodology.insert(0, "Collection scopes: " + "; ".join(scopes) + f" · mode: {mode} · generated {generated}.")
    recon_inputs = ((cfg.get("external") or {}).get("recon_inputs")) or []
    if recon_inputs:
        names = ", ".join(f"{item.get('type')}:{os.path.basename(str(item.get('path')))}" for item in recon_inputs)
        methodology.insert(1, f"External surface inputs: {names}.")
    methodology_html = "\n".join(f"<li>{esc(item)}</li>" for item in methodology[:8])
    if not methodology_html:
        methodology_html = "<li>Read-only cloud API collection; external surface merged from recon exports and analyst register. Point-in-time state.</li>"

    insight_html = "\n".join(f"<li>{esc(item)}</li>" for item in insights[:6])
    if not insight_html:
        insight_html = "<li>Review correlated public addresses first, then ownership and severity outliers.</li>"

    error_note = ""
    if errors:
        error_note = f"<div class='error-note'>{len(errors)} enumeration error(s) were recorded. Review collector permissions before relying on completeness.</div>"

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="mcai {esc(VERSION)}">
<title>{esc(client)} · Cloud Asset Intelligence</title>
<style>
:root {{
  --bg:#101318; --panel:#151a21; --panel2:#1a212a; --line:#2a323d; --text:#e9e7e0;
  --muted:#98a1ad; --cyan:#d9a441; --violet:#8496a9; --coral:#f76b15; --amber:#d9a441; --mint:#63a98c;
  --crit:#e5484d;
  --mono:ui-monospace,SFMono-Regular,Consolas,monospace;
}}
* {{ box-sizing:border-box }}
html {{ background:var(--bg); scroll-behavior:smooth }}
body {{
  margin:0; color:var(--text); font-family:"Avenir Next","Segoe UI",system-ui,-apple-system,sans-serif;
  background:linear-gradient(180deg,#101318 0%,#12161c 60%,#0e1116 100%);
}}
body::before {{
  content:""; position:fixed; inset:0; pointer-events:none; opacity:.05;
  background-image:repeating-linear-gradient(0deg,rgba(233,231,224,.5) 0 1px,transparent 1px 4px);
}}
a {{ color:var(--cyan) }}
.report-shell {{ width:min(1760px,calc(100% - 48px)); margin:0 auto; padding:36px 0 56px; position:relative; counter-reset:section }}
.topbar {{ display:flex; align-items:center; justify-content:space-between; gap:20px; margin-bottom:26px; padding-bottom:16px; border-bottom:1px solid var(--line) }}
.brand {{ display:flex; align-items:center; gap:12px; font-weight:650; letter-spacing:.02em; font-size:15px }}
.brand-mark {{ width:34px; height:34px; border:1px solid #3d4654; border-radius:4px; display:grid; place-items:center; color:var(--cyan); font-family:var(--mono); font-size:13px; background:rgba(217,164,65,.06) }}
.top-meta {{ color:var(--muted); font-size:12px; text-align:right; font-family:var(--mono); line-height:1.6 }}
.export-bar {{ display:flex; gap:8px; margin-left:auto }}
.export-btn {{ border:1px solid #3d4654; border-radius:3px; background:#1a212a; color:#c8b584; font-family:var(--mono); font-size:11.5px; letter-spacing:.04em; padding:8px 12px; cursor:pointer }}
.export-btn:hover {{ border-color:var(--cyan); color:var(--cyan) }}
@media print {{ .export-bar {{ display:none }} }}
.editing h1,.editing h2,.editing td,.editing li,.editing .hero-copy {{ outline:1px dashed rgba(217,164,65,.35); outline-offset:2px }}
.hero {{ border:1px solid var(--line); border-radius:6px; padding:40px 38px 34px; background:linear-gradient(160deg,#171d26 0%,#141a22 100%); position:relative }}
.hero::before {{ content:""; position:absolute; top:0; left:0; right:0; height:3px; background:linear-gradient(90deg,var(--cyan) 0%,rgba(217,164,65,.15) 60%,transparent 100%) }}
.eyebrow {{ color:var(--cyan); text-transform:uppercase; letter-spacing:.22em; font-size:11px; font-weight:700; font-family:var(--mono) }}
.section .eyebrow::before {{ counter-increment:section; content:counter(section,decimal-leading-zero) " / "; color:#5c6773 }}
h1 {{ font-family:Georgia,"Times New Roman",serif; font-weight:400; font-size:clamp(36px,4.6vw,60px); line-height:1.04; margin:16px 0 18px; max-width:880px; letter-spacing:-.015em }}
.hero-copy {{ max-width:720px; color:#b4bcc7; font-size:16.5px; line-height:1.6; margin:0 }}
.hero-meta {{ display:flex; flex-wrap:wrap; gap:0; margin-top:28px; border:1px solid var(--line); border-radius:4px; overflow:hidden }}
.chip {{ border:none; border-right:1px solid var(--line); background:rgba(21,26,33,.6); color:#aab4c0; border-radius:0; padding:10px 16px; font-size:12.5px; font-family:var(--mono) }}
.chip:last-child {{ border-right:none }}
.chip strong {{ color:var(--text); font-weight:650 }}
.kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(215px,1fr)); gap:12px; margin:16px 0 }}
.kpi-card {{ position:relative; min-height:132px; border:1px solid var(--line); border-radius:4px; padding:18px 20px; background:var(--panel) }}
.kpi-rule {{ position:absolute; inset:0 auto 0 0; width:3px }}
.kpi-label {{ color:var(--muted); font-size:10.5px; text-transform:uppercase; letter-spacing:.14em; font-weight:700; font-family:var(--mono) }}
.kpi-number {{ font-size:44px; font-weight:600; letter-spacing:-.02em; margin-top:12px; font-variant-numeric:tabular-nums; font-family:var(--mono) }}
.kpi-note {{ color:var(--muted); font-size:12.5px; margin-top:6px }}
.section {{ margin-top:18px }}
.section-card {{ border:1px solid var(--line); border-radius:6px; background:var(--panel); overflow:hidden }}
.section-head {{ display:flex; justify-content:space-between; align-items:end; gap:20px; padding:22px 26px 14px; border-bottom:1px solid rgba(42,50,61,.5) }}
h2 {{ margin:0; font-size:21px; letter-spacing:-.01em; font-weight:600; font-family:Georgia,"Times New Roman",serif }}
.section-note {{ color:var(--muted); font-size:12.5px; max-width:520px; line-height:1.5 }}
.atlas-wrap {{ padding:12px 18px 18px; overflow-x:auto }}
.atlas-svg {{ min-width:980px; width:100%; display:block }}
.atlas-print {{ display:none }}
.cloud-node,.asset-node {{ fill:#1c232d; stroke-width:1.4 }}
.ip-node {{ fill:#1a2530; stroke:#d9a441; stroke-width:1.2 }}
.ip-node-unlinked {{ fill:#181f28; stroke:#4d5966; stroke-width:1.1; stroke-dasharray:4 4 }}
.unlinked-node {{ fill:#161c24; stroke:#4d5966; stroke-width:1.1; stroke-dasharray:4 4 }}
.edge {{ fill:none; stroke-width:2; opacity:.8 }}
.internal-edge {{ stroke-width:1.5; opacity:.4 }}
.unlinked-edge {{ stroke-dasharray:5 6; opacity:.45 }}
.faint {{ opacity:.22 }}
.node-title {{ fill:#eef4ff; font-size:14px; font-weight:650 }}
.node-subtitle {{ fill:#98a1ad; font-size:12px }}
.ip-text {{ fill:#e8d5ae; font-size:13px; font-family:var(--mono) }}
.legend text {{ fill:#6f7c8b; font-size:10.5px; letter-spacing:.13em; font-weight:700; font-family:var(--mono) }}
.legend text {{ font-size:10px }}
.two-col {{ display:grid; grid-template-columns:1.1fr .9fr; gap:0 }}
.two-col > .panel:first-child {{ border-right:1px solid rgba(42,50,61,.5) }}
.panel {{ border-top:1px solid var(--line); padding:20px 26px 24px }}
.panel h3 {{ margin:0 0 18px; font-size:11px; color:#98a1ad; letter-spacing:.16em; text-transform:uppercase; font-family:var(--mono); font-weight:700 }}
.metric-row {{ display:grid; grid-template-columns:minmax(118px,180px) 1fr 40px; gap:12px; align-items:center; margin:11px 0 }}
.metric-label {{ color:#c2c9d3; font-size:13px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis }}
.metric-track {{ height:6px; border-radius:0; background:#232b36; overflow:hidden }}
.metric-track span {{ display:block; height:100%; border-radius:0 }}
.metric-value {{ text-align:right; color:var(--text); font-variant-numeric:tabular-nums; font-weight:650; font-family:var(--mono); font-size:13px }}
.dot {{ display:inline-block; width:7px; height:7px; border-radius:0; margin-right:8px }}
.split-panel {{ display:grid; grid-template-columns:170px 1fr; gap:18px; align-items:center }}
.donut {{ width:158px; height:158px }}
.donut-number {{ fill:var(--text); font-size:32px; font-weight:650; font-family:var(--mono) }}
.donut-label {{ fill:var(--muted); font-size:10px; letter-spacing:.12em; text-transform:uppercase; font-family:var(--mono) }}
.filter-row {{ padding:0 26px 14px }}
.filter-input {{ width:100%; border:1px solid #333d49; border-radius:3px; background:#12171e; color:var(--text); padding:11px 14px; outline:none; font-family:var(--mono); font-size:13px }}
.filter-input:focus {{ border-color:var(--cyan); box-shadow:none }}
.table-wrap {{ overflow-x:auto; border-top:1px solid var(--line) }}
table {{ width:100%; border-collapse:collapse; min-width:900px; table-layout:fixed }}
td {{ overflow-wrap:anywhere }}
th {{ color:#7d8896; text-align:left; font-size:10.5px; letter-spacing:.14em; text-transform:uppercase; padding:12px 14px; border-bottom:1px solid var(--line); background:#12171e; font-family:var(--mono); font-weight:700 }}
td {{ padding:13px 14px; border-bottom:1px solid rgba(42,50,61,.6); color:#cfd5dd; vertical-align:top; font-size:13px }}
tr:hover td {{ background:rgba(217,164,65,.03) }}
tr:target td {{ background:rgba(217,164,65,.1) }}
.atlas-link {{ cursor:pointer }}
.atlas-link:hover .asset-node {{ stroke-width:2.4 }}
.asset-cell {{ font-weight:650; color:var(--text) }}
.mono {{ font-family:var(--mono); font-size:12px; white-space:nowrap }}
.note-cell {{ color:#a5aeba; overflow-wrap:anywhere }}
.corr-cell {{ color:#c8b584; font-family:var(--mono); font-size:11.5px; overflow-wrap:anywhere }}
.status-cell {{ font-variant-numeric:tabular-nums; font-family:var(--mono) }}
.severity-pill {{ white-space:nowrap; display:inline-flex; align-items:center; border:1px solid color-mix(in srgb,var(--sev) 60%,transparent); color:var(--sev); border-radius:2px; padding:3px 7px; font-size:10.5px; font-weight:700; font-family:var(--mono); letter-spacing:.06em }}
.cloud-chip {{ display:inline-flex; border-radius:2px; padding:4px 8px; background:rgba(217,164,65,.08); color:var(--cyan); font-weight:700; font-size:11.5px; font-family:var(--mono) }}
.insight-list {{ margin:0; padding:0 0 0 20px; color:#b4bcc7; line-height:1.65; font-size:14px }}
.insight-list li {{ margin:8px 0 }}
.error-note {{ margin:18px 26px 0; border:1px solid rgba(217,164,65,.4); color:#e8cf9a; border-radius:3px; padding:12px 14px; background:rgba(217,164,65,.05); font-size:13px }}
.footer {{ margin-top:24px; padding-top:14px; border-top:1px solid var(--line); color:#6f7c8b; display:flex; justify-content:space-between; gap:20px; font-size:11.5px; font-family:var(--mono) }}
.empty {{ color:var(--muted) }}
.print-footer {{ display:none; position:fixed; bottom:0; left:0; right:0; padding:4px 12mm; border-top:1px solid var(--line); color:#6f7c8b; font-family:var(--mono); font-size:9.5px; letter-spacing:.06em; background:var(--bg) }}
@media (max-width:980px) {{ .two-col {{ grid-template-columns:1fr }} .two-col > .panel:first-child {{ border-right:none }} }}
@media (max-width:620px) {{ .report-shell {{ width:calc(100% - 24px); padding-top:20px }} .hero {{ padding:24px }} .topbar,.footer {{ flex-direction:column; align-items:flex-start }} .top-meta {{ text-align:left }} }}
@page {{ size:A4; margin:14mm 12mm }}
@page slide {{ size:13.333in 7.5in; margin:0 }}
@media print {{
  html, body {{ background:#101318 !important; -webkit-print-color-adjust:exact; print-color-adjust:exact }}
  body::before {{ display:none }}
  .topbar {{ display:none }}
  .filter-row {{ display:none }}
  .footer {{ display:none }}
  .print-footer {{ display:block }}
  .atlas-screen {{ display:none }}
  .atlas-print {{ display:block }}
  .print-slice {{ break-inside:avoid; margin:6mm 0 }}
  .print-slice .atlas-svg {{ width:100%; height:auto; display:block }}
  .hero {{ page-break-after:always }}
  .kpi-grid {{ page-break-after:always }}
  .section-card {{ break-inside:auto }}
  tr, .metric-row, .panel {{ break-inside:avoid }}
  /* slide mode (report.html#slides): every block paginates onto exact 16:9 pages */
  body.slides .report-shell {{ width:100%; padding:0; margin:0 }}
  body.slides .hero, body.slides .kpi-grid, body.slides .section-card {{ page:slide }}
  body.slides .print-slice {{ page:slide; margin:0; page-break-before:always }}
  body.slides .hero {{ border:none; border-radius:0; border-bottom:2px solid var(--cyan) }}
  body.slides .section-card {{ border:none; border-radius:0; page-break-before:always; background:var(--bg) }}
  body.slides .print-slice .atlas-svg {{ max-height:6.2in; width:auto; max-width:100%; margin:0 auto }}
}}
</style>
</head>
<body>
<div class="report-shell">
  <header class="topbar">
    <div class="brand"><span class="brand-mark">mc</span><span>mcai · cloud asset intelligence</span></div>
    <nav class="export-bar" aria-label="Export">
      <button type="button" class="export-btn" onclick="document.body.classList.remove('slides');window.print()">Print / PDF document</button>
      <button type="button" class="export-btn" onclick="document.body.classList.add('slides');window.print()">Export 16:9 slides</button>
      <button type="button" class="export-btn" id="editToggle" onclick="toggleEdit()">Edit text</button>
    </nav>
    <div class="top-meta">generated {esc(generated)}<br>mcai v{esc(VERSION)} · {esc(mode)}</div>
  </header>

  <section class="hero">
    <div class="eyebrow">{esc(classification)}</div>
    <h1>{esc(client)} asset inventory</h1>
    <p class="hero-copy">A normalized control-plane and public-edge view across cloud providers, external services, ownership, and exposure severity. Built for fast review first, with machine-readable exports for downstream evidence.</p>
    <div class="hero-meta">
      <span class="chip"><strong>{esc(prepared_by)}</strong> prepared</span>
      <span class="chip">version <strong>{esc(cfg.get('document_version') or VERSION)}</strong></span>
      <span class="chip"><strong>{actionable}</strong> actionable exposure rows</span>
      <span class="chip"><strong>{len(errors)}</strong> collection errors</span>
    </div>
  </section>

  <section class="kpi-grid" aria-label="Inventory key metrics">
{kpi_html}
  </section>

  <section class="section section-card">
    <div class="section-head">
      <div><div class="eyebrow">correlation atlas</div><h2>Internal estate to public edge</h2></div>
      <div class="section-note">Solid paths mean the same public IP appears in both cloud inventory and external exposure data. Dashed paths need ownership validation.</div>
    </div>
    <div class="atlas-wrap atlas-screen">{atlas_full}</div>
    <div class="atlas-print">{atlas_print_html}</div>
  </section>

  <section class="section section-card">
    <div class="section-head">
      <div><div class="eyebrow">composition</div><h2>Inventory shape and exposure posture</h2></div>
      <div class="section-note">Distribution is calculated from normalized rows, not presentation-only values.</div>
    </div>
    <div class="two-col">
      <div class="panel">
        <h3>Top internal resource types</h3>
        {counter_bars(resource_types, max(total_internal, 1), '#d9a441')}
        <h3 style="margin-top:28px">Cloud distribution</h3>
        {counter_bars(providers, max(total_internal, 1), '#8496a9', limit=4)}
      </div>
      <div class="panel">
        <h3>External severity posture</h3>
        <div class="split-panel">
          {donut_svg(external_rows)}
          <div>{severity_bars(external_rows)}</div>
        </div>
        <h3 style="margin-top:26px">Ownership model</h3>
        {counter_bars(ownership, max(total_external, 1), '#ffbf69', limit=5)}
      </div>
    </div>
    {error_note}
  </section>

  <section class="section section-card">
    <div class="section-head">
      <div><div class="eyebrow">public edge</div><h2>External exposure register</h2></div>
      <div class="section-note">Filter by host, provider, severity, ownership, or exposure note.</div>
    </div>
    <div class="filter-row"><input class="filter-input" id="assetFilter" type="search" placeholder="Filter external assets…" aria-label="Filter external assets"></div>
    <div class="table-wrap"><table id="externalTable">
      <colgroup><col style="width:8%"><col style="width:15%"><col style="width:9%"><col style="width:11%"><col style="width:12%"><col style="width:10%"><col style="width:6%"><col style="width:17%"><col style="width:18%"></colgroup>
      <thead><tr><th>Severity</th><th>Asset</th><th>IP</th><th>Kind</th><th>Provider</th><th>Ownership</th><th>Status</th><th>Internal correlation</th><th>Assessment note</th></tr></thead>
      <tbody>{external_table(external_rows, internal_index)}</tbody>
    </table></div>
  </section>

  <section class="section section-card">
    <div class="section-head">
      <div><div class="eyebrow">control plane</div><h2>Cloud inventory summary</h2></div>
      <div class="section-note">Condensed by tenancy or project. Detailed rows remain available in CSV, JSONL, and workbook exports.</div>
    </div>
    <div class="table-wrap"><table>
      <thead><tr><th>Cloud</th><th>Scope</th><th>Resources</th><th>Public endpoints</th><th>Most common types</th></tr></thead>
      <tbody>{cloud_inventory_table(internal_rows)}</tbody>
    </table></div>
  </section>

  <section class="section section-card">
    <div class="section-head">
      <div><div class="eyebrow">review focus</div><h2>Operating observations</h2></div>
    </div>
    <div class="panel"><ul class="insight-list">{insight_html}</ul></div>
  </section>

  <section class="section section-card">
    <div class="section-head">
      <div><div class="eyebrow">evidence basis</div><h2>Methodology and provenance</h2></div>
      <div class="section-note">Collection scope, inputs, and interpretation limits for this artifact.</div>
    </div>
    <div class="panel"><ul class="insight-list">{methodology_html}</ul></div>
  </section>

  <div class="print-footer">{esc(classification)} · {esc(client)} · generated {generated} · mcai v{esc(VERSION)}</div>
  <footer class="footer">
    <span>{esc(title)}</span>
    <span>read-only collection · normalized exports · sha-256 artifact manifest</span>
  </footer>
</div>
<script>
if (location.hash === '#slides') document.body.classList.add('slides');
function toggleEdit() {{
  const on = document.body.classList.toggle('editing');
  document.querySelectorAll('h1,h2,.hero-copy,.chip,.section-note,td,li,.kpi-note,.node-title,.node-subtitle,.ip-text')
    .forEach(el => {{ el.contentEditable = on; }});
  document.getElementById('editToggle').textContent = on ? 'Editing on — print when done' : 'Edit text';
}}
const filter = document.getElementById('assetFilter');
const table = document.getElementById('externalTable');
if (filter && table) {{
  filter.addEventListener('input', () => {{
    const needle = filter.value.toLowerCase();
    table.querySelectorAll('tbody tr').forEach((row) => {{
      row.style.display = row.textContent.toLowerCase().includes(needle) ? '' : 'none';
    }});
  }});
}}
</script>
</body>
</html>
"""


def write_html_report(path, cfg, internal_rows, external_rows, errors=None, offline=False):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    content = build_html_report(cfg, internal_rows, external_rows, errors=errors, offline=offline)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    return path
