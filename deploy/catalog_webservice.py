"""Import the prepared catalog using the native PrestaShop Webservice."""

import html
import json
import logging
import re
import socket
import ssl
import unicodedata
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from hashlib import sha256
from http.client import HTTPSConnection
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener
from uuid import uuid4
from xml.etree import ElementTree as XML

LOGGER = logging.getLogger("deploy.catalog.webservice")
PAGE_SIZE = 100


class WebserviceError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class LocalhostHTTPSConnection(HTTPSConnection):
    def connect(self):
        if self.host.lower() == "localhost":
            def connect_ipv4(address, *args, **kwargs):
                return socket.create_connection(("127.0.0.1", address[1]), *args, **kwargs)

            self._create_connection = connect_ipv4
        super().connect()


class LocalhostHTTPSHandler(HTTPSHandler):
    def https_open(self, request):
        return self.do_open(LocalhostHTTPSConnection, request, context=self._context)


class Webservice:
    def __init__(self, url, key, ca_file=None):
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or (parsed.query or parsed.fragment)
        ):
            raise ValueError("Pass an HTTPS shop URL without credentials or a query.")
        if not re.fullmatch(r"[A-Za-z0-9]{32}", key):
            raise ValueError(
                "PRESTASHOP_WEBSERVICE_KEY must contain 32 alphanumeric characters."
            )
        self.base = url.rstrip("/") + "/api/"
        self.auth = "Basic " + b64encode(f"{key}:".encode("ascii")).decode("ascii")
        context = ssl.create_default_context(cafile=ca_file)
        self.opener = build_opener(NoRedirect(), LocalhostHTTPSHandler(context=context))

    def request(self, method, endpoint, *, params=None, data=None, content_type=None):
        url = self.base + endpoint
        if params:
            url += "?" + urlencode(params)
        headers = {"Authorization": self.auth}
        if content_type:
            headers["Content-Type"] = content_type
        request = Request(url, data, headers, method=method)
        try:
            with self.opener.open(request, timeout=45) as response:
                return response.read()
        except HTTPError as error:
            detail = ""
            try:
                message = XML.fromstring(error.read(8192)).findtext(".//error/message")
                if message:
                    detail = ": " + " ".join(message.split())[:400]
            except XML.ParseError:
                pass
            raise WebserviceError(
                f"{method} {endpoint}: HTTP {error.code}{detail}"
            ) from None
        except (URLError, OSError) as error:
            raise WebserviceError(f"{method} {endpoint}: {error}") from None

    def get_xml(self, endpoint, params=None):
        return parse_xml(self.request("GET", endpoint, params=params))

    def rows(self, resource, fields, **filters):
        offset = 0
        while True:
            params = {
                "display": "[" + ",".join(fields) + "]",
                "sort": "[id_ASC]",
                "limit": f"{offset},{PAGE_SIZE}",
                **{f"filter[{key}]": str(value) for key, value in filters.items()},
            }
            rows = self.get_xml(resource, params).findall(f"./{resource}/*")
            yield from rows
            if len(rows) < PAGE_SIZE:
                break
            offset += PAGE_SIZE

    def save(self, resource, entity):
        record_id = entity.findtext("id")
        operation = "PATCH" if record_id else "POST"
        endpoint = f"{resource}/{record_id}" if record_id else resource
        root = XML.Element("prestashop")
        root.append(entity)
        result = parse_xml(
            self.request(
                operation,
                endpoint,
                data=XML.tostring(root, encoding="utf-8", xml_declaration=True),
                content_type="application/xml",
            )
        )
        return required_int(result, f"./{entity.tag}/id")

    def upload_image(self, product_id, path, image_id=None):
        boundary = uuid4().hex
        header = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="image"; filename="product.jpg"\r\n'
            "Content-Type: image/jpeg\r\n\r\n"
        )
        body = (
            header.encode("ascii")
            + path.read_bytes()
            + f"\r\n--{boundary}--\r\n".encode("ascii")
        )
        endpoint = f"images/products/{product_id}"
        if image_id is not None:
            endpoint += f"/{image_id}"
        self.request(
            "POST",
            endpoint,
            params={"ps_method": "PUT"} if image_id is not None else None,
            data=body,
            content_type=f"multipart/form-data; boundary={boundary}",
        )


def parse_xml(data):
    try:
        return XML.fromstring(data)
    except XML.ParseError as error:
        raise WebserviceError("The Webservice did not return valid XML.") from error


def required_int(entity, path="id"):
    try:
        return int(entity.findtext(path))
    except (ValueError, TypeError) as error:
        raise WebserviceError(
            f"Missing or invalid {path} in the Webservice response."
        ) from error


