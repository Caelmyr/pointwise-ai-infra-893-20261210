# 双温候选复核处置结论（以甲场新工位为准，12 套原双温礼盒工单）

## 1. 两场看板表面相同，承诺不能相同

两场各 4 轮热泡、4 轮冷泡，每水温各两轮 AB、两轮 BA；热泡候选差均为 +2，
冷泡候选差均为两条 +6、两条 −2。`/flight/compare` 显示两场整体看板一致、
两水温边际均值变化均为 0，清口超限计数也都是冷泡 1 张。看板只聚合水温边际，
看不见盲码次序和清口单的来料批，因此必须回到原始单逐场次判定：

| 组合 | 次序结构 | 候选批 `leaf-11` 清口 | 结论 |
|---|---|---|---|
| 甲场热泡 | AB/BA 各 2，次序均值都是 +2 | 同会话同批空白 trace=0，干净 | **支持** |
| 甲场冷泡 | AB 两条均 +6、BA 两条均 −2，AB 均值 +6 ≠ BA 均值 −2（杯位与次序混淆） | 同会话同批超限单 trace=5（阈值 3）+ 一张同批正常复测 trace=1 | **不支持**（两条独立理由） |
| 乙场热泡 | AB/BA 各 2，次序均值都是 +2 | 同批空白干净 | **支持** |
| 乙场冷泡 | +6/−2 在 AB、BA 各出现一次，次序均值都是 +2，无混淆 | 超限单来自旧批 `leaf-10`（列入 `foreign_lots`，不能跨批借用）；当前批 `leaf-11` 同会话空白 trace=1，干净 | **证据上支持**，但本工单以甲场为准，不据此投产 |

要点：乙场那张超限单是旧原料批的观察，对候选批 `leaf-11` 既不能定罪也不能背书；
甲场冷泡则同时存在次序混淆和本批本场次的真实清口告警。所以两个场次不能作同一承诺，
未获支持的组合在 release 中显式登记理由，不允许跨批借用清口观察。

## 2. 实际处置（甲场新工位，12 套原双温礼盒工单）

- 发布 release：`orchard` 绑定 `alpha-flight` 与候选批 `leaf-11`，受支持水温仅 `hot`。
- 候选冷包 `candidate-cold-12` 在投料入口被拒：
  `water cold has no supported evidence in release for orchard`，本轮不向任何未获支持水温投候选配方。
- 同版礼盒要求两包同属一个配方且冷泡也在 release 范围内，冷泡不支持，故 12 套礼盒全部不组（`gift_boxes = 0`）。
- 12 个候选热包作为独立货品生产：批次 `candidate-hot-12`，每包 newleaf 6 g + peel 2 g，
  实扣 newleaf 72 g（全部取自 `leaf-11`）、peel 24 g（取自 `zest-2`），已领取给 `warehouse`，
  标签 CSV 与 `/packing/audit` 流水核对 `correct=true`。
- 旧配方 `house`（`/blend/prior` 签审、无 release）维持原行为：另产 4 个热包
  `legacy-house-hot-4` 交 `shop`，证明正常单温茶包仍可生产、可查账。

## 3. 取舍失去了什么，以及数字如何验证

失去的是礼盒形态与候选冷泡产能：12 套双温礼盒 = 0 套，12 个候选冷包一个未投；
若强行投产，冷泡每包还需 newleaf 8 g + peel 1 g（12 包即 96 g newleaf、12 g peel），
但该水温没有可用证据，不能作这个承诺。

三方对账（`/gift/reconcile`，orchard 口径）：

- 礼盒 0 套，入盒热/冷包均为 0；
- 独立单温包：热泡 14 个 = 正常样例 2 个（`small-order`，`leaf-11` 实扣 12 g）+ 本工单 12 个；
- 实际耗料：newleaf 84 g（12 + 72）、peel 28 g（4 + 24），与两批称量流水逐克一致；
- `leaf-11` 来料 270 g，累计扣 84 g，余 186 g；流水仅两笔：`small-order` 12 g、`candidate-hot-12` 72 g。

## 4. 重投、重启与不重复扣减

- 甲场记录原样重投：`created=false`，摘要 digest 不变；同身份换成乙场内容提交被拒
  （`flight name already reflects different source evidence`），`/flight/overlap` 报出全部不同内容的单号。
- 出厂单同名重试：返回 `reused=true`，`leaf-11` 扣减不增加；脚本对同一 `station.db` 连跑两次，
  所有读数完全一致。
- 重启后从 `/packing/read`、`/release/read`、`/pantry/statement`、`/gift/reconcile` 读回，
  冷泡仍被拒、审计仍正确、库存仍为 186 g，没有第二笔扣料。
- 原始记录保留在 `alpha-flight-*.csv`、`beta-flight-*.csv`，完整机读结论见 `station_report.json`。
