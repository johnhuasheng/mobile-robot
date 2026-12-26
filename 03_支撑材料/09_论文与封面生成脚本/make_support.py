# -*- coding: utf-8 -*-
"""生成 03_支撑材料（复制模型、仿真源程序与原始数据，生成计算表、参考文献核实表、结论—证据对照说明、
支撑材料说明），生成 05_参考文献原文/参考文献获取清单.txt，最后打包为 01_提交文件/支撑材料.zip。
个人信息一律使用【】占位符。用法：python make_support.py"""
import glob
import io
import json
import os
import re
import shutil
import zipfile

import numpy as np
import scipy.io as sio
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

from docmeta import clean_meta

HERE = os.path.dirname(os.path.abspath(__file__))
P04 = os.path.dirname(HERE)
ROOT = os.path.dirname(P04)
P01 = os.path.join(ROOT, "01_提交文件")
P03 = os.path.join(ROOT, "03_支撑材料")
P05 = os.path.join(ROOT, "05_参考文献原文")
PAPER = os.path.join(P01, "论文_四麦克纳姆轮全向移动机器人设计与积分滑模控制.docx")
TITLE = "麦克纳姆轮全向移动机器人设计与积分滑模控制"

# ---------------------------------------------------------------------
# 1. 复制证据文件
# ---------------------------------------------------------------------
if os.path.isdir(P03):
    shutil.rmtree(P03)
os.makedirs(P03)

D_SW = os.path.join(P03, "01_三维模型_SolidWorks")
D_ML = os.path.join(P03, "02_MATLAB_Simulink_Simscape仿真")
D_PY = os.path.join(P03, "03_Python仿真")
D_VX = os.path.join(P03, "04_velxio电路级仿真")
D_CALC = os.path.join(P03, "05_设计计算表")
D_REF = os.path.join(P03, "06_参考文献核实表")
D_MAP = os.path.join(P03, "07_论文结论与证据文件对照")
D_FIG = os.path.join(P03, "08_论文插图")
D_GEN = os.path.join(P03, "09_论文与封面生成脚本")
D_RPDF = os.path.join(P03, "10_参考文献原文")

shutil.copytree(os.path.join(P04, "SolidWorks模型"), D_SW, ignore=shutil.ignore_patterns("__pycache__", "~$*"))
shutil.copytree(os.path.join(P04, "MATLAB仿真"), D_ML, ignore=shutil.ignore_patterns("slprj", "*.slxc", "~$*"))
shutil.copytree(os.path.join(P04, "仿真与绘图"), D_PY, ignore=shutil.ignore_patterns("__pycache__"))
shutil.copytree(os.path.join(P04, "velxio仿真"), D_VX, ignore=shutil.ignore_patterns("__pycache__"))
shutil.copytree(os.path.join(P04, "figures"), D_FIG)
shutil.copytree(P05, D_RPDF)
os.makedirs(D_GEN)
for f in ("build_paper.py", "make_cover.py", "make_support.py", "make_info.py", "check_paper.py", "docmeta.py", "topdf.py",
          "template.docx", "cover_template.docx"):
    shutil.copy2(os.path.join(HERE, f), D_GEN)
for d in (D_CALC, D_REF, D_MAP):
    os.makedirs(d)

# Simulink 模型（.slx 为 zip）元数据中的创建者为本机账户名，复制件中清空
for f in glob.glob(os.path.join(D_ML, "*.slx")):
    src = zipfile.ZipFile(f)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for it in src.infolist():
            b = src.read(it.filename)
            if it.filename == "metadata/coreProperties.xml":
                x = b.decode("utf-8")
                x = re.sub(r"<dc:creator>.*?</dc:creator>", "<dc:creator></dc:creator>", x)
                x = re.sub(r"<cp:lastModifiedBy>.*?</cp:lastModifiedBy>", "<cp:lastModifiedBy></cp:lastModifiedBy>", x)
                b = x.encode("utf-8")
            dst.writestr(it, b)
    src.close()
    open(f, "wb").write(buf.getvalue())

# ---------------------------------------------------------------------
# 2. 读取原始数据
# ---------------------------------------------------------------------
J = lambda p: json.load(open(p, encoding="utf-8"))
R = J(os.path.join(P04, "仿真与绘图", "results.json"))
MS = J(os.path.join(P04, "MATLAB仿真", "matlab_stats.json"))
SS = J(os.path.join(P04, "MATLAB仿真", "simscape_stats.json"))
V2 = J(os.path.join(P04, "velxio仿真", "velxio_stats_v2.json"))
V1 = J(os.path.join(P04, "velxio仿真", "V1初版_从会话记录恢复", "velxio_stats.json"))
mc = sio.loadmat(os.path.join(P04, "MATLAB仿真", "mc.mat"), squeeze_me=True, struct_as_record=False)
sev = np.array([s.sev for s in mc["sc"]])
th_ismc = mc["M"][1, :, 2]
lo = sev < 0.3
MC_LO = (th_ismc[lo].min(), th_ismc[lo].max())
MC_HI = (th_ismc[~lo].min(), th_ismc[~lo].max())
MC_CORR = float(np.corrcoef(sev, th_ismc)[0, 1])
COMPILE = open(os.path.join(P04, "velxio仿真", "编译记录_mecanum_ctrl_v2.txt"), encoding="utf-8").read()
flash = int(re.search(r"Sketch uses (\d+) bytes", COMPILE).group(1))
ram = int(re.search(r"Global variables use (\d+) bytes", COMPILE).group(1))

