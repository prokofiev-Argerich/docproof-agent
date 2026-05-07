"""测试真实 LLM 连接是否正常。

使用方法:
    cd backend
    python test_llm_connection.py

该脚本直接调用 LLM Factory，发送一段简单的学术文本进行审校，
打印 LLM 返回结果，用于验证 API key、网络、模型是否配置正确。
"""

import sys

# 确保能找到 app 包
sys.path.insert(0, "")

from app.core.config import settings
from app.core.enums import ParagraphType
from app.schemas.review import LanguageReviewInput
from app.services.llm.factory import get_llm_client


def main():
    print("=" * 60)
    print("LLM 连接测试")
    print("=" * 60)
    print()

    # 打印配置，确认 .env 被正确加载
    print("[配置检查]")
    print(f"  LLM_MOCK_MODE     = {settings.LLM_MOCK_MODE}")
    print(f"  LLM_PROVIDER      = {settings.LLM_PROVIDER}")
    print(f"  LLM_API_KEY       = {'已设置 (' + settings.LLM_API_KEY[:10] + '...)' if settings.LLM_API_KEY else '未设置'}")
    print(f"  LLM_BASE_URL      = {settings.LLM_BASE_URL}")
    print(f"  LLM_MODEL         = {settings.LLM_MODEL}")
    print(f"  LLM_TIMEOUT       = {settings.LLM_TIMEOUT_SECONDS}")
    print()

    # 获取 client
    print("[Factory 检查]")
    try:
        client = get_llm_client()
        print(f"  Client 类型: {type(client).__name__}")
        if hasattr(client, 'client') and hasattr(client.client, 'base_url'):
            print(f"  API Base URL: {client.client.base_url}")
        print()
    except Exception as e:
        print(f"  Factory 失败: {e}")
        print()
        return

    # 构造测试输入
    test_text = "这个东西能够显著提升系统性能，完全解决了该问题。"
    input_data = LanguageReviewInput(
        paragraph_uid="P000001",
        paragraph_type=ParagraphType.BODY,
        current_text=test_text,
        previous_text=None,
        next_text=None,
        glossary=[],
        protected_terms=[],
        review_strength="standard",
    )

    print(f"[测试文本] {test_text}")
    print()

    # 调用 LLM
    print("[请求 LLM...]")
    result = client.review_language(input_data)
    print()

    # 打印结果
    print("-" * 60)
    print(f"status        : {result.status}")
    print(f"need_revision : {result.need_revision}")
    print(f"risk_level    : {result.risk_level}")
    print()

    if result.revised_text:
        print(f"revised_text  : {result.revised_text}")
        print()

    if result.language_issues:
        print(f"发现 {len(result.language_issues)} 个问题:")
        for i, issue in enumerate(result.language_issues, 1):
            print(f"  {i}. [{issue.issue_type}] {issue.original_phrase} -> {issue.suggested_phrase}")
            print(f"     reason: {issue.reason}")
            print(f"     severity: {issue.severity}")
    else:
        print("未发现语言问题。")

    if result.suggestions:
        print()
        print("suggestions:")
        for s in result.suggestions:
            print(f"  - {s}")

    if result.error_message:
        print()
        print(f"ERROR: {result.error_message}")

    print("-" * 60)

    # 判断结果
    if result.status == "error":
        print("测试失败：LLM 返回错误。")
        print()
        print("常见原因:")
        print("  401: API key 错误、过期或被禁用")
        print("  400: 模型名称错误 (Moonshot 用 moonshot-v1-8k/32k/128k)")
        print("  404: base_url 错误或模型不存在")
        print("  超时: 网络不通或代理问题")
    else:
        print("测试成功：LLM 连接正常。")

    print("=" * 60)


if __name__ == "__main__":
    main()
