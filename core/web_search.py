"""联网搜索模块（博查 Web Search API）。

用途：为“赛事科普”补充赛事介绍、参赛对象、比赛形式、背景知识等信息。

约定/约束：
- 使用博查 Web Search 接口 https://api.bocha.cn/v1/web-search；
- 密钥从环境变量 BOCHA_API_KEY 读取，绝不写死或打印；
- 未配置密钥时返回不可用结构，由上层降级（只展示校内知识库答案）；
- 单次请求超时 8 秒；赛事科普最多发起 2 次查询；
- 来源按“官网 > 教育/政府站 > 其他 > 个人博客/自媒体”分级，官方优先，
  个人博客不作为主要依据；
- 网络/鉴权异常一律返回失败结构，不向上抛异常，避免中断页面。

接口说明（依据官方文档 https://docs.bocha.cn/api/web-search）：
    POST https://api.bocha.cn/v1/web-search
    Header: Authorization: Bearer <BOCHA_API_KEY>
    Body:   {"query": "...", "summary": true, "freshness": "noLimit", "count": 5}
    返回:   webPages.value[]，每项含 name（标题）、url（链接）、snippet、summary（详细摘要）。
"""

from __future__ import annotations

import os
from typing import Dict, List
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

# 项目根目录（本文件在 core/ 下，向上一级即项目根目录）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_PROJECT_ROOT, ".env"))

_BOCHA_ENDPOINT = "https://api.bocha.cn/v1/web-search"

# 赛事官方域名：命中则视为最权威来源，排在最前
_OFFICIAL_DOMAINS = (
    "lanqiao.cn", "lanqiao.org",        # 蓝桥杯全国软件和信息技术专业人才大赛官网
    "huawei.com", "huaweicloud.com",    # 华为 / 华为ICT大赛官方页面
)
# 已知赛事的官网域名提示：拼进搜索词，提高命中官网的概率
_OFFICIAL_QUERY_HINTS = (
    ("蓝桥杯", "lanqiao.cn"),
    ("华为ICT", "huawei.com"),
)
# 个人博客 / 自媒体 / 聚合站：不作为主要依据
_LOW_QUALITY_DOMAINS = (
    "cnblogs.com", "csdn.net", "jianshu.com", "zhihu.com",
    "sohu.com", "163.com", "sina.com.cn", "qq.com", "baijiahao.baidu.com",
    "youkee.com", "douban.com", "mp.weixin.qq.com", "toutiao.com",
)


def _get_api_key() -> str:
    """实时读取博查密钥（便于运行中修改 .env）。"""
    return os.getenv("BOCHA_API_KEY", "").strip()


def is_configured() -> bool:
    """是否已配置博查联网搜索密钥。"""
    return bool(_get_api_key())


def _official_query_hint(name: str) -> str:
    """命中已知赛事时返回其官网域名提示，用作搜索词的一部分。"""
    low = (name or "").lower()
    for key, hint in _OFFICIAL_QUERY_HINTS:
        if key.lower() in low:
            return hint
    return ""


def _source_rank(item: Dict[str, str]) -> int:
    """来源分级：0=赛事官网，1=教育/政府站，2=其他，3=个人博客/自媒体。"""
    host = urlparse((item.get("url") or "").lower()).netloc
    if any(d in host for d in _OFFICIAL_DOMAINS):
        return 0
    if host.endswith(".edu.cn") or host.endswith(".gov.cn") or ".edu.cn" in host or ".gov.cn" in host:
        return 1
    if any(d in host for d in _LOW_QUALITY_DOMAINS):
        return 3
    return 2


def _rank_official_first(results: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """官方/权威来源优先排序；存在官网或教育/政府来源时，剔除个人博客/自媒体。

    排序稳定（同一级别保持原检索顺序），确保官方来源作为主要依据。
    """
    ranked = [(_source_rank(it), idx, it) for idx, it in enumerate(results)]
    if any(rank <= 1 for rank, _, _ in ranked):
        ranked = [(rank, i, it) for rank, i, it in ranked if rank < 3]
    ranked.sort(key=lambda x: (x[0], x[1]))
    return [it for _, _, it in ranked]


def _extract_web_pages(data: dict) -> List[dict]:
    """从博查返回中取出 webPages.value 列表，兼容是否被 data 字段包裹。"""
    body = data
    if isinstance(data.get("data"), dict):
        body = data["data"]
    pages = (body or {}).get("webPages") or {}
    values = pages.get("value") or []
    return values if isinstance(values, list) else []


def _normalize(data: dict) -> List[Dict[str, str]]:
    """把博查返回整理成 [{title, url, content}]，丢弃无链接的条目。"""
    results: List[Dict[str, str]] = []
    for item in _extract_web_pages(data):
        url = (item.get("url") or "").strip()
        if not url:
            continue
        # summary 为博查按 summary=true 生成的详细摘要，优先使用；没有再用 snippet
        content = (item.get("summary") or item.get("snippet") or "").strip()
        results.append(
            {
                "title": (item.get("name") or item.get("title") or url).strip(),
                "url": url,
                "content": content,
            }
        )
    return results


def search(query: str, max_results: int = 5, timeout: int = 8) -> Dict:
    """执行一次博查 Web Search。

    返回 {ok, results, error}；任何异常都不抛出，交由上层展示降级提示。
    """
    key = _get_api_key()
    if not key:
        return {"ok": False, "results": [], "error": "未配置 BOCHA_API_KEY"}

    payload = {
        "query": query,
        "summary": True,
        "freshness": "noLimit",
        "count": max_results,
    }
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    try:
        resp = requests.post(
            _BOCHA_ENDPOINT, json=payload, headers=headers, timeout=timeout
        )
        resp.raise_for_status()
        data = resp.json()
        # 博查业务错误（如 Key 无效）常在 body 的 code 字段返回非 200
        code = data.get("code")
        if code is not None and str(code) not in ("200", "0"):
            return {
                "ok": False,
                "results": [],
                "error": data.get("message") or f"接口返回 code={code}",
            }
        return {"ok": True, "results": _normalize(data), "error": ""}
    except Exception as exc:  # 网络超时、鉴权失败、返回非 JSON 等统一兜底
        return {"ok": False, "results": [], "error": str(exc)}


def search_competition(name: str) -> Dict:
    """赛事科普搜索：最多 2 次查询、每次超时 8 秒，官网优先、个人博客不作主要依据。"""
    name = (name or "").strip()
    if not name:
        return {"ok": False, "results": [], "error": "缺少赛事名称"}

    # 第一个查询点出“官网”并附带已知官网域名提示，尽量命中官方网站/官方页面
    hint = _official_query_hint(name)
    first_query = f"{name} 官网 {hint}".strip() if hint else f"{name} 官网"
    queries = [
        first_query,
        f"{name} 官方 比赛介绍 参赛对象 比赛形式",
    ]
    merged: List[Dict[str, str]] = []
    seen = set()
    last_error = ""
    for q in queries[:2]:  # 最多搜索 2 次
        result = search(q, max_results=5, timeout=8)
        if result["ok"]:
            for item in result["results"]:
                if item["url"] not in seen:
                    seen.add(item["url"])
                    merged.append(item)
        else:
            last_error = result["error"]

    if merged:
        return {"ok": True, "results": _rank_official_first(merged)[:6], "error": ""}
    return {"ok": False, "results": [], "error": last_error or "无搜索结果"}