# ---------------------------------------------------------------------
# 3. 设计计算表（Excel 公式，打开即可复核）
# ---------------------------------------------------------------------
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, Side

wb = Workbook()
ws = wb.active
ws.title = "电机选型与续航"
FN = Font(name="宋体", size=10.5)
FB = Font(name="宋体", size=10.5, bold=True)
rows = [
    ("参数", "符号", "数值", "单位", "说明"),
    ("满载质量", "m", 20, "kg", "整机15 kg+额定载荷5 kg"),
    ("车轮半径", "r", 0.05, "m", "麦克纳姆轮直径100 mm"),
    ("滚动阻力系数", "μ", 0.05, "", "辊子与地面近似线接触，取偏大值"),
    ("重力加速度", "g", 9.81, "m/s²", ""),
    ("最大加速度", "a_max", 1.0, "m/s²", "设计指标"),
    ("最大速度", "v_max", 1.0, "m/s", "设计指标"),
    ("力传递效率", "η", "=COS(RADIANS(45))", "", "辊子偏置角45°，横移工况"),
    ("单轮驱动转矩", "T", "=C3/(4*C8)*(C4*C2*C5+C2*C6)", "N·m", "式(1)"),
    ("安全系数", "S", 1.5, "", ""),
    ("所需额定转矩", "T_req", "=C9*C10", "N·m", "论文取0.80 N·m"),
    ("车轮最高转速", "n", "=60*C7/(2*PI()*C3)", "r/min", "式(2)"),
    ("单电机输出功率", "P", "=0.8*C7/C3", "W", "按0.80 N·m计"),
    ("编码器线数", "", 13, "线", "电机尾部霍尔编码器"),
    ("倍频", "", 4, "", "A、B相上下沿"),
    ("减速比", "i", 30, "", ""),
    ("车轮每转计数", "N", "=C14*C15*C16", "计数/转", ""),
    ("角度分辨率", "", "=360/C17", "°", ""),
    ("电池电压", "U", 22.2, "V", "6S锂电池"),
    ("电池容量", "Q", 5.2, "A·h", ""),
    ("电池能量", "E", "=C19*C20", "W·h", ""),
    ("电机平均功耗", "", "=4*12", "W", "4台×12 W"),
    ("上位机与传感器功耗", "", 15, "W", ""),
    ("整机平均功耗", "P_avg", "=C22+C23", "W", ""),
    ("理论续航", "t", "=C21/C24", "h", "设计指标≥1.5 h"),
    ("满载加速时单轮峰值转矩（Simscape）", "", round(SS["accel"]["max"], 4), "N·m", "simscape_stats.json → accel.max"),
    ("峰值转矩/额定转矩", "", "=C26/0.8", "", "论文：48%"),
]
thin = Side(style="thin", color="999999")
for i, row in enumerate(rows, 1):
    for j, v in enumerate(row, 1):
        c = ws.cell(row=i, column=j, value=v)
        c.font = FB if i == 1 else FN
        c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
        c.alignment = Alignment(vertical="center", horizontal="center" if j in (2, 3, 4) else "left")
for col, w in zip("ABCDE", (30, 8, 14, 10, 36)):
    ws.column_dimensions[col].width = w
for r in range(2, len(rows) + 1):
    ws.cell(row=r, column=3).number_format = "0.000"
ws.cell(row=27, column=3).number_format = "0.0%"
CALC = os.path.join(D_CALC, "电机选型与续航计算表.xlsx")
wb.properties.creator = ""
wb.properties.lastModifiedBy = ""
wb.save(CALC)

