import ssl
from decimal import Decimal
from types import SimpleNamespace

import pytest

from deploy import catalog_webservice as ws


@pytest.mark.parametrize("host,target", [("localhost", "127.0.0.1"), ("shop.example", "shop.example")])
def test_https_transport_preserves_tls_hostname_and_only_remaps_localhost(monkeypatch, host, target):
    addresses = []
    tls_names = []
    fake_socket = SimpleNamespace(setsockopt=lambda *args: None)

    def connect(address, *args, **kwargs):
        addresses.append(address)
        return fake_socket

    context = ssl.create_default_context()

    def wrap_socket(sock, server_hostname):
        assert sock is fake_socket
        tls_names.append(server_hostname)
        return sock

    monkeypatch.setattr(ws.socket, "create_connection", connect)
    monkeypatch.setattr(context, "wrap_socket", wrap_socket)
    connection = ws.LocalhostHTTPSConnection(host, 8443, context=context)
    connection.connect()

    assert addresses == [(target, 8443)]
    assert tls_names == [host]
    assert context.check_hostname
    assert context.verify_mode == ssl.CERT_REQUIRED


def test_key_is_not_sent_over_http():
    with pytest.raises(ValueError, match="HTTPS"):
        ws.Webservice("http://localhost:8080", "A" * 32)


def test_markers_identify_source_records_without_using_display_names():
    first = ws.source_marker("https://flyhouse.pl", "product-42")
    assert first == ws.source_marker("https://flyhouse.pl/", "product-42")
    assert first != ws.source_marker("https://other.example", "product-42")
    assert first != ws.source_marker("https://flyhouse.pl", "product-43")
    rows = [
        ws.element("product", 12, reference=first),
        ws.element("product", 13, reference=first),
    ]
    with pytest.raises(ws.WebserviceError, match="Multiple records"):
        ws.find_managed(rows, "reference")


def test_product_update_reuses_image_positions_and_updates_stock(tmp_path):
    class API:
        def __init__(self):
            self.saved = []
            self.uploads = []

        def save(self, resource, node):
            self.saved.append((resource, node))
            return int(node.findtext("id") or 12)

        def get_xml(self, endpoint):
            assert endpoint == "products/12"
            return ws.parse_xml(b"""
                <prestashop><product><id>12</id><active>1</active><associations>
                <images><image><id>50</id></image></images>
                <stock_availables><stock_available><id>60</id><id_product_attribute>0</id_product_attribute>
                </stock_available></stock_availables>
                </associations></product></prestashop>""")

        def upload_image(self, product_id, path, image_id):
            self.uploads.append((product_id, path, image_id))

    api = API()
    product = {
        "name": "Łódź do łowienia",
        "description": "Żółta & zielona\nOpis",
        "price_gross": 123,
        "vat_rate": 23,
        "weight_kg": 1.5,
        "quantity": 7,
        "prepared_images": [{"file": "first.jpg"}, {"file": "second.jpg"}],
    }
    ws.sync_product(
        api, product, "fish-d2-example", 12, [5, 3], [1], {Decimal(23): 4}, tmp_path
    )
    assert [resource for resource, _ in api.saved] == ["products", "stock_availables"]
    saved = api.saved[0][1]
    assert saved.findtext("price") == "100.000000"
    assert saved.findtext("id_tax_rules_group") == "4"
    assert saved.findtext("weight") == "1.500000"
    assert saved.findtext("link_rewrite/language") == "lodz-do-lowienia"
    assert saved.findtext("description/language") == "Żółta &amp; zielona<br>Opis"
    assert [
        c.findtext("id") for c in saved.findall("associations/categories/category")
    ] == ["5", "3"]
    assert api.saved[1][1].findtext("quantity") == "7"
    assert api.uploads == [
        (12, tmp_path / "first.jpg", 50),
        (12, tmp_path / "second.jpg", None),
    ]


def test_vat_configuration_recovers_incomplete_group_without_creating_duplicates():
    class API:
        def __init__(self):
            self.catalog = {
                "countries": [ws.element("country", 14)],
                "taxes": [ws.element("tax", 15, rate=23)],
                "tax_rule_groups": [
                    ws.element("tax_rule_group", 16, name="Fishing D2 PL 23%"),
                ],
                "tax_rules": [],
            }
            self.created = []

        def rows(self, resource, fields, **filters):
            return self.catalog[resource]

        def save(self, resource, node):
            assert resource == "tax_rules"
            assert node.findtext("id_tax_rules_group") == "16"
            assert node.findtext("id_tax") == "15"
            assert node.findtext("id_country") == "14"
            assert node.findtext("id_state") == "0"
            self.created.append(resource)
            self.catalog[resource].append(node)
            return 17

    api = API()
    for _ in range(2):
        assert ws.polish_vat_groups(api, {Decimal(23)}, [1]) == {
            Decimal(0): 0,
            Decimal(23): 16,
        }
    assert api.created == ["tax_rules"]
