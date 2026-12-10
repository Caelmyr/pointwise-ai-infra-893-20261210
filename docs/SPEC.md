# 双温试饮表及投料接口

试饮卡的字段为 `slip,session,person,material,water,order,first,second,quality`。`water` 为 `hot` 或 `cold`，`order` 为盲码上桌次序，前后评分分别写在 `first`、`second`，质量权重为 0 的记录保留以便回访。操作者另外登记清口空白的 `slip,session,material,water,observer,trace`。空白单和试饮单各自有来源与批次。

`GET /healthz` 为运行探针，`GET /routes` 列表。其余操作接收 POST JSON，CLI `request <path> '<JSON>'` 执行相同功能。

| 接口 | 字段 | 用途 |
|---|---|---|
| `/flight/submit` | `name`, `trial`, `forms`, `blanks` | 提交试饮和独立清口结果 |
| `/flight/dossier` | `name`, `threshold` | 查阅总体、水温边际及控制记录计数 |
| `/flight/session` | `name`, `session`, `limit` | 查阅保留原始标识的场次数据 |
| `/flight/overlap` | `first`,`last` | 对比重投记录，报出同标识不同内容 |
| `/flight/lot-evidence` | `name`,`lot`,`threshold` | 按场次、水温、候选原料批给出可用结论与理由 |
| `/release/publish` | `blend`,`flight`,`lot`,`threshold` | 把配方绑定到不可变试饮与候选批，登记受支持水温 |
| `/release/read` `/release/list` | `blend` | 查签审水温范围及未支持组合的具体原因 |
| `/blend/register` | `name`, `formulas` | 录入两类水温同版本的每包固定克数 |
| `/blend/approve` | `name`, `flight` | 从已保存试饮审批配方 |
| `/pantry/add` | `lot`, `material`, `grams` | 登记一批有来源的实有原料 |
| `/packing/pack` | `name`, `blend`, `water`, `count`, `allowed` | 给定单温茶包的生产批次并实际扣料；受 release 水温范围约束 |
| `/packing/label` | `name` | 输出批次、材料、原料批及克数的 CSV |
| `/packing/collect` | `name`, `recipient` | 记录已称量茶包的领取去向 |
| `/packing/audit` | `name` | 从原料流水核对实际称量 |
| `/gift/assemble` | `name`, `blend`, `hot_batch`, `cold_batch`, `count` | 用两包同配方已称量批次登记同版礼盒，不再扣料 |
| `/gift/deliver` | `name`, `recipient` | 登记礼盒去向，重复领取到他处会被拒绝 |
| `/gift/reconcile` | `blend` | 礼盒数、单温包数与实际耗料三方对账 |

清口单按 `session` 与 `material` 归属：只有同场次、同候选原料批的超限空白能否决该水温；旧批空白只在 `foreign_lots` 中列示，不能跨批借用。看板的水温均值与清口计数相同不代表证据等价，次序均值不一致表示杯位与盲码次序混淆。未进入 release 范围的水温不能用候选配方投料；只有旧配方签审（`/blend/prior`）而无 release 的配方维持原单温生产行为。

面板评分在 0 至 20 之间。配方的原料用整数克表示。批次名和同一请求组合可原样重试，投料与产出写在同一事务。