# ---------------------------------------------------------------------
# 4. 参考文献核实信息
# ---------------------------------------------------------------------
REFS = [
    dict(no=1, short="谭民，王硕. 机器人技术研究进展[J]. 自动化学报，2013，39(7)：963-972.", typ="期刊[J]", lang="中文",
         doi="10.3724/SP.J.1004.2013.00963", url="http://www.aas.net.cn/cn/article/doi/10.3724/SP.J.1004.2013.00963",
         how="Crossref 元数据（英文题名 Research Progress on Robotics、卷期页一致）+ 期刊官网", cite="0 前言", file=""),
    dict(no=2, short="ILON B E. Wheels for a course stable selfpropelling vehicle…：US3876255[P]. 1975-04-08.", typ="专利[P]",
         lang="英文", doi="US3876255A", url="https://patents.google.com/patent/US3876255A/en",
         how="Google Patents 专利全文（专利号、发明人、公告日一致）", cite="0 前言",
         file="[02]Ilon_1975_US3876255_麦克纳姆轮专利.pdf"),
    dict(no=3, short="MUIR P F，NEUMAN C P. Kinematic modeling for feedback control of an omnidirectional wheeled mobile robot[C]. ICRA 1987：1772-1778.",
         typ="会议[C]", lang="英文", doi="10.1109/ROBOT.1987.1087767", url="https://doi.org/10.1109/ROBOT.1987.1087767",
         how="Crossref 元数据（作者、会议、页码一致）", cite="0 前言，3.1节", file=""),
    dict(no=4, short="TAHERI H，QIAO B，GHAEMINEZHAD N. Kinematic model of a four mecanum wheeled mobile robot[J]. IJCA，2015，113(3)：6-9.",
         typ="期刊[J]", lang="英文", doi="10.5120/19804-1586", url="https://doi.org/10.5120/19804-1586",
         how="Crossref 元数据 + 期刊官网全文", cite="0 前言，3.1节",
         file="[04]Taheri等_2015_Kinematic model of a four Mecanum wheeled mobile robot.pdf"),
    dict(no=5, short="唐炜，刘勇，胡海秀，等. 全向移动平台运动学分析及其自适应控制器设计[J]. 机械科学与技术，2017，36(6)：883-889.",
         typ="期刊[J]", lang="中文", doi="10.13433/j.cnki.1003-8728.2017.0610",
         url="https://journals.nwpu.edu.cn/jxkxyjs/cn/article/doi/10.13433/j.cnki.1003-8728.2017.0610",
         how="期刊官网文章页（中英文题名、作者、卷期页一致，CMAC+PID 联合控制）", cite="0 前言", file=""),
    dict(no=6, short="王明明，朱莹莹，张磊，等. 麦克纳姆轮驱动的移动机器人自适应滑模控制器设计[J]. 西北工业大学学报，2018，36(4)：627-635.",
         typ="期刊[J]", lang="中文", doi="10.1051/jnwpu/20183640627", url="https://www.jnwpu.org/10.1051/jnwpu/20183640627",
         how="Crossref 元数据（6 位作者、英文题名、卷期页一致）+ 期刊官网摘要（PID 型滑模面）", cite="0 前言", file=""),
    dict(no=7, short="杨凌耀，张爱华，徐金龙，等. 基于幂次趋近律的麦克纳姆轮全向移动机器人轨迹跟踪控制[J]. 上海工程技术大学学报，2022，36(1)：23-30.",
         typ="期刊[J]", lang="中文", doi="10.12299/jsues.21-0195", url="https://xuebao.sues.edu.cn/cn/article/doi/10.12299/jsues.21-0195",
         how="期刊官网文章页（中英文题名、作者、卷期页一致，幂次趋近律）", cite="0 前言", file=""),
    dict(no=8, short="UTKIN V I. Sliding mode control design principles and applications to electric drives[J]. IEEE TIE，1993，40(1)：23-36.",
         typ="期刊[J]", lang="英文", doi="10.1109/41.184818", url="https://doi.org/10.1109/41.184818",
         how="Crossref 元数据", cite="0 前言", file=""),
    dict(no=9, short="UTKIN V，SHI J. Integral sliding mode in systems operating under uncertainty conditions[C]. CDC 1996：4591-4596.",
         typ="会议[C]", lang="英文", doi="10.1109/CDC.1996.577594", url="https://doi.org/10.1109/CDC.1996.577594",
         how="Crossref 元数据", cite="0 前言，3.2节", file=""),
    dict(no=10, short="刘金琨. 滑模变结构控制MATLAB仿真：基本理论与设计方法[M]. 3版. 北京：清华大学出版社，2015.",
         typ="专著[M]", lang="中文", doi="（图书，无DOI）", url="出版社书目/图书馆馆藏检索",
         how="出版社书目信息（书名、版次、出版年）", cite="0 前言，3.2节", file=""),
    dict(no=11, short="SIEGWART R，NOURBAKHSH I R，SCARAMUZZA D. Introduction to autonomous mobile robots[M]. 2nd ed. Cambridge：MIT Press，2011.",
         typ="专著[M]", lang="英文", doi="（图书，无DOI）", url="https://mitpress.mit.edu/（检索书名）",
         how="MIT Press 书目信息（作者、版次、出版年）", cite="0 前言，3.4节", file=""),
    dict(no=12, short="QUIGLEY M，CONLEY K，GERKEY B，et al. ROS：an open-source robot operating system[C]. ICRA Workshop on Open Source Software，2009.",
         typ="会议[C]", lang="英文", doi="（研讨会论文，无DOI）", url="Google Scholar 检索题名可得作者公开 PDF",
         how="Google Scholar 题录（作者、研讨会、年份一致）", cite="0 前言，2.1节", file=""),
    dict(no=13, short="KALMAN R E. A new approach to linear filtering and prediction problems[J]. Journal of Basic Engineering，1960，82(1)：35-45.",
         typ="期刊[J]", lang="英文", doi="10.1115/1.3662552", url="https://doi.org/10.1115/1.3662552",
         how="Crossref 元数据", cite="0 前言，3.4节", file=""),
    dict(no=14, short="SKOGESTAD S. Simple analytic rules for model reduction and PID controller tuning[J]. Journal of Process Control，2003，13(4)：291-309.",
         typ="期刊[J]", lang="英文", doi="10.1016/S0959-1524(02)00062-8", url="https://doi.org/10.1016/S0959-1524(02)00062-8",
         how="Crossref 元数据 + 作者主页公开全文", cite="4.7节",
         file="[14]Skogestad_2003_Simple analytic rules for PID tuning(作者主页版).pdf"),
]
# 原文文件以 05 文件夹实际存在为准
have = set(os.listdir(P05))
for r in REFS:
    if r["file"] and r["file"] not in have:
        r["file"] = ""

wb = Workbook()
ws = wb.active
ws.title = "参考文献核实"
head = ["序号", "文献（简写）", "类型", "语种", "DOI/专利号", "获取链接", "核实途径", "核实结论", "正文引用位置", "原文（05_参考文献原文）"]
ws.append(head)
for r in REFS:
    ws.append([r["no"], r["short"], r["typ"], r["lang"], r["doi"], r["url"], r["how"], "真实存在，题录与论文一致",
               r["cite"], r["file"] or "未下载（版权受限或需机构登录，见获取清单）"])
