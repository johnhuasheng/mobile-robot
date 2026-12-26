# -*- coding: utf-8 -*-
"""用 Word 把 docx 导出为 PDF：python topdf.py 输入.docx 输出.pdf（独立的隐藏 Word 实例，不影响已打开的 Word）"""
import os
import sys

import win32com.client

src, dst = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
w = win32com.client.DispatchEx("Word.Application")
w.Visible = False
w.DisplayAlerts = 0
try:
    doc = w.Documents.Open(src, ReadOnly=True)
    doc.Repaginate()
    print("pages", doc.ComputeStatistics(2))
    doc.ExportAsFixedFormat(dst, 17)
    doc.Close(False)
finally:
    w.Quit()
