# 双温茶配方盲评与投料工作台

## 本机运行

使用 Python 3.11 标准库，在工程根目录执行。

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m steeppanel --store :memory: demo
PYTHONPATH=src python3 -m steeppanel bench --count 1024
PYTHONPATH=src python3 -m steeppanel fault-replay --count 127 --trials 15
```

正常演示保存试饮记录、登记配方和原料、批准当前配方、称量两包热泡茶并读回实扣库存。要保存记录，指定 `--store room.db`。

## 双温候选复核与同版礼盒

`ops/station_run.py` 是本轮工位的端到端处置：保存两场试饮的原始单与独立清口单，按场次/水温/候选批给出受支持范围（`/flight/lot-evidence`），发布 release 后才允许候选配方投料（`/release/publish`），冷泡未获支持时拒绝候选冷包与礼盒，只产出独立热包，并用 `/gift/reconcile` 把礼盒数、单温包数和实际耗料一次对平。脚本可对同一数据库重复执行，重试和重启只回读既有出厂单，不会重复扣料：

```sh
PYTHONPATH=src python3 -I ops/station_run.py
PYTHONPATH=src python3 -I ops/station_run.py
```

产物落在 `ops/output/`：两场原始 CSV、`station_report.json` 与持久化的 `station.db`。

## 接入

用 `request /routes` 列出操作，`serve` 提供相同的 JSON HTTP 路由。`tasting-sheets run1 orchard sample_data/flight.csv sample_data/blanks.csv` 可导入两张本地表。样品数据和业务字段见 `docs/SPEC.md`。

## 可选容器部署

`docker compose up -d --build` 后，宿主端口 18841 提供服务。命名卷 `tea-pantry` 保存试饮记录、工位账和原料余额。停机用 `docker compose down`。
