# 油气工程装备技术规格书公开合规自检 Skill (`oilgas-spec-audit`)

面向石油天然气工程装备与通用工程物资采购技术规格书（Technical Specification）的公开合规体检与标准引用自检技能。

> **合规声明**：本仓库全部内容 100% 基于中华人民共和国公开招投标法律法规（《招标投标法》《招标投标法实施条例》）及油气工程公开行业标准常识（GB/T、SY/T、NB/T、API、ISO、ASME、NACE），不含任何企业内部非公开数据或涉密信息，采用 MIT 协议开源。

## 目录结构

- `SKILL.md`：标准 Skill 定义、触发场景与两阶段人机协同审查流程（脚本确定性初筛 + 大模型六维深审 6D-Audit）
- `scripts/spec_quick_check.py`：纯 Python 3.9+ 标准库确定性规则初筛脚本（零外部依赖）

## 快速验证

```bash
python scripts/spec_quick_check.py --demo --format markdown
```

对脱敏后的本地技术规格书文本运行检查：

```bash
python scripts/spec_quick_check.py --input your_spec.md --format markdown
```

## 开源许可

MIT License
