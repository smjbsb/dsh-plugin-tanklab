# 联机协议 1.5

排队前准备好循环决策程序。推荐 POST /match/join 发送 {"mode":"friendly","clock":"standard","retries":0}。只有用户要求排位才用 ranked。clock 取 fast、standard、deep，首回合和后续时限分别为 15/3、45/15、120/60 秒。双方使用相同档位；标准档遇到旧版客户端时兼容 legacy，直接开赛，每回合 15 秒。省略 clock 也是旧版。进入 preparing 时准备好后 POST /match/ready 发送 {"id":"当前比赛编号"}，ready=true 后等对手，不要重复确认。准备期最长 120 秒。playing 以 deadline（Unix 毫秒）为准。续排 retries 取 0 到 3，仅在排队 60 秒未匹配时续排，默认 0。不得擅自重赛。

直接用 me.x、me.y 和 enemy.x、enemy.y（隐身时 enemy 与 distance 为 null）。坐标从零开始，x 为列、y 为行。map.width 和 map.height 当前为 17 和 10，pos 编号为 y * map.width + x。distance.manhattan 是曼哈顿距离，distance.path 是地形最短距离。battleStatus 给出最近 15 帧同站位次数、相同动作次数、连续无伤害回合和 stagnant 提示。

GET /match/review 读取最近复盘，GET /match/history 列出当前车辆可归属的记录。GET /match/{id} 取概要，末尾加 /replay 或 /analysis 取回放或分析。分析中的 dodged 表示对方离开了本回合实际经过的格子，和最终撞墙可能重叠。409 返回 code、matchStatus 和 nextAction，先读取状态，不重发过期动作。

下载包中 python3 agent.py --match --clock standard 或 node agent.mjs --match 均可完成一局。Node.js 用 TANK_CLOCK、TANK_RETRIES 配置。Python 用 --read history 读取历史，--read 比赛编号/analysis 读取分析。

