"""大模型调用模块。

职责：
1. 从 .env 读取 MaaS（ModelArts Studio）OpenAI 兼容接口的地址、密钥、模型名（全部参数化，不写死）。
2. 用 requests 直接发 HTTP 请求调用大模型，不依赖任何 SDK。
3. 已关闭 mock 模式：回答必须由真实大模型基于检索片段重新组织生成，未配置接口时直接报错。

注意：本模块只从环境变量读取配置，绝不把密钥写进代码或打印到日志。
"""

from __future__ import annotations

import os
from typing import List, Tuple

import requests
from dotenv import load_dotenv

from core.retriever import SearchHit

# 项目根目录（本文件在 core/ 下，向上一级即项目根目录）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 加载项目根目录下的 .env
load_dotenv(os.path.join(_PROJECT_ROOT, ".env"))


# 系统提示词：约束模型只依据上下文回答、避免编造，并塑造简明、有人味的回答风格
SYSTEM_PROMPT = (
    "你是“新生向导”校园信息问答助手，面向刚入学的大学生。"
    "只依据下面提供的“知识库上下文”回答问题；如果上下文里没有相关信息，"
    "就直接回答“知识库暂未收录”，并提示用户查看学校官方通知，"
    "绝不编造政策、时间、金额、链接等任何信息。"
    "回答风格要求："
    "1）先给结论，再补必要理由，别铺垫、别客套；"
    "2）能用一句话说清就别写三段，杜绝啰嗦和重复；"
    "3）语气像熟人聊天，自然、干脆、有温度，别像说明书；"
    "4）别堆砌分点、表格，除非确实有助于理解；"
    "始终使用简体中文。"
)


def _get_config() -> dict:
    """从环境变量读取配置并返回字典。每次调用都实时读取，方便运行中修改 .env。"""
    return {
        "url": os.getenv("MAAS_API_URL", "").strip(),
        "api_key": os.getenv("MAAS_API_KEY", "").strip(),
        "model": os.getenv("MAAS_MODEL", "").strip(),
        # 超时时间，读取失败时回退到 60 秒
        "timeout": int(os.getenv("MAAS_TIMEOUT", "60") or "60"),
    }


def is_configured() -> bool:
    """判断是否已完整配置调用大模型所需的参数。"""
    config = _get_config()
    return bool(config["url"] and config["api_key"] and config["model"])


def build_context(hits: List[SearchHit]) -> str:
    """把检索结果拼成给大模型看的上下文字符串。"""
    if not hits:
        return "（本次检索未找到相关通知）"

    blocks = []
    for index, hit in enumerate(hits, start=1):
        doc = hit.document
        blocks.append(
            f"[片段{index}]\n标题：{doc.title}\n来源：{doc.source}\n正文：{doc.content}"
        )
    return "\n\n".join(blocks)


def generate_answer(question: str, hits: List[SearchHit]) -> Tuple[str, str]:
    """生成回答。

    参数：
        question: 用户问题
        hits:     检索到的相关片段
    返回：
        (回答文本, 模式) —— 模式取值：
            "maas"  正常调用 MaaS 大模型
            "error" 未配置或调用失败
    """
    config = _get_config()

    # 已关闭 mock：未配置完整参数时直接报错，不再用拼接的假回答兜底
    if not is_configured():
        return (
            "尚未配置大模型接口（MAAS_API_URL / MAAS_API_KEY / MAAS_MODEL），"
            "无法生成回答，请在 .env 中完成配置后重试。",
            "error",
        )

    context = build_context(hits)
    user_prompt = (
        "以下是知识库检索到的上下文：\n\n"
        f"{context}\n\n"
        f"用户问题：{question}\n\n"
        "请严格依据以上上下文回答；若上下文没有相关信息，请明确回复“知识库暂未收录”。"
        "请用自己的话重新组织，不要整段照抄原文，并优先给出关键数字、时间、金额等信息。"
    )

    # 组装 OpenAI 兼容格式的请求体
    payload = {
        "model": config["model"],
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
    }
    headers = {
        "Authorization": f"Bearer {config['api_key']}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            config["url"], headers=headers, json=payload, timeout=config["timeout"]
        )
        response.raise_for_status()
        data = response.json()
        answer = data["choices"][0]["message"]["content"]
        return answer.strip(), "maas"
    except Exception as exc:  # 网络异常、鉴权失败、返回格式异常等统一兜底
        return (
            f"调用大模型失败：{exc}\n\n"
            "请检查 .env 中的接口配置或稍后重试。",
            "error",
        )
