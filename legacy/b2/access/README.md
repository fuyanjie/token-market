# Token Market 数据与模型发布说明

**审阅结论**　可先发布自有代码、模拟费率、无逐题内容的统计与图表，以及署名后的 BurstGPT 时隙计数。上游任务源和模型按需获取。原始交付、带监督的交易图和封存材料不进入候选包。

核对日期为 2026 年 12 月 17 日。这里记录可查的上游授权、材料边界和本次选包决策。没有取得额外授权。公开下载不自动赋予再分发权。需要归因的材料仍适用原许可，仓库 MIT 仅覆盖作者有权按该条款发布的代码。

[获取与构建](BUILD.md) · [机器可读清单](sources.json) · [首页](../README.md)

## 九个任务来源和一个负载来源

**每行的许可对应上游明确覆盖的部分。** 只需引用作者和结果时，无须随包分发原题。单独有条件可分享的标注，为便于保留来源关系，本次也由使用者从上游获取。下表最后一行是时间负载，不计入任务来源。

| 来源及作者 | 用途 | 依据 | 本次处理 |
|---|---|---|---|
| [2WikiMultihopQA](https://github.com/Alab-NII/2wikimultihop) · Ho 等 | 比较题与文档证据 | [Apache-2.0](https://github.com/Alab-NII/2wikimultihop/blob/13800e5be57df1b4040b9b1588c6c811779e69e9/LICENSE) | 作者标注可附 Apache 文本、保留声明并标明改动。维基段落另核版本与署名。 [实际使用的 Parquet 镜像](https://huggingface.co/datasets/xanhho/2WikiMultihopQA) |
| [MuSiQue](https://github.com/StonyBrookNLP/musique) · Trivedi 等 | 多跳、检索与付费笔记 | [CC-BY-4.0](https://github.com/StonyBrookNLP/musique/blob/922ac98f19a201998dbdae6d7f2887a5258dbdeb/README.md) | 原作者问题与组合标注可署名共享。种子题、别名和段落另审。训练还须避免评测种子重叠。 [官方说明](https://github.com/StonyBrookNLP/musique) |
| [FinQA](https://github.com/czyssrs/FinQA) · Chen 等 | 财报计算与程序 | [MIT (repository)](https://github.com/czyssrs/FinQA/blob/0f16e2867befa6840783e58be38c9efb9229d742/LICENSE) | MIT 覆盖范围内保留版权和许可。财报页面、表和原文未逐一获权，不镜像整个数据包。 [源码说明](https://github.com/czyssrs/FinQA) |
| [TAT-QA](https://github.com/NExTplusplus/TAT-QA) · Zhu 等 | 单题与六问组合 | [CC-BY-4.0](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/README.md) | 标注署名并注明修改。仓库 MIT 只作代码依据。财报另审，本实验曾按原表修正开发组一处重复年份。 [数据声明](https://github.com/NExTplusplus/TAT-QA#license) |
| [FanOutQA](https://github.com/zhudotexe/fanoutqa) · Zhu 等 | 问题、逐条核验与纠错 | [CC-BY-SA-4.0](https://github.com/zhudotexe/fanoutqa/blob/989f4c40d9deea1ecb0897d7a17a9c0fe20d5c33/fanoutqa/data/LICENSE) | 数据目录另有许可。若公开改编题目，须署名、标明修改，并对改编部分沿用同许可或兼容许可。维基材料另审。 [数据许可全文](notices/FanOutQA-DATA.txt) |
| [WikiSQL](https://github.com/salesforce/WikiSQL) · Zhong 等 | 多行查询与拆表 | [BSD-3-Clause (repository)](https://github.com/salesforce/WikiSQL/blob/cffb423077756d04c1bac5bcd45167c86903fbcb/LICENSE) | 保留 BSD 版权、条件、免责声明，不借作者背书。维基原表按来源逐页核查。 [原始仓库](https://github.com/salesforce/WikiSQL) |
| [LiveSum](https://github.com/HKUST-KnowComp/LiveSum) · HKUST-KnowComp | 比赛分段统计与纠错 | [MIT (repository)](https://github.com/HKUST-KnowComp/LiveSum/blob/6fcac3bd825877b80a8662d8cd4b16b0e54e2352/LICENSE) | 官方代码与数据同仓，根目录 MIT。比赛报道未见独立转授权，先只给统计与程序。 [作者说明](https://github.com/HKUST-KnowComp/LiveSum#livesum-dataset) |
| [Qasper](https://huggingface.co/datasets/allenai/qasper) · Dasigi 等 | 段落选择与论文问答 | [CC-BY-4.0](https://huggingface.co/datasets/allenai/qasper/blob/fdc9d8214fbab5dd782958601db4d678e6934a54/qasper.py) | 标注可署名共享。逐篇论文、引用和图表要看原文许可，不能靠数据卡或 arXiv 收录推定。 [数据卡](https://huggingface.co/datasets/allenai/qasper) |
| [TANQ](https://github.com/google-deepmind/tanq) · Akhtar 等 | 多文档检索、分表与单元格评分 | [CC-BY-4.0](https://github.com/google-deepmind/tanq/blob/5c3c6c1b3b224f7f9262adbb3664bb8577d252c4/README.md) | 作者区分代码 Apache 和材料 CC BY。QAMPARI、维基证据及原文分别核查。 [材料说明](https://github.com/google-deepmind/tanq#license-and-disclaimer) |
| [BurstGPT](https://github.com/HPMLL/BurstGPT) · Wang 等 | 到达负载 | [CC-BY-4.0](https://github.com/HPMLL/BurstGPT/blob/d895a53bb7b8ec137d0d2fe203b335835a78c10a/LICENSE) | 可按 CC BY 共享已转换的计数。项目取四个各 4,000 请求的窗口，按 667 个时隙计数，不带请求属性。 [实际变换表](loads.csv) |

### 为什么不能只看 GitHub 顶部的徽章

FanOutQA 的 [MIT](notices/fan-LICENSE) 适用于仓库的一般代码，数据另有 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en)。把原题翻译、改写或拼入可还原的改编材料时，要单独评估相同方式共享义务。独立代码不会仅因读取题库就自动适用该许可。题号、数值和短字段的组合也需检查能否重建材料或影响题库保密。

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.en) 需按合理方式保留作者、来源、适用声明、许可链接及修改说明。不能为上游已授予的权利另加限制。[Apache 2.0 第四条](https://www.apache.org/licenses/LICENSE-2.0#redistribution) 要求分发时提供许可、保留适用声明、标识修改并处理上游 NOTICE。MIT 和 BSD 应随材料保留相应原文。上游声明未覆盖的第三方内容应另行核查，包括 [Wikimedia 文本再使用](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use#7._Licensing_of_Content) 和 [arXiv 非独占分发许可](https://arxiv.org/licenses/nonexclusive-distrib/1.0/)。

**随包署名**　Yuxin Wang 等，[BurstGPT](https://arxiv.org/abs/2401.17644)，[来源](https://github.com/HPMLL/BurstGPT)，[CC BY 4.0](notices/burst-LICENSE)。Token Market 将原始请求变换成上述时隙计数。计数沿用 CC BY 4.0。上游作者未为本研究背书。

## 十个推理模型与一个嵌入模型

表中“可附条件分发”指上游模型许可层面。实际候选包对所有模型都只给出官方入口，不附权重、分词器、模型代码或完整生成内容。十个推理服务的实验登记与当前官方版本分开记录。[实验文件清单](registry.csv) 使用当时的镜像文件摘要，不能由今天的仓库提交号反推历史版本。

| 标识 | 模型 | 上游依据 | 决策 |
|---|---|---|---|
| q0 | [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B) | [Apache-2.0](https://huggingface.co/Qwen/Qwen3.5-0.8B/tree/2fc06364715b967f1860aea9cf38778875588b17) | 可按 Apache 条件分发。保留许可与适用声明，标明改动。 |
| q2 | [Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B) | [Apache-2.0](https://huggingface.co/Qwen/Qwen3.5-2B/tree/15852e8c16360a2fea060d615a32b45270f8a8fc) | 可按 Apache 条件分发。保留许可与适用声明，标明改动。 |
| q4 | [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) | [Apache-2.0](https://huggingface.co/Qwen/Qwen3.5-4B/tree/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a) | 可按 Apache 条件分发。保留许可与适用声明，标明改动。 |
| q9 | [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) | [Apache-2.0](https://huggingface.co/Qwen/Qwen3.5-9B/tree/c202236235762e1c871ad0ccb60c8ee5ba337b9a) | 可按 Apache 条件分发。保留许可与适用声明，标明改动。 |
| m3 | [Ministral-3-3B-Instruct-2512](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512) | [Apache-2.0](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512/tree/d07744a1b69c36ce86636d90ac03c7ca710d40d4) | 可按 Apache 条件分发。保留许可与适用声明，标明改动。 |
| ge | [gemma-3-4b-it](https://huggingface.co/google/gemma-3-4b-it) | [Gemma Terms](https://ai.google.dev/gemma/terms) | 按 Gemma 条款获取。分发模型或衍生模型要附协议、落实使用限制并处理修改说明与通知。 |
| ll | [Llama-3.1-8B-Instruct](https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct) | [Llama 3.1 Community](https://www.llama.com/llama3_1/license/) | 按社区协议获取。再分发模型或包含模型的产品须核对协议副本、NOTICE、Built with Llama 标识、可接受使用政策及规模门槛。 |
| ds | [DeepSeek-V2-Lite-Chat](https://huggingface.co/deepseek-ai/DeepSeek-V2-Lite-Chat) | [DeepSeek model license](https://huggingface.co/deepseek-ai/DeepSeek-V2-Lite-Chat/blob/85864749cd611b4353ce1decdb286193298f64c7/LICENSE) | 按模型协议获取。模型与衍生物分发须传递使用限制、许可、修改与归属声明。 |
| gl | [GLM-4.7-Flash](https://huggingface.co/zai-org/GLM-4.7-Flash) | [MIT](https://huggingface.co/zai-org/GLM-4.7-Flash/tree/7dd20894a642a0aa287e9827cb1a1f7f91386b67) | 可附条件分发 MIT 覆盖部分，保留版权与许可。 |
| os | [gpt-oss-20b](https://huggingface.co/openai/gpt-oss-20b) | [Apache-2.0](https://huggingface.co/openai/gpt-oss-20b/tree/6cee5e81ee83917806bbde320786a8fb61efebee) | 可按 Apache 条件分发。保留许可与适用声明，标明改动。 |
| mini | [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | [Apache-2.0](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41) | 仅用于历史问题相似度。可按 Apache 条件分发。没有历史嵌入权重指纹，不能承诺数值复现。 |

### 最容易忽略的是买方策略参数

- [Llama 3.1 协议第 1.b.i 条](https://www.llama.com/llama3_1/license/)单独涉及使用其材料、输出或结果创建、训练或改进并对外提供的 AI 模型，触发时模型名称须以 Llama 开头。十模型版买方若用这些结果拟合，先按训练输入追踪每一组参数。对外提供前决定适用义务，或独立重训不使用相关结果的版本。四模型 Qwen 演练不能据此认定使用过 Llama。
- [Gemma 第 1、3 节](https://gemma.ai/resources/terms/)与 [DeepSeek 定义及第 4–6 条](https://huggingface.co/deepseek-ai/DeepSeek-V2-Lite-Chat/blob/main/LICENSE)区分生成输出和模型衍生物。两者不主张一般输出权利并不消除使用限制和输入材料权利。判断是否通过输出迁移模型行为时要看目的与实际做法。预测采购收益与模仿模型生成属于不同用途。
- 本轮不分发 policy、invoice、rollout、calibration、外部买方 model.json 或逐题监督数据。它们可以在有权使用的环境中拟合。只发布汇总统计时也不附逐题可逆索引。独立盲测答案和隐藏身份继续由评测端保管。

## 旧版本和图表资产

| 材料 | 检查结论 |
|---|---|
| [GSM8K](https://github.com/openai/grade-school-math/blob/master/LICENSE) | OpenAI MIT。保留版权及许可时可分享许可覆盖的题目。此次新包不重复附历史测试题。 |
| [MATH-500](https://huggingface.co/datasets/HuggingFaceH4/MATH-500) | [PRM800K](https://github.com/openai/prm800k) 与 [MATH](https://github.com/hendrycks/math) 根许可为 MIT。竞赛原题权利与镜像具体范围仍需区分。本次不附题面和参考解答。 |
| 旧 Qwen2.5-Instruct | [0.5B](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct)、[1.5B](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct)、[7B](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) 为 Apache 2.0。[3B](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE) 是研究许可，限研究或评估，不能按全系列 Apache 处理。 |
| [Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc) | 绘图字体按 [SIL OFL 1.1](../experiments/b2/figures/fonts/OFL.txt) 随原版权声明和许可一同保留。 |
| 价格与网页 | 三国 82 店的模拟定价和项目自制图可独立提供。商业网页截图、原始响应、商标及整库价格快照不进入本包。 |

旧仓库中已经存在的历史文件没有从 GitHub 删除。此清单用于本地候选快照，不代表历史版本已逐文件清理。法律归属有争议、需要公开原文或转交受限模型时，应将具体文件、用途和分发方式交由机构授权负责人确认。
