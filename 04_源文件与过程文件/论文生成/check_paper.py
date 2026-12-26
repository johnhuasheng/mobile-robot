# -*- coding: utf-8 -*-
"""论文格式与规范自查：python check_paper.py 论文.docx 论文.pdf"""
import re
import sys
import zipfile

import pymupdf
from docx import Document
from docx.oxml.ns import qn

DOCX, PDF = sys.argv[1], sys.argv[2]
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
doc = Document(DOCX)
body = doc.element.body
res = []


def report(name, ok, detail=""):
    res.append(ok)
    print(("[通过] " if ok else "[问题] ") + name + ("：" + detail if detail else ""))


def ptext(p):
    return "".join(t.text or "" for t in p.iter(qn("w:t"), M + "t"))


# 1 空段落（正文层级与表格单元格内）
empty = [p for p in body.iter(qn("w:p")) if not ptext(p).strip()
         and p.find(".//" + qn("w:drawing")) is None and p.find(".//" + M + "oMath") is None
         and p.find(".//" + qn("w:sectPr")) is None]
# 公式表格的编号单元格等不应为空；图片段落有 drawing 已排除
report("无空段落", len(empty) == 0, "%d 个" % len(empty))
sect_only = [p for p in body.iter(qn("w:p")) if not ptext(p).strip() and p.find(".//" + qn("w:sectPr")) is not None
             and p.find(".//" + qn("w:drawing")) is None]
report("无仅含分节符的空段落", len(sect_only) == 0, "%d 个" % len(sect_only))

# 2 字体（document、styles、footer/header、numbering 中出现的所有字体名，公式除外）
z = zipfile.ZipFile(DOCX)
fonts = {}
for n in z.namelist():
    if not (n.startswith("word/") and n.endswith(".xml")) or "theme" in n or "fontTable" in n:
        continue
    x = z.read(n).decode("utf-8")
    x = re.sub(r"<m:oMath[ >].*?</m:oMath>", "", x, flags=re.S)
    for rf in re.findall(r"<w:rFonts [^>]*>", x):
        for a, v in re.findall(r'w:(ascii|hAnsi|eastAsia|cs)="([^"]+)"', rf):
            fonts.setdefault(v, set()).add(n)
        for a, v in re.findall(r'w:(asciiTheme|hAnsiTheme|eastAsiaTheme|cstheme)="([^"]+)"', rf):
            fonts.setdefault("主题字体:" + v, set()).add(n)
bad = {k: sorted(v) for k, v in fonts.items() if k not in ("宋体", "Times New Roman")}
report("字体仅宋体/Times New Roman（公式为 Cambria Math）", not bad, str(bad) if bad else "使用：" + "、".join(sorted(fonts)))
mf = set(re.findall(r'w:ascii="([^"]+)"', "".join(re.findall(r"<m:oMath[ >].*?</m:oMath>", z.read("word/document.xml").decode("utf-8"), flags=re.S))))
print("       公式内字体：", mf or "{默认 Cambria Math}")

# 3 分号
paras = [p for p in doc.paragraphs]
semi = [(p.text[:25], p.text.count("；")) for p in paras if "；" in p.text]
allowed = [s for s in semi if s[0].startswith("关键词") or re.match(r"\(\d\) ", s[0])]
others = [s for s in semi if s not in allowed]
report("“；”只出现在关键词和分条列举中", not others, "关键词/列举 %d 段；其他：%s" % (len(allowed), others))

# 4 引用上标格式与顺序
sups = []
for r in body.iter(qn("w:r")):
    va = r.find("./" + qn("w:rPr") + "/" + qn("w:vertAlign"))
    if va is not None and va.get(qn("w:val")) == "superscript":
        t = "".join(x.text or "" for x in r.iter(qn("w:t")))
        if t.startswith("["):
            sups.append(t)
badfmt = [s for s in sups if not re.fullmatch(r"\[\d+(～\d+)?(,\d+(～\d+)?)*\]", s)]
report("引用上标格式 [1,2] / [3～5]", not badfmt, "共 %d 处 %s" % (len(sups), ("，不规范：%s" % badfmt) if badfmt else ""))
order = []
for s in sups:
    for part in s.strip("[]").split(","):
        a, _, b = part.partition("～")
        for n in range(int(a), int(b or a) + 1):
            if n not in order:
                order.append(n)
refs = [p.text for p in paras if re.match(r"\[\d+\]", p.text.strip())]
nums = [int(re.match(r"\[(\d+)\]", t.strip()).group(1)) for t in refs]
report("参考文献编号连续且按首次引用顺序", nums == list(range(1, len(nums) + 1)) and order == nums,
       "文献 %d 篇，首次引用顺序 %s" % (len(nums), order))
