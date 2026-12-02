"""知识库检索模块。

职责：
1. 从 knowledge/ 目录读取并解析通知文档（固定格式：标题 / 来源 / 空行 / 正文）。
2. 对用户问题与文档正文做“字符级 2-gram”重合度打分，返回最相关的若干片段。

为什么不用 split()？
    中文词与词之间没有空格，按空格分词会把整句中文当成一个“词”，失去意义。
    因此这里改用“字符级 2-gram（相邻两字组成一个片段）”，通过统计片段重合度衡量相似度，
    无需任何分词库，轻量且对中文有效。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List


# 知识库目录：位于项目根目录下的 knowledge/，这里基于本文件位置定位，避免依赖启动路径
_KNOWLEDGE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "knowledge")


@dataclass
class Document:
    """一篇知识库文档。"""

    title: str      # 标题
    source: str     # 来源链接
    content: str    # 正文
    path: str       # 文件路径（便于排查问题）


@dataclass
class SearchHit:
    """一条检索结果：文档 + 相关度分数。"""

    document: Document
    score: float


def _parse_document(file_path: str) -> Document:
    """按约定格式解析单个知识库文件。

    约定格式（严格）：
        第 1 行：标题: xxx
        第 2 行：来源: https://...
        第 3 行：空行
        第 4 行起：正文
    """
    with open(file_path, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()

    # 用切片容错：即使文件行数不足也不会报 IndexError
    title_line = lines[0] if len(lines) > 0 else ""
    source_line = lines[1] if len(lines) > 1 else ""
    # 第 3 行（索引 2）应为空行，正文从索引 3 开始
    body = "\n".join(lines[3:]).strip()

    # 去掉字段前缀，例如 "标题: xxx" -> "xxx"
    title = title_line.split(":", 1)[1].strip() if ":" in title_line else title_line.strip()
    source = source_line.split(":", 1)[1].strip() if ":" in source_line else source_line.strip()

    return Document(title=title, source=source, content=body, path=file_path)


def load_documents(knowledge_dir: str | None = None) -> List[Document]:
    """加载知识库目录下的所有 .txt 文档。

    参数：
        knowledge_dir: 可选，自定义知识库目录；默认使用项目内 knowledge/。
    返回：
        Document 列表。
    """
    target_dir = knowledge_dir or _KNOWLEDGE_DIR
    if not os.path.isdir(target_dir):
        return []

    documents: List[Document] = []
    for filename in sorted(os.listdir(target_dir)):
        if filename.lower().endswith(".txt"):
            full_path = os.path.join(target_dir, filename)
            try:
                documents.append(_parse_document(full_path))
            except Exception:
                # 单个文件解析失败不影响整体加载
                continue
    return documents


def _to_bigrams(text: str) -> set[str]:
    """把文本转为“字符级 2-gram”集合。

    处理步骤：
        1. 去掉所有空白字符（空格、换行、制表符）；
        2. 相邻两个字符组成一个片段，加入集合（用集合去重）。
    例如 "数学建模" -> {"数学", "学建", "建模"}。
    """
    cleaned = "".join(text.split())  # split() 无参时按任意空白切分，再拼接即“删除空白”
    if len(cleaned) < 2:
        # 太短的文本返回自身作为唯一片段，避免空集
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


def _similarity(query: str, text: str) -> float:
    """计算查询与文本的相关度（Dice 系数）。

    Dice 系数 = 2 * |交集| / (|A| + |B|)，取值范围 0~1，越大越相关。
    使用字符级 2-gram，对中文无需分词即可工作。
    """
    q_bigrams = _to_bigrams(query)
    t_bigrams = _to_bigrams(text)
    if not q_bigrams or not t_bigrams:
        return 0.0
    overlap = len(q_bigrams & t_bigrams)
    return 2.0 * overlap / (len(q_bigrams) + len(t_bigrams))


def search(query: str, documents: List[Document], top_k: int = 3, min_score: float = 0.0) -> List[SearchHit]:
    """检索与查询最相关的文档。

    参数：
        query:      用户问题
        documents:  已加载的文档列表
        top_k:      最多返回条数
        min_score:  相关度阈值，分数低于该值的文档不返回（默认 0，即只过滤掉完全无关的）
    返回：
        按相关度从高到低排序的 SearchHit 列表。
    """
    query = (query or "").strip()
    if not query:
        return []

    hits: List[SearchHit] = []
    for doc in documents:
        # 轻微加权：标题命中同样计入，这里把标题与正文拼在一起打分，标题写前面对 2-gram 无影响，
        # 但为提高标题相关性，额外与标题单独计算一次并取较大值。
        content_score = _similarity(query, doc.content)
        title_score = _similarity(query, doc.title)
        score = max(content_score, title_score)
        if score > min_score:
            hits.append(SearchHit(document=doc, score=score))

    # 按分数从高到低排序，取前 top_k 条
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:top_k]
