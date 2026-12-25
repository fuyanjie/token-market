# 七国市场采购对照

使用仓库的短题缓存与同目录 history 中的独立历史。安装项目依赖后，从仓库根目录按顺序运行。结果写入本目录的 results。

```bash
cd studies/market94_quality_history
python logic_order.py
python arithmetic_order.py
python arithmetic_results.py
python shared_order.py
python shared_results.py
python warning_order.py
python warning_results.py
python test_warning_order.py
```

排序对照中 old 为仅难逻辑，new 为难逻辑加难算术，wide 为所有难题。审计对照固定 new，private、shared、warning 分别代表私有、全部共享、仅异常。
