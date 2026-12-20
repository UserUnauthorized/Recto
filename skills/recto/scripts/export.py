#!/usr/bin/env python3
"""Export one semantic Markdown source to Recto LaTeX/PDF/editable Word.

Run doctor.py first; references/setup.md handles missing dependencies separately.
Pandoc and LuaLaTeX are external executables. Export runs offline.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from doctor import check
from latex import export_latex, validate_math

try:
    import docx
    import lxml.etree
except (ImportError, OSError) as error:
    raise SystemExit(f'{error}\nRun scripts/doctor.py, then follow references/setup.md.')

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.part import XmlPart
from docx.shared import Mm, Pt, RGBColor
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
MATH_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main', 'm': MATH_NS}
STYLES = {
    'reference': dict(size=12, title_size=22, line=18, margins=(20,20,18,18)),
    'gbt9704': dict(size=16, title_size=22, line=29.609, margins=(37,35,28,26)),
}


def run(args, **kwargs):
    result = subprocess.run(args, capture_output=True, check=False, **kwargs)
    error = result.stderr.decode() if isinstance(result.stderr, bytes) else result.stderr
    if result.returncode or error.strip():
        # Treat converter warnings as failures: missing equations must not silently ship.
        details=error or (result.stdout.decode(errors='replace') if isinstance(result.stdout,bytes) else result.stdout)
        raise RuntimeError(f'{args[0]} failed or reported diagnostics:\n{details}')
    return result.stdout


def writer_options(help_text, needs_bottom_caption):
    options = []
    if '--table-caption-position' in help_text:
        options.append('--table-caption-position=below')
    elif needs_bottom_caption:
        raise ValueError('This table needs a caption below it. Use a Pandoc with '
                         '--table-caption-position to preserve the requested layout.')
    flag = '--syntax-highlighting' if '--syntax-highlighting' in help_text else '--highlight-style'
    return [*options, flag, str(ROOT / 'assets/styles/code.theme')]


def elem(name, **attrs):
    out = OxmlElement(name)
    for key, value in attrs.items(): out.set(qn(key.replace('_', ':')), str(value))
    return out


def font_style(style, east, latin, size, bold=False):
    style.font.name = latin
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.italic = False
    style.font.color.rgb = RGBColor(0,0,0)
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn('w:rFonts'))
    for key in ('asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme'):
        fonts.attrib.pop(qn('w:'+key), None)
    for key, value in [('eastAsia',east),('ascii',latin),('hAnsi',latin),('cs',latin)]:
        fonts.set(qn('w:'+key), value)
    lang = rpr.find(qn('w:lang'))
    if lang is None: lang = elem('w:lang'); rpr.append(lang)
    lang.set(qn('w:eastAsia'), 'zh-CN')


def field(paragraph, code):
    r = paragraph.add_run()
    r._r.append(elem('w:fldChar', w_fldCharType='begin'))
    instruction = elem('w:instrText'); instruction.text = ' '+code+' '; r._r.append(instruction)
    r._r.append(elem('w:fldChar', w_fldCharType='separate'))
    t = elem('w:t'); t.text = '1'; r._r.append(t)
    r._r.append(elem('w:fldChar', w_fldCharType='end'))


def configure_section(section, profile, landscape=False):
    cfg = STYLES[profile]
    section.page_width = Mm(297 if landscape else 210)
    section.page_height = Mm(210 if landscape else 297)
    top,bottom,left,right = cfg['margins']
    if landscape: top,bottom,left,right = (28,26,37,35)
    for key, value in [('top',top),('bottom',bottom),('left',left),('right',right)]:
        setattr(section, key+'_margin', Mm(value))
    section.header_distance = Mm(0)
    if profile == 'reference':
        section.footer_distance = Mm(10)
    else:
        section.footer_distance = Mm(21 if not landscape else 6)
    pg = section._sectPr.find(qn('w:pgSz'))
    if landscape: pg.set(qn('w:orient'), 'landscape')
    else: pg.attrib.pop(qn('w:orient'),None)


def statement_styles(doc, cfg):
    # Matching paragraph borders form one box around the heading and its text.
    for name, heading in [('Statement Heading', True), ('Statement Body', False)]:
        style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles['Normal']
        font_style(style, cfg['body'], cfg['latin'], 14.5 if heading else 12, heading)
        border = elem('w:pBdr')
        for side in ('top', 'left', 'bottom', 'right'):
            border.append(elem('w:' + side, w_val='single', w_sz=4, w_space=8, w_color='555555'))
        style.element.get_or_add_pPr().append(border)
        spacing = style.paragraph_format
        spacing.left_indent = spacing.right_indent = Pt(9)
        spacing.space_before = Pt(12 if heading else 0)
        spacing.space_after = Pt(5 if heading else 8)
        spacing.keep_with_next = heading


def make_reference(path, profile):
    path.write_bytes(run(['pandoc','--print-default-data-file=reference.docx']))
    doc = Document(path); cfg = STYLES[profile]; course = profile == 'reference'
    for name in ['Normal','Body Text','First Paragraph','Compact','Footnote Text','Caption',
                 'Image Caption','Table Caption','Title','Subtitle','Heading 1','Heading 2',
                 'Heading 3','Heading 4','Appendix Label','Appendix Title','Footer']:
        if name not in doc.styles: doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        s = doc.styles[name]
        font_style(s, cfg['body'], cfg['latin'], cfg['size'])
        p = s.paragraph_format
        p.space_before = Pt(0); p.space_after = Pt(8 if course else 0)
        p.line_spacing = Pt(cfg['line']); p.line_spacing_rule = WD_LINE_SPACING.AT_LEAST
        p.first_line_indent = Pt(0 if course else 31.57)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if course else WD_ALIGN_PARAGRAPH.JUSTIFY
        p.widow_control = True
        p.keep_with_next = False
    for name in (('Title',) if course else ('Title', 'Appendix Title')):
        s = doc.styles[name]
        font_style(s,cfg['title'],cfg['latin'],cfg['title_size'],False if course else cfg['title_bold'])
        p=s.paragraph_format; p.first_line_indent=Pt(0)
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.space_after=Pt(0 if course else cfg['line']); p.keep_with_next=True
    s=doc.styles['Subtitle']; font_style(s,cfg['body'],cfg['latin'],14 if course else 13.5,not course)
    p=s.paragraph_format; p.first_line_indent=Pt(0); p.keep_with_next=True
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER if course else WD_ALIGN_PARAGRAPH.JUSTIFY
    p.space_after=Pt(8 if course else 0)
    if course:
        statement_styles(doc, cfg)
        numbering=s.element.get_or_add_pPr().find(qn('w:numPr'))
        if numbering is not None: s.element.get_or_add_pPr().remove(numbering)
    for level in range(1,5):
        s=doc.styles[f'Heading {level}']
        east=cfg['body'] if course or level>2 else (cfg['hei'] if level==1 else cfg['kai'])
        size=(16.5 if level==1 else 13.5 if level==2 else 12) if course else 16
        font_style(s,east,cfg['latin'],size,course)
        p=s.paragraph_format; p.keep_with_next=True
        p.space_before=Pt((15,12,8,8)[level-1] if course else 0)
        p.space_after=Pt((8,5,4,4)[level-1] if course else 0)
        p.alignment=WD_ALIGN_PARAGRAPH.LEFT if course else WD_ALIGN_PARAGRAPH.JUSTIFY
    for name in ['Caption','Image Caption','Table Caption','Footnote Text']:
        s=doc.styles[name]; size=9 if name=='Footnote Text' else 10.5 if course else 16
        font_style(s,cfg['body'],cfg['latin'],size)
        p=s.paragraph_format; p.first_line_indent=Pt(0); p.line_spacing=Pt(size*1.4)
        p.space_before=Pt(4); p.space_after=Pt(9)
    s=doc.styles['Appendix Label']; font_style(s,cfg['hei'],cfg['latin'],16)
    p=s.paragraph_format; p.first_line_indent=Pt(0); p.space_after=Pt(cfg['line']); p.keep_with_next=True
    for name in ['Verbatim Char','Hyperlink']:
        if name in doc.styles: doc.styles[name].font.color.rgb=RGBColor(0,0,0)
    char_style=doc.styles['Verbatim Char']; font_style(char_style,cfg['code_cjk'],cfg['mono'],10.5)
    if 'Source Code' not in doc.styles:
        code=doc.styles.add_style('Source Code', WD_STYLE_TYPE.PARAGRAPH)
        code.base_style=doc.styles['Normal']
    else: code=doc.styles['Source Code']
    font_style(code,cfg['code_cjk'],cfg['mono'],10.5)
    p=code.paragraph_format; p.first_line_indent=Pt(0); p.space_before=Pt(4); p.space_after=Pt(4)
    p.line_spacing=Pt(15); p.line_spacing_rule=WD_LINE_SPACING.AT_LEAST
    p.alignment=WD_ALIGN_PARAGRAPH.LEFT
    p.keep_together=False; p.keep_with_next=False; p.widow_control=True
    props=code.element.get_or_add_pPr()
    props.append(elem('w:wordWrap',w_val='0'))
    props.append(elem('w:shd',w_val='clear',w_color='auto',w_fill='F5F5F5'))
    if not course:
        for name in ['Normal','Body Text','First Paragraph','Compact','Heading 1','Heading 2','Heading 3','Heading 4']:
            doc.styles[name].element.get_or_add_rPr().append(elem('w:spacing',w_val=-5))
    font_style(doc.styles['Footer'],cfg['folio'],cfg['folio'],10 if course else 14)
    configure_section(doc.sections[0],profile)
    doc.settings.odd_and_even_pages_header_footer = not course
    for even in ([False] if course else [False,True]):
        footer=doc.sections[0].even_page_footer if even else doc.sections[0].footer
        p=footer.paragraphs[0]; p.style=doc.styles['Footer']; p.paragraph_format.first_line_indent=Pt(0)
        p.paragraph_format.space_before=Pt(0); p.paragraph_format.space_after=Pt(0)
        p.paragraph_format.line_spacing=Pt(14)
        p.alignment=WD_ALIGN_PARAGRAPH.CENTER if course else WD_ALIGN_PARAGRAPH.LEFT if even else WD_ALIGN_PARAGRAPH.RIGHT
        if not course:
            if even: p.paragraph_format.left_indent=Pt(14)
            else: p.paragraph_format.right_indent=Pt(14)
            p.add_run('— ')
        field(p,'PAGE')
        if not course: p.add_run(' —')
        for r in p.runs:
            r.font.name=cfg['folio']; r.font.size=Pt(10 if course else 14)
    doc.settings.element.append(elem('w:updateFields',w_val='true'))
    doc.save(path)


def align_word_math(root):
    # Word and LibreOffice disagree on eqArr markers; explicit OMML columns work in both.
    for array in reversed(root.findall('.//m:eqArr',NS)):
        rows=[]
        for argument in array.findall('m:e',NS):
            cells=[elem('m:e')]
            for child in list(argument):
                # Pandoc marks a literal \& with m:sty; a column marker has no rPr.
                if (child.tag==qn('m:r') and child.find('m:rPr',NS) is None
                        and child.findtext('m:t',namespaces=NS)=='&'):
                    cells.append(elem('m:e'))
                else:
                    copied=deepcopy(child)
                    text=copied.find('m:t',NS)
                    # Preserve explicit math spaces, including a continuation's leading \quad.
                    if text is not None and text.text and text.text.isspace() and copied.find('m:rPr',NS) is None:
                        rpr=elem('m:rPr'); rpr.append(elem('m:nor')); copied.insert(0,rpr)
                        text.set(qn('xml:space'),'preserve')
                    cells[-1].append(copied)
            rows.append(cells)
        columns=max(map(len,rows),default=0)
        if columns<2: continue
        matrix=elem('m:m'); props=elem('m:mPr'); matrix.append(props)
        props.extend([elem('m:plcHide',m_val=1),elem('m:cGpRule',m_val=3),elem('m:cGp',m_val=0)])
        specs=elem('m:mcs'); props.append(specs)
        for i in range(columns):
            column=elem('m:mc'); spec=elem('m:mcPr'); column.append(spec); specs.append(column)
            spec.extend([elem('m:count',m_val=1),elem('m:mcJc',m_val='right' if i%2==0 else 'left')])
        for cells in rows:
            row=elem('m:mr'); matrix.append(row)
            cells.extend(elem('m:e') for _ in range(columns-len(cells)))
            for cell in cells:
                # LibreOffice drops empty math arguments; a normal-text space keeps the cell.
                if not len(cell):
                    run=elem('m:r'); rpr=elem('m:rPr'); rpr.append(elem('m:nor')); run.append(rpr)
                    text=elem('m:t',xml_space='preserve'); text.text=' '; run.append(text); cell.append(run)
                row.append(cell)
        array.getparent().replace(array,matrix)


def polish_docx(path, profile, expected_math, orientation):
    doc=Document(path); cfg=STYLES[profile]
    # Pandoc does not copy mathPr from reference.docx, so set the final document.
    settings=doc.settings.element
    mathpr=settings.find(qn('m:mathPr'))
    if mathpr is None:
        mathpr=elem('m:mathPr')
        settings.insert_element_before(mathpr,'w:attachedSchema','w:themeFontLang','w:clrSchemeMapping',
            'w:doNotIncludeSubdocsInStats','w:doNotAutoCompressPictures','w:forceUpgrade','w:captions',
            'w:readModeInkLockDown','w:smartTagType','sl:schemaLibrary','w:shapeDefaults',
            'w:doNotEmbedSmartTags','w:decimalSymbol','w:listSeparator')
    old=mathpr.find(qn('m:mathFont'))
    if old is not None: mathpr.remove(old)
    mathpr.insert(0,elem('m:mathFont',m_val=cfg['word_math']))
    for part in doc.part.package.parts:
        if str(part.partname).startswith('/word/') and str(part.partname).endswith('.xml'):
            root=part.element if isinstance(part,XmlPart) else etree.fromstring(part.blob)
            if not root.findall('.//m:eqArr',NS): continue
            align_word_math(root)
            if not isinstance(part,XmlPart):
                part._blob=etree.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True)
    # Native Word sections keep wide tables editable; PDF uses the standard's rotation.
    final=doc._element.body.sectPr
    base=deepcopy(final)
    for p in list(doc.paragraphs):
        if p.text in ('RECTO_PORTRAIT','RECTO_LANDSCAPE'):
            end=deepcopy(base)
            p._p.get_or_add_pPr().append(end)
            for child in list(p._p):
                if child.tag!=qn('w:pPr'): p._p.remove(child)
        elif p.text == 'RECTO_PAGEBREAK':
            p.clear(); p.add_run().add_break(WD_BREAK.PAGE)
            p.paragraph_format.space_after=Pt(0); p.paragraph_format.space_before=Pt(0)
        elif p.text == 'RECTO_APPENDIX_END':
            p._p.getparent().remove(p._p)
    # Pandoc does not preserve arbitrary keyword delimiters; pass section state directly.
    orientation=[x=='landscape' for x in orientation]
    for i,section in enumerate(doc.sections):
        configure_section(section,profile,orientation[i] if i<len(orientation) else False)
        typ=section._sectPr.find(qn('w:type'))
        if typ is None: section._sectPr.insert(0,elem('w:type',w_val='nextPage'))
        else: typ.set(qn('w:val'),'nextPage')
    for p in doc.paragraphs:
        if p._p.style == 'StatementHeading':
            previous = p._p.getprevious()
            if previous is not None and previous.tag == qn('w:p') and previous.style == 'StatementBody':
                # Without an unbordered gap, Word joins consecutive statements into one frame.
                gap = p.insert_paragraph_before().paragraph_format
                gap.line_spacing = Pt(4)
                gap.space_before = gap.space_after = Pt(0)
                gap.keep_with_next = True
        if p._p.xpath('.//m:oMathPara'):
            display_spacing = Pt(8 if profile == 'reference' else 14)
            pf=p.paragraph_format; pf.first_line_indent=Pt(0)
            pf.space_before=display_spacing; pf.space_after=display_spacing
            pf.alignment=WD_ALIGN_PARAGRAPH.CENTER
            previous=p._p.getprevious()
            if previous is not None and previous.tag==qn('w:p'):
                previous.get_or_add_pPr().append(elem('w:keepNext'))
        text_runs=[r for r in p.runs if r.text.strip()]
        if text_runs and all(r.bold for r in text_runs): p.paragraph_format.keep_with_next=True
    for style_name,prefix in [('Image Caption','图'),('Table Caption','表')]:
        n=0
        for p in doc.paragraphs:
            if p.style.name==style_name:
                n+=1
                if not re.match(r'^[图表]\s*\d+',p.text):
                    r=p.add_run(f'{prefix} {n}　'); p._p.insert(1,r._r)
    # Determine page width at each table from section boundaries, working backwards.
    next_width=doc.sections[-1].page_width-doc.sections[-1].left_margin-doc.sections[-1].right_margin
    widths={}
    for child in reversed(list(doc._element.body)):
        sect=child.find('w:pPr/w:sectPr',NS)
        if sect is not None:
            size=sect.find('w:pgSz',NS); margin=sect.find('w:pgMar',NS)
            next_width=(int(size.get(qn('w:w')))-int(margin.get(qn('w:left')))-int(margin.get(qn('w:right'))))*635
        if child.tag==qn('w:tbl'): widths[child]=next_width
    for table in doc.tables:
        width=widths[table._tbl]; table.autofit=False
        columns=list(table.columns); values=[c.width or width/len(columns) for c in columns]
        if profile=='gbt9704':
            def cell_width(cell):
                content=''.join(cell._tc.xpath('.//w:t/text() | .//m:t/text()'))
                return sum(1 if ord(ch)>255 else .5 for ch in content)
            values=[max(cell_width(row.cells[i]) for row in table.rows)+2.2 for i in range(len(columns))]
        total=sum(values)
        for c,v in zip(columns,values): c.width=int(width*v/total)
        props=table._tbl.tblPr
        borders=props.find(qn('w:tblBorders'))
        if borders is not None: props.remove(borders)
        borders=elem('w:tblBorders')
        for side in ['top','left','bottom','right','insideH','insideV']:
            value='nil' if profile=='reference' and side in ('left','right','insideV') else 'single'
            borders.append(elem('w:'+side,w_val=value,w_sz=4,w_color='000000'))
        props.append(borders)
        margins=props.find(qn('w:tblCellMar'))
        if margins is not None: props.remove(margins)
        margins=elem('w:tblCellMar')
        for side,v in [('top',140),('bottom',140),('left',120),('right',120)]: margins.append(elem('w:'+side,w_w=v,w_type='dxa'))
        props.append(margins)
        for ri,row in enumerate(table.rows):
            if ri==0: row._tr.get_or_add_trPr().append(elem('w:tblHeader'))
            row._tr.get_or_add_trPr().append(elem('w:cantSplit'))
            for ci,cell in enumerate(row.cells):
                cell.width=columns[min(ci,len(columns)-1)].width
                cell.vertical_alignment=WD_ALIGN_VERTICAL.CENTER
                for p in cell.paragraphs:
                    pf=p.paragraph_format; pf.first_line_indent=Pt(0); pf.space_before=Pt(0); pf.space_after=Pt(0)
                    code_paragraph=p.style.name=='Source Code'
                    size=10.5 if profile=='reference' or code_paragraph else 16
                    pf.line_spacing=Pt(size*1.55)
                    if code_paragraph: pf.line_spacing=Pt(15)
                    for r in p.runs:
                        r.font.size=Pt(size)
                        fonts=r._r.get_or_add_rPr().find(qn('w:rFonts'))
                        if fonts is None: fonts=elem('w:rFonts'); r._r.get_or_add_rPr().append(fonts)
                        run_style=r._r.find('w:rPr/w:rStyle',NS)
                        code_run=(run_style is not None and
                                  (run_style.get(qn('w:val'))=='VerbatimChar' or run_style.get(qn('w:val')).endswith('Tok')))
                        fonts.set(qn('w:eastAsia'),cfg['code_cjk'] if code_paragraph or code_run else
                                  (cfg['hei'] if ri==0 and profile=='gbt9704' else cfg['body']))
                        if not code_paragraph and not code_run: r.bold=ri==0 and profile=='reference'
    doc.save(path)
    with ZipFile(path) as z:
        math_count=sum(len(etree.fromstring(z.read(n)).xpath('//m:oMath',namespaces=NS)) for n in z.namelist() if n.startswith('word/') and n.endswith('.xml'))
        if math_count!=expected_math: raise ValueError(f'Math coverage: {math_count} native OMML equations, expected {expected_math}')
    return math_count


def walk(value):
    if isinstance(value,dict):
        yield value
        for child in value.values(): yield from walk(child)
    elif isinstance(value,list):
        for child in value: yield from walk(child)


def implementation_hashes(style):
    paths = ['scripts/export.py', 'scripts/latex.py', 'scripts/doctor.py', 'scripts/blocks.lua',
             'assets/latexmkrc', 'assets/styles/common.tex', 'assets/styles/code.theme', f'assets/styles/{style}.tex',
             'assets/fonts/SHA256SUMS.json']
    paths.extend('assets/fonts/' + name for name in json.loads((ROOT / 'assets/fonts/SHA256SUMS.json').read_text()))
    return {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in paths}


def delivery_hashes(out, outputs):
    paths = {out / name for name in ['content.md', *outputs]}
    folders = [out / 'media']
    if 'latex/document.tex' in outputs:
        paths.add(out / 'latex/latexmkrc')
        folders.append(out / 'latex')
    for folder in folders:
        paths.update(path for path in folder.rglob('*') if path.is_file())
    result = {}
    for path in sorted(paths):
        if not path.resolve().is_relative_to(out):
            raise ValueError(f'Delivery resource escapes output directory: {path}')
        result[path.relative_to(out).as_posix()] = sha256(path.read_bytes()).hexdigest()
    return result


def verify_report(report, source, out, style, formats, bundled_fonts):
    outputs = {'latex/document.tex' if name == 'tex' else f'document.{name}' for name in formats}
    if (report['style'] != style or set(report['outputs']) != outputs
            or report['bundled_fonts'] != bundled_fonts):
        raise ValueError('Requested style, formats or font mode differs from export report')
    proof = report['template_check']
    if proof['implementation_sha256'] != implementation_hashes(style):
        raise ValueError('Recto implementation/template changed; rerun the official export')
    recorded = proof['files_sha256']
    actual = delivery_hashes(out, sorted(outputs))
    if recorded != actual:
        changed = sorted(name for name in set(recorded) | set(actual) if recorded.get(name) != actual.get(name))
        raise ValueError('Delivery changed or incomplete: ' + ', '.join(changed))
    # The normalized common source is also valid after moving the delivery folder.
    if sha256(source.read_bytes()).hexdigest() not in {report['source_sha256'], actual['content.md']}:
        raise ValueError('Input source differs from the verified export; rerun the official export')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--style',choices=STYLES,default='reference')
    parser.add_argument('--formats',default='tex,pdf')
    parser.add_argument('--bundled-fonts',action='store_true',help='Use only the bundled open-source fonts')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--verify-report',type=Path,help='Verify a successful export report against this skill and delivery; do not export')
    args=parser.parse_args()
    formats=set(args.formats.split(','))
    if not formats or formats-{'tex','pdf','docx'}: parser.error('formats must be tex,pdf,docx; Typst output was replaced by tex')
    source=args.source.resolve(); out=args.output.resolve()
    if args.verify_report:
        try:
            verify_report(json.loads(args.verify_report.read_text()),source,out,args.style,formats,args.bundled_fonts)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise SystemExit(f'Template verification failed: {error}')
        print(json.dumps(dict(template_verified=True,style=args.style,outputs=sorted(formats))))
        return
    source_digest=sha256(source.read_bytes()).hexdigest()
    out.mkdir(parents=True,exist_ok=True)
    runtime=check(args.style, formats, bundled_fonts=args.bundled_fonts)
    if not runtime['ready']:
        raise SystemExit(json.dumps(runtime,ensure_ascii=False,indent=2))
    fonts=runtime['fonts']
    STYLES[args.style].update(fonts, title_bold=args.style=='gbt9704' and fonts['title']=='FandolSong')
    if runtime['substitutions']:
        print('Font substitutions: '+json.dumps(runtime['substitutions'],ensure_ascii=False),file=sys.stderr)
    ast=json.loads(run(['pandoc',str(source),'-f','markdown-latex_macros','--preserve-tabs','-t','json']))
    math_count=0; orientations=['portrait']
    seen_appendix=False
    top_appendices=0
    for block in ast['blocks']:
        is_appendix=block.get('t')=='Div' and 'appendix' in block['c'][0][1]
        if seen_appendix and not is_appendix: raise ValueError('Appendices must be top-level blocks at the end of the document')
        if is_appendix: seen_appendix=True; top_appendices+=1
    all_appendices=sum(n.get('t')=='Div' and 'appendix' in n['c'][0][1] for n in walk(ast))
    if all_appendices!=top_appendices: raise ValueError('Nested appendix blocks are not supported')
    for node in walk(ast):
        if node.get('t')=='Math':
            validate_math(node['c'][1])
            math_count+=1
        if node.get('t')=='RawBlock' or node.get('t')=='RawInline':
            raise ValueError('Raw markup is not portable. Use semantic Markdown and the documented Divs.')
        if node.get('t')=='Div':
            (_, classes, _), blocks = node['c']
            if 'statement' in classes:
                if args.style != 'reference' or classes != ['statement']:
                    raise ValueError('Use statement alone in reference style')
                if not any(node is block for block in ast['blocks']):
                    raise ValueError('A statement must be a top-level block')
                # Framed material cannot carry footnotes or floats across pages.
                if any(n.get('t') in ('Note', 'Image') for n in walk(blocks)):
                    raise ValueError('Move notes and figures outside the statement')
                if (len(blocks) < 2 or any(b['t'] != 'Para' for b in blocks)
                        or len(blocks[0]['c']) != 1 or blocks[0]['c'][0]['t'] != 'Strong'):
                    raise ValueError('A statement needs a separate bold heading followed by text or math paragraphs')
            elif not set(classes) & {'appendix','pagebreak'}:
                raise ValueError('Unsupported Div: use statement, appendix or pagebreak')
        if node.get('t')=='Div' and 'appendix' in node['c'][0][1]:
            if args.style!='gbt9704': raise ValueError('Appendix Divs require gbt9704 style')
            orientations.append('landscape' if 'landscape' in node['c'][0][1] else 'portrait')
        if node.get('t')=='Image':
            src=node['c'][2][0]
            if '://' in src or src.startswith('data:'): raise ValueError('Use a local image file, not remote URLs')
            image=(source.parent/src).resolve()
            if not image.is_file(): raise FileNotFoundError(image)
            dest=image if image.parent==out/'media' else out/'media'/(sha256(image.read_bytes()).hexdigest()[:8]+'-'+image.name)
            dest.parent.mkdir(exist_ok=True)
            if image!=dest: shutil.copy2(image,dest)
            node['c'][2][0]=str(dest.relative_to(out))
    env=dict(os.environ,RECTO_STYLE=args.style)
    # The GB/T LaTeX filter places its own captions. Other writers use Pandoc's placement.
    needs_bottom_caption = (args.style == 'reference' or 'docx' in formats) and any(
        node.get('t') == 'Table' and any(node['c'][1]) for node in walk(ast))
    common=['pandoc','-f','json','--lua-filter',str(ROOT/'scripts/blocks.lua'),'--resource-path',str(out),
            *writer_options(run(['pandoc', '--help']).decode(), needs_bottom_caption)]
    outputs=[]
    if formats & {'tex','pdf'}:
        latex_ast=deepcopy(ast)
        latex_ast['meta']={key:value for key,value in ast['meta'].items() if key in ('title','subtitle')}
        outputs.extend(export_latex(json.dumps(latex_ast).encode(),common,run,args.style,fonts,out,formats,env))
    if 'docx' in formats:
        word_ast=deepcopy(ast)
        for node in walk(word_ast):
            if node.get('t')=='Math':
                # Pandoc maps \\square to emoji-capable U+25AB; use the mathematical white square.
                node['c'][1]=re.sub(r'\\square(?![A-Za-z])','□',node['c'][1])
        with tempfile.TemporaryDirectory(prefix='recto-word-') as tmp:
            ref=Path(tmp)/'reference.docx'; make_reference(ref,args.style)
            target=out/'document.docx'
            run(common+['-t','docx','--reference-doc',str(ref),'-o',str(target)],input=json.dumps(word_ast).encode(),env=env,cwd=out)
            native_math=polish_docx(target,args.style,math_count,orientations)
            outputs.append(target.name)
    normalized=deepcopy(ast)
    (out/'content.md').write_bytes(run(['pandoc','-f','json','-t','markdown','--standalone','--wrap=none'],input=json.dumps(normalized).encode()))
    report=dict(pdf_engine='lualatex' if 'pdf' in formats else None,style=args.style,source_sha256=source_digest,outputs=outputs,
                bundled_fonts=args.bundled_fonts,
                template_check=dict(implementation_sha256=implementation_hashes(args.style),files_sha256=delivery_hashes(out,outputs)),
                fonts=fonts,font_substitutions=runtime['substitutions'],versions=runtime['versions'],
                word_font_note=runtime['word_font_note'],
                source_math_count=math_count,native_word_math_count=native_math if 'docx' in formats else None,
                word_visual_qa='pending' if 'docx' in formats else None,
                word_landscape='native landscape sections; PDF uses GB/T rotated portrait pages' if 'landscape' in orientations else None)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__': main()
