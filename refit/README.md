# 买家重训与复核 · Buyer refits

三种架构 Neural、Hybrid、Ensemble，两个买家 Solo、Dynamic，三个训练日程，合计 18 组。M 为领域静态 10 遍，C 为纯领域链式 10 遍，T 为领域链式 9 遍后静态 1 遍。每臂 3,200 题，每批 40 题，800 步。800 对替换共享 400 个材料块，配对种子 77135–77139。每套实现有 72,000 行，不能把重复评测当作独立题数。

| 文件 | 用途 | Contents |
|---|---|---|
| [cpu.csv](cpu.csv) | 公开 NumPy 训练均值 | CPU means |
| [accelerator.csv](accelerator.csv) | 四卡训练均值 | Batched accelerator means |
| [accelerator_seeds.csv](accelerator_seeds.csv) | 五个种子的全部结果 | Per-seed accelerator results |
| [comparison.csv](comparison.csv) | 按设置、种子、指标对齐，空种子表示均值 | Matched values and differences, blank seed for means |
| [shards.csv](shards.csv) | CPU 分片起止位置和文件摘要 | CPU half-open ranges and file digests |
| [check.py](check.py) | 核对 144 个均值和 720 个逐种子结果 | Audit the two implementations against the published tables |

`item` 是原问与同材料异问的 OUT−IN 均方误差差，`common` 和 `relative` 为共同误差与相对误差部分。`accuracy_id`、`accuracy_source`、`accuracy_combo` 分别按同域 2,000、留来源 1,200、未见组合 1,200 题计百分数。`accuracy_all` 是 4,400 题整体正确率。`cost_all` 是每题平均模拟实付。CPU 整体正确率均值与公开表最大差 0.0080 个百分点。四卡正确率均值差低于 0.000001 个百分点。浮点计算可能影响临界决策，不能要求不同设备逐题一致。

## 从仓库根目录运行 · Run from the repository root

第一条只读取结果表。其余命令在 Linux 的[训练环境](../requirements.txt)执行，输出位置须为空。分片训练和[单进程训练](../docs/REPLICATION.md)二选一。CPU 分片数为 80，`TM_CPUS` 控制进程数。

```sh
python3 -I -B refit/check.py
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
repo="$PWD"
mkdir ../buyer-runs
cd ../buyer-runs
python3 -I -B "$repo/tm.py" train --workers 2 --out bank
TM_CPUS=2 python3 -I -B "$repo/refit/canonical.py"
python3 -I -B "$repo/refit/check.py" --means tables/cpu.csv
```

**可选四卡路径**　在同一外部工作目录，复用 `bank`。需有兼容的 PyTorch 环境和四张已分配的空闲卡，每个进程只可见一张。`TM_CARD` 是分片号 0–3。使用设备调度器或可见性环境变量绑定物理卡，程序不申请设备。先运行参考小批，再为四个分片分别执行 worker，全部完成后执行 audit。以下示例使用 AMD 运行环境，卡号需与授权分配相符。

```sh
python3 -I -B "$repo/ten_pass.py" --base bank --out ref
for i in 0 1 2 3; do
  HIP_VISIBLE_DEVICES=$i TM_CARD=$i python3 -I -B "$repo/refit/worker.py" 0 800 &
done
wait
python3 -I -B "$repo/refit/audit_clean.py" 800
```

## English

Each of the 18 settings combines a buyer and architecture with static mixing (M), domain chaining (C), or nine chained passes followed by one mixed pass (T). Each arm uses 3,200 tasks, 40 per batch and 800 updates. The 800 interventions share 400 material blocks. Five paired seeds give 72,000 records per implementation. The memory contrast subtracts the sibling-question OUT−IN effect from the original-question effect. Accuracies are percentages on 2,000 new-material, 1,200 held-source and 1,200 unseen-combination tasks, plus their union. Costs are simulated per-task payments.

The first command audits the archived grid without training. The CPU workflow runs 80 shards outside the repository. The optional accelerator workflow uses the same training bank and requires PyTorch and four allocated devices. Bind one visible device per worker. Run the audit after all four workers finish. These are buyer refits over cached service deliveries, not base-model inference. The maximum absolute deviation of the CPU mean accuracy on the combined panel is 0.0080 percentage points. The accelerator means match the published accuracy table to floating-point precision.