def element(tag, record_id=None, **values):
    node = XML.Element(tag)
    if record_id is not None:
        XML.SubElement(node, "id").text = str(record_id)
    for name, value in values.items():
        XML.SubElement(node, name).text = str(value)
    return node


def localized(node, languages, **values):
    for name, value in values.items():
        field = XML.SubElement(node, name)
        for language in languages:
            XML.SubElement(field, "language", id=str(language)).text = value


def source_marker(base_url, source_id):
    return (
        "fish-d2-"
        + sha256(f"{base_url.rstrip('/')}\n{source_id}".encode()).hexdigest()[:32]
    )


def find_managed(rows, marker_path):
    found = {}
    for row in rows:
        marker = row.findtext(marker_path, "")
        if marker.startswith("fish-d2-"):
            if marker in found:
                raise WebserviceError(f"Multiple records already use {marker}.")
            found[marker] = required_int(row)
    return found


def polish_vat_groups(api, needed_rates, languages):
    countries = list(api.rows("countries", ("id",), iso_code="PL", active=1))
    if len(countries) != 1:
        raise WebserviceError("Exactly one active Polish country is required.")
    country = required_int(countries[0])
    rates = {
        required_int(row): Decimal(row.findtext("rate"))
        for row in api.rows("taxes", ("id", "rate"), active=1, deleted=0)
    }
    active_groups = {
        required_int(row): row.findtext("name")
        for row in api.rows("tax_rule_groups", ("id", "name"), active=1, deleted=0)
    }
    rules_by_group = {}
    fields = (
        "id",
        "id_tax_rules_group",
        "id_tax",
        "id_state",
        "zipcode_from",
        "zipcode_to",
    )
    for rule in api.rows("tax_rules", fields, id_country=country):
        rules_by_group.setdefault(required_int(rule, "id_tax_rules_group"), []).append(
            rule
        )
    groups = {Decimal(0): 0}
    for group_id in sorted(active_groups):
        rules = rules_by_group.get(group_id, [])
        if len(rules) != 1:
            continue
        rule = rules[0]
        if rule.findtext("id_state") == "0" and all(
            rule.findtext(field, "").strip() in {"", "0"}
            for field in ("zipcode_from", "zipcode_to")
        ):
            rate = rates.get(required_int(rule, "id_tax"))
            if rate is not None:
                groups.setdefault(rate, group_id)

    existing_taxes = {
        rate: tax_id for tax_id, rate in sorted(rates.items(), reverse=True)
    }
    for rate in sorted(needed_rates - groups.keys()):
        label = f"Fishing D2 PL {rate.normalize():f}%"
        matching_groups = [
            group for group, name in active_groups.items() if name == label
        ]
        try:
            if len(matching_groups) > 1 or any(
                rules_by_group.get(group) for group in matching_groups
            ):
                raise WebserviceError(f"Conflicting tax configuration for {label}.")
            tax_id = existing_taxes.get(rate)
            if tax_id is None:
                tax = element("tax", rate=f"{rate:f}", active=1)
                localized(tax, languages, name=label)
                tax_id = api.save("taxes", tax)
            group_id = (
                matching_groups[0]
                if matching_groups
                else api.save(
                    "tax_rule_groups",
                    element("tax_rule_group", name=label, active=1),
                )
            )
            api.save(
                "tax_rules",
                element(
                    "tax_rule",
                    id_tax_rules_group=group_id,
                    id_tax=tax_id,
                    id_country=country,
                    id_state=0,
                    zipcode_from=0,
                    zipcode_to=0,
                    behavior=0,
                ),
            )
            groups[rate] = group_id
        except WebserviceError as error:
            LOGGER.error("VAT %s%%: %s", rate, error)
    return groups


