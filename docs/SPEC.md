# 双温试饮表及投料接口

试饮卡的字段为 `slip,session,person,material,water,order,first,second,quality`。`water` 为 `hot` 或 `cold`，`order` 为盲码上桌次序，前后评分分别写在 `first`、`second`，质量权重为 0 的记录保留以便回访。操作者另外登记清口空白的 `slip,session,material,water,observer,trace`。空白单和试饮单各自有来源与批次。

`GET /healthz` 为运行探针，`GET /routes` 列表。其余操作接收 POST JSON，CLI `request <path> '<JSON>'` 执行相同功能。

| 接口 | 字段 | 用途 |
|---|---|---|
| `/flight/submit` | `name`, `trial`, `forms`, `blanks` | 提交试饮和独立清口结果 |
| `/flight/dossier` | `name`, `threshold` | 查阅总体、水温边际及控制记录计数 |
| `/flight/session` | `name`, `session`, `limit` | 查阅保留原始标识的场次数据 |
| `/blend/register` | `name`, `formulas` | 录入两类水温同版本的每包固定克数 |
| `/blend/approve` | `name`, `flight` | 从已保存试饮审批配方 |
| `/pantry/add` | `lot`, `material`, `grams` | 登记一批有来源的实有原料 |
| `/packing/pack` | `name`, `blend`, `water`, `count`, `allowed` | 给定单温茶包的生产批次并实际扣料 |
| `/packing/label` | `name` | 输出批次、材料、原料批及克数的 CSV |
| `/packing/collect` | `name`, `recipient` | 记录已称量茶包的领取去向 |
| `/packing/audit` | `name` | 从原料流水核对实际称量 |

面板评分在 0 至 20 之间。配方的原料用整数克表示。批次名和同一请求组合可原样重试，投料与产出写在同一事务。
