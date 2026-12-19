"""Editable 10-slide skeleton for the final presentation (≤10 slides, ≤10 minutes).

Figures and tables are generated from committed results; every text box marked [WRITE] is for the group's own
words. Speaker notes hold timing, speaker and the facts to cover, not a script.

    python scripts/make_slides.py   -> slides_final/Group30_Presentation_Slides_skeleton.pptx
"""
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / 'reports/figures'
OUT = ROOT / 'slides_final'
INK, GREY, BLUE = RGBColor(0x19, 0x19, 0x19), RGBColor(0x66, 0x66, 0x66), RGBColor(0x25, 0x7D, 0xE0)

# (title, speaker, seconds, figure or None, table rows or None, facts for notes)
SLIDES = [
    ('Urdu–English Math Reasoning: Structure-Aware Demonstration Selection', 'Ammar', 40, None, None,
     'Title, group 30, members. Research question in one sentence.'),
    ('Problem and motivation', 'Ammar', 60, None, None,
     'Urdu is low-resource for math reasoning; few-shot example choice matters; question/example/instruction language can each be Urdu or English.'),
    ('Related work', 'Ammar', 50, None, None,
     'Chain-of-thought (Wei 2022); MGSM multilingual CoT (Shi 2023); example retrieval (Liu 2022, Rubin 2022); diversity (Levy 2023, Su 2023); MMR (Carbonell and Goldstein 1998); complexity prompting (Fu 2023).'),
    ('Dataset: MultiMWP v2', 'Hussain', 60, None, 'dataset',
     '240 verified bilingual demos (153 single-step, 87 multi-step); 101 dev = 31 MultiMWP + 70 authored (14 families x 5); 162 corrections approved 16 Dec.'),
    ('Baselines and setup', 'Saad', 60, 'fig_pipeline', None,
     'Gemma 3 1B via Ollama, T=0, seed 42. Conditions U-U-U, U-U-E, U-E-E, E-E-E. Random x3 seeds, Urdu similarity, zero-shot. 3,131 responses.'),
    ('Proposed method', 'Rayyan', 75, 'fig_method', None,
     'Structure from the model\'s own zero-shot English draft; struct = 0.6 F1 + 0.4 step agreement; + 0.5 masked-English similarity; MMR 0.5. Fixed before runs; no gold answers used.'),
    ('Main results', 'Rayyan', 75, 'fig_accuracy_by_condition', None,
     'P 245/404 (60.6%) vs random mean 50.2%: +10.5 points, CI [+5.2, +15.9], p<0.001. Zero-shot E-E-E 94 > P 88; say so.'),
    ('Ablation: where the gain comes from', 'Saad', 60, 'fig_ablation', None,
     'Masked similarity alone +0.6 (n.s.); adding structure gives the jump (A1->A2 E-E-E 26/6, p<0.001); MMR adds nothing measurable.'),
    ('Error analysis and limitations', 'Hussain', 70, 'fig_error_categories', None,
     'Wrong reasoning structure dominates in both arms (22/40 P, 19/40 B4); Urdu comprehension 5/5. All 80 labels human-reviewed. Limitations: extra draft call, 60 held-out questions, one 1B model, template dependence.'),
    ('Confirmatory runs and conclusion', 'Ammar', 40, None, 'confirmatory',
     'Answer the research question; key caveat (zero-shot E-E-E); future work.'),
]


