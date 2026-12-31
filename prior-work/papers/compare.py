"""Check whether the published Figure 7 graphics have the same PDF drawing instructions."""

import argparse
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen

from pypdf import PdfReader

MANIFEST = Path(__file__).with_name("figures.json")


def figure(pdf, record):
    page = PdfReader(io.BytesIO(pdf)).pages[record["page"] - 1]
    name = record["pdf_object"]
    source = page.get_contents() if name == "/page" else page["/Resources"]["/XObject"][name]
    stream = source.get_data()
    if not all(term in stream for term in (b"unit_conversion", b"linguistic_mappings")):
        raise ValueError("The expected legend labels are missing")
    return stream


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, help="Read <key>.pdf files from this directory")
    args = parser.parse_args()
    records = json.loads(MANIFEST.read_text())
    if set(records) != {"v1", "v2", "v3", "tmlrpaper", "linearities"}:
        raise ValueError("Expected four papers and one reference graphic")
    reference = None
    for key, record in records.items():
        if args.local:
            pdf = (args.local / f"{key}.pdf").read_bytes()
        else:
            with urlopen(record["url"], timeout=120) as response:
                pdf = response.read()
        if hashlib.sha256(pdf).hexdigest() != record["pdf_sha256"]:
            raise ValueError(f"{key} PDF differs from the archived source. Recheck its provenance.")
        stream = figure(pdf, record)
        if reference is None:
            reference = stream
        digest = hashlib.sha256(stream).hexdigest()
        if stream != reference or digest != record["figure_content_sha256"]:
            raise ValueError(f"Different drawing instructions in {key}")
        if len(stream) != record["figure_content_length"]:
            raise ValueError(f"Wrong length for {key}")
        if stream.find(b"unit_conversion") != record["unit_conversion_offset"]:
            raise ValueError(f"Wrong legend offset in {key}")
        print(f"{key:12} page {record['page']:2}   {len(stream)} bytes   {digest}")
    print("All five decoded drawing streams are byte-identical.")


if __name__ == "__main__":
    main()
