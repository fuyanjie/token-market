# 题面、标签和模型回复 · Tasks, labels and model replies

[English](#english) · [逐源许可](rights.csv) · [上游署名](ATTRIBUTION.md) · [模型卡](MODELS.md) · [覆盖与校验值](manifest.csv)

| 供给方式 | 来源 | 题目 | 公开回复 |
|---|---:|---:|---:|
| 按来源随包提供 | 12 | 10,012 | 430,362 |
| 在本地重建题目和标签 | 3 | 4,388 | 0 |
| 合计 | 15 | 14,400 | 430,362 |

每题都有一个从零开始的行号 `index`，与仓库 `open` 中数组对应。每个来源下的 `questions.jsonl` 保存题面和材料，`labels.jsonl` 保存评分答案、任务图和判定依据。`locator.jsonl` 用于定位共享许可的四个上游来源。`responses.jsonl.gz` 中每个角色的数组依次是可见输出、结束原因、输入量和可见输出量。`withheld` 表示筛查保留项，不算空答或错误。行号、来源、标签、任务图、未购回复及事后成本均不得用于买前决策。

**核验命令**　在仓库根目录运行。第一条只需要 Python 标准库，第二条使用仓库依赖。12 源可核对 300,219 个终答，其中 300,198 条路径具有全部回复。核对范围的差异源于 154 份回复命中长数字、联系方式、标识或思考标签等筛查条件。筛查不能证明所有文本均无风险。

```sh
python3 -I -B materials/restore.py --public-only --out ../coverage
python3 -I -B materials/verify.py
```

**本地重建**　仅限符合对应来源条款的非商业研究。使用 curl 和 PyArrow。TabMWP 按非商业相同方式共享，SciQ 限非商业。SciFact 声明和证据标注与论文摘要适用不同许可，数据库许可不保证逐篇摘要可转发。三个来源均不分发原文。请先阅读 [许可与改编说明](ATTRIBUTION.md)。脚本不传送项目内容、不调用模型，仅读入重建所需的上游文件和记录。SciFact 官方分发为压缩包，仅解析语料和训练声明。

```sh
python3 -m pip install pyarrow
python3 -I -B materials/rebuild.py --noncommercial-research --cache ../raw --out ../rebuilt
python3 -I -B materials/restore.py --recovered ../rebuilt --out ../coverage
python3 -I -B materials/verify.py --rebuilt ../rebuilt
```

网络受限时，使用下列官方备用入口，或将已合法取得的对应训练文件放入 `../raw`，按 `TabMWP`、`SciQ`、`SciFact` 命名，不加后缀。文件的 SHA-256 必须与 `rebuild.py` 一致。重建器也接受用摘要命名的文件。可用 `--source SciQ` 等单独重试。上游文件摘要、每题题面和标签指纹必须全部一致。

```sh
python3 -I -B materials/mirror.py TabMWP ../raw --noncommercial-research
python3 -I -B materials/mirror.py SciQ ../raw --noncommercial-research
python3 -I -B materials/rebuild.py --offline --noncommercial-research --cache ../raw --out ../rebuilt
```

**授权缓存**　上游不含模型历史回答。仅当持有完整合法回复缓存时，使用以下命令。每份源文件名为来源英文名称加 `.jsonl.gz`（保留空格），内部按 `index` 和 `replies` 组织。不要提交本地文件。完整缓存含 619,200 份真实回复，可核对 432,000 个终答。评分一致性不能证明上游答案语义无误。

```sh
python3 -I -B materials/restore.py --recovered ../rebuilt --cache ../authorized --out ../controlled
python3 -I -B materials/verify.py --rebuilt ../rebuilt --cache ../controlled
```

## English

Run the commands above from the repository root. The first block checks the 12 bundled sources offline. A zero-based `index` joins tasks to the arrays in `open`. Questions contain the visible assignment. Labels, dependency graphs, source locators and unpurchased replies are evaluator-only. Each reply records visible text, finish reason, input tokens and visible output tokens. The screen withholds 154 replies. Missing replies do not count as empty answers or errors. Of 300,219 verifiable final grades, 300,198 have all path responses.

For eligible noncommercial research, the second block reconstructs 4,388 tasks and labels from TabMWP, SciQ and SciFact. Review the [terms and credits](rights.csv) first. The official sources and local transformations are pinned by file and row digests. The third block supplies download alternatives and an offline mode for lawfully obtained, matching originals. For offline use place the files under `../raw` using their source names without extensions. A mismatch stops the affected source.

Rebuilding tasks does not recover historical model replies. The final commands are for holders of the authorized cache only. The public archive excludes the 188,684 replies associated with the three locally reconstructed sources and the 154 screened replies. Never submit restricted files. The benchmark checks consistency with its scoring rules, not independent semantic ground truth.
