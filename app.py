"""新生向导 —— 校园信息问答 Web 应用（Streamlit 界面）。

核心链路：
    输入问题 -> 从 knowledge/ 检索最相关通知 -> 作为上下文调用大模型 -> 展示回答与引用来源。

运行：
    streamlit run app.py --server.address 0.0.0.0 --server.port 8501
"""

import html
import re

import streamlit as st

from core import llm, retriever, web_search


# 页面基础配置（深色、居中、低调图标）
st.set_page_config(
    page_title="新生向导 · 校园信息问答",
    page_icon="🏛",
    layout="wide",
)


# 全局样式：深灰黑底、近白/中灰文字、单一低饱和灰蓝强调色；大量留白，克制无动效
_CSS = """
<style>
:root, .stApp { color-scheme: dark; }

/* 字体栈与基础文字 */
html, body, .stApp, .stApp p, .stApp li, .stApp span, .stApp label,
[data-testid="stMarkdownContainer"], [data-testid="stChatMessage"] {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC",
                 "Hiragino Sans GB", "Microsoft YaHei", "Helvetica Neue", Arial,
                 "Noto Sans CJK SC", sans-serif;
}

/* 背景统一为深灰黑 */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main {
    background-color: #0e1117 !important;
}

/* 主内容最大宽度并水平居中，四周充足留白 */
.block-container {
    max-width: 860px !important;
    padding: 3.4rem 1.5rem 4.5rem 1.5rem !important;
    margin: 0 auto !important;
}

/* 隐藏 Streamlit 默认装饰：右上角 Share/星标/编辑/GitHub/三点菜单、底部 Manage app/footer/header */
#MainMenu,
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
[data-testid="stHeader"],
[data-testid="stAppDeployButton"],
.stAppDeployButton,
footer {
    display: none !important;
    visibility: hidden !important;
}

/* 标题层级 */
h1, h2, h3, h4, h5, h6 { color: #ededed !important; font-weight: 600 !important; }

/* 头部文字 */
.app-title {
    font-size: 1.6rem; font-weight: 600; letter-spacing: .2px;
    color: #ededed; margin: 0 0 .5rem 0; line-height: 1.3;
}
.app-sub {
    font-size: .9rem; color: #9a9a9a; line-height: 1.6;
    margin: 0 0 2.4rem 0; font-weight: 400;
}

/* 提问卡片（表单容器） */
[data-testid="stForm"] {
    background: #1a1a1a !important;
    border: 1px solid #2b2b2b !important;
    border-radius: 6px !important;
    padding: 1.15rem 1.2rem 1.25rem 1.2rem !important;
    box-shadow: none !important;
}

/* 输入标签：次要灰色小字 */
[data-testid="stWidgetLabel"] p,
[data-testid="stTextArea"] label p {
    color: #9a9a9a !important; font-size: .82rem !important; font-weight: 400 !important;
}

/* 多行输入框：贴近卡片底色、细边框、舒适内边距 */
[data-testid="stTextArea"] textarea {
    background: #141414 !important;
    color: #e8e8e8 !important;
    border: 1px solid #2b2b2b !important;
    border-radius: 6px !important;
    font-size: .95rem !important;
    line-height: 1.6 !important;
    padding: .75rem .85rem !important;
}
[data-testid="stTextArea"] textarea::placeholder { color: #6c6c6c !important; }
[data-testid="stTextArea"] textarea:focus {
    border-color: #4a6fa5 !important; box-shadow: none !important;
}

/* 按钮：单一低饱和灰蓝，无渐变、无夸张阴影 */
.stFormSubmitButton button, .stButton button {
    background: #5b7a99 !important;
    color: #f3f6f9 !important;
    border: 1px solid #5b7a99 !important;
    border-radius: 6px !important;
    font-size: .92rem !important;
    font-weight: 500 !important;
    letter-spacing: .3px !important;
    padding: .5rem 1.2rem !important;
    box-shadow: none !important;
    transition: background .15s ease, border-color .15s ease !important;
}
.stFormSubmitButton button:hover, .stButton button:hover {
    background: #4a6fa5 !important; border-color: #4a6fa5 !important;
}
.stFormSubmitButton button:focus, .stButton button:focus {
    box-shadow: none !important; outline: none !important;
}

/* 轻量聊天气泡 */
[data-testid="stChatMessage"] {
    background: #1a1a1a !important;
    border: 1px solid #2b2b2b !important;
    border-radius: 6px !important;
    padding: .7rem .9rem !important;
    margin-bottom: .9rem !important;
}
[data-testid="stChatMessage"] .stMarkdown p {
    font-size: .95rem !important; line-height: 1.7 !important; color: #e2e2e2 !important;
    margin: .2rem 0 !important;
}
[data-testid="stChatMessage"] .stMarkdown ul,
[data-testid="stChatMessage"] .stMarkdown ol { margin: .3rem 0 .3rem 1.1rem !important; }
[data-testid="stChatMessage"] .stMarkdown li {
    font-size: .95rem !important; line-height: 1.7 !important; color: #e2e2e2 !important;
}

/* 回答卡片 */
.answer-card {
    background: #141414; border: 1px solid #2b2b2b; border-radius: 6px;
    padding: 1rem 1.15rem;
}
.answer-card p { font-size: .95rem; line-height: 1.7; color: #e5e5e5; margin: 0 0 .55rem 0; }

/* 引用来源：小字号、灰色、链接可点击 */
.sources { margin-top: 1.1rem; }
.src-label {
    display: block; font-size: .8rem; color: #8a8a8a;
    letter-spacing: .4px; margin-bottom: .45rem;
}
.source-line { font-size: .8rem; color: #9a9a9a; line-height: 1.65; margin: .18rem 0; }
.source-line a { color: #7f9db8; text-decoration: none; }
.source-line a:hover { color: #9dbcd6; text-decoration: underline; }

/* 提示/告警：与整体深色统一 */
[data-testid="stAlert"] {
    background: #1a1a1a !important; border: 1px solid #2b2b2b !important;
    border-radius: 6px !important; color: #dcdcdc !important;
}

/* 分区小标题：校内依据 / 联网科普 */
.section-label {
    font-size: .8rem; color: #7f9db8; letter-spacing: .6px; font-weight: 600;
    margin: 1.15rem 0 .55rem 0; padding-bottom: .35rem;
    border-bottom: 1px solid #1e1e1e;
}

/* 首次进入引导语 */
.guide {
    color: #8a8a8a; font-size: .92rem; line-height: 1.7;
    padding-top: 1.5rem; margin-top: 1.8rem; border-top: 1px solid #1e1e1e;
}
</style>
"""

