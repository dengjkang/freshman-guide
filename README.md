# 新生向导 · 校园信息问答 Web 应用

面向大学新生的校园信息问答应用。输入问题后，系统会从本地通知知识库中检索最相关的文档，
把检索片段作为上下文交给大模型生成回答，并在回答下方列出引用的通知标题和来源链接。

技术栈：**Python + Streamlit**，模块化分层，依赖轻量。

## 目录结构

```
新生向导/
├── app.py                  # Streamlit 界面入口
├── core/
│   ├── __init__.py         # 包标识
│   ├── retriever.py        # 知识库加载 + 字符级 2-gram 相关度检索
│   ├── llm.py              # 调用 MaaS 大模型（校内问答 + 联网科普摘要）
│   └── web_search.py       # 联网搜索（博查 Web Search，赛事科普用）
├── knowledge/              # 知识库目录（校内通知与竞赛清单）
│   ├── 01-外语能力提升资助.txt
│   ├── 02-国家助学金评审.txt
│   ├── 03-心资赋能培养计划.txt
│   ├── 04-经济关注对象认定.txt
│   ├── 05-学科竞赛管理办法.txt
│   └── 06-学科竞赛体系清单.txt
├── .env.example            # 环境变量模板
├── .gitignore              # 忽略 .env 与 __pycache__
├── requirements.txt        # 依赖清单
└── README.md               # 本文件
```

## 一、安装

建议使用 Python 3.9+。在项目根目录（本文件所在目录）执行：

```bash
python3 -m pip install -r requirements.txt
```

> 提示：若下载较慢，可加国内镜像，例如：
> `python3 -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple`

## 二、配置

复制环境变量模板为 `.env`：

```bash
cp .env.example .env
```

然后编辑 `.env`，填写 MaaS（ModelArts Studio）OpenAI 兼容接口的三项配置：

| 变量 | 说明 |
| --- | --- |
| `MAAS_API_URL` | 完整的 chat/completions 接口地址，如 `https://<你的服务地址>/v1/chat/completions` |
| `MAAS_API_KEY` | 访问密钥（Bearer Token） |
| `MAAS_MODEL` | 模型名称，如 `deepseek-v3` |
| `MAAS_TIMEOUT` | 请求超时时间（秒），可选，默认 60 |

> **已关闭 mock 模式**：MaaS 三项配置未填写完整时，程序会提示未配置、无法生成回答，不再用假回答兜底。

### 联网科普（可选）

应用支持“校内知识库 + 联网赛事科普”双层问答：
- **校内依据**：竞赛等级、认定、加分、支持政策等，只以本地知识库为准，优先展示并引用校内通知；
- **联网科普**：赛事介绍、参赛对象、比赛形式、背景等，由联网搜索补充，来源单独列出。

若要启用联网科普，在上面的 `.env` 中额外配置：

| 变量 | 说明 |
| --- | --- |
| `BOCHA_API_KEY` | 博查 Web Search API 密钥（到 https://open.bochaai.com 登录控制台创建获取） |

> 联网接口：`POST https://api.bocha.cn/v1/web-search`，请求体含 `query` / `summary=true` / `freshness=noLimit` / `count=5`，鉴权方式为 `Authorization: Bearer <BOCHA_API_KEY>`。

未配置该 Key 时：侧边栏会提示“联网科普暂不可用”，仅展示校内知识库答案；配置后侧边栏“联网科普”开关默认开启，可按需关闭。联网失败时自动降级，不影响校内依据展示。

`.env` 已写入 `.gitignore`，不会被提交到 Git。

## 三、运行

```bash
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

启动后浏览器访问 `http://localhost:8501`。

### 在云环境（CloudIDE）中预览

本应用监听 `0.0.0.0:8501`，云开发环境会通过端口转发对外暴露。把下面的地址替换为你的实际端口与容器 ID 即可访问：

```
https://<端口>-<容器ID>.workspace.developer.huaweicloud.com/
```

例如端口为 `8501` 时，形如：

```
https://8501-<容器ID>.workspace.developer.huaweicloud.com/
```

> `localhost` / `127.0.0.1` 只能在环境内部访问，外部浏览器无法打开，需使用上面的转发地址。

## 四、知识库文件格式

`knowledge/` 下的通知文件统一为 `.txt`，格式严格如下：

```
第 1 行：标题: xxx
第 2 行：来源: https://...
第 3 行：空行
第 4 行起：正文
```

要新增通知，按此格式保存到 `knowledge/` 目录即可，程序启动后会自动加载。

## 五、检索原理（为什么不用空格分词）

中文词与词之间没有空格，直接 `split()` 按空格分词没有意义。
本项目采用**字符级 2-gram**：把相邻两个字符组成一个片段（如“数学建模”→“数学/学建/建模”），
用 [Dice 系数](https://zh.wikipedia.org/wiki/Dice系数) 衡量问题与文档的 2-gram 重合度作为相关度，
无需任何分词库，轻量且对中文有效。

## 六、系统提示词约束

调用大模型时使用固定系统提示词：**只依据检索到的上下文回答；若上下文没有相关信息，
必须明确回复“知识库暂未收录”，禁止编造**。从而降低模型幻觉风险。
