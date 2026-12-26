# -*- coding: utf-8 -*-
"""清理 docx 元数据：模板与 Word 会留下作者、最后修改人、单位等信息，提交前一律清空，题目写入标题属性"""
import re


def clean_meta(doc, title):
    cp = doc.core_properties
    cp.author = ""
    cp.last_modified_by = ""
    cp.title = title
    cp.subject = ""
    cp.keywords = ""
    cp.comments = ""
    cp.category = ""
    cp.content_status = ""
    cp.identifier = ""
    cp.revision = 1
    pkg = doc.part.package
    # 自定义属性（模板残留的 MathType/WPS 记录）整体删除
    for rid, rel in list(pkg.rels.items()):
        if rel.reltype.endswith("/custom-properties"):
            pkg.rels.pop(rid)
    # 扩展属性中的单位、经理字段清空
    for part in pkg.iter_parts():
        if str(part.partname) == "/docProps/app.xml":
            x = part.blob.decode("utf-8")
            x = re.sub(r"<Company>.*?</Company>", "<Company></Company>", x, flags=re.S)
            x = re.sub(r"<Manager>.*?</Manager>", "", x, flags=re.S)
            part._blob = x.encode("utf-8")
