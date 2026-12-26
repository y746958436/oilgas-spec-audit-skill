#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
油气工程装备技术规格书公开合规快速预检脚本（纯 Python 标准库，零外部依赖）
用途：配合 SKILL.md，对脱敏后的工程物资采购技术规格书执行确定性规则初筛。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List


@dataclass
class Finding:
    rule_id: str
    dimension: str
    severity: str  # HIGH / MEDIUM / LOW
    line_no: int
    excerpt: str
    reason: str
    suggestion: str


DEMO_SPEC_TEXT = """采购标的：某油气田地面集输用固定球阀 20 台（虚构演示文本，估算总价 260 万元）。
1. ★品牌要求：必须采用“海星牌”或指定某省内企业生产的固定球阀，需提供近三年在某特定省内油田的供货业绩至少 3 份；
2. 压力等级：公称压力 PN100（备注栏注明按 Class 300 制造）；
3. 材料要求：阀体采用优质碳钢，质量应达到国内一流水平，耐腐蚀性能良好；
4. 执行标准：按 API 6D-2002 和 GB/T 12224-2005 执行；
5. ★外形尺寸：阀门总重必须控制在 412.5kg ± 0.5kg 之间，手轮颜色为深海蓝；
6. 交货期：合同签订后 7 日内现货交付全部 20 台并完成第三方防火及微泄漏试验。
"""

# 规则 1：倾向性/排他性关键词（依据《招标投标法》第20条、《实施条例》第32条）
BIAS_PATTERNS = [
    (r"(必须采用|仅限|指定).{0,16}(品牌|厂家|制造商|原产地|省内|市内|集团)", "疑似直接指定品牌、特定供应商或限定行政区域"),
    (r"(某省内|本省|本地|特定省|特定集团).{0,12}(业绩|案例|奖项)", "疑似以特定行政区域或特定单位业绩/奖项限制潜在投标人"),
    (r"“[^”]{1,12}牌”|「[^」]{1,12}牌」", "疑似直接点名特定商标或品牌名称"),
]

# 规则 2：无法客观量化评标的模糊词
VAGUE_WORDS = [
    "国内一流",
    "国际领先",
    "国内领先",
    "行业领先",
    "知名品牌",
    "一线品牌",
    "优质碳钢",
    "优质钢材",
    "性能良好",
    "质量优良",
    "运行平稳",
    "售后服务好",
]

# 规则 3：疑似“量身定制”非功能性★号否决项
TAILORED_STAR_PATTERN = re.compile(
    r"[★\*].{0,40}(总重|重量|净重|颜色|色号|外观|漆色|长宽高).{0,25}(±|精确|必须|控制|为)"
)

# 规则 4：标准号及年份提取（检出 2010 年以前疑似陈旧版本）
STD_YEAR_PATTERN = re.compile(
    r"\b((?:GB/T|GB|SY/T|NB/T|HG/T|API\s*(?:Spec\s*|Std\s*|RP\s*)?|ISO|ASME|ASTM)\s*[A-Z0-9\.\-]+)\s*[-—–]\s*((?:19|20)\d{2})\b",
    re.IGNORECASE,
)

# 规则 5：异常超短定制交货期（<=10天且含试验/制造关键词）
SHORT_LEADTIME_PATTERN = re.compile(
    r"(合同签订后|下单后|中标后).{0,8}([1-9]|10)\s*(日|天)内.{0,30}(交付|交货|现货|试验|制造)"
)


