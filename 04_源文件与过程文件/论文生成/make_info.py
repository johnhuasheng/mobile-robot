# -*- coding: utf-8 -*-
"""扫描提交文件与支撑材料中的【】占位符，生成 01_提交文件/个人信息填写说明.txt。用法：python make_info.py"""
import os
import re

import pymupdf
from docx import Document
from docx.oxml.ns import qn

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
P01 = os.path.join(ROOT, "01_提交文件")
P03 = os.path.join(ROOT, "03_支撑材料")
PAPER = "论文_四麦克纳姆轮全向移动机器人设计与积分滑模控制"
PH = re.compile(r"【[^】]*】")


def pdf_hits(pdf):
    """返回 [(页码, 所在行文字, 占位符列表)]"""
    out = []
    for i, pg in enumerate(pymupdf.open(pdf)):
        for b in pg.get_text("blocks"):
            t = " ".join(b[4].split())
            if "【" in t:
                out.append((i + 1, t, PH.findall(t)))
    return out


def docx_hits(path):
    out = []
    d = Document(path)
    paras = list(d.paragraphs) + [cp for t in d.tables for row in t.rows for c in row.cells for cp in c.paragraphs]
    for p in paras:
        t = p.text.strip()
        if "【" in t:
            out.append(("", t, PH.findall(t)))
    return out


L = []
w = L.append
w("个人信息填写说明")
w("")
w("论文、封面与支撑材料中，除论文题目外的个人信息全部用【】占位符表示，没有填入任何真实个人信息。")
w("请作者本人按下面的位置与格式逐项替换（连同【】一起替换掉）。")
w("")
w("一、占位符位置")
w("")
blocks = [
    ("01_提交文件/论文封面.docx（PDF 第几页见括号）", os.path.join(P01, "论文封面.pdf"), "pdf"),
    ("01_提交文件/%s.docx" % PAPER, os.path.join(P01, PAPER + ".pdf"), "pdf"),
    ("03_支撑材料/00_支撑材料说明.docx（已打包在 支撑材料.zip 中）", os.path.join(P03, "00_支撑材料说明.docx"), "docx"),
    ("03_支撑材料/07_论文结论与证据文件对照/论文结论—证据文件对照说明.docx（已打包在 支撑材料.zip 中）",
     os.path.join(P03, "07_论文结论与证据文件对照", "论文结论—证据文件对照说明.docx"), "docx"),
]
POS = {  # 便于查找的位置描述
    "论文封面": {"【学院】": "第1页 学院一栏下划线处", "【专业】": "第1页 专业一栏下划线处", "【学号】": "第1页 学号一栏",
             "【姓名】": "第1页 学生姓名一栏", "【日期】": "第1页 底部日期"},
}
total = 0
for title, path, kind in blocks:
    w("■ " + title)
    hits = pdf_hits(path) if kind == "pdf" else docx_hits(path)
    for page, text, phs in hits:
        total += len(phs)
        where = ("第%d页" % page) if page else "文中"
        w("   %s：%s" % (where, text[:70] + ("…" if len(text) > 70 else "")))
        w("        需填写：%s" % "、".join(phs))
    w("")
w("（共 %d 处占位符。论文页码以当前 PDF 为准：第1页为题目下方的作者、单位行和英文作者、单位行，"
  "最后一页参考文献之后为作者简介与 E-mail。）" % total)
w("")
w("二、各占位符的含义与填写格式")
w("")
rows = [
    ("【姓名】", "中文姓名", "张三"),
    ("【Name in pinyin】", "英文作者名：姓全大写，名首字母大写", "ZHANG San"),
    ("【学号】", "学号", "按学校学号填写"),
    ("【学院】", "学院名称。封面和作者简介中模板已带“学院”二字的，只填前面的部分", "封面“____学院”填“××”；单位行填“××学院”"),
    ("【专业】", "专业名称。封面与作者简介中模板已带“专业”二字的，只填前面的部分", "机械电子工程"),
    ("【School of ×××】", "学院英文名", "School of ×××"),
    ("【学校地址】", "单位行中的城市", "无锡"),
    ("【City】", "英文单位行中的城市", "Wuxi"),
    ("【邮编】 / 【Postcode】", "邮政编码", "214064"),
    ("【性别】", "作者简介中的性别", "男"),
    ("【出生年】", "作者简介中的出生年份（后面已有“年出生”）", "2004"),
    ("【邮箱】", "作者简介中的 E-mail", "按本人邮箱填写"),
    ("【日期】", "封面日期", "2026年12月10日"),
]
for a, b, c in rows:
    w("   %-22s %s，例：%s" % (a, b, c))
w("")
w("填好后的样例：")
w("   中文作者行：张三")
w("   中文单位行：（无锡太湖学院 ××学院  无锡  214064）")
w("   英文作者行：ZHANG San")
w("   英文单位行：(School of ×××, Wuxi Taihu University, Wuxi 214064, China)")
w("   作者简介：张三，男，2004年出生，无锡太湖学院××学院××专业学生。主要研究方向为移动机器人运动控制。")
w("   E-mail：（本人邮箱）")
w("   封面日期：2026年12月10日")
w("")
w("三、注意事项")
w("")
w("1. 填完后在 Word 中按 Ctrl+F 搜索“【”，确认没有遗漏的占位符（论文、封面、支撑材料说明、结论—证据对照说明都要搜）。")
w("2. 替换时保持原有字体：中文宋体，英文与数字 Times New Roman，不要改成其他字体，也不要改字号。")
w("3. 填写后在 Word 中“另存为 PDF”，重新导出论文与封面的 PDF，并检查论文页数仍为 5～8 页（当前为8页，作者简介位于最后一页底部，"
  "姓名、学院较长时请确认没有挤到第9页）。")
w("4. 支撑材料中的两个说明文档修改后，请重新压缩“03_支撑材料”文件夹，替换 01_提交文件/支撑材料.zip。")
w("5. 支撑材料说明“AI 工具使用说明”第(4)条需由作者本人如实填写自己完成的工作。")
out = os.path.join(P01, "个人信息填写说明.txt")
open(out, "w", encoding="utf-8-sig").write("\r\n".join(L))
print("\n".join(L))
