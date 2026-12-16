"""SEO helpers: page meta and schema.org JSON-LD builders."""
from flask import current_app

SITE_DESCRIPTION = (
    "Characterized synthetic peptides for in vitro and non-clinical laboratory research. "
    "Supplied only to verified research organizations, with lot-specific certificates of analysis."
)


def site_name() -> str:
    return current_app.config["SITE_NAME"]


def base_url() -> str:
    return current_app.config["BASE_URL"].rstrip("/")


def page_meta(title=None, description=None, path=None, noindex=False, og_type="website", jsonld=None) -> dict:
    """Meta for the layout. Private pages (account, cart, admin, auth) pass noindex=True."""
    full_title = f"{title} | {site_name()}" if title else f"{site_name()} | Research peptides for verified laboratories"
    return {
        "title": full_title,
        "description": (description or SITE_DESCRIPTION)[:300],
        "canonical": base_url() + path if path is not None else None,
        "noindex": noindex,
        "og_type": og_type,
        "jsonld": jsonld or [],
    }


def organization_ld() -> dict:
    return {
        "@context": "https://schema.org", "@type": "Organization", "@id": f"{base_url()}/#organization",
        "name": site_name(), "url": base_url() + "/", "description": SITE_DESCRIPTION,
    }


def website_ld() -> dict:
    return {
        "@context": "https://schema.org", "@type": "WebSite", "@id": f"{base_url()}/#website",
        "name": site_name(), "url": base_url() + "/", "publisher": {"@id": f"{base_url()}/#organization"},
        "potentialAction": {
            "@type": "SearchAction",
            "target": {"@type": "EntryPoint", "urlTemplate": f"{base_url()}/catalog?q={{search_term_string}}"},
            "query-input": "required name=search_term_string",
        },
    }


def breadcrumb_ld(items: list[tuple[str, str]]) -> dict:
    return {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": base_url() + path}
            for i, (name, path) in enumerate(items, start=1)
        ],
    }


def product_ld(p, sizes) -> dict:
    """Product schema. Prices are gated behind verified accounts, so no Offer is published."""
    props = [
        ("CAS number", p["cas_number"]), ("Molecular formula", p["molecular_formula"]),
        ("Molecular weight", p["molecular_weight"]), ("Sequence", p["sequence"]),
        ("Purity specification", p["purity_spec"]), ("Form", p["form"]), ("Storage", p["storage"]),
        ("Intended use", "For research use only. Not for human or veterinary use."),
    ]
    ld = {
        "@context": "https://schema.org", "@type": "Product", "@id": f"{base_url()}/products/{p['slug']}#product",
        "name": p["name"], "description": p["description"], "category": p["category"],
        "url": f"{base_url()}/products/{p['slug']}", "brand": {"@type": "Brand", "name": site_name()},
        "additionalProperty": [{"@type": "PropertyValue", "name": n, "value": v} for n, v in props if v],
    }
    if sizes:
        ld["sku"] = sizes[0]["sku"]
    return ld


def item_list_ld(products) -> dict:
    return {
        "@context": "https://schema.org", "@type": "ItemList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "url": f"{base_url()}/products/{p['slug']}", "name": p["name"]}
            for i, p in enumerate(products, start=1)
        ],
    }


def faq_ld(qas) -> dict:
    return {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qas
        ],
    }
