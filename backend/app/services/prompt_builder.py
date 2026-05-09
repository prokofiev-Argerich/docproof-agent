from app.schemas.review import LanguageReviewInput


def build_language_review_prompt(input_data: LanguageReviewInput) -> str:
    sections = [
        "你是一位学术论文语言审校专家。",
        "请审校以下段落的语言是否符合毕业论文写作要求。",
        "",
        "## 审校规则",
        "",
        "1. 只审校【当前段落】，不得修改上下文内容。",
        "2. 可以参考上下文理解语境，但只能修改当前段落。",
        "3. 保持原意不变，不新增事实、数据、结论。",
        "4. 不得修改公式、变量名、编号、引用编号、图表编号。",
        "5. 不改变专业术语，除非术语表要求统一。",
        "6. 如果原文已经符合学术表达，返回 need_revision=false。",
        "",
        "## 重点检查",
        "",
        "1. 是否存在口语化、网络化、宣传化表达；",
        "2. 是否存在不够学术、不够客观的表达；",
        "3. 是否存在冗余、重复、啰嗦的表达；",
        "4. 是否存在过度绝对化、夸大化、缺乏证据支撑的判断；",
        "5. 是否存在指代不明、逻辑衔接不清的问题；",
        "6. 是否存在术语不一致；",
        "7. 是否存在图表、公式、文献引用表达不规范；",
        "8. 是否存在标点、单位、数字格式问题。",
        "",
        f"## 审校强度: {input_data.review_strength.value}",
        "",
    ]

    if input_data.previous_text:
        sections.append(f"## 上文\n{input_data.previous_text}")
        sections.append("")

    sections.append(f"## 当前段落\n{input_data.current_text}")
    sections.append("")

    if input_data.next_text:
        sections.append(f"## 下文\n{input_data.next_text}")
        sections.append("")

    if input_data.glossary:
        sections.append(f"## 术语表\n{', '.join(input_data.glossary)}")
        sections.append("")

    if input_data.protected_terms:
        sections.append(f"## 保护术语（不得修改）\n{', '.join(input_data.protected_terms)}")
        sections.append("")

    sections.extend([
        "## 输出要求",
        "",
        "输出严格 JSON，格式如下：",
        "{",
        '  "paragraph_uid": "...",',
        '  "status": "success",',
        '  "need_revision": true/false,',
        '  "original_text": "...",',
        '  "revised_text": "..." or null,',
        '  "language_issues": [...],',
        '  "suggestions": [...],',
        '  "reasons": [...],',
        '  "style_score": {"academic_tone": 1-5, "conciseness": 1-5, "clarity": 1-5, "logical_coherence": 1-5},',
        '  "risk_level": "low"/"medium"/"high"/"critical"',
        "}",
        "",
        "**强制要求**：",
        "1. 只输出合法 JSON 对象，不要包裹在 ```json 代码块中。",
        "2. 不要输出任何解释性文字。你的整个回答必须仅包含一个 JSON 对象。",
    ])

    return "\n".join(sections)
