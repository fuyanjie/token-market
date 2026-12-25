# 获取上游材料与构建本地输入

[逐项许可](README.md) · [版本与下载地址](sources.json) · [准备脚本](prepare.py) · [构建脚本](stage.py)

**只复核结果时无需获取题库或模型。** 从仓库根目录使用 Python 3.12。第一条命令检查三图数据，第二条检查许可清单、负载、错误响应与本地构建。两者均离线。

```bash
python3 -IB experiments/b2/verify.py
python3 -B -S access/test_access.py
```

## 获取数据

先阅读来源条款。plan 只显示版本、上游链接及文件名。确认你有权使用后才传入 --accepted。它只是本地确认，不代替上游许可、注册或审批。将数据放在仓库之外。fetch 需要 curl。build 只用已有文件。以下以 FanOutQA 为例。

```bash
python3 -B -S access/prepare.py plan fan
ROOT="$HOME/TokenMarket-inputs"
python3 -B -S access/prepare.py fetch fan --root "$ROOT" --accepted
python3 -B -S access/prepare.py build fan --root "$ROOT" --accepted
python3 -B -S access/stage.py --root "$ROOT" fan
```

| 标识 | 取得的文件 | 本轮核验 |
|---|---|---|
| wiki | 2Wiki 训练与开发 Parquet | 两个固定地址响应成功，构建时检查文件头尾 |
| mu | MuSiQue 原版 ZIP | [官方页面](https://github.com/StonyBrookNLP/musique)指向 Google Drive。下载到 ROOT 下的 mu/musique_v1.0.zip，再运行 build mu。只取训练与开发的答案版 JSONL |
| fin | FinQA 训练 JSON | 固定地址响应成功，附 Git 对象指纹 |
| tat | TAT-QA 原始训练与开发 JSON | 两个固定地址响应成功，附 Git 对象指纹 |
| fan | FanOutQA 开发 JSON | 真实文件 1,205,846 字节，310 条，Git 对象指纹、记录数和构建前后 SHA-256 已核对 |
| sql | WikiSQL 官方压缩包 | 地址响应成功，构建检查训练、开发及对应表成员。官方整包可能含其他分区 |
| live | LiveSum 训练 JSON | 地址响应成功，构建时按旧读取器路径封装单个训练文件 |
| paper | Qasper v0.3 训练与开发 TGZ | 地址响应成功，构建检查成员 |
| tanq | TANQ v1 开发 JSONL | 官方存储桶地址响应成功，构建逐行解析 |
| burst | BurstGPT 第一段原始轨迹 | 固定地址响应成功。研究优先用随包的时隙计数，不假设用不同版本轨迹能逐时隙复现 |

其余标识替换 fan 即可。先逐个准备所需源，再一次运行 stage.py 并在末尾列出全部所需标识。输出为 ROOT 下的 staged 目录和 inputs.json。它不会覆盖既有目录。需要加入其他源时，在一个新的根目录准备输入。源文件若来自授权的本地副本，按清单的键和文件名存放即可。首次构建记录 SHA-256，后续比较同一份清单。只有部分文件有独立上游内容指纹，地址响应成功不等同于完整内容验证。

## 获取模型

```bash
python3 -B -S access/prepare.py plan q0
python3 -B -S access/prepare.py model q0 --root "$HOME/TokenMarket-models" --accepted
```

第二条会下载指定版本的整个官方仓库，可能很大。仅在有存储、授权和网络的环境运行。需要安装 Hugging Face CLI 并通过官方方式登录。ge 与 ll 等模型需先按上游要求取得访问权限。无权访问时不自动切换到镜像。脚本不接受令牌参数，也不运行远程模型代码。本轮只查模型卡与版本元数据，没有下载权重或执行推理。

q0、q2、q4、q9 为 Qwen，m3、ge、ll、ds、gl、os 对应其余六家族，mini 是旧任务表示模型。清单固定的是本轮核对的官方来源版本。[原实验登记](registry.csv)为当时服务文件。两者不保证相同。重跑前按 service、filename、size 和 registry_sha256 核对。发现差异时单列新版本结果。

## 复现边界

这些脚本构建上游源文件目录。后续可用[任务图接入与训练](../docs/data.md)将 FanOutQA 接入市场。公开数据无法单独还原原研究的筛题、历史相似邻域、排重清单、模型后继调用、计量与监督值。原版研究工作区还依赖上一代 market-unified、原始交付、获授权的评测材料和人工裁定。具有这些输入时，研究侧按 trials/jobs.py 与 trials/deck.py 的流程生成任务图，在独立目录用 tools/training.py 打包。本候选包可在独立工作目录内训练与练习，封存资料始终留在评测端。新采样应报告新版本。

## 比对历史模型

```bash
python3 -B -S access/check_model.py q0 "$HOME/TokenMarket-models/q0"
```

只读比对历史清单中列出的文件，不加载模型，不执行模型仓库脚本。缺少文件、大小不同或 SHA-256 不同均返回失败。官方仓库和当时使用的镜像可能有不同的 README、模板或分片命名，应分别检查，不能凭同名判断等价。
