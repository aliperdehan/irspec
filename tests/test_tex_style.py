"""Standalone TeX examples using only public plot commands and small fixtures."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
STYLE = ROOT / 'tex' / 'irspec.sty'
WHEEL_STYLE = ROOT / 'src' / 'irspec' / 'data' / STYLE.name

PANELS = (r'\irpanel{trace.csv}{ymin=20}{1700/42}'
          r'\irpanel{trace.csv}{ymin=20}{1700/38}')
CASES = {
    'ir': ('wavenumber,intensity\n4000,90\n1700,50\n650,78\n',
           r'\irspectrum[ymin=20]{trace.csv}{Transmittance \%}{1700/42}{IR caption}'),
    'gc': ('time,signal\n0,3\n2,10\n4,3\n',
           r'\chromatogram[ymax=15]{trace.csv}{2/10/13/Peak}{GC caption}'),
    'titration': ('volume,ph\n0,3\n10,5\n11,11\n20,13\n',
                  r'\labplot[kind=titration]{trace.csv}{10/5/7/Endpoint}{Titration caption}'),
    'ms': ('mz,intensity\n10,5\n21,80\n30,12\n',
           r'\labplot[kind=ms,ymax=100]{trace.csv}{21/80/93/{}}{MS caption}'),
    'nmr': ('shift,intensity\n0,5\n2,60\n4,5\n',
            r'\labplot[kind=nmr,ymax=100]{trace.csv}{2/60/68/2.3/83/2.00}{NMR caption}'),
    'uvvis': ('wavelength,absorbance\n300,0.1\n450,0.5\n600,0.1\n',
              r'\labplot[kind=uvvis,ymax=0.8]{trace.csv}{450/0.5/0.67/{}}{UV-Vis caption}'),
    'stack': ('wavenumber,intensity\n4000,90\n1700,50\n650,78\n',
              r'\irspectrumstack[height=4cm][H]{' + PANELS + r'}{Stack caption}'),
    'stackpage': ('wavenumber,intensity\n4000,90\n1700,50\n650,78\n',
                  r'Main text.\irspectrumpage[]{' + PANELS + r'}{Stack page caption}'),
    'overlay': ('wavenumber,intensity\n4000,90\n1700,50\n650,78\n',
                r'\irspectrumoverlay[ymin=20]{' + PANELS + r'}{Overlay caption}'),
    'gel': ('kind,x,y,text\nlane,0.3,0.0,1\nmark,0,0.4,50\narrow,0.7,0.6,Band\n',
            r'\gelfigure{gel.png}{Gel caption}'),
}

# Check a peak label and representative ticks, using words or values unique to
# the annotations where a peak falls on a tick. The gel has lane and band labels.
LABELS = {
    'ir': ('1700', '3,500', '90'),
    'gc': ('Peak', '2.5', '14'),
    'titration': ('Endpoint', '18', '14'),
    'ms': ('21', '24', '100'),
    'nmr': ('2.00', '3.5'),
    'uvvis': ('450', '420', '0.8'),
    'stack': ('1700', '3,500', '80'),
    'stackpage': ('1700', '3,500', '90'),
    'overlay': ('1700', '3,500', '90'),
    'gel': ('Band', '50', 'kDa'),
}


def write_example(folder, name, preamble=''):
    data, body = CASES[name]
    if name == 'gel':
        Image.new('L', (60, 90), 180).save(folder / 'gel.png')
        (folder / 'gel_labels.csv').write_text(data, encoding='utf-8')
    else:
        (folder / 'trace.csv').write_text(data, encoding='utf-8')
    if name == 'ir':
        body = r'\begin{landscape}' + body + r'\end{landscape}'
    document = (r'\documentclass[a4paper]{article}' '\n' + preamble + '\n'
                r'\usepackage{irspec}' '\n'
                r'\irspecsetup{furniture=false,captions=bare,captionskip=4pt}' '\n'
                r'\begin{document}' '\n' + body + '\n' r'\end{document}' '\n')
    (folder / 'figure.tex').write_text(document, encoding='utf-8')


class StyleCopies(unittest.TestCase):
    def test_style_version_is_the_package_version(self):
        from irspec import __version__
        for style in (STYLE, WHEEL_STYLE):
            with self.subTest(style=str(style.relative_to(ROOT))):
                found = re.search(r'\\ProvidesPackage\{irspec\}\[[^\]]*? v([0-9.]+) ',
                                  style.read_text(encoding='utf-8'))
                self.assertIsNotNone(found)
                self.assertEqual(found.group(1), __version__)

    def test_wheel_copy_matches_source(self):
        self.assertEqual(STYLE.read_bytes(), WHEEL_STYLE.read_bytes())

    def test_only_standalone_tex_style_is_in_package_data(self):
        self.assertEqual({path.name for path in WHEEL_STYLE.parent.glob('*.sty')}, {STYLE.name})


@unittest.skipUnless(shutil.which('lualatex'), 'needs LuaLaTeX')
class StyleCompile(unittest.TestCase):
    def compile(self, folder, *, halt_on_error=True):
        command = ['lualatex', '-recorder', '-interaction=nonstopmode']
        if halt_on_error:
            command.append('-halt-on-error')
        result = subprocess.run([*command, 'figure.tex'], cwd=folder,
                                capture_output=True, encoding='utf-8', errors='replace', timeout=90)
        missing = re.search(r"LaTeX Error: File \x60([^']+\.sty)' not found", result.stdout)
        if missing and missing[1] != STYLE.name:
            self.skipTest(f'LuaLaTeX cannot find {missing[1]}')
        return result

    def build(self, folder):
        result = self.compile(folder)
        self.assertEqual(result.returncode, 0, result.stdout[-3000:] + result.stderr)
        self.assertTrue((folder / 'figure.pdf').is_file())
        recorder = (folder / 'figure.fls').read_text(encoding='utf-8')
        loaded = {Path(line[6:]).name: (folder / line[6:]).resolve()
                  for line in recorder.splitlines()
                  if line.startswith('INPUT ') and line.endswith('.sty')}
        self.assertEqual(loaded.get('irspec.sty'), (folder / STYLE.name).resolve())
        self.assertNotIn('nulabreport.sty', loaded)

    def assert_caption_pages_match(self, actual, expected, caption, setup=''):
        renderer = shutil.which('pdftoppm')
        if not renderer:
            self.skipTest('needs pdftoppm')
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shutil.copyfile(STYLE, folder / STYLE.name)
            (folder / 'figure.tex').write_text(r'''\documentclass[12pt]{article}
\usepackage{irspec}
\pagestyle{empty}
\raggedbottom
\newcommand{\ExamplePlot}{\rule{0.5\linewidth}{2cm}}
\newcommand{\ExampleCaption}{''' + caption + r'''}
\makeatletter
\renewcommand{\irspec@plotbody}[4]{\ExamplePlot}
\makeatother
\begin{document}
''' + setup + '\n' + actual + r'''
\clearpage
\setcounter{figure}{0}
''' + expected + r'''
\end{document}
''', encoding='utf-8')
            self.build(folder)
            subprocess.run([renderer, '-r', '150', '-png', 'figure.pdf', 'page'],
                           cwd=folder, check=True, timeout=30)
            pages = sorted(folder.glob('page-*.png'))
            self.assertEqual(len(pages), 2)
            with Image.open(pages[0]) as result, Image.open(pages[1]) as reference:
                self.assertIsNone(ImageChops.difference(result, reference).getbbox())

    def test_numbered_plot_caption_defaults(self):
        self.assert_caption_pages_match(
            r'\irspectrum{unused.csv}{Intensity}{}{\ExampleCaption}',
            r'''\begin{figure}[H]
  \centering
  \ExamplePlot
  \captionsetup{font={footnotesize,it},labelfont={},labelsep=period,
    justification=centering,singlelinecheck=true,skip=0.3\baselineskip,
    belowskip=0.3\baselineskip}
  \caption{\ExampleCaption}
\end{figure}''',
            'A synthetic trace with a marked trough. ' * 4,
        )

    def test_numbered_plot_caption_skips(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shutil.copyfile(STYLE, folder / STYLE.name)
            (folder / 'figure.tex').write_text(r'''\documentclass{article}
\usepackage{irspec}
\makeatletter
\renewcommand{\irspec@plotbody}[4]{\rule{2cm}{1cm}}
\DeclareCaptionFont{logskips}{%
  \typeout{Caption \thefigure: \the\abovecaptionskip, \the\belowcaptionskip}}
\makeatother
\irspecsetup{caption style={font+=logskips,singlelinecheck=false}}
\newcommand{\Example}{\irspectrum{unused.csv}{Intensity}{}{Trace}}
\begin{document}
\typeout{Shared skip: \the\LabCaptionSkip}
\Example
\irspecsetup{caption above skip=10pt,caption below skip=0pt}
\Example
\irspecsetup{captionskip=14pt}
\Example
\irspecsetup{caption below skip=3pt,caption style={belowskip=0pt}}
\Example
\end{document}
''', encoding='utf-8')
            self.build(folder)
            log = (folder / 'figure.log').read_text(encoding='utf-8')
            shared = re.search(r'^Shared skip: (.+)$', log, re.M)[1]
            self.assertEqual(re.findall(r'^Caption \d+: (.+)$', log, re.M),
                             [f'{shared}, {shared}', '10.0pt, 0.0pt',
                              '14.0pt, 14.0pt', '14.0pt, 0.0pt'])

    def write_caption_probe(self, folder, body, *, options='', preamble=''):
        shutil.copyfile(STYLE, folder / STYLE.name)
        package = rf'\usepackage[{options}]{{irspec}}' if options else r'\usepackage{irspec}'
        (folder / 'figure.tex').write_text(r'''\documentclass{article}
''' + package + r'''
\pagestyle{empty}
\makeatletter
\renewcommand{\irspec@plotbody}[4]{\rule{2cm}{1cm}}
\DeclareCaptionFont{loglook}{%
  \typeout{Look \thefigure: \f@size, \f@shape, \the\leftskip, \the\rightskip}%
  \typeout{Skips \thefigure: \the\abovecaptionskip, \the\belowcaptionskip}}
\makeatother
\captionsetup{textfont=loglook}
\newcommand{\Example}{\irspectrum{unused.csv}{Intensity}{}{Trace}}
''' + preamble + r'''
\begin{document}
''' + body + r'''
\end{document}
''', encoding='utf-8')

    def caption_probe(self, folder):
        extractor = shutil.which('pdftotext')
        if not extractor:
            self.skipTest('needs pdftotext to read the caption label separator')
        self.build(folder)
        log = (folder / 'figure.log').read_text(encoding='utf-8')
        pages = subprocess.check_output([extractor, '-layout', 'figure.pdf', '-'],
                                        cwd=folder, encoding='utf-8')
        return log, pages

    def test_numbered_plot_caption_look_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.write_caption_probe(folder, r'''
\Example
\irspecsetup{caption size=small,caption shape=up,caption label separator=space,
  caption justification=raggedright}
\Example
\irspecsetup{caption size=large,caption shape=sl,caption label separator=none,
  caption justification=justified}
\Example
\irspecsetup{caption look=report}
\Example''')
            log, pages = self.caption_probe(folder)
            self.assertIn('Look 2: 9, n, 0.0pt, 0.0pt plus 1.0fil', log)
            self.assertIn('Look 3: 12, sl, 0.0pt, 0.0pt\n', log)
            self.assertIn('Look 4: 8, it, 0.0pt plus 1.0fil, 0.0pt plus 1.0fil', log)
            for text in ('Figure 1. Trace', 'Figure 2 Trace', 'Figure 3Trace',
                         'Figure 4. Trace'):
                self.assertIn(text, pages)

    def test_numbered_plot_caption_package_options_and_raw_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.write_caption_probe(
                folder, r'\Example',
                options='caption style={font={small,it},labelsep=period,belowskip=0pt},'
                        'caption look=plain,caption size=large,caption shape=up,'
                        'caption label separator=space,caption justification=raggedright,'
                        'caption above skip=10pt,caption below skip=9pt',
                preamble=r'\irspecsetup{caption shape=sl,caption size=Large}',
            )
            log, pages = self.caption_probe(folder)
            self.assertIn('Look 1: 9, it, 0.0pt, 0.0pt plus 1.0fil', log)
            self.assertIn('Skips 1: 10.0pt, 0.0pt', log)
            self.assertIn('Figure 1. Trace', pages)

    def test_numbered_plot_caption_plain_matches_caption_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.write_caption_probe(folder, r'''
\Example
\clearpage
\setcounter{figure}{0}
\begin{figure}[H]
  \centering
  \rule{2cm}{1cm}
  \caption{Trace}
\end{figure}''',
                preamble=r'\irspecsetup{caption look=plain,caption above skip=10pt,caption below skip=0pt}')
            log, pages = self.caption_probe(folder)
            actual, expected, trailing = pages.split('\f')
            self.assertEqual(actual, expected)
            self.assertEqual(trailing, '')
            self.assertIn('Look 1: 10, n, 0.0pt plus 1.0fil, 0.0pt plus 1.0fil', log)
            self.assertIn('Figure 1: Trace', actual)

    def test_numbered_plot_caption_invalid_look_values(self):
        choices = {'caption size': 'normalsize', 'caption shape': 'up',
                   'caption label separator': 'colon', 'caption justification': 'centering',
                   'caption look': 'plain'}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            invalid = '\n'.join(rf'\irspecsetup{{{key}=invalid}}' for key in choices)
            self.write_caption_probe(folder, r'\Example', preamble=invalid)
            result = self.compile(folder, halt_on_error=False)
            self.assertNotEqual(result.returncode, 0)
            log = (folder / 'figure.log').read_text(encoding='utf-8')
            errors = re.sub(r'\s+', '', log.replace('(irspec)', ''))
            for key, choice in choices.items():
                with self.subTest(key=key):
                    name = key.replace(' ', '')
                    self.assertRegex(errors,
                                     rf"PackageirspecError:Invalid`{name}'value`invalid'\.Choose[^.]*{choice}")

    def test_readme_caption_look_examples(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        block = re.search(r'^#### Caption look\n.*?^```latex\n(.*?)^```', readme, re.M | re.S)
        self.assertIsNotNone(block, 'README needs a Caption look example block')
        examples = block[1].strip().splitlines()
        self.assertEqual(len(examples), 3)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.write_caption_probe(folder, '\n'.join(line + '\n' + r'\Example' for line in examples))
            log, pages = self.caption_probe(folder)
        self.assertIn('Look 1: 8, it, 0.0pt plus 1.0fil, 0.0pt plus 1.0fil', log)
        self.assertIn('Look 2: 10, n, 0.0pt plus 1.0fil, 0.0pt plus 1.0fil', log)
        self.assertIn('Look 3: 9, n, 0.0pt, 0.0pt plus 1.0fil', log)
        for text in ('Figure 1. Trace', 'Figure 2: Trace', 'Figure 3 Trace'):
            self.assertIn(text, pages)

    def test_numbered_plot_caption_overrides_are_local(self):
        plain = r'''\begin{figure}[H]
  \centering
  \ExamplePlot
  \caption{Ordinary figure}
\end{figure}'''
        self.assert_caption_pages_match(
            r'\irspectrum{unused.csv}{Intensity}{}{\ExampleCaption}' + '\n' + plain,
            r'''\begin{figure}[H]
  \centering
  \ExamplePlot
  \captionsetup{font={small,bf},labelsep=colon,justification=raggedright,
    singlelinecheck=false,skip=14pt,belowskip=0pt}
  \caption{\ExampleCaption}
\end{figure}
\begin{figure}[H]
  \centering
  \ExamplePlot
  \captionsetup{font=normalfont,labelsep=colon,skip=10pt,belowskip=0pt}
  \caption{Ordinary figure}
\end{figure}''',
            'Short plot caption',
            r'''\irspecsetup{captionskip=14pt,
  caption style={font={small,bf},labelsep=colon,justification=raggedright,
    singlelinecheck=false,belowskip=0pt}}''',
        )

    def test_numbered_none_plot_spacing_is_local(self):
        before = r'\noindent Before the plot.\par' + '\n'
        after = r'''
\noindent After the plot.\par
\begin{center}
Ordinary centered text.
\end{center}
\noindent Before the bare plot.\par
\irspecsetup{captions=bare}
'''
        tail = '\n' + r'\noindent After the bare plot.\par'
        plot = r'\irspectrum[][none]{unused.csv}{Intensity}{}{\ExampleCaption}'
        self.assert_caption_pages_match(
            before + plot + after + plot + tail,
            before + r'''\begingroup
\setlength{\topsep}{0pt}
\setlength{\partopsep}{0pt}
\setlength{\parsep}{0pt}
\begin{center}
  \ExamplePlot
  \setcaptiontype*{figure}
  \captionsetup{font={footnotesize,it},labelsep=period,justification=centering,
    skip=0.3\baselineskip,belowskip=0.3\baselineskip}
  \caption{\ExampleCaption}
\end{center}
\endgroup''' + after + r'''\begin{center}
  \ExamplePlot
  \captionof{figure}{\ExampleCaption}
\end{center}''' + tail,
            'A caption at the call site.',
        )

    def test_standalone_tikz_positioning(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shutil.copyfile(STYLE, folder / STYLE.name)
            (folder / 'figure.tex').write_text(r'''\documentclass{article}
\usepackage{irspec}
\begin{document}
\begin{tikzpicture}
  \node (anchor) {Trace};
  \node[below=of anchor] {Annotation};
\end{tikzpicture}
\end{document}
''', encoding='utf-8')
            self.build(folder)

    def test_standalone_plot_colors_and_legacy_overlay(self):
        presets = r'''\usepackage{xcolor}
\definecolor{irspecred}{HTML}{123456}
\definecolor{nuirred}{HTML}{654321}
\definecolor{nugold}{HTML}{112233}
'''
        for preamble, red, legacy_red, legacy_gold in (
            ('', 'B03A2E', 'B03A2E', 'E0B154'),
            (presets, '123456', '654321', '112233'),
        ):
            with self.subTest(predefined=bool(preamble)), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                shutil.copyfile(STYLE, folder / STYLE.name)
                write_example(folder, 'overlay', preamble + r'\def\LabPlotCacheDir{cache/}')
                tex = folder / 'figure.tex'
                checks = r'''\newcommand{\CheckColor}[2]{%
  \extractcolorspec{#1}{\PlotColorSpec}%
  \expandafter\convertcolorspec\PlotColorSpec{HTML}\PlotColorHex
  \ifdefstring{\PlotColorHex}{#2}{}{\PackageError{test}{Wrong color #1}{}}}
'''
                for name, value in (('irspecred', red), ('irspecgold', 'E0B154'),
                                    ('nuirred', legacy_red), ('nugold', legacy_gold)):
                    checks += rf'\CheckColor{{{name}}}{{{value}}}' + '\n'
                tex.write_text(tex.read_text(encoding='utf-8').replace(
                    r'\begin{document}', checks + r'\begin{document}').replace(
                    r'{trace.csv}{ymin=20}{1700/38}',
                    r'{trace.csv}{ymin=20,trace color=nuirred}{1700/38}'), encoding='utf-8')
                self.build(folder)
                request = (folder / 'figure.plotreq').read_text(encoding='utf-8')
                self.assertRegex(request, r'\\def\s*\\irspec@tracecolor\s*\{irspecred\}')

    def test_standalone_plot_kinds(self):
        pdftotext = shutil.which('pdftotext')
        for name in CASES:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                shutil.copyfile(STYLE, folder / STYLE.name)
                write_example(folder, name)
                self.build(folder)
                if pdftotext:
                    text = subprocess.check_output(
                        [pdftotext, '-layout', 'figure.pdf', '-'], cwd=folder, encoding='utf-8')
                    words = text.split()
                    for label in LABELS[name]:
                        self.assertIn(label, words, f'{label!r} missing from the {name} PDF')

    def test_pdfmd_cache_request_captures_setup_trace_color(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            shutil.copyfile(STYLE, folder / STYLE.name)
            write_example(folder, 'ir', r'\def\LabPlotCacheDir{cache/}')
            tex = folder / 'figure.tex'
            tex.write_text(tex.read_text(encoding='utf-8').replace(
                'captionskip=4pt}', 'captionskip=4pt,trace color=blue}'), encoding='utf-8')
            self.build(folder)
            request = (folder / 'figure.plotreq').read_text(encoding='utf-8')
            key, macro, args, context = request.strip().split('@@|@@')
            self.assertRegex(key, r'^[0-9a-fA-F]{32}$')
            self.assertEqual(macro, r'\irspec@plotbody')
            self.assertIn('{trace.csv}{1700/42}', args)
            self.assertRegex(context, r'\\def\s*\\irspec@tracecolor\s*\{blue\}')

            # A pdfmd replay job receives the command and context verbatim.
            replay = folder / 'replay'
            replay.mkdir()
            for filename in ('trace.csv', STYLE.name):
                shutil.copyfile(folder / filename, replay / filename)
            (replay / 'figure.tex').write_text(
                r'\documentclass{article}\def\LabPlotRender{1}\usepackage{irspec}' '\n'
                r'\begin{document}\makeatletter\catcode95=11 \catcode58=11' '\n'
                + context + '\n' + macro + args + '\n' +
                r'\end{document}', encoding='utf-8')
            self.build(replay)

            # The nulabreport kit tells pdfmd to write these three names.
            cache = folder / 'cache'
            cache.mkdir()
            shutil.copyfile(replay / 'figure.pdf', cache / f'{key}.pdf')
            (cache / f'{key}.dim').write_text(
                r'\gdef\Lab@pc@wd{10pt}\gdef\Lab@pc@ht{20pt}\gdef\Lab@pc@dp{0pt}'
                r'\gdef\pdfmdCachePostStored{\typeout{Plot cache dimensions loaded}}',
                encoding='utf-8')
            self.build(folder)
            self.assertEqual((folder / 'figure.plotreq').read_text(encoding='utf-8'), '')
            self.assertIn('Plot cache dimensions loaded',
                          (folder / 'figure.log').read_text(encoding='utf-8'))