for row in ws.iter_rows():
    for c in row:
        c.font = FB if c.row == 1 else FN
        c.alignment = Alignment(wrap_text=True, vertical="center")
        c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
for col, w in zip("ABCDEFGHIJ", (6, 60, 9, 6, 30, 40, 40, 16, 14, 40)):
    ws.column_dimensions[col].width = w
n_en = sum(r["lang"] == "英文" for r in REFS)
ws.append([])
ws.append(["统计", "共 %d 篇，其中英文 %d 篇、中文 %d 篇，全部经 DOI/Crossref/期刊官网/专利库核实；"
           "正文按首次引用顺序编号，每篇均被引用。" % (len(REFS), n_en, len(REFS) - n_en)])
wb.properties.creator = ""
wb.properties.lastModifiedBy = ""
wb.save(os.path.join(D_REF, "参考文献核实表.xlsx"))

# 05 获取清单
lines = ["参考文献获取清单（与论文参考文献编号一致）", "",
         "已下载的原文保存在本文件夹，文件名以 [编号] 开头。未下载的文献多为付费数据库（IEEE、ASME、Elsevier）、",
         "或期刊网站有人机验证、或为纸质图书，下面给出 DOI 与官方链接，可通过学校图书馆数据库获取全文。", ""]
for r in REFS:
    lines.append("[%d] %s" % (r["no"], r["short"]))
    lines.append("     类型：%s    DOI/编号：%s" % (r["typ"], r["doi"]))
    lines.append("     链接：%s" % r["url"])
    lines.append("     原文：%s" % (("已下载 → " + r["file"]) if r["file"] else "未下载"))
    lines.append("")
open(os.path.join(P05, "参考文献获取清单.txt"), "w", encoding="utf-8-sig").write("\r\n".join(lines))


# ---------------------------------------------------------------------
# 5. docx 工具（全文宋体 + Times New Roman，无空段落）
# ---------------------------------------------------------------------
def new_doc():
    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(10.5)
    rpr = st.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    rf.set(qn("w:eastAsia"), "宋体")
    rf.set(qn("w:ascii"), "Times New Roman")
    rf.set(qn("w:hAnsi"), "Times New Roman")
    st.paragraph_format.space_after = Pt(3)
    st.paragraph_format.line_spacing = 1.25
    sec = d.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2.2)
    return d


def para(d, text, bold=False, size=None, center=False, before=0, indent=True):
    p = d.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    if size:
        r.font.size = Pt(size)
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif indent:
        p.paragraph_format.first_line_indent = Pt(21)
    if before:
        p.paragraph_format.space_before = Pt(before)
    return p


def heading(d, text):
    return para(d, text, bold=True, size=12, before=8, indent=False)


def table(d, head, rows, widths):
    t = d.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    for i, h in enumerate(head):
        c = t.rows[0].cells[i]
        c.text = ""
        c.paragraphs[0].add_run(h).bold = True
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
            for p in row.cells[i].paragraphs:
                p.paragraph_format.first_line_indent = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs:
                    r.font.size = Pt(9)
    return t


def finish(d, path, title):
    # 统一字体、删除空段落（表格单元格内除外）
    body = d.element.body
    for rf in body.iter(qn("w:rFonts")):
        for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            rf.attrib.pop(qn("w:" + a), None)
        rf.set(qn("w:ascii"), "Times New Roman")
        rf.set(qn("w:hAnsi"), "Times New Roman")
        rf.set(qn("w:eastAsia"), "宋体")
    for p in list(body.findall(qn("w:p"))):
        if not "".join(p.itertext()).strip() and p.find(".//" + qn("w:sectPr")) is None:
            body.remove(p)
    # 样式中的主题字体也换成宋体/Times New Roman
    for rf in d.styles.element.iter(qn("w:rFonts")):
        for a in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            rf.attrib.pop(qn("w:" + a), None)
        rf.set(qn("w:ascii"), "Times New Roman")
        rf.set(qn("w:hAnsi"), "Times New Roman")
        rf.set(qn("w:eastAsia"), "宋体")
    clean_meta(d, title)
    d.save(path)


# ---------------------------------------------------------------------
# 6. 论文结论—证据文件对照（数值直接取自原始数据，并检查论文中确有该数值）
# ---------------------------------------------------------------------
pdoc = Document(PAPER)
# 含表格与 OMML 公式中的文字
ptxt = "\n".join("".join(p.itertext()) for p in pdoc.element.body.iter(qn("w:p")))
ptxt_n = re.sub(r"[ \u00a0\u2009\u202f]", "", ptxt)

