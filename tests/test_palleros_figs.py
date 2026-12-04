"""Exercise the Palleros command on a synthetic bitmap and PDF page."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw, ImageOps


ROOT = Path(__file__).resolve().parents[1]
HAVE_PDFIMAGES = shutil.which("pdfimages") is not None
HAVE_PDFTOTEXT = shutil.which("pdftotext") is not None


def pdf_stream(data, attributes=b""):
    return (b"<< /Length %d %s >>\nstream\n" % (len(data), attributes)
            + data + b"\nendstream")


def make_page(path):
    """Embed a generated 1-bit ink mask and add a caption in the text layer."""
    mask = Image.new("1", (96, 72))
    draw = ImageDraw.Draw(mask)
    draw.rectangle((8, 5, 23, 8), fill=255)
    draw.rectangle((19, 24, 71, 38), fill=255)

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 96 72] /Contents 4 0 R "
        b"/Resources << /XObject << /Mask 5 0 R >> /Font << /F1 6 0 R >> >> >>",
        pdf_stream(b"q 96 0 0 72 0 0 cm /Mask Do Q\n"
                   b"BT /F1 9 Tf 10 12 Td (Figure 1.2 Test) Tj ET"),
        pdf_stream(mask.tobytes(), b"/Type /XObject /Subtype /Image /Width 96 /Height 72 "
                   b"/ColorSpace /DeviceGray /BitsPerComponent 1"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(b"%d 0 obj\n" % number + obj + b"\nendobj\n")
    xref = len(pdf)
    size = len(objects) + 1
    pdf.extend(b"xref\n0 %d\n0000000000 65535 f \n" % size)
    for offset in offsets:
        pdf.extend(b"%010d 00000 n \n" % offset)
    pdf.extend(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (size, xref))
    path.write_bytes(pdf)
    return ImageOps.invert(mask.convert("L")).convert("1")


class PallerosCLI(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)

    def run_cli(self, *args, path=None, code=0):
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
        if path is not None:
            env["PATH"] = path
        result = subprocess.run([sys.executable, "-m", "irspec", *args], cwd=self.folder,
                                env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result

    def assert_bitmap(self, filename, expected):
        with Image.open(self.folder / filename) as image:
            self.assertEqual(image.mode, "1")
            self.assertEqual(image.size, expected.size)
            self.assertEqual(image.tobytes(), expected.tobytes())

    def test_help_lists_command_and_subcommands(self):
        self.assertIn("irspec palleros", self.run_cli("--help").stdout)
        help_text = self.run_cli("palleros", "--help", path="").stdout
        self.assertIn("usage: irspec palleros", help_text)
        self.assertIn("{page,auto,crop,build}", help_text)
        crop_help = self.run_cli("palleros", "crop", "--help", path="").stdout
        for option in ("--out-dir", "--rotate", "--deskew", "--angle"):
            self.assertIn(option, crop_help)

    def test_pdfimages_missing_has_one_line_of_guidance(self):
        result = self.run_cli("palleros", "page", "synthetic.pdf", "1", path="", code=1)
        self.assertEqual(result.stderr, "pdfimages not found on PATH (poppler-utils)\n")

    def test_crop_rotates_the_page_before_taking_the_box(self):
        page = make_page(self.folder / "synthetic.pdf")
        page.save(self.folder / "page.png")
        box = (30, 15, 51, 73)
        self.run_cli("palleros", "crop", "page.png", "sample", "30,15,51,73",
                     "--rotate", "-90", "--out-dir", "crop", path="")
        self.assert_bitmap("crop/Palleros_sample.png",
                           page.transpose(Image.Transpose.ROTATE_270).crop(box))

    @unittest.skipUnless(HAVE_PDFIMAGES, "Palleros PDF extraction needs pdfimages (poppler-utils)")
    def test_page_and_build_use_the_inverted_ink_mask(self):
        page = make_page(self.folder / "synthetic page.pdf")
        self.run_cli("palleros", "page", "synthetic page.pdf", "1", "--out-dir", "page")
        self.assert_bitmap("page/p1.png", page)

        (self.folder / "figures.tsv").write_text(
            "PDF\tsynthetic page.pdf\n# Two crops on one page\n\nsample\t1\t15,20,76,44\n"
            "header\t1\t4,2,28,12\t0.0\n", encoding="utf-8",
        )
        self.run_cli("palleros", "build", "figures.tsv", "--out-dir", "build")
        self.assert_bitmap("build/p1.png", page)
        self.assert_bitmap("build/Palleros_sample.png", page.crop((15, 20, 76, 44)))
        self.assert_bitmap("build/Palleros_header.png", page.crop((4, 2, 28, 12)))

        self.run_cli("palleros", "build", "figures.tsv", "--out-dir", "build", path="")
        self.assert_bitmap("build/Palleros_sample.png", page.crop((15, 20, 76, 44)))

    @unittest.skipUnless(HAVE_PDFIMAGES, "Palleros auto needs pdfimages (poppler-utils)")
    @unittest.skipUnless(HAVE_PDFTOTEXT, "Palleros auto needs pdftotext (poppler-utils)")
    def test_auto_proposes_a_box_from_the_caption(self):
        page = make_page(self.folder / "synthetic.pdf")
        result = self.run_cli("palleros", "auto", "synthetic.pdf", "1", "--out-dir", "auto")
        self.assertRegex(result.stdout, r"Fig\. 1\.2\s+13,18,77,44")
        self.assert_bitmap("auto/p1.png", page)
        with Image.open(self.folder / "auto/p1_boxes.png") as preview:
            self.assertEqual(preview.size, (32, 24))
