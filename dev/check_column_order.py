import argparse
import difflib
import json
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ORDER_FILE = ROOT / "dev" / "column-order.json"
TABLES = {
    "delivery_salesperson": ("dev/fixtures.html", "fixture-delivery-salesperson"),
    "delivery_admin_dispatch": ("dev/fixtures.html", "fixture-delivery-admin"),
    "delivery_production_operational": ("dev/fixtures.html", "fixture-delivery-production"),
    "production_store": ("production-store.html", None),
    "route_admin": ("dev/fixtures.html", "route-admin-table"),
    "delivery_activity": ("dev/fixtures.html", "delivery-activity-table"),
    "route_activity": ("route-admin.html", "route-activity-table"),
    "designer": ("designer.html", "designer-queue-table"),
    "artwork_admin": ("admin.html", None),
    "users": ("users.html", None),
}


class TableHeaders(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.current_table = None
        self.current_header = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "table":
            self.current_table = {
                "id": attributes.get("id", ""),
                "classes": attributes.get("class", "").split(),
                "columns": [],
            }
        elif tag == "th" and self.current_table is not None:
            self.current_header = {
                "label": "",
                "classes": attributes.get("class", "").split(),
            }

    def handle_data(self, data):
        if self.current_header is not None:
            self.current_header["label"] += data

    def handle_endtag(self, tag):
        if tag == "th" and self.current_header is not None:
            self.current_header["label"] = " ".join(self.current_header["label"].split())
            self.current_table["columns"].append(self.current_header)
            self.current_header = None
        elif tag == "table" and self.current_table is not None:
            self.tables.append(self.current_table)
            self.current_table = None


def collect_orders():
    orders = {}
    for name, (relative_path, table_class) in TABLES.items():
        parser = TableHeaders()
        parser.feed((ROOT / relative_path).read_text(encoding="utf-8"))
        matches = [
            table for table in parser.tables
            if table_class is None or table_class in table["classes"] or table_class == table["id"]
        ]
        if len(matches) != 1 or not matches[0]["columns"]:
            raise RuntimeError(f"Expected one header table for {name} in {relative_path}")
        orders[name] = matches[0]["columns"]
    return orders


def main():
    argument_parser = argparse.ArgumentParser()
    argument_parser.add_argument("--check", action="store_true")
    args = argument_parser.parse_args()
    generated = json.dumps(collect_orders(), ensure_ascii=False, indent=2) + "\n"

    if not args.check:
        ORDER_FILE.write_text(generated, encoding="utf-8")
        print(f"Wrote {ORDER_FILE.relative_to(ROOT)}")
        return 0

    baseline = ORDER_FILE.read_text(encoding="utf-8")
    if baseline == generated:
        print("Column order diff: <empty>")
        return 0

    print("".join(difflib.unified_diff(
        baseline.splitlines(keepends=True),
        generated.splitlines(keepends=True),
        fromfile="dev/column-order.json (before)",
        tofile="dev/column-order.json (current)",
    )), end="")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