st.markdown(_CSS, unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def load_documents_cached():
    """加载知识库文档并缓存，避免每次交互都重复读取磁盘。"""
    return retriever.load_documents()


def _extract_url(text: str) -> str | None:
    """从来源字段中提取合法 URL 前缀；没有则返回 None，避免生成无效链接。"""
    match = re.match(r"^(https?://[^\s（）()【】]+)", text or "")
    return match.group(1) if match else None


def _render_sources(hits) -> None:
    """渲染参考来源：小字号灰色文字，标题保留可点击链接。"""
    if not hits:
        st.markdown(
            '<div class="source-line">知识库暂未收录与该问题相关的通知。</div>',
            unsafe_allow_html=True,
        )
        return

    parts = ['<div class="sources"><span class="src-label">参考来源</span>']
    for hit in hits:
        doc = hit.document
        url = _extract_url(doc.source)
        if url:
            label = f'<a href="{url}" target="_blank" rel="noopener">{doc.title}</a>'
        else:
            label = f"<span>{doc.title}</span>"
        parts.append(f'<div class="source-line">{label}　·　相关度 {hit.score:.2f}</div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


# “列出/显示/查看知识库（有哪些通知/文档/资料）”这类明确查询的关键词
_LIST_STRONG = [
    "列出知识库", "显示知识库", "查看知识库", "知识库列表", "知识库清单",
    "知识库有哪些", "有哪些知识库", "全部知识库", "所有知识库", "知识库全部",
]
_LIST_WEAK = [
    "有哪些通知", "有哪些文档", "有哪些资料", "有哪些文件",
    "文档列表", "通知列表", "资料列表", "文件列表", "有几份文档", "有几份资料",
]


def _is_list_knowledge_intent(text: str) -> bool:
    """轻量判断是否为“列出知识库”类明确查询，命中则不检索、不调模型。"""
    q = (text or "").strip().lower().replace(" ", "")
    if not q:
        return False
    if ("list" in q and "知识库" in q) or any(k in q for k in _LIST_STRONG):
        return True
    # 较短的问题里出现“有哪些通知/文档/资料”等才判定，避免误伤正常提问
    return len(q) <= 12 and any(k in q for k in _LIST_WEAK)


def _render_knowledge_list(documents) -> None:
    """直接列出知识库全部文档：序号 + 标题 + 来源链接（不检索、不调用模型）。"""
    st.markdown(f"当前知识库共收录 {len(documents)} 份文档：")
    parts = ['<div class="sources">']
    for i, doc in enumerate(documents, 1):
        url = _extract_url(doc.source)
        if url:
            src = f'<a href="{url}" target="_blank" rel="noopener">原文链接</a>'
        elif doc.source:
            src = f'<span>{doc.source}</span>'
        else:
            src = '<span>—</span>'
        parts.append(f'<div class="source-line">{i}. {doc.title}　·　{src}</div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


# 赛事科普意图关键词（含这些词才考虑联网补充）
_WEB_STRONG = [
    "介绍", "简介", "含金量", "考什么", "怎么准备", "如何准备", "参赛对象",
    "比赛形式", "背景", "科普", "有什么用", "价值", "怎么样", "怎么参加",
    "赛制", "规则", "官网", "是什么比赛", "是啥", "干什么",
]
# 校内政策类关键词：出现时说明更偏“等级/认定”而非“科普”，避免误触发联网
_POLICY_WORDS = [
    "等级", "级别", "认定", "加分", "资助", "支持", "政策", "评奖",
    "分为", "几类", "a类", "b类", "c类", "培育", "保研",
]


def _needs_web_intro(text: str) -> bool:
    """是否需要联网做赛事科普。

    规则：
    - 出现明确的赛事科普词（介绍/参赛对象/比赛形式/含金量…）直接联网；
    - “是什么”后不接“等级/级别”的独立科普提问（如“蓝桥杯是什么？”）也联网，
      这样“蓝桥杯是什么？在吉林大学是什么等级？”这类复合问题能同时出校内等级与联网科普；
    - “是什么等级/级别”“什么是×政策”这类纯认定/政策问题不联网，只在校内依据中回答。
    """
    q = (text or "").strip().lower()
    if not q:
        return False
    if any(w.lower() in q for w in _WEB_STRONG):
        return True
    if re.search(r"是什么\s*(?!等级|级别)", q):
        return True
    if "什么是" in q or "是啥" in q:
        return not any(w.lower() in q for w in _POLICY_WORDS)
    return False


def _extract_competition_name(text: str) -> str:
    """从提问里粗提赛事名称，用作联网搜索词（如“蓝桥杯是什么”→“蓝桥杯”）。"""
    cleaned = re.sub(
        r"在吉林大学|吉林大学|是什么比赛|是什么|什么是|是啥|有哪些|怎么样|含金量|"
        r"考什么|怎么准备|如何准备|参赛对象|比赛形式|介绍|简介|科普一下|科普|"
        r"吗|呢|的?等级|级别|认定|加分|，|,|。|？|\?",
        "",
        text or "",
    )
    cleaned = cleaned.strip()
    return cleaned or (text or "").strip()


def _render_web_sources(results) -> None:
    """渲染联网来源：网页标题 + 链接（标题、链接均做转义）。"""
    if not results:
        return
    parts = ['<div class="sources"><span class="src-label">联网来源</span>']
    for item in results:
        url = (item.get("url") or "").strip()
        title = (item.get("title") or url or "").strip()
        safe_title = html.escape(title, quote=True)
        if url:
            safe_url = html.escape(url, quote=True)
            parts.append(
                f'<div class="source-line"><a href="{safe_url}" target="_blank" '
                f'rel="noopener">{safe_title}</a></div>'
            )
        else:
            parts.append(f'<div class="source-line">{safe_title}</div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def main() -> None:
    # 头部：纯文字标题 + 简短副标题，无 banner 大图
    st.markdown('<div class="app-title">新生向导 · 校园信息问答</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="app-sub">面向本校新生，从校园通知知识库中检索并给出回答与引用来源。</div>',
        unsafe_allow_html=True,
    )

    documents = load_documents_cached()
    if not documents:
        st.error("知识库为空：请检查 knowledge/ 目录下是否存在 .txt 通知文件。")
        return

    # 侧边栏：联网科普开关（默认开启；未配置 Key 时提示不可用）
    with st.sidebar:
        st.markdown("#### 设置")
        web_intro_enabled = st.toggle("联网科普", value=True)
        if not web_search.is_configured():
            st.caption("联网科普暂不可用：未配置 BOCHA_API_KEY")

    with st.form("ask_form"):
        question = st.text_area(
            "请输入你的问题",
            placeholder="例如：怎么报数学建模竞赛？保研政策是什么？",
            height=100,
        )
        submitted = st.form_submit_button("提问")

    if submitted:
        if not question.strip():
            st.warning("请先输入问题再提交。")
            return

        # 用户提问气泡
        with st.chat_message("user", avatar="🧑‍🎓"):
            st.markdown(question)

        # 助手回答气泡
        with st.chat_message("assistant", avatar="🤖"):
            # 轻量意图：明确的“列出/显示/查看知识库”类查询，直接列出全部文档（不检索、不调用模型）
            if _is_list_knowledge_intent(question):
                _render_knowledge_list(documents)
            else:
                # 1) 先检索知识库（top_k=3），校内依据优先、只以知识库为准
                hits = retriever.search(question, documents, top_k=3)

                st.markdown('<div class="section-label">校内依据</div>', unsafe_allow_html=True)
                with st.spinner("正在检索并生成校内依据……"):
                    answer, mode = llm.generate_answer(question, hits)

                st.markdown(answer)

                if mode == "error":
                    st.warning("大模型调用失败，已展示检索到的片段作为参考。")

                _render_sources(hits)

                # 2) 赛事科普需求：再联网补充，与校内依据分区展示、来源分开
                if _needs_web_intro(question) and web_intro_enabled:
                    st.markdown('<div class="section-label">联网科普</div>', unsafe_allow_html=True)
                    if not web_search.is_configured():
                        st.info("联网科普暂不可用：未配置 BOCHA_API_KEY。")
                    else:
                        with st.spinner("正在联网查询赛事资料……"):
                            comp_name = _extract_competition_name(question)
                            result = web_search.search_competition(comp_name)
                        if result.get("ok") and result.get("results"):
                            intro, intro_mode = llm.generate_web_intro(question, result["results"])
                            if intro_mode == "maas" and intro.strip():
                                st.markdown(intro)
                            else:
                                st.caption("联网资料已获取，但生成科普摘要失败。")
                            _render_web_sources(result["results"])
                        else:
                            st.info("联网科普暂不可用（搜索失败或无结果），已展示校内依据。")
    else:
        # 首次进入引导语
        st.markdown(
            '<div class="guide">你好，我是新生向导。可以把你在报到、资助、评奖、学科竞赛等方面的疑问告诉我。</div>',
            unsafe_allow_html=True,
        )


if __name__ == "__main__":
    main()
