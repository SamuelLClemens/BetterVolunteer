"""IRS Form 990 e-file data (R3, United States): read one filing's XML (mission, website, phone, address, programs) and fetch a single filing out of the IRS's public bulk zip with HTTP range requests, so a batch never downloads a 100 MB archive. Source: https://apps.irs.gov/pub/epostcard/990/xml/<year>/ (public domain)."""

import csv
import io
import re
import struct
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

from . import clean

BASE = "https://apps.irs.gov/pub/epostcard/990/xml"
MAX_XML = 8 * 1024 * 1024
AGENT = "BetterVolunteerBot/1.0 (+https://bettervolunteer.org/)"
PROGRAM_TAGS = re.compile(r"ProgSrvcAccomActy(\d|Other)?Grp$|ProgramSrvcAccomplishmentGrp$")
PROGRAM_TEXT = ("Desc", "DescriptionProgramSrvcAccomTxt", "DescriptionProgramServiceAccomTxt")


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def parse(xml):
    """{mission, website, phone, address, programs, revenue} from one filing's bytes, or {} when it is not a readable 990. A document with a DOCTYPE or entity is refused (no entity expansion)."""
    if len(xml) > MAX_XML or b"<!DOCTYPE" in xml[:2000] or b"<!ENTITY" in xml[:20000]:
        return {}
    try:
        root = ET.fromstring(xml)  # noqa: S314  (a DOCTYPE or ENTITY was refused above, so nothing expands)
    except ET.ParseError:
        return {}
    found = {}
    programs = []
    filer = None
    for element in root.iter():
        name = _local(element.tag)
        if name == "Filer" and filer is None:
            filer = element
        elif name in ("MissionDesc", "ActivityOrMissionDesc") and "mission" not in found:
            found["mission"] = element.text or ""
        elif name == "WebsiteAddressTxt" and "website" not in found:
            found["website"] = element.text or ""
        elif name in ("CYTotalRevenueAmt", "TotalRevenueAmt") and "revenue" not in found:
            found["revenue"] = element.text or ""
    for (
        parent
    ) in root.iter():  # program lines in document order: the main one sits under the form itself
        under = _local(parent.tag)
        if under == "IRS990" or PROGRAM_TAGS.search(under):
            for child in parent:
                if _local(child.tag) in PROGRAM_TEXT and child.text:
                    programs.append(child.text)
    if filer is not None:
        pieces = {_local(e.tag): (e.text or "") for e in filer.iter()}
        found["phone"] = pieces.get("PhoneNum", "")
        street = pieces.get("AddressLine1Txt", "")
        place = ", ".join(
            p for p in (pieces.get("CityNm", ""), pieces.get("StateAbbreviationCd", "")) if p
        )
        found["address"] = ", ".join(p for p in (street, place, pieces.get("ZIPCd", "")[:5]) if p)
    lines = []
    for line in programs:
        line = re.sub(r"\s*-?\s*SEE SCHEDULE O\.?", "", line, flags=re.I)
        line = clean.text(line, 140)
        if line and line not in lines:
            lines.append(line)
    found["programs"] = lines[:6]
    try:
        found["revenue"] = int(float(found.get("revenue") or 0)) or None
    except ValueError:
        found["revenue"] = None
    return found


def load_index(path, year_label=None):
    """{EIN: (object_id, batch, return type, minus the tax period)} for the newest Form 990 of every filer in an IRS index CSV (`index_<year>.csv`, downloaded once by the person who runs the batch). Only 990 and 990EZ returns are kept (not 990-T or 990-PF)."""
    best = {}
    with open(path, newline="", encoding="utf-8", errors="replace") as handle:
        for row in csv.DictReader(handle):
            if row.get("RETURN_TYPE") not in ("990", "990EZ"):
                continue
            ein, period = row.get("EIN", ""), row.get("TAX_PERIOD", "")
            if ein not in best or period > best[ein][2]:
                best[ein] = (row["OBJECT_ID"], row["XML_BATCH_ID"], period, row["RETURN_TYPE"])
    return {
        ein: (oid, batch, "990" if ret == "990" else "990EZ", -int(period or 0))
        for ein, (oid, batch, period, ret) in best.items()
    }


class RangeFile(io.RawIOBase):
    """A read-only file over an https address that fetches only the bytes asked for, with HTTP range requests (the zip's directory first, then one entry)."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        head = urllib.request.Request(url, method="HEAD", headers={"User-Agent": AGENT})  # noqa: S310
        with urllib.request.urlopen(head, timeout=30) as response:  # noqa: S310  (a fixed IRS address)
            self.size = int(response.headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = (
            offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        )
        return self.pos

    def readinto(self, buffer):
        if self.pos >= self.size:
            return 0
        end = min(self.pos + len(buffer), self.size) - 1
        request = urllib.request.Request(  # noqa: S310
            self.url, headers={"Range": f"bytes={self.pos}-{end}", "User-Agent": AGENT}
        )
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
            data = response.read()
        buffer[: len(data)] = data
        self.pos += len(data)
        return len(data)


def open_batch(year, batch):
    """(zip directory, the range file under it) for one IRS bulk archive; reading the directory takes about ten seconds, so open each archive once per run."""
    stream = io.BufferedReader(RangeFile(f"{BASE}/{year}/{batch}.zip"), buffer_size=1 << 20)
    return zipfile.ZipFile(stream), stream


def read_filing(archive, stream, object_id):
    """The bytes of one filing from an open archive. The IRS stores them with Deflate64, which Python's zipfile cannot read, so the entry's raw bytes are fetched and inflated here."""
    import inflate64  # noqa: PLC0415  (only the batch needs it)

    info = archive.getinfo(f"{object_id}_public.xml")
    if info.file_size > MAX_XML:
        return b""
    stream.seek(info.header_offset)
    head = stream.read(30)
    name_len, extra_len = struct.unpack("<HH", head[26:30])
    stream.seek(info.header_offset + 30 + name_len + extra_len)
    raw = stream.read(info.compress_size)
    if info.compress_type == 9:
        return inflate64.Inflater().inflate(raw)
    import zlib  # noqa: PLC0415

    return zlib.decompress(raw, -15)