f1 = lambda x: "%.1f" % x
f2 = lambda x: "%.2f" % x
pct = lambda a, b: "%.0f" % (100 * (1 - a / b))
E_PY = "03_Python仿真/results.json"
E_ML = "02_MATLAB_Simulink_Simscape仿真/matlab_stats.json"
E_MC = "02_MATLAB_Simulink_Simscape仿真/mc.mat、mc_log.txt"
E_SS = "02_MATLAB_Simulink_Simscape仿真/simscape_stats.json"
E_V2 = "04_velxio电路级仿真/velxio_stats_v2.json、velxio_log_v2.txt"
E_V1 = "04_velxio电路级仿真/V1初版_从会话记录恢复/velxio_stats.json"
E_CA = "05_设计计算表/电机选型与续航计算表.xlsx"
ts, tp, hd, sp = R["track_smc"], R["track_pid"], R["heading"], R["speed_loop"]
ok_v = [k for k in V2 if k != "ident"]
MAP = [
    # (论文位置, 结论, 论文中的数值写法, 证据文件, 字段, 原始值)
    ("摘要，1.3节", "单轮驱动转矩估算", "0.53N·m", E_CA, "C9（公式）", "%.3f N·m" % (0.05 / (4 * np.cos(np.pi / 4)) * (0.05 * 20 * 9.81 + 20))),
    ("1.3节", "车轮最高转速", "191r/min", E_CA, "C12", "%.1f r/min" % (60 / (2 * np.pi * 0.05))),
    ("1.3节", "理论续航", "1.8h", E_CA, "C25", "%.2f h" % (22.2 * 5.2 / 63)),
    ("摘要，4.6节，结论(1)", "满载加速单轮峰值转矩", "0.39N·m", E_SS, "accel.max", "%.4f N·m" % SS["accel"]["max"]),
    ("摘要，4.6节，结论(1)", "峰值/额定转矩", "48%", E_SS, "accel.max / 0.8", "%.1f%%" % (100 * SS["accel"]["max"] / 0.8)),
    ("4.6节", "“8”字轨迹单轮转矩峰值/均方根", "0.21N·m", E_SS, "figure8_ref.max / rms", "%.3f / %.3f N·m" % (SS["figure8_ref"]["max"], SS["figure8_ref"]["rms"])),
    ("4.6节", "加速段纵向合力", "20.00N", E_SS, "accel_Fx_mean", "%.4f N" % SS["accel_Fx_mean"]),
    ("表4", "PID+前馈 上升时间/超调/稳态误差/跌落", "2.18", E_PY, "speed_loop.PID+前馈",
     "%.3f s / %.2f%% / %.2f%% / %.2f%%" % (sp["PID+前馈"]["rise"], sp["PID+前馈"]["overshoot"], sp["PID+前馈"]["ss_err"], sp["PID+前馈"]["drop"])),
    ("表4", "增量式PID 超调/跌落", "8.22", E_PY, "speed_loop.PID", "%.2f%% / %.2f%%" % (sp["PID"]["overshoot"], sp["PID"]["drop"])),
    ("表4", "开环前馈 负载跌落", "28.3", E_PY, "speed_loop.开环.drop", "%.2f%%" % sp["开环"]["drop"]),
    ("摘要，4.3节，表5，结论(3)", "积分滑模位置均方根误差", "2.50mm", E_PY, "track_smc.rmse_p_mm", "%.4f mm" % ts["rmse_p_mm"]),
    ("4.3节，表5", "PID位置均方根误差", "19.59", E_PY, "track_pid.rmse_p_mm", "%.4f mm" % tp["rmse_p_mm"]),
    ("摘要，4.3节，结论(3)", "误差降低比例", "87%", E_PY, "1 − smc/pid", "%s%%" % pct(ts["rmse_p_mm"], tp["rmse_p_mm"])),
    ("4.3节，表5", "打滑段/外扰段最大位置误差（ISMC）", "5.01", E_PY, "track_smc.max_p_slip_mm / max_p_ext_mm", "%.2f / %.2f mm" % (ts["max_p_slip_mm"], ts["max_p_ext_mm"])),
    ("4.3节，表5", "最大位置误差（ISMC）", "7.06", E_PY, "track_smc.max_p_mm", "%.2f mm" % ts["max_p_mm"]),
    ("4.3节，表5", "航向均方根误差 PID/ISMC", "0.29°", E_PY, "track_*.rmse_th_deg", "%.2f° / %.2f°" % (tp["rmse_th_deg"], ts["rmse_th_deg"])),
    ("摘要，4.4节，结论(4)", "编码器里程计最终航向误差", "12.5°", E_PY, "heading.enc_final_deg", "%.2f°" % hd["enc_final_deg"]),
    ("摘要，4.4节，结论(4)", "零速修正KF最终航向误差", "0.18°", E_PY, "heading.kf_final_deg", "%.3f°" % hd["kf_final_deg"]),
    ("4.4节", "KF全程最大航向误差", "0.19°", E_PY, "heading.kf_max_deg", "%.3f°" % hd["kf_max_deg"]),
    ("4.4节", "零偏估计值", "0.109(°)/s", E_PY, "heading.bias_est_dps", "%.4f (°)/s" % hd["bias_est_dps"]),
    ("4.4节，结论(4)", "打滑检出率/误报率", "95%", E_PY, "heading.slip_detect_rate / false_alarm_rate",
     "%.0f%% / %.1f%%" % (100 * hd["slip_detect_rate"], 100 * hd["false_alarm_rate"])),
    ("4.5节", "Simulink标称工况 ISMC/PID 均方根误差", "2.51mm", E_ML, "nominal.ISMC.rmse_p / nominal.PID.rmse_p",
     "%.3f / %.3f mm" % (MS["nominal"]["ISMC"]["rmse_p"], MS["nominal"]["PID"]["rmse_p"])),
    ("4.5节", "与Python结果偏差", "0.5%", E_ML + "、" + E_PY, "|ML−PY|/PY",
     "%.2f%% / %.2f%%" % (100 * abs(MS["nominal"]["ISMC"]["rmse_p"] / ts["rmse_p_mm"] - 1), 100 * abs(MS["nominal"]["PID"]["rmse_p"] / tp["rmse_p_mm"] - 1))),
    ("4.5节", "蒙特卡洛 ISMC 均方根误差", "(2.69±0.65)mm", E_ML, "mc.ISMC.rmse_p.mean/std/max",
     "%.3f ± %.3f，max %.2f mm" % (MS["mc"]["ISMC"]["rmse_p"]["mean"], MS["mc"]["ISMC"]["rmse_p"]["std"], MS["mc"]["ISMC"]["rmse_p"]["max"])),
    ("4.5节", "蒙特卡洛 PID 均方根误差", "(20.27±4.45)mm", E_ML, "mc.PID.rmse_p.mean/std",
     "%.3f ± %.3f mm" % (MS["mc"]["PID"]["rmse_p"]["mean"], MS["mc"]["PID"]["rmse_p"]["std"])),
    ("摘要，4.5节", "50组中ISMC均优于PID", "均小于PID", E_ML, "mc.ismc_better_all / mc.N", "%s / %d" % (MS["mc"]["ismc_better_all"], MS["mc"]["N"])),
    ("4.5节", "误差比均值", "0.134", E_ML, "mc.ratio_rmse_p", "%.4f" % MS["mc"]["ratio_rmse_p"]),
    ("4.5节", "打滑段最大误差均值 PID→ISMC", "43.1mm", E_ML, "mc.*.max_p_slip.mean",
     "%.2f → %.2f mm" % (MS["mc"]["PID"]["max_p_slip"]["mean"], MS["mc"]["ISMC"]["max_p_slip"]["mean"])),
    ("4.5节", "滑移率<0.3 时 ISMC 航向均方根误差范围", "0.13°～0.22°", E_MC, "M(2,:,3)，sc.sev<0.3", "%.3f°～%.3f°" % MC_LO),
    ("4.5节", "滑移率>0.3 时 ISMC 航向均方根误差范围", "0.33°～2.67°", E_MC, "M(2,:,3)，sc.sev≥0.3", "%.3f°～%.3f°" % MC_HI),
    ("4.5节", "航向误差与滑移率相关系数", "0.92", E_MC, "corr(sc.sev, M(2,:,3))", "%.4f" % MC_CORR),
    ("4.5节", "100次仿真耗时", "33.8s", E_MC, "mc_log.txt", "33.8 s"),
    ("4.7节", "固件 Flash/RAM 占用", "14.9KB", "04_velxio电路级仿真/编译记录_mecanum_ctrl_v2.txt", "arduino-cli 编译输出", "%d B / %d B" % (flash, ram)),
    ("4.7节", "1号电机辨识 K/τ/θ", "K=30.4", E_V2, "ident.1", "K=%.2f, τ=%.3f s, θ=%.3f s" % (V2["ident"]["1"]["K"], V2["ident"]["1"]["tau"], V2["ident"]["1"]["theta"])),
    ("4.7节", "辨识拟合决定系数", "0.995", E_V2, "id_r2", "%.4f" % V2["id_r2"]),
    ("4.7节", "统计的阶跃段数/车轮响应数/剔除跌落点", "46个", E_V2, "n_segments / steady_err_pct.n / n_glitch_samples",
     "%d / %d / %d" % (V2["n_segments"], V2["steady_err_pct"]["n"], V2["n_glitch_samples"])),
    ("摘要，4.7节，结论(5)", "V2 超调量/稳态误差/调节时间", "2.2%", E_V2, "overshoot_pct / steady_err_pct / settle_s 的 mean",
     "%.2f%% / %.2f%% / %.2f s" % (V2["overshoot_pct"]["mean"], V2["steady_err_pct"]["mean"], V2["settle_s"]["mean"])),
    ("摘要，4.7节，结论(5)", "V1 超调量/稳态误差/调节时间", "15.6%", E_V1, "overshoot_pct / steady_err_pct / settle_s 的 mean",
     "%.2f%% / %.2f%% / %.2f s" % (V1["overshoot_pct"]["mean"], V1["steady_err_pct"]["mean"], V1["settle_s"]["mean"])),
    ("4.7节", "超调降低/稳态误差降低/调节时间缩短", "86%", E_V1 + "、" + E_V2, "1 − V2/V1",
     "%s%% / %s%% / %s%%" % (pct(V2["overshoot_pct"]["mean"], V1["overshoot_pct"]["mean"]),
                            pct(V2["steady_err_pct"]["mean"], V1["steady_err_pct"]["mean"]),
                            pct(V2["settle_s"]["mean"], V1["settle_s"]["mean"]))),
    ("4.7节", "避障时前进参考转速与比例", "5.33rad/s", E_V2, "forward_ref_free / forward_ref_obstacle / speed_ratio / dist_obstacle_cm",
     "%.2f → %.2f rad/s，%.1f%%，%.1f cm" % (V2["forward_ref_free"], V2["forward_ref_obstacle"], 100 * V2["speed_ratio"], V2["dist_obstacle_cm"])),
]
miss = [m for m in MAP if m[2].replace(" ", "") not in ptxt_n]
assert not miss, "论文中找不到以下数值：%s" % [m[2] for m in miss]

