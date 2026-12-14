"""Catalog of PEP 594 and Python 3.12-3.14 removed modules and known upgrade blockers."""
from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class RemovedModuleInfo:
    name: str
    removed_in: Tuple[int, int]
    replacement: str
    pep: str = "PEP 594"


REMOVED_MODULES: Dict[str, RemovedModuleInfo] = {
    # Removed in Python 3.12
    "asynchat": RemovedModuleInfo("asynchat", (3, 12), "Use asyncio", "PEP 594"),
    "asyncore": RemovedModuleInfo("asyncore", (3, 12), "Use asyncio", "PEP 594"),
    "distutils": RemovedModuleInfo("distutils", (3, 12), "Use setuptools, packaging, or sysconfig", "PEP 632"),
    "imp": RemovedModuleInfo("imp", (3, 12), "Use importlib", "Stdlib"),
    "smtpd": RemovedModuleInfo("smtpd", (3, 12), "Use aiosmtpd", "PEP 594"),
    # Removed in Python 3.13 (PEP 594 dead batteries + lib2to3/tkinter.tix)
    "aifc": RemovedModuleInfo("aifc", (3, 13), "Use soundfile or standard wave"),
    "audioop": RemovedModuleInfo("audioop", (3, 13), "Install audioop-lts (drop-in) or use numpy/scipy"),
    "cgi": RemovedModuleInfo("cgi", (3, 13), "Use urllib.parse, email.message, or python-multipart"),
    "cgitb": RemovedModuleInfo("cgitb", (3, 13), "Use traceback or rich.traceback"),
    "chunk": RemovedModuleInfo("chunk", (3, 13), "Use struct or an IFF chunk parser"),
    "crypt": RemovedModuleInfo("crypt", (3, 13), "Use passlib, bcrypt, or argon2-cffi"),
    "imghdr": RemovedModuleInfo("imghdr", (3, 13), "Use Pillow (PIL.Image), puremagic, or filetype"),
    "lib2to3": RemovedModuleInfo("lib2to3", (3, 13), "Use libcst, bowler, or ruff", "Stdlib"),
    "mailcap": RemovedModuleInfo("mailcap", (3, 13), "Use mimetypes"),
    "msilib": RemovedModuleInfo("msilib", (3, 13), "Use WiX Toolset or msitools"),
    "nis": RemovedModuleInfo("nis", (3, 13), "Use ldap3 or python-ldap"),
    "nntplib": RemovedModuleInfo("nntplib", (3, 13), "Use pynntp"),
    "ossaudiodev": RemovedModuleInfo("ossaudiodev", (3, 13), "Use sounddevice or pyaudio"),
    "pipes": RemovedModuleInfo("pipes", (3, 13), "Use shlex.quote and subprocess"),
    "sndhdr": RemovedModuleInfo("sndhdr", (3, 13), "Use puremagic, filetype, or soundfile"),
    "spwd": RemovedModuleInfo("spwd", (3, 13), "Use python-pam or system auth helpers"),
    "sunau": RemovedModuleInfo("sunau", (3, 13), "Use soundfile"),
    "telnetlib": RemovedModuleInfo("telnetlib", (3, 13), "Use telnetlib3 or paramiko"),
    "tkinter.tix": RemovedModuleInfo("tkinter.tix", (3, 13), "Use tkinter.ttk", "Stdlib"),
    "uu": RemovedModuleInfo("uu", (3, 13), "Use base64 or binascii"),
    "xdrlib": RemovedModuleInfo("xdrlib", (3, 13), "Use struct or xdrlib3"),
    # Packaging ecosystem removals
    "pkg_resources": RemovedModuleInfo(
        "pkg_resources",
        (3, 13),
        "Use importlib.metadata / importlib.resources (removed in setuptools>=82)",
        "setuptools",
    ),
}

# Known third-party dependencies that fail or warn on Python 3.13+ unless replaced/paired.
KNOWN_BLOCKED_PACKAGES: Dict[str, str] = {
    "pydub": "pydub imports audioop (removed in 3.13); add audioop-lts or switch to pydub-lts.",
    "pdfminer": "pdfminer is abandoned; migrate to pdfminer.six or pypdf.",
    "fuzzywuzzy": "fuzzywuzzy is unmaintained; migrate to rapidfuzz.",
}