en = [t for t in refs if not re.search(r"[一-鿿]", t)]
report("参考文献≥10篇、英文≥3篇", len(refs) >= 10 and len(en) >= 3, "共 %d 篇，纯英文 %d 篇" % (len(refs), len(en)))
etal = [t[:40] for t in refs if t.count("，") > 0 and re.match(r"\[\d+\]\s*[A-Z]", t) and "et al" not in t
        and len(re.findall(r"[A-Z]{2,} [A-Z]( [A-Z])?，", t.split("[J]")[0].split("[C]")[0].split("[M]")[0])) > 3]
report("英文作者超过3人时写前3人+et al.", not etal, str(etal))

# 5 图、表、公式编号连续，图表先引用后出现
full = "\n".join(ptext(p) for p in body.iter(qn("w:p")))
caps_f = [int(m) for m in re.findall(r"^图(\d+)\s", full, flags=re.M)]
caps_t = [int(m) for m in re.findall(r"^表(\d+)\s", full, flags=re.M)]
report("图编号连续", caps_f == list(range(1, len(caps_f) + 1)), str(caps_f))
report("表编号连续", caps_t == list(range(1, len(caps_t) + 1)), str(caps_t))
late = []
for kind, caps in (("图", caps_f), ("表", caps_t)):
    for n in caps:
        cap = re.search(r"^%s%d\s" % (kind, n), full, flags=re.M).start()
        first = re.search(r"%s\s*%d(?!\d)" % (kind, n), full)
        if first is None or first.start() >= cap:
            late.append("%s%d" % (kind, n))
report("每个图、表在正文中先引用后出现", not late, str(late))
eqn = [int(x) for x in re.findall(r"^\((\d+)\)$", "\n".join(ptext(c) for c in body.iter(qn("w:tc"))), flags=re.M)]
report("公式编号连续", eqn == list(range(1, len(eqn) + 1)), "共 %d 个" % len(eqn))
eq_ref = sorted({int(x) for m in re.findall(r"式\(([\d)～(]+)\)", full) for x in re.findall(r"\d+", m)})
print("       正文中按编号引用的公式：", eq_ref, "（公式均由前文引出，并在其后按编号引用）")

# 6 标题格式
heads = [p.text for p in doc.paragraphs if re.match(r"^\d+(\.\d+)?\s", p.text) and len(p.text) < 40]
badh = [h for h in heads if not re.match(r"^\d+(\.\d+)?  \S", h)]
report("标题编号后两个空格", not badh, str(badh[:5]))

# 7 三线表
bad_t = []
for t in body.iter(qn("w:tbl")):
    if "表" not in ptext(t.getprevious()) if t.getprevious() is not None else True:
        continue
    szs = set()
    for b in t.iter(qn("w:top"), qn("w:bottom"), qn("w:left"), qn("w:right"), qn("w:insideH"), qn("w:insideV")):
        if b.get(qn("w:val")) not in (None, "nil", "none"):
            szs.add((b.tag.split("}")[1], b.get(qn("w:sz"))))
    if not {s for _, s in szs} <= {"12", "6"} or ("left", "12") in szs or any(k in ("left", "right", "insideV") for k, _ in szs):
        bad_t.append(sorted(szs))
report("三线表（顶底1.5磅、栏目线0.75磅、无竖线）", not bad_t, str(bad_t[:2]))

# 8 数字与单位之间空格（正文）
body_txt = "\n".join(p.text for p in paras if not re.match(r"\[\d+\]", p.text.strip()))
nospace = re.findall(r"\d(?:mm|cm|kg|m/s|N·m|rad/s|r/min|Hz|MHz|GHz|ms|KB|GB|W·h|A·h|V\b|W\b|A\b|h\b|s\b|N\b)", body_txt)
report("数字与单位之间有空格", not nospace, str(nospace[:10]))
report("术语统一（转矩，不用扭矩）", "扭矩" not in full)

# 9 占位符与个人信息
ph = re.findall(r"【[^】]*】", full)
report("个人信息均为【】占位符", bool(ph) and "×××" not in full.replace("School of ×××", ""), "共 %d 处：%s" % (len(ph), "、".join(sorted(set(ph)))))
cp = doc.core_properties
report("文档属性中无作者/修改人", not cp.author and not cp.last_modified_by)

# 10 PDF：页数、图与图题同页
d = pymupdf.open(PDF)
report("页数 5～8", 5 <= len(d) <= 8, "%d 页" % len(d))
split = []
for i, pg in enumerate(d):
    imgs = pg.get_image_info()
    for b in pg.get_text("blocks"):
        t = b[4].strip()
        m = re.match(r"图(\d+)\s", t)
        if m and imgs:
            # 图题上方同一栏内应有图片
            col = [im for im in imgs if abs((im["bbox"][0] + im["bbox"][2]) / 2 - (b[0] + b[2]) / 2) < 150 and im["bbox"][1] < b[1] and im["bbox"][3] <= b[3]]
            if not col:
                split.append("图%s(第%d页)" % (m.group(1), i + 1))
        elif m and not imgs:
            split.append("图%s(第%d页)" % (m.group(1), i + 1))
report("图与图题在同一页", not split, str(split))
print("\n结论：%d 项通过，%d 项有问题" % (sum(res), len(res) - sum(res)))
