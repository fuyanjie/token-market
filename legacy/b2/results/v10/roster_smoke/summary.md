# v1.0 run summary (plain means over seeds; inference is done by Experiment)

E = fraud_share (per purchase), E_tok = billed-token share; Q = unweighted mean of q over seller-present tail rounds, simple mean of modes; tail_trade_rate = fraction of runs with >=1 sale to a strategic seller in the last 12 rounds (Q not identifiable / hollow point when low).

| method | π | n | E | E_tok | Q | Q_swap | Q_theft | Q_downgrade | J | quality | cost | tail_trade_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cheapest_fixed | 0.2 | 1 | 0.0000 | 0.0000 | 0.4852 | 0.4611 | 0.4472 | 0.5472 | 0.6208 | 0.6208 | 4.0503 | 0.00 (0/1) |