def sync_product(
    api, entry, marker, existing, category_ids, languages, vat_groups, images
):
    rate = Decimal(str(entry.get("vat_rate") or 0))
    if rate not in vat_groups:
        raise WebserviceError(f"No active nationwide Polish tax group for {rate}% VAT.")
    net = Decimal(str(entry["price_gross"])) / (1 + rate / 100)
    weight = Decimal(str(entry.get("weight_kg") or 0))
    fields = {
        "reference": marker,
        "id_category_default": category_ids[0],
        "id_tax_rules_group": vat_groups[rate],
        "price": f"{net:.6f}",
        "weight": f"{weight:.6f}",
        "visibility": "both",
        "available_for_order": 1,
        "show_price": 1,
    }
    if existing is None:
        fields.update(active=0, product_type="standard", state=1)
    node = element("product", existing, **fields)
    normalized = unicodedata.normalize("NFKD", entry["name"].lower().replace("ł", "l"))
    ascii_name = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")[:115] or marker
    localized(
        node,
        languages,
        name=entry["name"],
        link_rewrite=slug,
        description=html.escape(entry["description"]).replace("\n", "<br>"),
    )
    categories = XML.SubElement(XML.SubElement(node, "associations"), "categories")
    for category_id in category_ids:
        categories.append(element("category", category_id))
    product_id = api.save("products", node)
    saved = api.get_xml(f"products/{product_id}").find("product")
    if saved is None:
        raise WebserviceError("The Webservice did not return the saved product.")
    stock_ids = [
        required_int(stock)
        for stock in saved.findall("./associations/stock_availables/stock_available")
        if stock.findtext("id_product_attribute") == "0"
    ]
    if len(stock_ids) != 1:
        raise WebserviceError(
            f"Expected one base stock record for product {product_id}."
        )
    if saved.findtext("product_type") != "combinations":
        api.save(
            "stock_availables",
            element(
                "stock_available",
                stock_ids[0],
                quantity=entry["quantity"],
                out_of_stock=0,
            ),
        )
    current_images = [
        required_int(image) for image in saved.findall("./associations/images/image")
    ]
    for index, image in enumerate(entry["prepared_images"]):
        image_id = current_images[index] if index < len(current_images) else None
        api.upload_image(product_id, images / image["file"], image_id)
    if saved.findtext("active") != "1":
        api.save("products", element("product", product_id, active=1))
    return product_id


def existing_id(index, marker, mapped):
    discovered = index.get(marker)
    if mapped and discovered and mapped != discovered:
        raise WebserviceError(f"Source mapping conflicts with API record {marker}.")
    return mapped or discovered


def sync_catalog(api, catalog, images, home_category, mappings):
    languages = [required_int(row) for row in api.rows("languages", ("id",), active=1)]
    if not languages:
        raise WebserviceError("No active shop language found.")
    if api.get_xml(f"categories/{home_category}").find("category") is None:
        raise WebserviceError("The configured home category was not found.")
    needed_rates = {
        Decimal(str(product.get("vat_rate") or 0)) for product in catalog["products"]
    }
    vat_groups = polish_vat_groups(api, needed_rates, languages)
    category_index = find_managed(
        api.rows("categories", ("id", "link_rewrite")), "link_rewrite/language"
    )
    product_index = find_managed(api.rows("products", ("id", "reference")), "reference")
    source = catalog["source"]["base_url"]
    ids, depths = {}, {}
    report = {
        resource: {"created": 0, "updated": 0, "rejected": 0}
        for resource in ("categories", "products")
    }

    for category in catalog["categories"]:
        source_id = category["source_id"]
        parent = category["parent_source_id"]
        marker = source_marker(source, source_id)
        try:
            existing = existing_id(
                category_index, marker, mappings["categories"].get(source_id)
            )
            node = element(
                "category",
                existing,
                id_parent=home_category if parent is None else ids[parent],
                active=int(category["active"]),
            )
            localized(node, languages, name=category["name"])
            if existing is None:
                localized(node, languages, link_rewrite=marker)
            ids[source_id] = api.save("categories", node)
            category["webservice_id"] = ids[source_id]
            depths[source_id] = 1 if parent is None else depths[parent] + 1
        except (WebserviceError, KeyError) as error:
            report["categories"]["rejected"] += 1
            LOGGER.error("Category %s: %s", source_id, error)
        else:
            report["categories"]["updated" if existing else "created"] += 1

    def sync_entry(entry):
        source_id = entry["source_id"]
        marker = source_marker(source, source_id)
        try:
            existing = existing_id(
                product_index, marker, mappings["products"].get(source_id)
            )
            ordered = sorted(
                entry["category_ids"], key=depths.__getitem__, reverse=True
            )
            if not entry["prepared_images"]:
                raise WebserviceError("Product has no prepared image.")
            entry["webservice_id"] = sync_product(
                api,
                entry,
                marker,
                existing,
                [ids[key] for key in ordered],
                languages,
                vat_groups,
                images,
            )
        except (WebserviceError, KeyError, OSError) as error:
            LOGGER.error("Product %s: %s", source_id, error)
            return "rejected"
        return "updated" if existing else "created"

    with ThreadPoolExecutor(max_workers=4) as executor:
        for index, result in enumerate(
            executor.map(sync_entry, catalog["products"]), start=1
        ):
            report["products"][result] += 1
            if index % 100 == 0:
                LOGGER.info(
                    "Processed %d/%d products through Webservice",
                    index,
                    len(catalog["products"]),
                )
    print(json.dumps(report), flush=True)
    return report
