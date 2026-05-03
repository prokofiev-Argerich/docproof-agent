import re

from app.core.enums import ParagraphType
from app.schemas.document import ParsedParagraph
from app.schemas.logic import DocumentOutline, HeadingNode

_HEADING_LEVEL_RE = re.compile(r"(?:heading|标题)\s*(\d+)", re.IGNORECASE)


def _extract_heading_level(style_name: str | None) -> int:
    if not style_name:
        return 1
    m = _HEADING_LEVEL_RE.search(style_name)
    return int(m.group(1)) if m else 1


def _compute_max_depth(nodes: list[HeadingNode], current_depth: int = 1) -> int:
    if not nodes:
        return 0
    best = current_depth
    for node in nodes:
        child_depth = _compute_max_depth(node.children, current_depth + 1)
        if child_depth > best:
            best = child_depth
    return best


def build_outline(paragraphs: list[ParsedParagraph]) -> DocumentOutline:
    roots: list[HeadingNode] = []
    stack: list[HeadingNode] = []
    heading_count = 0

    current_chapter_title: str | None = None
    current_section_title: str | None = None

    for para in paragraphs:
        if para.paragraph_type == ParagraphType.HEADING:
            level = _extract_heading_level(para.style_name)
            node = HeadingNode(
                paragraph_uid=para.uid,
                paragraph_index=para.index,
                text=para.text,
                level=level,
                style_name=para.style_name,
            )
            heading_count += 1

            while stack and stack[-1].level >= level:
                stack.pop()

            if stack:
                stack[-1].children.append(node)
            else:
                roots.append(node)

            stack.append(node)

            if level == 1:
                current_chapter_title = para.text
                current_section_title = None
            else:
                current_section_title = para.text

            para.chapter_title = current_chapter_title
            para.section_title = current_section_title
            continue

        if para.paragraph_type == ParagraphType.EMPTY:
            continue

        para.chapter_title = current_chapter_title
        para.section_title = current_section_title

        if (
            para.paragraph_type == ParagraphType.BODY
            and para.should_process
            and stack
        ):
            stack[-1].body_paragraph_uids.append(para.uid)

    max_depth = _compute_max_depth(roots)

    return DocumentOutline(
        roots=roots,
        heading_count=heading_count,
        max_depth=max_depth,
    )