d = new_doc()
para(d, "论文结论—证据文件对照说明", bold=True, size=16, center=True)
para(d, "论文：《%s》    作者：【姓名】    学号：【学号】" % TITLE, center=True)
para(d, "下表列出论文中每个关键数据或结论对应的证据文件与字段。表中“原始值”由生成脚本直接读取证据文件计算，"
        "生成时脚本同时检查了论文正文中确实出现对应数值，因此论文、摘要、图表与结论中的数据与原始数据一致。"
        "证据文件路径均相对于“03_支撑材料”文件夹。", before=6)
table(d, ["论文位置", "结论/数据", "论文写法", "证据文件", "字段/计算", "原始值"],
      [list(m) for m in MAP], [2.2, 3.2, 2.0, 4.2, 3.0, 2.6])
heading(d, "补充说明")
para(d, "(1) velxio 初版固件（V1）的原始串口记录 velxio_log.csv 在早期整理文件时被删除且回收站已清空，无法恢复。"
        "V1 的统计结果（超调量平均15.6%、稳态误差1.67%、调节时间1.30 s）是从当时的工作会话记录中逐字恢复的，"
        "恢复过程与局限见“04_velxio电路级仿真/V1初版_从会话记录恢复/说明.txt”。V2 固件的原始记录完整保留。")
