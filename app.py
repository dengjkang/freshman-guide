"""新生向导 —— 校园信息问答 Web 应用（Streamlit 界面）。

核心链路：
    输入问题 -> 从 knowledge/ 检索最相关通知 -> 作为上下文调用大模型 -> 展示回答与引用来源。

运行：
    streamlit run app.py --server.address 0.0.0.0 --server.port 8501
"""

import streamlit as st

from core import llm, retriever


# 页面基础配置
st.set_page_config(page_title="新生向导", page_icon="🎓", layout="centered")


@st.cache_data(show_spinner=False)
def load_documents_cached():
    """加载知识库文档并缓存，避免每次交互都重复读取磁盘。"""
    return retriever.load_documents()


def main() -> None:
    st.title("🎓 新生向导 · 校园信息问答")
    st.caption("输入你的问题，系统会从校园通知知识库中检索最相关的通知，并给出回答与引用来源。")

    documents = load_documents_cached()
    if not documents:
        st.error("知识库为空：请检查 knowledge/ 目录下是否存在 .txt 通知文件。")
        return

    # 使用表单，回车或点击按钮时提交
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

        # 1) 检索最相关的通知片段
        hits = retriever.search(question, documents, top_k=3)

        # 2) 调用大模型生成回答（未配置密钥时自动进入 mock 模式）
        with st.spinner("正在检索并生成回答……"):
            answer, mode = llm.generate_answer(question, hits)

        # 3) 展示回答
        st.subheader("回答")
        st.text(answer)

        if mode == "mock":
            st.info("当前为 mock 模式：未配置大模型 API，以上回答由检索片段拼接生成。")
        elif mode == "error":
            st.warning("大模型调用失败，已展示检索到的片段作为参考。")

        # 4) 展示引用的通知标题与来源链接
        st.subheader("参考通知")
        if hits:
            for hit in hits:
                doc = hit.document
                st.markdown(f"**[{doc.title}]({doc.source})**")
                st.caption(f"来源：{doc.source} · 相关度：{hit.score:.2f}")
        else:
            st.info("知识库暂未收录与该问题相关的通知。")


if __name__ == "__main__":
    main()
