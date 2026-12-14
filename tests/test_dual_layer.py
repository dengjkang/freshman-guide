"""双层问答验收用例（测试用例）。

预期口径：蓝桥杯、华为ICT大赛在校内知识库《学科竞赛体系清单》中均为
B*（B 类培育项目），不是 B 类。

运行方式：
    python tests/test_dual_layer.py                 # 离线用例（等级 / 意图）
    RUN_NETWORK=1 python tests/test_dual_layer.py   # 追加真实联网用例（需 .env 中 BOCHA_API_KEY）
"""

import os
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import retriever, web_search

# 校内等级预期：以知识库为准，蓝桥杯与华为ICT大赛均为 B*（培育项目）
LEVEL_EXPECT = {
    "蓝桥杯": "B*",
    "华为ICT大赛": "B*",
}

# 个人博客 / 自媒体 / 聚合站：不应作为主要依据
LOW_QUALITY_DOMAINS = (
    "cnblogs.com", "csdn.net", "jianshu.com", "zhihu.com",
    "sohu.com", "163.com", "sina.com.cn", "qq.com", "toutiao.com", "youkee.com",
)


def _corpus() -> str:
    docs = retriever.load_documents()
    return "\n".join(d.content for d in docs)


def test_competition_levels_are_bstar():
    """蓝桥杯、华为ICT大赛的校内等级应为 B*，且来自《学科竞赛体系清单》。"""
    corpus = _corpus()
    for name, expect in LEVEL_EXPECT.items():
        line = next((ln for ln in corpus.splitlines() if name in ln and "——" in ln), None)
        assert line, f"知识库未找到赛事：{name}"
        assert expect in line, f"{name} 预期 {expect}，实际行：{line.strip()}"


def test_intent_composite_and_pure_level():
    """复合问题需联网科普；纯等级问题只走校内。"""
    import app

    assert app._needs_web_intro("蓝桥杯是什么？在吉林大学是什么等级？") is True
    assert app._needs_web_intro("蓝桥杯在吉林大学是什么等级") is False


def test_official_source_priority():
    """联网来源优先官方/权威，个人博客不作为主要依据。"""
    res = web_search.search_competition("华为ICT大赛")
    assert res["ok"] and res["results"], f"联网失败或空结果：{res.get('error')}"
    hosts = [urlparse(r["url"]).netloc.lower() for r in res["results"]]
    assert any("huawei.com" in h for h in hosts), f"未命中官方域名：{hosts}"
    assert not any(b in hosts[0] for b in LOW_QUALITY_DOMAINS), f"首条为低质来源：{hosts[0]}"


def _run():
    test_competition_levels_are_bstar()
    print("PASS 校内等级：蓝桥杯=B*，华为ICT大赛=B*（B* 培育项目）")
    test_intent_composite_and_pure_level()
    print("PASS 意图：复合问题联网、纯等级不联网")
    if os.getenv("RUN_NETWORK"):
        test_official_source_priority()
        print("PASS 联网来源：官方优先、个人博客不作主要依据")
    else:
        print("SKIP 联网用例（设置 RUN_NETWORK=1 运行）")
    print("全部通过")


if __name__ == "__main__":
    _run()
