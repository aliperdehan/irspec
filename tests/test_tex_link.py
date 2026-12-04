"""Exercise the public link command with kpathsea and a temporary user tree."""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from irspec import tex_link

ROOT = Path(__file__).resolve().parents[1]
STYLE = ROOT / 'tex' / 'irspec.sty'


@unittest.skipUnless(shutil.which('kpsewhich'), 'needs kpsewhich')
class TexLink(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.home = self.root / 'texmf-home'
        self.link = self.home / 'tex/latex/irspec'
        self.marker = self.link.with_name('.irspec-link.json')
        self.project = self.root / 'project'
        self.distribution = self.root / 'distribution'
        self.project.mkdir()
        self.distribution.mkdir()
        self.env = {
            **os.environ,
            'PYTHONPATH': str(ROOT / 'src'),
            'TEXMFHOME': str(self.home),
            'TEXMFVAR': str(self.root / 'texmf-var'),
            'TEXINPUTS': os.pathsep.join(('.', '$TEXMFHOME/tex/latex//', str(self.distribution))),
            'PYTHONDONTWRITEBYTECODE': '1',
        }

    def run_link(self, *args, code=0):
        result = subprocess.run([sys.executable, '-m', 'irspec', 'tex', 'link', *args],
                                cwd=self.project, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout if code == 0 else result.stderr

    def write_distribution_style(self, release):
        self.distribution.joinpath(STYLE.name).write_text(
            f'\\ProvidesPackage{{irspec}}[2026/11/25 v{release} Test package]\n', encoding='utf-8')

    def test_links_checkout_and_reports_the_active_copy(self):
        self.assertIn('Linked', self.run_link())
        self.assertTrue(self.link.is_symlink())
        self.assertEqual(self.link.resolve(), STYLE.parent)
        self.assertIn('Already linked', self.run_link())
        status = self.run_link('--status')
        self.assertIn(str(self.link / STYLE.name), status)
        self.assertIn('irspec-managed link in TEXMFHOME', status)
        self.assertIn('Unlinked', self.run_link('--unlink'))
        self.assertFalse(self.link.is_symlink())
        self.assertIn('could not find', self.run_link('--status'))

    def test_same_or_newer_distribution_copy_takes_precedence(self):
        current = tex_link.version(STYLE)
        self.assertIsNotNone(current)
        prefix, patch_number = current.rsplit('.', 1)
        newer = f'{prefix}.{int(patch_number) + 1}'
        for v in (current, newer):
            with self.subTest(version=v):
                self.write_distribution_style(v)
                self.assertIn('no link is needed', self.run_link())
                self.assertFalse(self.link.is_symlink())
                self.assertIn(f'v{v}, first match outside TEXMFHOME', self.run_link('--status'))

    def test_links_over_an_older_distribution_copy(self):
        self.write_distribution_style('0.3.12')
        self.assertIn('Linked', self.run_link())
        self.assertIn(str(self.link / STYLE.name), self.run_link('--status'))
        self.run_link('--unlink')
        self.assertIn(str(self.distribution / STYLE.name), self.run_link('--status'))

    def test_managed_link_reports_a_newer_distribution_copy_it_shadows(self):
        distributed = self.distribution / STYLE.name
        linked = self.link / STYLE.name

        def lookup(exe, *args, env=None, cwd=None):
            if args == ('-var-value=TEXMFHOME',):
                return str(self.home)
            self.assertEqual(args, ('-all', STYLE.name))
            matches = []
            if env is None and linked.is_file():
                matches.append(str(linked))
            if distributed.is_file():
                matches.append(str(distributed))
            return '\n'.join(matches)

        def run(*args):
            stdout = io.StringIO()
            with patch.object(sys, 'argv', ['irspec tex', 'link', *args]), redirect_stdout(stdout):
                tex_link.main()
            return stdout.getvalue()

        with patch.object(tex_link, 'kpse', side_effect=lookup):
            self.assertIn('Linked', run())
            current = tex_link.version(STYLE)
            prefix, patch_number = current.rsplit('.', 1)
            newer = f'{prefix}.{int(patch_number) + 10}'
            self.write_distribution_style(newer)
            for args in ((), ('--status',)):
                with self.subTest(args=args):
                    output = run(*args)
                    self.assertIn('shadows the newer copy', output)
                    self.assertIn(str(distributed), output)
                    self.assertIn(f'v{newer}', output)
                    self.assertIn('--unlink', output)
                    self.assertTrue(self.link.is_symlink())
            run('--unlink')
            self.assertIn(f'TeX uses {distributed}', run('--status'))

    def test_install_replaces_the_record_for_a_manually_removed_link(self):
        self.run_link()
        self.link.unlink()
        self.assertTrue(self.marker.is_file())
        result = self.run_link()
        self.assertIn('Removed stale link record', result)
        self.assertIn('Linked', result)
        self.assertIn('irspec-managed link', self.run_link('--status'))

    def test_unlink_clears_the_record_for_a_manually_removed_link(self):
        self.run_link()
        self.link.unlink()
        self.assertTrue(self.marker.is_file())
        self.assertIn('Removed stale link record', self.run_link('--unlink'))
        self.assertFalse(self.marker.exists())

    def test_status_reports_project_local_precedence(self):
        shutil.copyfile(STYLE, self.project / STYLE.name)
        self.run_link()
        result = self.run_link('--status')
        self.assertIn(str(self.project / STYLE.name), result)
        self.assertIn('project-local copy takes precedence', result)
        self.assertIn('shadowed by the selected copy', result)

    def test_unlink_leaves_manual_installations_intact(self):
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(STYLE.parent, target_is_directory=True)
        self.assertIn('already exists', self.run_link(code=1))
        self.assertIn('No irspec-managed link', self.run_link('--unlink', code=1))
        self.assertTrue(self.link.is_symlink())
        self.link.unlink()
        self.link.mkdir()
        shutil.copyfile(STYLE, self.link / STYLE.name)
        self.assertIn('No irspec-managed link', self.run_link('--unlink', code=1))
        self.assertEqual((self.link / STYLE.name).read_bytes(), STYLE.read_bytes())

    def test_unlink_refuses_a_replacement_even_with_the_same_target(self):
        self.run_link()
        self.link.rename(self.link.with_name('moved'))
        self.link.symlink_to(STYLE.parent, target_is_directory=True)
        self.assertIn('No irspec-managed link', self.run_link('--unlink', code=1))
        self.assertTrue(self.link.is_symlink())
        self.assertFalse(self.marker.exists())