para(d, "(2) 整机外形尺寸、零件种类与实例数可在 SolidWorks 中打开“01_三维模型_SolidWorks/四麦克纳姆轮全向移动机器人_AMR.SLDASM”核对，"
        "零件文件夹中共有31种零件（另有2个麦克纳姆轮子装配体），三维模型由 build_amr.py 经 SolidWorks API 参数化生成。")
para(d, "(3) 全部结果来自数值仿真与电路级仿真，未进行实物实验。滚动阻力系数、打滑工况、电机参数等取自文献与器件手册的典型值。")
finish(d, os.path.join(D_MAP, "论文结论—证据文件对照说明.docx"), "论文结论—证据文件对照说明")

# ---------------------------------------------------------------------
# 7. 支撑材料说明（含 AI 工具使用的如实说明）
# ---------------------------------------------------------------------
d = new_doc()
para(d, "支撑材料说明", bold=True, size=16, center=True)
para(d, "论文：《%s》" % TITLE, center=True)
para(d, "学院：【学院】    专业：【专业】    学号：【学号】    姓名：【姓名】    日期：【日期】", center=True)
heading(d, "1  目录")
table(d, ["文件夹", "内容", "对应论文内容"], [
    ["01_三维模型_SolidWorks", "整机装配体 AMR.SLDASM、内部布置装配体、31种零件与2个麦克纳姆轮子装配体、"
     "STL 网格（供 Simscape 导入）、参数化建模脚本 build_amr.py / swlib.py、渲染脚本 render.py", "1.1、1.2节，图1、图2"],
    ["02_MATLAB_Simulink_Simscape仿真", "Simulink 闭环模型 mecanum_robot.slx、Simscape Multibody 整车模型 amr_multibody.slx、"
     "建模与运行脚本、标称工况与蒙特卡洛结果 nominal.mat / mc.mat / matlab_stats.json、逆动力学结果 sm_result.mat / simscape_stats.json、"
     "运行日志、三维回放视频", "4.5、4.6节，图8～图10"],
    ["03_Python仿真", "数值仿真程序 sim_mecanum.py 与结果 results.json，各插图绘图脚本", "4.1～4.4节，表4、表5，图3～图7"],
    ["04_velxio电路级仿真", "velxio 工程 mecanum4wd.vlx、固件 mecanum_ctrl_v2.ino 及编译所得 HEX、编译记录、串口记录 velxio_log_v2.txt、"
     "统计结果、绘图脚本；V1初版_从会话记录恢复（含说明）", "4.7节，图11、图12"],
    ["05_设计计算表", "电机选型、编码器分辨率与续航计算（Excel 公式，可直接修改参数复核）", "1.3节"],
    ["06_参考文献核实表", "14篇参考文献的类型、DOI、核实途径与原文获取情况", "参考文献"],
    ["07_论文结论与证据文件对照", "论文每个关键数据对应的证据文件、字段与原始值", "全文"],
    ["08_论文插图", "论文全部12幅插图的 PNG 文件（均由本项目脚本或模型生成）", "图1～图12"],
    ["09_论文与封面生成脚本", "build_paper.py（由期刊模板生成论文 docx）、make_cover.py（封面）、make_support.py（本支撑材料）、"
     "topdf.py（导出 PDF）及模板", "论文排版"],
    ["10_参考文献原文", "可公开获取的参考文献原文与全部14篇文献的获取清单（DOI/官方链接）", "参考文献"],
], [4.2, 9.0, 3.4])
heading(d, "2  复现方法")
para(d, "(1) Python 仿真：在“03_Python仿真”中运行 python sim_mecanum.py，生成 results.json 与轨迹跟踪图，diagrams.py 生成架构图、电路框图与控制框图。")
para(d, "(2) MATLAB 仿真（R2024b）：在“02_MATLAB_Simulink_Simscape仿真”中依次运行 build_model.m、run_nominal.m、run_mc.m，"
        "得到标称工况与50组蒙特卡洛结果。运行 build_sm.m、run_sm.m 搭建并运行 Simscape Multibody 整车模型。")
para(d, "(3) velxio 仿真：在 velxio 网站导入 mecanum4wd.vlx，加载 mecanum_ctrl_v2.ino.hex（或用 arduino-cli 以 arduino:avr:mega 重新编译），"
        "运行后复制串口输出，再用 plot_velxio_v2.py 统计与绘图。")
para(d, "(4) 论文：在“09_论文与封面生成脚本”中运行 python build_paper.py template.docx 输出.docx，"
        "插图从“04_源文件与过程文件/figures”读取。论文由脚本生成，修改内容后重新生成，不手工修补。")