def audit_text(text: str) -> List[Finding]:
    findings: List[Finding] = []
    lines = text.splitlines()

    pn_lines: List[int] = []
    class_lines: List[int] = []
    psi_lines: List[int] = []

    for idx, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            continue

        # 1. 倾向性与排他性条款
        for pattern, desc in BIAS_PATTERNS:
            if re.search(pattern, line):
                findings.append(
                    Finding(
                        rule_id="R01-BIAS",
                        dimension="倾向性与排他性条款",
                        severity="HIGH",
                        line_no=idx,
                        excerpt=line[:90],
                        reason=f"{desc}，涉嫌违反《招标投标法》第20条及《实施条例》第32条。",
                        suggestion="删除特定品牌、产地与区域业绩限制，改为客观性能指标、通用接口标准及同类工况业绩要求。",
                    )
                )
                break

        # 2. 量身定制非功能性★号否决项
        if TAILORED_STAR_PATTERN.search(line):
            findings.append(
                Finding(
                    rule_id="R02-TAILORED-STAR",
                    dimension="量身定制实质性否决项",
                    severity="HIGH",
                    line_no=idx,
                    excerpt=line[:90],
                    reason="将非核心承压/功能性的精确重量区间或外观颜色列为“★”号否决项，涉嫌以不合理条件排斥潜在投标人。",
                    suggestion="取消外观颜色及过窄重量区间的否决属性，仅依据公开标准限定安装接口尺寸与防腐涂层体系。",
                )
            )

        # 3. 模糊不可量化评标措辞
        hit_vague = [w for w in VAGUE_WORDS if w in line]
        if hit_vague:
            findings.append(
                Finding(
                    rule_id="R03-VAGUE",
                    dimension="评标可操作性与量化判据",
                    severity="MEDIUM",
                    line_no=idx,
                    excerpt=line[:90],
                    reason=f"包含无法客观量化打分的模糊表述：{', '.join(hit_vague)}。",
                    suggestion="替换为明确的材料牌号、可量化性能指标、对应公开检测标准及第三方检验报告要求。",
                )
            )

        # 4. 疑似陈旧标准年代号
        for m in STD_YEAR_PATTERN.finditer(line):
            std_code = m.group(1).strip()
            year = int(m.group(2))
            if year <= 2010:
                findings.append(
                    Finding(
                        rule_id="R04-OLD-STD",
                        dimension="标准引用现行有效性",
                        severity="MEDIUM",
                        line_no=idx,
                        excerpt=f"{std_code}-{year}",
                        reason=f"引用的标准年代号（{year}年）距今较久，可能已修订或废止。",
                        suggestion="核实国家标准全文公开系统或 API/ISO 官方目录，更新为现行有效版本或注明“按现行有效版本执行”。",
                    )
                )

        # 5. 异常超短交货期
        if SHORT_LEADTIME_PATTERN.search(line):
            findings.append(
                Finding(
                    rule_id="R05-SHORT-LEAD",
                    dimension="交货期合理性与履约风控",
                    severity="HIGH",
                    line_no=idx,
                    excerpt=line[:90],
                    reason="交货期极短（<=10日）且叠加制造或第三方试验要求，存在变相排他或先供后招隐患。",
                    suggestion="结合正常制造与检测周期核定合理交货期；型式试验可明确接受同系列产品的有效第三方历史报告。",
                )
            )

        # 收集压力体系标记
        if re.search(r"\bPN\s*\d+", line, re.IGNORECASE):
            pn_lines.append(idx)
        if re.search(r"\b(?:Class|CL)\s*\d+|\b\d+\s*LB\b", line, re.IGNORECASE):
            class_lines.append(idx)
        if re.search(r"\b\d+\s*psi\b", line, re.IGNORECASE):
            psi_lines.append(idx)

    # 6. 全文压力体系混用检查
    used_systems = []
    if pn_lines:
        used_systems.append(f"PN体系(第{pn_lines[0]}行)")
    if class_lines:
        used_systems.append(f"Class/LB体系(第{class_lines[0]}行)")
    if psi_lines:
        used_systems.append(f"psi体系(第{psi_lines[0]}行)")

    if len(used_systems) >= 2:
        findings.append(
            Finding(
                rule_id="R06-PRESSURE-MIX",
                dimension="工况参数逻辑自洽性",
                severity="HIGH",
                line_no=min(pn_lines + class_lines + psi_lines),
                excerpt=" / ".join(used_systems),
                reason="同一技术文件混用多种压力等级体系（如 PN 与 Class/psi），极易引发压力等级不匹配或法兰对接冲突。",
                suggestion="统一明确主控压力等级体系与设计压力（MPa），若涉及公英制对照须清晰标明等效关系及配对法兰标准。",
            )
        )

    return findings


def summarize_rating(findings: List[Finding]) -> str:
    high_cnt = sum(1 for f in findings if f.severity == "HIGH")
    med_cnt = sum(1 for f in findings if f.severity == "MEDIUM")
    if high_cnt > 0:
        return f"🔴 高风险（检出 {high_cnt} 项高风险、{med_cnt} 项中风险，建议修改后再发布）"
    if med_cnt > 0:
        return f"🟡 中风险（检出 {med_cnt} 项中风险，建议完善量化指标与标准现行性）"
    return "🟢 规则初筛未发现明显硬性违规线索（仍建议结合专业工况人工复核）"


def render_markdown(findings: List[Finding]) -> str:
    lines = [
        "## 油气装备技术规格书规则初筛报告",
        "",
        f"**初筛结论**：{summarize_rating(findings)}",
        "",
    ]
    if not findings:
        lines.append("未命中高/中风险确定性规则。")
        return "\n".join(lines)

    lines.append("| 编号 | 行号 | 风险维度 | 等级 | 命中摘录 | 风险说明 | 修改建议 |")
    lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    for f in findings:
        excerpt = f.excerpt.replace("|", "\\|")
        reason = f.reason.replace("|", "\\|")
        suggestion = f.suggestion.replace("|", "\\|")
        lines.append(
            f"| `{f.rule_id}` | L{f.line_no} | {f.dimension} | **{f.severity}** | {excerpt} | {reason} | {suggestion} |"
        )
    lines.append("")
    lines.append("> 注：本脚本仅执行公开确定性规则预检，须配合大模型六维语义审查与现行有效正式标准原文进行终审。")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="油气工程装备技术规格书公开合规快速预检工具")
    parser.add_argument("--input", type=str, help="待检查的脱敏规格书文本/Markdown文件路径")
    parser.add_argument("--demo", action="store_true", help="使用内置纯虚构脱敏样本运行自测演示")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="输出格式")
    args = parser.parse_args()

    if args.demo:
        content = DEMO_SPEC_TEXT
    elif args.input:
        path = Path(args.input)
        if not path.exists():
            print(f"错误：找不到输入文件 {path}", file=sys.stderr)
            return 2
        content = path.read_text(encoding="utf-8")
    else:
        parser.print_help()
        return 1

    findings = audit_text(content)
    if args.format == "json":
        payload = {
            "summary": summarize_rating(findings),
            "total": len(findings),
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(findings))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
