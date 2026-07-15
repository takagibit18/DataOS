FOCUS_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "优势": ("优势", "擅长", "支持", "提供"),
    "短板": ("短板", "不足", "缺少", "下降", "不支持", "有限", "问题"),
    "风险": ("风险", "延期", "延迟", "依赖", "不足", "不支持", "问题"),
    "兼容": ("兼容", "驱动", "适配"),
    "血缘": ("血缘", "影响分析"),
    "安全": ("安全", "权限", "控制", "脱敏", "加密", "审计"),
    "能力": ("能力", "支持", "提供"),
    "专利": ("专利",),
    "编号": ("编号", "专利号"),
    "付款": ("付款", "支付", "首付款", "尾款"),
    "条款": ("条款", "约定", "比例"),
    "原因": ("原因", "因为", "由于", "依赖", "导致"),
    "部署": ("部署", "节点", "集群", "私有化"),
    "离线": ("离线", "隔离网络", "定制网关"),
    "交付": ("交付", "验收", "延期", "延长", "迁移窗口"),
    "整改": ("整改", "修复", "优化", "适配"),
}


def focus_markers(question: str) -> set[str]:
    """Expand explicit evidence topics into deterministic supporting terms."""

    return {
        marker
        for concept, expansions in FOCUS_EXPANSIONS.items()
        if concept in question
        for marker in expansions
    }


def strict_focus_markers(question: str) -> set[str]:
    """Return exact, closed-world topics safe to apply before retrieval scoring."""

    strict_concepts = ("专利", "编号")
    return {
        marker
        for concept in strict_concepts
        if concept in question
        for marker in FOCUS_EXPANSIONS[concept]
    }
