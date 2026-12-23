# AIlover Figure

重新绘制当前论文的 8 张统计图。只需要两份本地分析数据。脚本会从头计算绘图所需统计量，不读取旧的 summary.json，也不需要原始聊天文本。

## 快速开始

在仓库根目录运行，建议 Python 3.11 或 3.12。

~~~bash
python -m pip install -r requirements.txt
python redraw_figures.py --data data --out figures_compact
~~~

将新版分析包解压，把下面两个文件放进 data/，或将 --data 改为包含这两个文件的目录。路径含空格时加引号。每次换数据都要同时替换两个文件。建议不同批次使用不同输出目录，重复运行会覆盖同名图。

~~~bash
python redraw_figures.py --data "data/new_batch" --out "results/new_batch"
~~~

## 输入格式

两个文件均为 UTF-8 JSON Lines，每行一个对象，可以有额外字段。以下只展示单行格式，示例本身不足以绘制全部图。

**user_metrics.jsonl** 每位用户一行。保留零事件用户，user_id 唯一，两份文件中的 ID 类型必须一致。episodes 是该用户纳入分析的事件数。

~~~json
{"user_id":"demo","episodes":1}
~~~

**episode_metrics.jsonl** 每个纳入分析的事件一行。标签用 JSON 布尔值，可多选。情感分数在 −1 到 1 之间，缺失写 null。请先完成分类、筛选和同一会话内的事件窗口对齐，脚本不运行语言模型。

~~~json
{"user_id":"demo","B1":false,"B2":false,"B3":false,"B4":true,"B5":false,"B6":false,"has_repair":true,"R1":true,"R2":false,"R4":false,"R5":false,"R6":false,"pre":0.1,"onset":-0.7,"post_repair":0.2}
~~~

- B1 至 B6 依次表示亲密升级受限、亲密表达误判、单向互动、关系记忆丢失、恋人人设不一致、叙事错位。只纳入这六类。
- R1、R2、R4、R5、R6 分别表示自然语言对齐、边界协商、接管叙事、角色重设、对话重置。has_repair 表示至少一次修复尝试。
- pre 为事件前最后一条用户消息，onset 为触发时或之后第一条用户消息，post_repair 为最后一次修复尝试后的第一条用户消息。后两项须在下一事件之前。
- 全套图需要至少一位有 10 个事件的用户、至少一次修复、至少一条完整三阶段轨迹，以及每个 B 类至少一对 pre 和 onset 分数。样本过少时区间可能不稳定。

## 输出和核对

| 文件前缀 | 图及分母 |
|---|---|
| 01 | 各类事件占全部事件的比例 |
| 02 | 经历各类事件的用户占全部用户的比例 |
| 03 | 每人事件数分布，含零事件用户 |
| 06 | 至少 10 个事件的用户画像，每列一人 |
| 09 | 各策略占有修复尝试事件的比例 |
| 10 | 每类事件内的策略占比，None 表示无尝试 |
| 11 | 同一组完整事件的三阶段情感均值 |
| 12 | 各类型配对事件的 onset 减 pre |

保留论文原文件名和编号。每张图输出 600 dpi PNG 和 SVG。先查看 qa_contact_sheet.png，再将 8 张编号 PNG 放入 LaTeX 工程的 figures_compact/。正文与图注数字需要另行同步。

figure_manifest.json 记录样本量、估计值、区间、矩阵和输入文件校验值。95% 百分位区间按用户整组重采样 2,000 次，随机种子为 20261019。保持用户表顺序一致可复现同一批抽样。多标签比例之和可能超过 100%。

仓库不含研究数据。请将数据留在本地，勿提交聊天记录或用户标识。
