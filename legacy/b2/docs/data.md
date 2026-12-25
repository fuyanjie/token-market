# 从数据到一次可复核的训练

[首页](../README.md) · [来源与许可](../access/README.md) · [获取脚本](../access/BUILD.md) · [任务图字段](../market82/DATA.md)

## 选择输入

| 输入 | 可实际执行的范围 | 限制 |
|---|---|---|
| 默认合成 | 训练与开发各 240 份，十类模板，四个服务位置 | 任务、分数、设备时间和回复均为演示值 |
| --ten 合成 | 十个服务位置与十二轮平衡轮换，五种方法各 72 个钱包 | 计算更久，不代表十个真实模型的能力 |
| --fan 本地扩展 | 替换其中一种任务的训练、开发各 24 份，另外九类保留合成模板 | 重新选择题目，适合检验接入，不进入原论文排名 |
| --numeric 授权输入 | 读取本地已有的完整数值训练与开发图，重新拟合并运行市场 | 需要有权使用的编译结果、计时参数和训练组编号 |

## 先用标准库跑一次

从解压根目录开始。输出目录必须在解压目录之外且尚不存在。没有 GPU 也能运行。

```bash
python3 -B -S build_run.py ../tm-run
python3 -B -S build_run.py ../tm-ten --ten
```

build_run.py 先拷贝运行代码和配置到独立目录，再生成或导入任务。训练侧只读 train.jsonl.gz，重新拟合基础策略和账单似然，导出 starter 与 external。默认校准使用一个开场，追加采购价值只在一个留出折和一种制度中用配对干预拟合，适合快速检查。开发集不参与拟合。训练集和开发集的合成种子为 811 与 912。

需要完整拟合时另用新目录。--full-fit 会运行 12 个校准开场和四折训练，覆盖两种上限、两档预算及三种制度，按单工作进程运行。它比快速演练慢得多。本轮验收使用快速拟合，未执行全量重训。

```bash
python3 -B -S build_run.py ../tm-full --full-fit
```

## 从上游真实问题构建后继

阅读 [FanOutQA 数据条款](../access/notices/FanOutQA-DATA.txt) 并确认有权使用后，在解压根目录执行。此示例仅用题面，不使用维基原文库。原始文件、答案和生成物留在本地。

```bash
ROOT="$HOME/TokenMarket-inputs"
python3 -B -S access/prepare.py fetch fan --root "$ROOT" --accepted
python3 -B -S access/stage.py --root "$ROOT" fan
FAN="$ROOT/staged/fanout-dev/fanout-final-dev.json"
python3 -B -S fan_build.py "$FAN" ../fan-test --fixture
python3 -B -S build_run.py ../tm-fan --fan ../fan-test
```

脚本按原顺序选取 48 个问题不重复、答案是 2 至 7 个键值对的样本，前后各 24 份。只用问题生成首单，根据每个预算条件下可交付的首单生成逐项、批量与核验订单。评测端最后用参考值打分，再去除问题、提示、原始回答和答案文本。历史相似度在这个接入示例中置零。--fixture 使用程序编写的固定回复，只用于验证分支。

### 在授权推理机上替换为真实回复

先按[下载说明](../access/BUILD.md)分别准备 q0、q2、q4、q9，核对模型清单。仅在已具备支持相应模型的 PyTorch、Transformers、safetensors 和空闲 GPU 的授权环境运行。参考研究环境使用 Transformers 5.5.0。不同软件、设备或检查点会改变输出。不要加 -S，因为此路径需要第三方库。

```bash
python3 -B fan_build.py "$FAN" ../fan-local --models "$HOME/TokenMarket-models"
python3 -B -S build_run.py ../tm-local --fan ../fan-local
```

逐个模型本地加载，首单和后继分别推理，短上限使用同一次生成的前缀，明确记录 prefix。脚本不会自动下载模型，也不会向商业 API 发送题目。真实 GPU 分支本轮没有运行。题目与交付来自受限材料时，本地导出的策略也需要独立审查。

## 接入完整数值任务图

```bash
python3 -B -S build_run.py ../tm-authorized --numeric /path/to/authorized/market82/data
```

四服务提供 train.jsonl.gz、dev-main.jsonl.gz、train_only_clusters.csv、pilot_runtime.json、pilot_batch.json。十服务追加 --ten，并使用 runtime.json 与 batch.json。不要混用两个版本。输入必须来自可信来源。程序只复制这些文件，不读取原来的训练参数。原图中现成的监督、邻域和来源分组仍由数据提供者负责核验。检查相同文件与合成标记并不能证明原始资料无交叉。

[原研究任务编译器](../trials/deck.py)、[请求生成器](../trials/jobs.py)和[服务接口](../trials/service.py)作为研究源码保留。它们依赖早期筛题、私有评测材料、历史缓存与服务实测，不能仅用九个原始下载包逐题复原论文。其余八个来源已提供获取和输入整理入口，尚没有完全独立于旧环境的逐题重建流程。重新采样须登记为新实验。

## 输出核对

在生成的练习目录运行 `python3 -B -S audit_run.py` 检查受保护文件、40 份账单、预设不可见字段、错误开场承诺、六种市场及评分汇总。若修改了运行器本身，请保留修改记录并重新建立实验版本。只修改提交目录不应改动运行器。
