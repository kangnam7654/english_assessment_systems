"""Public datasets this module downloads, with pinned checksums and licences."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    """One downloadable file.

    Attributes:
        name: Dataset key used on the command line.
        url: Download URL pinned to a fixed version.
        sha256: Expected checksum of the downloaded file.
        filename: Local file name under ``<data-dir>/<name>/raw``.
        license: Licence of the content.
        size_note: Human-readable download size.
    """

    name: str
    url: str
    sha256: str
    filename: str
    license: str
    size_note: str


SOURCES = {
    "clinc150": Source(
        name="clinc150",
        url="https://raw.githubusercontent.com/clinc/oos-eval/828f8093932c8fe6ca7936c3d2e52903b1c523de/data/data_full.json",
        sha256="36923c3705a59e08fe9c3883d8bc2dd966ef93e22cb78ac41171782a698d56e0",
        filename="data_full.json",
        license="CC BY 3.0",
        size_note="2.5 MB",
    ),
    "ell": Source(
        name="ell",
        url="https://archive.org/download/stackexchange/ell.stackexchange.com.7z",
        sha256="c070d74364edf888f3e184382f8b0f2b6837848bccaef323ae6bf3365e3109a5",
        filename="ell.stackexchange.com.7z",
        license="CC BY-SA 2.5/3.0/4.0 (per post)",
        size_note="237 MB",
    ),
}
