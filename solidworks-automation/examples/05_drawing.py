"""
示例 5: 创建工程图
仅演示视图与尺寸导入调用，不是生产图模板。
生产交付必须执行 references/drawing-workflow.md：统一基准、关联属性、
驱动/从动判定、隔离副本改值恢复与保存重开、原生文件和目视复核。
"""
import sys
sys.path.insert(0, r"../scripts")

from sw_connect import connect_solidworks, new_document
from sw_drawing import (
    create_standard_views,
    insert_dimensions,
    export_sheet_to_pdf
)

def main():
    sw, _ = connect_solidworks()

    # 创建新工程图
    print("创建工程图...")
    drawing = new_document(sw, "drawing")

    # 指定零件路径
    part_path = r"C:\parts\mypart.sldprt"

    # 创建标准三视图
    print("创建三视图...")
    create_standard_views(drawing, part_path)

    # 自动标注尺寸
    print("添加尺寸标注...")
    insert_dimensions(drawing)

    # 材料、处理、图号、图名须按实际模板关联三维属性；不写死示例值。

    # 导出为 PDF
    output_pdf = r"C:\exports\drawing.pdf"
    print(f"导出 PDF: {output_pdf}")
    export_sheet_to_pdf(drawing, output_pdf)

    print("演示草稿已导出；尚未执行工程图生成与验收流程，不得作为生产交付。")

if __name__ == "__main__":
    main()