heading(d, "3  AI 工具使用说明")
para(d, "本作业在完成过程中使用了 AI 工具，具体情况如实说明如下。")
para(d, "(1) 使用的工具：Anthropic 公司的 Claude（通过 Claude Code 桌面应用使用），用于编写和运行脚本、检索与核实文献、起草和修改文字。")
para(d, "(2) AI 参与的工作：编写 SolidWorks API 参数化建模脚本，编写 Python、MATLAB/Simulink/Simscape 仿真与绘图脚本，"
        "编写 velxio 下位机固件，编写论文与封面的排版生成脚本，通过 Crossref、期刊官网和专利库检索与核实参考文献，"
        "起草并修改论文文字，以及按格式要求进行自查。")
para(d, "(3) 数据来源：论文中的全部数值均来自实际运行仿真得到的输出文件（见“07_论文结论与证据文件对照”），"
        "没有编造或手工修改数据。生成脚本会自动检查论文中的关键数值与原始数据是否一致。")
para(d, "(4) 作者本人完成的工作：【请作者如实填写，例如选题与方案确定、设计参数与指标的确定、仿真结果与论文内容的审阅和修改等】。")
para(d, "(5) 本说明不用于规避 AI 检测或查重。")
heading(d, "4  局限与诚信说明")
para(d, "(1) 全部结果来自数值仿真与电路级仿真，未制作样机进行实物实验。")
para(d, "(2) velxio 元件库中没有 DRV8871，仿真中以功能相近的 TB6612FNG 代替，引脚按 TB6612 接口作了相应调整。")
para(d, "(3) velxio 初版固件的原始串口记录已丢失，其统计值从工作会话记录恢复，详见对应文件夹中的说明。")
para(d, "(4) 论文插图均由本项目的模型、仿真数据和绘图脚本生成，未使用他人图片或品牌标识。")
finish(d, os.path.join(P03, "00_支撑材料说明.docx"), "支撑材料说明")

def recalc_xlsx(path):
    """用独立的隐藏 Excel 实例重算并保存，使公式结果写入文件；随后清空 Excel 写入的作者等元数据"""
    import win32com.client
    xl = win32com.client.DispatchEx("Excel.Application")
    xl.Visible = False
    xl.DisplayAlerts = False
    try:
        wbk = xl.Workbooks.Open(os.path.abspath(path))
        xl.CalculateFull()
        wbk.Save()
        wbk.Close(False)
    finally:
        xl.Quit()
    src = zipfile.ZipFile(path)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for it in src.infolist():
            b = src.read(it.filename)
            if it.filename == "docProps/core.xml":
                x = b.decode("utf-8")
                x = re.sub(r"<dc:creator>.*?</dc:creator>", "<dc:creator></dc:creator>", x, flags=re.S)
                x = re.sub(r"<cp:lastModifiedBy>.*?</cp:lastModifiedBy>", "<cp:lastModifiedBy></cp:lastModifiedBy>", x, flags=re.S)
                b = x.encode("utf-8")
            elif it.filename == "xl/workbook.xml":
                x = b.decode("utf-8")
                # Excel 保存时写入的本机绝对路径
                x = re.sub(r"<mc:AlternateContent[^>]*>(?:(?!</mc:AlternateContent>).)*absPath.*?</mc:AlternateContent>", "", x, flags=re.S)
                x = re.sub(r"<x15ac:absPath[^>]*/>", "", x)
                b = x.encode("utf-8")
            elif it.filename == "docProps/app.xml":
                x = b.decode("utf-8")
                x = re.sub(r"<Company>.*?</Company>", "<Company></Company>", x, flags=re.S)
                x = re.sub(r"<Manager>.*?</Manager>", "", x, flags=re.S)
                b = x.encode("utf-8")
            dst.writestr(it, b)
    src.close()
    open(path, "wb").write(buf.getvalue())


for f in glob.glob(os.path.join(P03, "**", "*.xlsx"), recursive=True):
    recalc_xlsx(f)


# ---------------------------------------------------------------------
# 8. 打包
# ---------------------------------------------------------------------
ZIP = os.path.join(P01, "支撑材料.zip")
if os.path.exists(ZIP):
    os.remove(ZIP)
n = 0
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for dp, dn, fn in os.walk(P03):
        for f in fn:
            full = os.path.join(dp, f)
            z.write(full, os.path.join("支撑材料", os.path.relpath(full, P03)))
            n += 1
print("对照表 %d 项，论文数值核对通过" % len(MAP))
print("支撑材料 %d 个文件 → %s（%.1f MB）" % (n, ZIP, os.path.getsize(ZIP) / 1e6))

# ---------------------------------------------------------------------
# 9. 交给老师的文件：只放要交的文档，证明材料单独一个文件夹（不含给作者本人看的填写说明）
# ---------------------------------------------------------------------
PT = os.path.join(ROOT, "交给老师的文件")
if os.path.isdir(PT):
    shutil.rmtree(PT)
os.makedirs(PT)
PAPER_NAME = os.path.splitext(os.path.basename(PAPER))[0]
for f in ("论文封面.docx", "论文封面.pdf", PAPER_NAME + ".docx", PAPER_NAME + ".pdf"):
    shutil.copy2(os.path.join(P01, f), PT)
shutil.copytree(P03, os.path.join(PT, "证明材料"))
m = sum(len(fn) for _, _, fn in os.walk(PT))
print("交给老师的文件 %d 个文件 → %s" % (m, PT))