def textbox(slide, x, y, w, h, text, size=14, color=INK, bold=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(size)
    p.font.color.rgb = color
    p.font.bold = bold
    return tb


def dataset_table(slide, audit):
    d = audit['dataset']
    rows = [('Item', 'Count'), ('Demonstrations (verified)', str(d['pool'])),
            ('  single-step / multi-step', f"{d['pool_steps']['single']} / {d['pool_steps']['multi']}"),
            ('Dev questions', str(d['dev'])),
            ('  original / authored', f"{d['dev_groups']['old31']} / {d['dev_groups']['new70']}"),
            ('  authored families', str(d['families'])), ('Approved corrections', str(d['corrections_approved']))]
    tbl = slide.shapes.add_table(len(rows), 2, Inches(6.9), Inches(1.6), Inches(5.6), Inches(3.4)).table
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            cell = tbl.cell(i, j)
            cell.text = v
            cell.text_frame.paragraphs[0].font.size = Pt(14)


def main():
    audit = json.loads((ROOT / 'reports/final/audit.json').read_text())
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    total = 0
    for i, (title, speaker, secs, fig, table, facts) in enumerate(SLIDES, 1):
        s = prs.slides.add_slide(blank)
        textbox(s, 0.6, 0.35, 12.1, 0.9, title, size=28, bold=True)
        textbox(s, 0.6, 7.0, 6, 0.4, f'Group 30 · CS5316 Fall 2026 · {i}/{len(SLIDES)}', size=10, color=GREY)
        if fig:
            img = FIG / f'{fig}.png'
            s.shapes.add_picture(str(img), Inches(0.6), Inches(1.5), width=Inches(7.6) if i != 7 else Inches(11.0))
            if i != 7:
                textbox(s, 8.5, 1.6, 4.3, 4.8, '[WRITE: your key points for this slide]', size=16, color=GREY)
            else:
                textbox(s, 0.6, 6.3, 12.1, 0.6, '[WRITE: one-line takeaway]', size=16, color=GREY)
        elif table == 'confirmatory':
            textbox(s, 0.7, 1.5, 5.7, 0.6, 'Dev · 101 questions', size=22, bold=True)
            textbox(s, 0.7, 2.3, 5.7, 3.0, 'P (English draft)   245/404\nP-ur   227/404\nUrdu similarity   221/404', size=20)
            textbox(s, 6.6, 1.5, 6.0, 0.6, 'Held-out · 60 questions', size=22, bold=True)
            textbox(s, 6.6, 2.3, 6.0, 3.0, 'P   151/240\nUrdu similarity   144/240\nRandom   137/240\nZero-shot   101/180', size=20)
            textbox(s, 0.7, 5.1, 12, 0.8, 'Held-out P vs random: +5.8 points (95% CI −1.6 to +12.9), p = 0.125', size=18)
            textbox(s, 0.7, 6.1, 12, 0.6, '[WRITE: conclusion]', size=16, color=GREY)
        elif table == 'dataset':
            dataset_table(s, audit)
            textbox(s, 0.6, 1.6, 5.9, 4.8, '[WRITE: your key points for this slide]', size=16, color=GREY)
        else:
            textbox(s, 0.6, 1.6, 12.1, 4.8, '[WRITE: your key points for this slide]', size=18, color=GREY)
        total += secs
        s.notes_slide.notes_text_frame.text = (f'Speaker: {speaker} · target {secs} s\n'
                                               f'Facts to cover (verified; say them in your own words): {facts}')
    OUT.mkdir(exist_ok=True)
    path = OUT / 'Group30_Presentation_Slides_skeleton.pptx'
    prs.save(path)
    plan = ['# Presentation timing plan', '', f'Total target: {total} s ({total / 60:.1f} min), under the 10-minute limit.', '',
            '| # | Slide | Speaker | Seconds |', '|---|---|---|---|']
    plan += [f'| {i} | {t} | {sp} | {sec} |' for i, (t, sp, sec, *_rest) in enumerate(SLIDES, 1)]
    per = {}
    for _, sp, sec, *_r in SLIDES:
        per[sp] = per.get(sp, 0) + sec
    plan += ['', 'Per speaker: ' + ', '.join(f'{k} {v} s' for k, v in per.items()),
             '', 'Speaker allocation is a suggestion: reassign in `scripts/make_slides.py` and rerun. '
             'Every member must appear in the recording (course rule). The recording itself must be made by the group.']
    (OUT / 'TIMING.md').write_text('\n'.join(plan) + '\n')
    print(path.relative_to(ROOT), total)


if __name__ == '__main__':
    main()
