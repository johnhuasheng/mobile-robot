# -*- coding: utf-8 -*-
"""由老师给的封面模板（机器人技术B论文封面.doc 另存的 cover_template.docx）生成论文封面。
个人信息一律用【】占位符，由作者本人填写。用法：python make_cover.py 输出.docx"""
import copy
import os
import sys

from docmeta import clean_meta
from docx import Document
from docx.oxml.ns import qn

HERE = os.path.dirname(os.path.abspath(__file__))
TITLE = "麦克纳姆轮全向移动机器人设计与积分滑模控制"

d = Document(os.path.join(HERE, "cover_template.docx"))
ps = d.paragraphs


def set_text(run, text):
    run.text = text


def underlined(p):
    return [r for r in p.runs if r.underline]


# 题目：下划线内填题目（标题较长时换行由 Word 自动处理）
# 题目较长，按语义分两行，第二行与第一行题目文字对齐（悬挂缩进 = “题目：”3 个字宽，二号字 22 磅）
u = underlined(ps[2])
assert len(u) == 1
set_text(u[0], "麦克纳姆轮全向移动机器人设计")
u[0]._r.append(u[0]._r.makeelement(qn("w:br"), {}))
t2 = u[0]._r.makeelement(qn("w:t"), {})
t2.text = "与积分滑模控制"
u[0]._r.append(t2)
ind = ps[2]._p.pPr.find(qn("w:ind"))
for a in list(ind.attrib):
    del ind.attrib[a]
ind.set(qn("w:left"), str(442 + 1320))
ind.set(qn("w:hanging"), "1320")
# 题目占两行，删去其下方模板留白中的一个空段，使封面保持一页
blank = ps[9]
assert not blank.text.strip()
blank._p.getparent().remove(blank._p)
# 学院、专业：下划线内填占位符，其后模板自带“学院”“专业”字样
u = underlined(ps[4])
assert len(u) == 2
set_text(u[0], "  【学院】  ")
set_text(u[1], "  【专业】  ")
# 学号、姓名
u = underlined(ps[6])
assert len(u) == 1
set_text(u[0], "     【学号】      ")
u = underlined(ps[7])
assert len(u) == 1
set_text(u[0], "     【姓名】      ")
# 日期：模板为“   年     月”，改为占位符
p = ps[12]
r0 = p.runs[0]
for r in p.runs[1:]:
    r._r.getparent().remove(r._r)
set_text(r0, "【日期】")


# 题目、占位符等文字统一为宋体 / Times New Roman（校名保留模板原有字体）
def norm(run):
    rpr = run._r.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = rpr.makeelement(qn("w:rFonts"), {})
        rpr.insert(0, rf)
    for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        rf.attrib.pop(qn("w:" + a), None)
    rf.set(qn("w:ascii"), "Times New Roman")
    rf.set(qn("w:hAnsi"), "Times New Roman")
    rf.set(qn("w:eastAsia"), "宋体")


for i, p in enumerate(ps):
    if i == 0:
        continue
    for r in p.runs:
        norm(r)

clean_meta(d, TITLE)
out = sys.argv[1]
d.save(out)
print("saved", out)
