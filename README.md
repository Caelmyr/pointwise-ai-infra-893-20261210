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

## 接入

用 `request /routes` 列出操作，`serve` 提供相同的 JSON HTTP 路由。`tasting-sheets run1 orchard sample_data/flight.csv sample_data/blanks.csv` 可导入两张本地表。样品数据和业务字段见 `docs/SPEC.md`。

## 可选容器部署

`docker compose up -d --build` 后，宿主端口 18841 提供服务。命名卷 `tea-pantry` 保存试饮记录、工位账和原料余额。停机用 `docker compose down`。
